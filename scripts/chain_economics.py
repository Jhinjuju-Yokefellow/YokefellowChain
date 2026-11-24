#!/usr/bin/env python3
"""Read-only native YES economic baseline and explicit local bank workload."""
import argparse
from datetime import datetime
from decimal import Decimal
import json
from pathlib import Path
import statistics
import subprocess
import time
import urllib.request
import urllib.error

import validator_rotation as rotation

UNIT = 10**18
ROOT = Path(__file__).resolve().parents[1]
COSMOS_ID = 'yokefellow-dev-1'
EVM_ID = 84532026
DENOM = 'fellow'
SUPPLY = 4000*UNIT
GAS = 200000
FEE = 200000


def yes(amount):
    return format(Decimal(int(amount))/Decimal(UNIT), 'f')


def rpc(url, method, params):
    req = urllib.request.Request(url, data=json.dumps(dict(
        jsonrpc='2.0', id=1, method=method, params=params)).encode(),
        headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req, timeout=15) as reply:
        obj = json.load(reply)
    if 'error' in obj:
        raise ValueError(f'{method}: {obj["error"]}')
    return obj['result']


def power_summary(validators):
    powers = sorted((int(v['voting_power']) for v in validators), reverse=True)
    total = sum(powers)
    if not powers or total <= 0:
        raise ValueError('no live voting power')
    q = 2*total//3+1
    cumulative=0
    for i,power in enumerate(powers,1):
        cumulative += power
        if cumulative >= total-q+1:
            break
    return dict(active_validators=len(powers),total_voting_power=total,
                quorum_power=q,blocking_power=total-q+1,
                minimum_largest_validators_to_block=i,
                largest_voting_share=powers[0]/total,
                validators=validators)


def receipt_fee(receipt, tx=None):
    price=receipt.get('effectiveGasPrice')
    if price is None and tx is not None:
        price=tx.get('gasPrice')
    if price is None:
        raise ValueError('receipt lacks effective gas price')
    return int(receipt['gasUsed'],16)*int(price,16)


def query(binary, endpoint, *args):
    return rotation.call_json(str(binary),'query',*args,'--node',endpoint,
                              '--output','json')


def supply(binary, endpoint):
    result=query(binary,endpoint,'bank','total')
    coins=[int(c['amount']) for c in result['supply'] if c['denom']==DENOM]
    if coins != [SUPPLY]:
        raise ValueError(f'unexpected native YES supply: {coins}')
    return coins[0]


