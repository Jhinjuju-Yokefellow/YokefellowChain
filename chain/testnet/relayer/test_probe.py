import contextlib
import io
import unittest
from unittest.mock import patch
import probe

class ProbeTest(unittest.TestCase):
    def response(self, url, body=None):
        if url.endswith("/status"):
            chain = "yokefellow-testnet-2" if url.startswith(probe.YF) else "injective-888"
            return {"result":{"node_info":{"network":chain,"version":"0.39.0"},"sync_info":{"catching_up":False,"latest_block_height":"15","latest_block_time":"2026-12-28T15:01:00Z"}}}
        if "/block?" in url:
            return {"result":{"block_id":{"hash":probe.FIRST_BLOCK}}}
        if url == probe.EVM:
            return {"result":"0x59f" if body["method"]=="eth_chainId" else "0x06"}
        if "/staking/" in url:
            return {"params":{"unbonding_time":"1209600s"}}
        if "/supply/" in url:
            from urllib.parse import parse_qs,urlsplit
            denom=parse_qs(urlsplit(url).query)["denom"][0]
            return {"amount":{"denom":denom,"amount":"100" if denom=="erc20:"+probe.CONTRACT else "0"}}
        raise AssertionError(url)

    def test_observed_case_preserved_and_no_activation_claim(self):
        out=io.StringIO()
        with patch.object(probe,"get",side_effect=self.response),contextlib.redirect_stdout(out):
            probe.probe()
        self.assertIn("erc20:"+probe.CONTRACT,out.getvalue())
        self.assertIn("still requires native mapping",out.getvalue())

    def test_wrong_genesis_stops(self):
        def bad(url,body=None):
            if "/block?" in url:
                return {"result":{"block_id":{"hash":"wrong"}}}
            return self.response(url,body)
        with patch.object(probe,"get",side_effect=bad),contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(ValueError,"block-one"):
                probe.probe()

    def test_ambiguous_bank_denom_stops(self):
        def both(url,body=None):
            r=self.response(url,body)
            if "/supply/" in url:
                r["amount"]["amount"]="100"
            return r
        with patch.object(probe,"get",side_effect=both),contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(ValueError,"uniquely"):
                probe.probe()

    def test_wrong_evm_chain_stops(self):
        def bad(url,body=None):
            if url==probe.EVM:
                return {"result":"0x6f0"}
            return self.response(url,body)
        with patch.object(probe,"get",side_effect=bad),contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(ValueError,"EVM chain ID"):
                probe.probe()
