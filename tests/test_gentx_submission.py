import base64
import hashlib
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import verify_gentx_submission as v
import check_gentx_pr as pr


class CryptoTests(unittest.TestCase):
    def test_keccak_known_vectors(self):
        self.assertEqual(v.keccak(b"").hex(), "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470")
        self.assertEqual(v.keccak(b"abc").hex(), "4e03657aea45a94fc7d47ba826c8d667c0d1e6e33a64a036ec44f58fa12d6c45")

    def test_public_ecdsa_and_tamper(self):
        # Fixed mathematical test vector, not any real validator's key.
        digest = v.keccak(b"test-only sign document")
        r = v.point_mul(2, v.G)[0] % v.N
        s = (int.from_bytes(digest, "big") + r) * pow(2, -1, v.N) % v.N
        s = min(s, v.N-s)
        sig = r.to_bytes(32, "big") + s.to_bytes(32, "big") + b"\x00"
        v.verify_ecdsa(v.G, digest, sig)
        with self.assertRaisesRegex(ValueError, "Invalid cryptographic signature"):
            v.verify_ecdsa(v.G, v.keccak(b"tampered sign document"), sig)
        with self.assertRaises(ValueError):
            v.verify_ecdsa(v.G, digest, sig[:-1] + b"\x02")

    def test_raw_fields_reject_duplicates(self):
        valid = v.field(1,b"a") + v.field(2,b"b") + v.field(3,b"c")
        self.assertEqual(v.raw_fields(valid), {10:b"a",18:b"b",26:b"c"})
        with self.assertRaises(ValueError):
            v.raw_fields(valid+v.field(1,b"d"))

    def test_peer_mode_address_validation(self):
        node = "a"*40
        self.assertEqual(v.validate_peer(node+"@example.org:26656", node), "example.org:26656")
        with self.assertRaises(ValueError):
            v.validate_peer(node+"@example.org:0", node)

    def test_duplicate_json_fields_rejected(self):
        with self.assertRaises(ValueError):
            v.no_duplicate_keys([("a", 1), ("a", 2)])


class IntakeTests(unittest.TestCase):
    event = {"base":{"repo":{"full_name":"owner/repo"}}, "head":{"repo":{"full_name":"other/repo"}}, "number":1}
    def entry(self, name, status="added"):
        return {"filename":name, "status":status, "sha":"a"*40}
    @patch.object(pr, "api")
    def test_accepts_two_data_blobs_only(self, api):
        files, blobs = [], []
        for kind, payload in (("gentx", b'{"body":{}}'), ("receipt", b'{"operator_id":"operator"}')):
            digest = hashlib.sha1(f"blob {len(payload)}\0".encode()+payload).hexdigest()
            files.append({"filename":f"genesis/yokefellow-testnet-99/submissions/operator/{kind}.json","status":"added","sha":digest})
            blobs.append({"encoding":"base64","size":len(payload),"content":base64.b64encode(payload).decode()})
        api.side_effect = [files, *blobs]
        chain, op, data = pr.pr_files(self.event)
        self.assertEqual((chain,op),("yokefellow-testnet-99","operator"))
        self.assertEqual(data["gentx"],b'{"body":{}}')
    @patch.object(pr, "api")
    def test_rejects_extra_code(self, api):
        api.return_value = [self.entry("genesis/yokefellow-testnet-99/submissions/operator/gentx.json"), self.entry("genesis/yokefellow-testnet-99/submissions/operator/receipt.json"), self.entry("scripts/evil.py")]
        with self.assertRaisesRegex(ValueError, "precisely"):
            pr.pr_files(self.event)
    @patch.object(pr, "api")
    def test_rejects_different_operators(self, api):
        api.return_value = [self.entry("genesis/yokefellow-testnet-99/submissions/operator/gentx.json"), self.entry("genesis/yokefellow-testnet-99/submissions/other/receipt.json")]
        with self.assertRaisesRegex(ValueError, "exactly one operator"):
            pr.pr_files(self.event)
    @patch.object(pr, "api")
    def test_rejects_replace(self, api):
        api.return_value = [self.entry("genesis/yokefellow-testnet-99/submissions/operator/gentx.json", "modified"), self.entry("genesis/yokefellow-testnet-99/submissions/operator/receipt.json")]
        with self.assertRaisesRegex(ValueError, "only its new submission files"):
            pr.pr_files(self.event)


if __name__ == "__main__":
    unittest.main()
