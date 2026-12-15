import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import entrypoint as ep

class Guards(unittest.TestCase):
    def test_fresh_and_upgrade(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            (home / "data").mkdir()
            (home / "data/priv_validator_state.json").write_text('{"height":"0"}')
            ep.check_fresh(home)
            ep.check_upgrade(home)
            (home / "data/blockstore.db").mkdir()
            with self.assertRaises(RuntimeError): ep.check_fresh(home)
            (home / "data/upgrade-info.json").write_text("{}")
            with self.assertRaises(RuntimeError): ep.check_upgrade(home)

    def test_disk(self):
        with patch.object(ep.shutil, "disk_usage") as usage:
            usage.return_value.free = ep.MIN_FREE_BYTES - 1
            with self.assertRaises(RuntimeError): ep.check_space(Path("/data"))
            usage.return_value.free = ep.MIN_FREE_BYTES
            ep.check_space(Path("/data"))

    def test_peers(self):
        env = dict(YF_PERSISTENT_PEERS="b"*40+"@peer.example:26656",
                   YF_PRIVATE_PEER_IDS="c"*40,
                   YF_EXTERNAL_ADDRESS="sentry.example:12345", YF_MIN_GAS_PRICES="0.000006yoke")
        ep.peer_config(env, "a"*40)
        for changes in ({"YF_PERSISTENT_PEERS":"a"*40+"@peer.example:26656"},
                        {"YF_PRIVATE_PEER_IDS":"b"*40}, {"YF_PRIVATE_PEER_IDS":"bad"},
                        {"YF_EXTERNAL_ADDRESS":"bad"}, {"YF_MIN_GAS_PRICES":"0yoke"},
                        {"YF_PERSISTENT_PEERS":"b"*40+"@sentry.example:12345"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                ep.peer_config(dict(env, **changes), "a"*40)

    def test_nonvoting(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            (home / "config").mkdir()
            (home / "config/priv_validator_key.json").write_text(json.dumps({"pub_key":{"value":"test-public-key"}}))
            ep.check_nonvoting(home, {"validators":[]})
            with self.assertRaises(RuntimeError):
                ep.check_nonvoting(home, {"app_state":{"genutil":{"gen_txs":[{"pubkey":{"key":"test-public-key"}}]}}})

if __name__ == "__main__":
    unittest.main()
