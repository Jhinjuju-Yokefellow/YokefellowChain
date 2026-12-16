import base64
import unittest
from unittest.mock import patch
from testnet_qualification import *

class QualificationTests(unittest.TestCase):
    key = base64.b64encode(bytes(range(1,33))).decode()
    anchor = "a"*64
    def chunk(self, days=30, misses=0):
        # 721 samples one hour apart, with contiguous synthetic blocks.
        rows = []
        parent = ""
        for i in range(days*24+1):
            block = self.anchor if i==0 else hashlib.sha256(str(i).encode()).hexdigest()
            rows.append([i+1,block,parent,1700000000+i*3600,int(i>=misses)])
            parent = block
        return {"chain_id":CHAIN,"anchor":self.anchor,"consensus_key":self.key,"records":rows}
    def test_valid_and_excused(self):
        c = self.chunk(misses=40)
        with self.assertRaises(ValueError): summarize([c],[],30)
        r=summarize([c],[{"first":1,"last":10,"reason":"approved restart"}],30)
        self.assertEqual(r["eligible_blocks"],711)
        self.assertEqual(r["signed_blocks"],681)
    def test_short_gaps_duplicate_and_wrong_chain(self):
        for c in (self.chunk(29),{**self.chunk(),"chain_id":"yokefellow-1"}):
            with self.assertRaises(ValueError): summarize([c],[],30)
        c=self.chunk();c["records"].pop(20)
        with self.assertRaises(ValueError): summarize([c],[],30)
        c=self.chunk();c["records"][20][2]="b"*64
        with self.assertRaises(ValueError): summarize([c],[],30)
    def test_agreement_and_anchor(self):
        h={"time":"2026-12-16T00:00:00Z"}
        c={"signatures":[{"block_id_flag":2,"validator_address":public_address(self.key),"signature":"example"}]}
        record=(h,c,self.anchor,"")
        with patch("testnet_qualification.fetch",return_value=record):
            self.assertEqual(collect(["http://127.0.0.1:1","http://127.0.0.1:2"],self.anchor,self.key,1,1)["records"][0][-1],1)
            with self.assertRaises(ValueError): collect(["http://127.0.0.1:1","http://127.0.0.1:2"],"b"*64,self.key,1,1)
        with patch("testnet_qualification.fetch",side_effect=[record,(h,c,"b"*64,"")]):
            with self.assertRaises(ValueError): compare(["a","b"],1,public_address(self.key))
        with self.assertRaises(ValueError): rpc_origin("https://example.com")
