import copy
import json
from pathlib import Path
import re
import tomllib
import unittest
import os
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent
from manage import render, validate, pending_count

def address(value,hrp="yoke"):
    if not isinstance(value,str) or not re.fullmatch(r"0x[0-9a-fA-F]{40}",value) or int(value,16)==0:
        raise ValueError("Supply explicit nonzero EVM public addresses")
    raw=bytes.fromhex(value[2:])
    alphabet="qpzry9x8gf2tvdw0s3jn54khce6mua7l"
    data=[(int.from_bytes(raw,"big")>>i)&31 for i in range(155,-1,-5)]
    check=1
    for v in [ord(c)>>5 for c in hrp]+[0]+[ord(c)&31 for c in hrp]+data+[0]*6:
        top=check>>25
        check=((check&0x1ffffff)<<5)^v
        for i,g in enumerate((0x3b6a57b2,0x26508e6d,0x1ea119fa,0x3d4233dd,0x2a1462b3)):
            if (top>>i)&1:check^=g
    return hrp+"1"+"".join(alphabet[v] for v in data+[((check^1)>>i)&31 for i in range(25,-1,-5)])

class RelayerProfileTest(unittest.TestCase):
    def profile(self):
        p=json.loads((HERE/"profile.example.json").read_text())
        p["hermes_sha256"]="a"*64
        for i,c in enumerate(p["chains"]):
            c.update(rpc="http://127.0.0.1:26657",grpc="http://127.0.0.1:9090",
                     websocket="ws://127.0.0.1:26657/websocket",
                     public_signer=address("0x"+str(i+1)*40,c["account_prefix"]),
                     min_balance_atoms=100,gas_price=100000000000,trusting_period="7days",
                     pubkey_type=c["pubkey_type"] or "/injective.crypto.v1beta1.ethsecp256k1.PubKey")
        return p

    def test_empty_profile_refused(self):
        with self.assertRaises(ValueError):
            validate(json.loads((HERE/"profile.example.json").read_text()))

    def test_bootstrap_has_no_permitted_paths_or_automatic_clearing(self):
        d=tomllib.loads(render(self.profile(),Path("/tmp/relayer-test")))
        self.assertFalse(d["mode"]["clients"]["enabled"])
        self.assertFalse(d["mode"]["connections"]["enabled"])
        self.assertFalse(d["mode"]["channels"]["enabled"])
        self.assertTrue(d["mode"]["packets"]["enabled"])  # Required by Hermes validator.
        self.assertFalse(d["mode"]["packets"]["clear_on_start"])
        self.assertEqual(d["mode"]["packets"]["clear_interval"],0)
        self.assertEqual(d["rest"], {"enabled":False,"host":"127.0.0.1","port":39003})
        self.assertEqual(d["telemetry"]["host"],"127.0.0.1")
        self.assertTrue(all(c["packet_filter"]["list"]==[] for c in d["chains"]))
        self.assertTrue(all(c["trusted_node"] is False for c in d["chains"]))

    @unittest.skipUnless(os.environ.get('HERMES_BIN'), 'set HERMES_BIN to the verified Hermes executable')
    def test_real_hermes_parser(self):
        with tempfile.TemporaryDirectory() as td:
            cfg=Path(td)/'config.toml'
            cfg.write_text(render(self.profile(),Path(td)/'keys'))
            subprocess.run([os.environ['HERMES_BIN'], '--config', str(cfg), 'config', 'validate'], check=True, timeout=30)

    def test_active_requires_evidence_and_exact_identifiers(self):
        p=self.profile()
        p["mode"]="active"
        with self.assertRaises(ValueError):validate(p)
        for i,c in enumerate(p["chains"]):
            c.update(channel=f"channel-{i+10}",client=f"07-tendermint-{i}",connection=f"connection-{i}")
        with self.assertRaises(ValueError):validate(p)
        p["path_evidence_sha256"]="b"*64
        d=tomllib.loads(render(p,Path("/tmp/relayer-test")))
        self.assertTrue(d["mode"]["packets"]["enabled"])
        self.assertTrue(d["mode"]["packets"]["clear_on_start"])
        self.assertEqual(d["mode"]["packets"]["clear_interval"],10)
        self.assertFalse(d["mode"]["connections"]["enabled"])
        self.assertEqual(d["chains"][0]["packet_filter"]["list"],[["transfer","channel-10"]])
        self.assertEqual(d["chains"][1]["packet_filter"]["list"],[["transfer","channel-11"]])

    def test_wrong_chain_and_shared_keys_refused(self):
        p=self.profile()
        p["chains"][1]["id"]="injective-1"
        with self.assertRaises(ValueError):validate(p)
        p=self.profile()
        p["chains"][1]["public_signer"]=address("0x"+"1"*40,"inj")
        with self.assertRaises(ValueError):validate(p)

    def test_mainnet_yokefellow_refused(self):
        p=self.profile()
        p["chains"][0]["id"]="yokefellow-1"
        with self.assertRaises(ValueError):validate(p)

    def test_rc3_fee_floor_and_signing_type(self):
        p=self.profile()
        p["chains"][0]["gas_price"]=1
        with self.assertRaises(ValueError):validate(p)
        p=self.profile()
        p["chains"][1]["pubkey_type"]="/cosmos.crypto.secp256k1.PubKey"
        with self.assertRaises(ValueError):validate(p)

    def test_reject_remote_plaintext(self):
        p=self.profile()
        p["chains"][1]["rpc"]="http://example.org:26657"
        with self.assertRaises(ValueError):validate(p)

    def test_pending_count(self):
        self.assertEqual(pending_count({"forward":{"unreceived_packets":[1,2],"unreceived_acks":[]},
                                        "reverse":{"unreceived_packets":[],"unreceived_acks":[3]}}),3)

if __name__=="__main__":unittest.main()

