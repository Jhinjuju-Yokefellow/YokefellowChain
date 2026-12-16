#!/usr/bin/env python3
"""Read-only local node audit. Never reads private key contents or starts services."""
import hashlib
import json
from pathlib import Path
import sys
import tomllib


def sha256(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def audit(conf, parent):
    checks = []

    def check(name, ok):
        checks.append({'check': name, 'ok': bool(ok)})

    installed = (conf / 'node.json').exists()
    meta = conf / ('node.json' if installed else 'prepared.json')
    home = parent / ('node' if installed else '.prepared')
    try:
        record = json.loads(meta.read_text())
        role = record['role']
        check('network identity and separate testnet instance', ((record['chain_id'],record['evm_chain_id']) == ('yokefellow-1',9653) and not conf.name.startswith('testnet-')) or ((record['chain_id'],record['evm_chain_id']) == ('yokefellow-testnet-1',9653001) and conf.name.startswith('testnet-')))
        check('recognized role', role in ('validator', 'sentry', 'rpc'))
        check('node home private', home.is_dir() and not home.is_symlink() and not (home.stat().st_mode & 0o077))
        for rel in ('config/priv_validator_key.json', 'config/node_key.json', 'data/priv_validator_state.json'):
            p = home / rel
            check(rel + ' private', p.is_file() and not p.is_symlink() and not (p.stat().st_mode & 0o077) and p.stat().st_uid == home.stat().st_uid)
        check('no standard wallet keyring directories', not any(p.name.startswith('keyring-') for p in home.iterdir()))
        if installed:
            check('binary hash', sha256(Path(record['binary'])) == record['binary_sha'])
            check('genesis hash', sha256(home / 'config/genesis.json') == record['genesis_sha'])
            c = tomllib.loads((home / 'config/config.toml').read_text())
            a = tomllib.loads((home / 'config/app.toml').read_text())
            check('EVM identity', int(a['evm']['evm-chain-id']) == record['evm_chain_id'])
            check('gas configuration', a['minimum-gas-prices'] == record['min_gas_prices'] == '100000000000yoke')
            check('Comet RPC local and safe', c['rpc']['laddr'].startswith('tcp://127.0.0.1:') and c['rpc']['unsafe'] is False and not c['rpc']['pprof_laddr'])
            check('API and gRPC disabled', a['api']['enable'] is False and a['grpc']['enable'] is False and a['grpc-web']['enable'] is False)
            j = a['json-rpc']
            check('EVM RPC restricted', j['enable'] == (role == 'rpc') and j['address'].startswith('127.0.0.1:') and j['ws-address'].startswith('127.0.0.1:') and set(j['api'].split(',')) == {'eth', 'net', 'web3'} and j['allow-insecure-unlock'] is False)
            if role == 'validator':
                check('validator peer discovery disabled', c['p2p']['pex'] is False and not c['p2p']['external_address'] and not c['p2p']['seeds'])
                if record.get('bootstrap_local'):
                    check('local validator P2P loopback', c['p2p']['laddr'].startswith('tcp://127.0.0.1:'))
            check('generated firewall exists (not proof of application)', (conf / 'firewall.nft').is_file())
        else:
            check('prepared identity not installed', not (parent / 'node').exists())
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        check('required files readable and valid', False)
    return {'instance': conf.name, 'stage': 'installed' if installed else 'prepared', 'checks': checks}


def main():
    root = Path('/etc/yokefellow')
    pairs = []
    if any((root / n).exists() for n in ('node.json', 'prepared.json')):
        pairs.append((root, Path('/var/lib/yokefellow')))
    for conf in sorted((root / 'instances').glob('*')):
        if conf.is_dir() and any((conf / n).exists() for n in ('node.json', 'prepared.json')):
            pairs.append((conf, Path('/var/lib/yokefellow-instances') / conf.name))
    reports = [audit(*pair) for pair in pairs]
    print(json.dumps({'nodes': reports, 'limitations': ['No proof of live firewall or external exposure, offline wallet custody, signer isolation, host integrity, quorum or release approval.', 'Prepared nodes are not production-ready. Standard keyring check does not prove no wallet secrets exist. Local consensus keys remain accessible to host root.']}, indent=2))
    return 0 if reports and all(c['ok'] for r in reports for c in r['checks']) else 1


if __name__ == '__main__':
    sys.exit(main())