def audit(args):
    base=args.base.resolve()
    binary=args.binary.resolve()
    rotation.baseline(base)
    comet=f'http://127.0.0.1:{36657+args.node}'
    endpoint=f'tcp://127.0.0.1:{36657+args.node}'
    evm=f'http://127.0.0.1:{28545+10*args.node}'
    status=rotation.read_json(comet+'/status')['result']
    if status['node_info']['network'] != COSMOS_ID or status['sync_info']['catching_up']:
        raise ValueError('wrong chain or unsynchronized node')
    if int(rpc(evm,'eth_chainId',[]),16)!=EVM_ID:
        raise ValueError('wrong EVM chain')
    before=supply(binary,endpoint)
    height=int(status['sync_info']['latest_block_height'])
    validators=rotation.read_json(f'{comet}/validators?height={height}&per_page=100')['result']
    if int(validators['total']) != len(validators['validators']):
        raise ValueError('validator pagination required')
    gas_price=int(rpc(evm,'eth_gasPrice',[]),16)
    fees={}
    for module in ('staking','distribution','slashing','mint','feemarket'):
        try:
            fees[module]=query(binary,endpoint,module,'params')
        except (subprocess.CalledProcessError, ValueError) as exc:
            fees[module]={'query_unavailable':type(exc).__name__}
    latest=int(rpc(evm,'eth_blockNumber',[]),16)
    observed=[]
    timestamps=[]
    total_gas=total_fees=0
    tx_count=failed=0
    for h in range(max(1,latest-args.blocks+1),latest+1):
        block=rpc(evm,'eth_getBlockByNumber',[hex(h),True])
        if block is None:
            raise ValueError(f'missing EVM block {h}')
        timestamps.append(int(block['timestamp'],16))
        for tx in block['transactions']:
            receipt=rpc(evm,'eth_getTransactionReceipt',[tx['hash']])
            if receipt is None:
                raise ValueError('missing receipt for mined transaction')
            fee=receipt_fee(receipt,tx)
            gas=int(receipt['gasUsed'],16)
            total_fees+=fee
            total_gas+=gas
            tx_count+=1
            failed+=int(receipt.get('status')=='0x0')
            observed.append(dict(hash=tx['hash'],gas_used=gas,fee_fellow=str(fee),
                                 fee_yes=yes(fee),status=receipt.get('status')))
    elapsed=timestamps[-1]-timestamps[0] if len(timestamps)>1 else 0
    report=dict(chain=COSMOS_ID,evm_chain_id=EVM_ID,node=args.node,
                supply_fellow=str(before),supply_yes=yes(before),
                live_voting_power=power_summary(validators['validators']),
                module_params=fees,quoted_gas_price_fellow=str(gas_price),
                illustrative_fee_yes={str(g):yes(g*gas_price) for g in (21000,100000,300000,1000000)},
                observed_evm=dict(blocks=len(timestamps),transactions=tx_count,failed=failed,
                                  total_gas=total_gas,total_fees_fellow=str(total_fees),
                                  total_fees_yes=yes(total_fees),sample_elapsed_seconds=elapsed,
                                  mean_block_interval_seconds=elapsed/(len(timestamps)-1) if len(timestamps)>1 else None,
                                  receipts=observed),
                limits=['Quoted eth_gasPrice is not a measured fee or a guaranteed inclusion price.',
                        'EVM receipt fees exclude Cosmos-native transactions and do not measure validator distributions.',
                        'A quiet chain cannot establish peak throughput or sustainable validator revenue.'])
    if args.transactions:
        if not args.execute:
            raise ValueError('bank workload requires --execute')
        home=base/'node0/evmd'
        recipient_home=base/'node4/evmd'
        recipient=subprocess.run([str(binary),'keys','show','node4','-a',
                                  '--home',str(recipient_home),'--keyring-backend','test'],
                                 check=True,capture_output=True,text=True).stdout.strip()
        if not recipient.startswith('yoke1'):
            raise ValueError('unexpected recipient address')
        results=[]
        for i in range(args.transactions):
            start=time.monotonic()
            broadcast=rotation.call_json(str(binary),'tx','bank','send','node0',recipient,'1fellow',
                    '--home',str(home),'--keyring-backend','test','--chain-id',COSMOS_ID,
                    '--node',endpoint,'--gas',str(GAS),'--fees',str(FEE)+'fellow','--yes','--output','json')
            if int(broadcast.get('code',0)):
                raise ValueError(f'broadcast rejected: {broadcast}')
            txhash=broadcast['txhash']
            deadline=time.monotonic()+45
            while True:
                try:
                    confirmed=query(binary,endpoint,'tx',txhash)
                    if int(confirmed.get('height',0))>0:
                        break
                except subprocess.CalledProcessError:
                    pass
                if time.monotonic()>=deadline:
                    raise TimeoutError(f'confirmation unknown for {txhash}; do not rebroadcast automatically')
                time.sleep(.5)
            if int(confirmed.get('code',0)):
                raise ValueError(f'finalized transaction failed: {txhash}')
            results.append(dict(hash=txhash,height=int(confirmed['height']),
                                gas_used=int(confirmed['gas_used']),fee_fellow=str(FEE),
                                confirmation_seconds=round(time.monotonic()-start,3)))
        after=supply(binary,endpoint)
        report['bank_workload']=dict(transactions=len(results),total_sent_fellow=str(len(results)),
                                    total_fee_fellow=str(len(results)*FEE),total_fee_yes=yes(len(results)*FEE),
                                    mean_confirmation_seconds=statistics.mean(r['confirmation_seconds'] for r in results),
                                    supply_unchanged=after==before,receipts=results,
                                    limits='Sequential Cosmos bank transfers, not EVM contract load or maximum TPS.')
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base',type=Path,default=rotation.DEFAULT_BASE)
    p.add_argument('--binary',type=Path,default=rotation.DEFAULT_BINARY)
    p.add_argument('--node',type=int,choices=range(5),default=4)
    p.add_argument('--blocks',type=int,default=20)
    p.add_argument('--transactions',type=int,default=0)
    p.add_argument('--execute',action='store_true')
    args=p.parse_args()
    if not 1<=args.blocks<=100 or not 0<=args.transactions<=50:
        p.error('blocks must be 1..100 and transactions 0..50')
    if args.transactions and not args.execute:
        p.error('explicit --execute required for transfers')
    print(json.dumps(audit(args),indent=2))


if __name__=='__main__':
    main()
