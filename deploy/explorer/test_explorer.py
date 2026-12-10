import unittest
from explorer import Explorer, endpoint, quantity, HASH, CHAIN, EVM
import datetime as dt
import time
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from threading import Thread
from explorer import server_for

H=lambda n:format(n,"064x")
A=lambda n:format(n,"040x")
NOW=2000000000
def stamp(h):return dt.datetime.fromtimestamp(NOW-5*(10-h),dt.timezone.utc).isoformat()
class Fixture:
    def __init__(self):self.wrong=False;self.disagree=False;self.stale=False;self.tx_wrong=False
    def eth(self,m,p):
        if m=="eth_chainId":return hex(1 if self.wrong else EVM)
        if m=="eth_blockNumber":return "0xa"
        if m=="eth_getBlockByNumber":
            h=int(p[0],16);return {"number":hex(h),"hash":"0x"+H(100+h+(1 if self.disagree and h==9 else 0)),"transactions":["0x"+H(501)]}
        if m=="eth_call":return "0x"+H(10**18)
        if m=="eth_getBalance":return hex(12)
        if m=="eth_getTransactionByHash":return {"hash":p[0],"blockNumber":"0x9","blockHash":"0x"+H(109),"from":"0x"+A(1),"to":"0x"+A(2),"value":"0x1"}
        if m=="eth_getTransactionReceipt":return {"transactionHash":p[0],"blockNumber":"0x9","blockHash":"0x"+H(999 if self.tx_wrong else 109),"status":"0x1","gasUsed":"0x5208","effectiveGasPrice":"0x2"}
        raise AssertionError(m)
    def query(self,p,**kw):
        h=kw.get("height",10)
        header={"chain_id":CHAIN,"height":str(h),"time":stamp(h),"app_hash":H(900+h),"proposer_address":A(1)}
        if p=="/status":return {"node_info":{"network":CHAIN},"sync_info":{"latest_block_height":"10","latest_block_time":stamp(0 if self.stale else 10),"catching_up":False}}
        if p=="/block":return {"block_id":{"hash":H(h)},"block":{"header":header,"data":{"txs":["fixture"]}}}
        if p=="/validators":return {"block_height":str(h),"total":"4","validators":[{"address":A(i),"voting_power":"25"} for i in range(1,5)]}
        if p=="/commit":return {"signed_header":{"header":header,"commit":{"block_id":{"hash":H(h)},"signatures":[{"validator_address":A(i),"block_id_flag":2} for i in range(1,4)]}}}
        raise AssertionError(p)
class Tests(unittest.TestCase):
    def setUp(self):
        self.r=Fixture();self.other=Fixture()
        self.e=Explorer({"evm_first_block_hash":"0x"+H(101),"comet_first_block_hash":H(1)},rpc=self.r,independent=self.other,now=lambda:NOW)
    def test_snapshot_and_supply(self):
        self.e.refresh();s=self.e.snapshot()
        self.assertEqual(s["status"],"healthy");self.assertEqual(s["independent_comparison"],"matched");self.assertEqual(s["height"],9);self.assertEqual(s["yes_supply_atoms"],str(10**18));self.assertEqual(s["signed_voting_power"],"75");self.assertEqual(s["sample_mean_block_seconds"],5)
    def test_chain_and_comparison_fail_closed(self):
        for fixture,field in [(self.r,"wrong"),(self.other,"disagree")]:
            setattr(fixture,field,True);self.e.refresh();self.assertEqual(self.e.snapshot()["status"],"unavailable");setattr(fixture,field,False)
    def test_stale_sample(self):
        self.e.refresh();self.e.now=lambda:NOW+91;self.assertEqual(self.e.snapshot()["status"],"unavailable")
    def test_lookup_receipt_and_bounds(self):
        self.e.refresh();self.assertEqual(self.e.lookup("block","9")["height"],9)
        with self.assertRaises(ValueError):self.e.lookup("block","10")
        self.assertEqual(self.e.lookup("account","0x"+A(2))["balance_yes_atoms"],"12")
        self.assertEqual(self.e.lookup("transaction","0x"+H(501))["fee_yes_atoms"],"42000")
        self.r.tx_wrong=True
        with self.assertRaises(ValueError):self.e.lookup("transaction","0x"+H(501))
    def test_origins(self):
        self.assertEqual(endpoint("http://127.0.0.1:8545"),"http://127.0.0.1:8545")
        for url in ["http://example.com","https://user:password@example.com","https://example.com/a","https://example.com/?q=1"]:
            with self.assertRaises(ValueError):endpoint(url)
    def test_http_readonly(self):
        self.e.refresh();s=server_for(self.e,0);t=Thread(target=s.serve_forever,daemon=True);t.start()
        u="http://127.0.0.1:"+str(s.server_port)
        try:
            with urlopen(u+"/healthz") as r:self.assertEqual(r.status,200)
            with urlopen(u+"/") as r:self.assertIn(b"Network explorer",r.read());self.assertIn("default-src 'none'",r.headers["Content-Security-Policy"])
            for req,code in [(Request(u+"/",data=b"{}"),405),(u+"/rpc",404)]:
                with self.assertRaises(HTTPError) as e:urlopen(req)
                self.assertEqual(e.exception.code,code)
        finally:s.shutdown();s.server_close();t.join()
if __name__=="__main__":unittest.main()
