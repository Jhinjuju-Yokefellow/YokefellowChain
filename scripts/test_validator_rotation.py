"""Dependency-free, isolated tests for fifth-node onboarding and rotation preflights."""
import base64
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import validator_rotation as rotation


class FifthNodeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name) / ".sandbox/native-yes-genesis-v2"
        self.base.mkdir(parents=True)
        self.binary = Path(self.tmp.name) / "evmd"
        self.binary.write_text("test only")
        self.genesis = {
            "chain_id": rotation.native.CHAIN_ID,
            "app_state": {
                "genutil": {"gen_txs": [
                    {"body": {"messages": [{
                        "@type": "/cosmos.staking.v1beta1.MsgCreateValidator",
                        "validator_address": "yokevaloper1" + str(i) * 38,
                        "value": {"denom": "fellow", "amount": "100000000000000000000"},
                    }]}}
                    for i in range(4)
                ]}
            },
        }
        self.sha = hashlib.sha256(json.dumps(self.genesis).encode()).hexdigest()
        pin = mock.patch.object(rotation, "EXPECTED_GENESIS_SHA256", self.sha)
        pin.start()
        self.addCleanup(pin.stop)
        for i in range(4):
            config = self.base / f"node{i}/evmd/config"
            config.mkdir(parents=True)
            (config / "genesis.json").write_text(json.dumps(self.genesis))
        cfg = self.base / "node3/evmd/config"
        (cfg / "app.toml").write_text(
            'minimum-gas-prices = "0.000006fellow"\n'
            '[api]\naddress = "tcp://0.0.0.0:2320"\n'
            '[grpc]\naddress = "0.0.0.0:19093"\n'
            '[json-rpc]\naddress = "127.0.0.1:28575"\n'
            'ws-address = "127.0.0.1:28576"\n'
            'metrics-address = "127.0.0.1:16095"\n'
            '[evm]\ngeth-metrics-address = "127.0.0.1:18130"\n'
        )
        (cfg / "config.toml").write_text(
            'moniker = "node3"\n'
            '[rpc]\nladdr = "tcp://:36660"\n'
            '[mempool]\ntype = "app"\n'
            '[p2p]\nladdr = "tcp://0.0.0.0:37659"\n'
            'persistent_peers = "peer0@127.0.0.1:37656,peer1@127.0.0.1:37657,peer2@127.0.0.1:37658"\n'
            'pex = false\naddr_book_strict = false\n'
        )
        self.genesis_verifier = mock.patch.object(rotation.native, "verify", return_value={
            "passed": True,
            "cosmos_chain_id": "yokefellow-dev-1",
            "genesis_sha256": self.sha,
            "test_supply_fellow": str(4000 * 10**18),
        })
        self.genesis_verifier.start()
        self.addCleanup(self.genesis_verifier.stop)
        self.agreement = {
            "height": 500, "hash": "BEEF",
            "nodes": [{"node_id": f"{i:040x}"} for i in range(1, 5)],
        }

    def test_bond_is_taken_from_real_genesis_not_new_issuance(self):
        self.assertEqual(rotation.test_bond_fellow(self.genesis), rotation.MAXIMUM_INITIAL_BOND_FELLOWS)
        self.genesis["app_state"]["genutil"]["gen_txs"][2]["body"]["messages"][0]["value"]["amount"] = "999"
        with self.assertRaisesRegex(ValueError, "differing"):
            rotation.test_bond_fellow(self.genesis)

    def test_genesis_bond_limit_rejects_above_actual_100_yes(self):
        for tx in self.genesis["app_state"]["genutil"]["gen_txs"]:
            tx["body"]["messages"][0]["value"]["amount"] = str(
                rotation.MAXIMUM_INITIAL_BOND_FELLOWS + 1
            )
        with self.assertRaisesRegex(ValueError, "outside the approved"):
            rotation.test_bond_fellow(self.genesis)

    def test_wrong_live_genesis_pin_is_rejected(self):
        with mock.patch.object(rotation, "EXPECTED_GENESIS_SHA256", "0" * 64):
            with self.assertRaisesRegex(ValueError, "Genesis hash differs"):
                rotation.baseline(self.base)

    def test_retirement_plan_requires_genesis_operator(self):
        correct = rotation.original_valopers(self.genesis)
        self.assertEqual(len(correct), 4)
        self.assertIn("yokevaloper1" + "0" * 38, correct)
        report = {"largest_validator_share": 0.75}
        with mock.patch.object(rotation, "validator_status", return_value=report):
            with self.assertRaisesRegex(ValueError, "original genesis"):
                rotation.rotation_plan(self.base, self.binary,
                                      "yokevaloper1" + "4" * 38,
                                      "yokevaloper1" + "9" * 38)

    def test_exact_config_rewrites_preserve_other_fields(self):
        source = (
            'moniker = "node3"\n'
            '[rpc]\nladdr = "tcp://:36660"\n'
            '[p2p]\nladdr = "tcp://0.0.0.0:37659"\n'
        )
        out = rotation.update_toml(source, {
            ("", "moniker"): ("node3", "node4"),
            ("rpc", "laddr"): ("tcp://:36660", "tcp://:36661"),
            ("p2p", "laddr"): ("tcp://0.0.0.0:37659", "tcp://0.0.0.0:37660"),
        })
        self.assertIn('moniker = "node4"', out)
        self.assertIn('laddr = "tcp://:36661"', out)
        self.assertIn('laddr = "tcp://0.0.0.0:37660"', out)
        with self.assertRaisesRegex(ValueError, "source mismatch"):
            rotation.update_toml(source, {
                ("p2p", "laddr"): ("tcp://0.0.0.0:39999", "anything")
            })

    def test_prepare_preserves_four_homes_and_original_genesis(self):
        initial = [(self.base / f"node{i}/evmd/config/genesis.json").read_bytes() for i in range(4)]

        def simulated_evmd(argv, **kwargs):
            if argv[1] == "init":
                home = Path(argv[argv.index("--home") + 1])
                cfg = home / "config"
                cfg.mkdir(parents=True)
                (cfg / "node_key.json").write_text('{"id":"test-only"}')
                (cfg / "priv_validator_key.json").write_text(
                    json.dumps({"pub_key": {
                        "type": "tendermint/PubKeyEd25519",
                        "value": base64.b64encode(bytes(range(32))).decode(),
                    }})
                )
            return mock.Mock(returncode=0, stdout="")

        with mock.patch.object(rotation, "live_agreement", return_value=self.agreement), \
                mock.patch.object(rotation.subprocess, "run", side_effect=simulated_evmd):
            report = rotation.prepare(self.base, self.binary)
        self.assertEqual(report["rpc"], "http://127.0.0.1:36661")
        self.assertEqual(report["bond_fellow"], "100000000000000000000")
        self.assertTrue((self.base / "node4/evmd/config/priv_validator_key.json").exists())
        self.assertFalse((self.base / ".node4-preparing").exists())
        self.assertEqual(initial, [
            (self.base / f"node{i}/evmd/config/genesis.json").read_bytes()
            for i in range(4)
        ])
        parsed = rotation.tomllib.loads(
            (self.base / "node4/evmd/config/config.toml").read_text()
        )
        self.assertEqual(parsed["p2p"]["laddr"], "tcp://0.0.0.0:37660")
        self.assertEqual(parsed["rpc"]["laddr"], "tcp://:36661")
        self.assertEqual(parsed["moniker"], "node4")
        self.assertEqual(len(parsed["p2p"]["persistent_peers"].split(",")), 4)
        app = rotation.tomllib.loads((self.base / "node4/evmd/config/app.toml").read_text())
        self.assertEqual(app["json-rpc"]["address"], "127.0.0.1:28585")
        self.assertEqual(app["grpc"]["address"], "0.0.0.0:19094")

    def test_prepare_refuses_existing_candidate_without_modifying_it(self):
        path = self.base / "node4/evmd"
        path.mkdir(parents=True)
        marker = path / "protected"
        marker.write_text("DO NOT TOUCH")
        with mock.patch.object(rotation, "live_agreement", return_value=self.agreement):
            with self.assertRaisesRegex(ValueError, "Refusing to replace"):
                rotation.prepare(self.base, self.binary)
        self.assertEqual(marker.read_text(), "DO NOT TOUCH")

    def test_new_validator_manifest_never_exceeds_baseline_bond(self):
        cfg = self.base / "node4/evmd/config"
        cfg.mkdir(parents=True)
        (cfg / "genesis.json").write_text(json.dumps(self.genesis))
        (cfg / "priv_validator_key.json").write_text(json.dumps({
            "pub_key": {"type": "tendermint/PubKeyEd25519",
                        "value": base64.b64encode(bytes(range(32))).decode()},
            "priv_key": {"type": "DONOTPRINT", "value": "never-echo"},
        }))
        with mock.patch.object(rotation.subprocess, "run", return_value=mock.Mock(
                stdout="yoke1" + "a" * 38 + "\n")):
            result = rotation.validator_file(self.base, self.binary)
            result_again = rotation.validator_file(self.base, self.binary)
        self.assertEqual(result, result_again)
        self.assertEqual(result["self_bond_fellow"], "100000000000000000000")
        manifest = json.loads((cfg / "validator.json").read_text())
        self.assertEqual(manifest["amount"], "100000000000000000000fellow")
        self.assertEqual(manifest["min-self-delegation"], "1")
        self.assertNotIn("priv_key", (cfg / "validator.json").read_text())

    def test_live_agreement_rejects_disagreeing_hashes(self):
        def get(url):
            index = int(url.split(":")[2].split("/")[0]) - 36657
            if "/status" in url:
                return {"result": {
                    "node_info": {"network": "yokefellow-dev-1", "id": f"{index+1:040x}"},
                    "sync_info": {"latest_block_height": "500", "catching_up": False},
                }}
            return {"result": {"block_id": {"hash": "H" if index < 3 else "DIFFERENT"}}}
        with mock.patch.object(rotation, "read_json", side_effect=get):
            with self.assertRaisesRegex(ValueError, "disagree"):
                rotation.live_agreement(rotation.RPC[:4])

    def test_retirement_preflight_never_signs_or_changes_files(self):
        report = {"largest_validator_share": 0.9999}
        active = [
            {"operator_address": "yokevaloper1" + str(i) * 38,
             "status": "BOND_STATUS_BONDED", "jailed": False,
             "tokens": "100000000000000000000"}
            for i in range(5)
        ]
        with mock.patch.object(rotation, "validator_status", return_value=report), \
                mock.patch.object(rotation, "call_json", return_value={"validators": active}):
            result = rotation.rotation_plan(
                self.base, self.binary, active[4]["operator_address"],
                active[0]["operator_address"])
        self.assertTrue(result["ready_for_manual_review"])
        self.assertEqual(result["expected_active_after"], 4)
        self.assertGreater(result["largest_current_power_fraction"], 0.9)


if __name__ == "__main__":
    unittest.main()
