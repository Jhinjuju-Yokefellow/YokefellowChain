"""Local, dependency-free tests for native YES genesis invariants."""
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

HERE = Path(__file__).parent
spec = importlib.util.spec_from_file_location("native_yes_devnet", HERE / "native_yes_devnet.py")
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


def sample():
    return {
        "chain_id": app.CHAIN_ID,
        "consensus": {"params": {"block": {"max_bytes": "22020096", "max_gas": "-1"},
                                  "evidence": {"max_age_num_blocks": "100000"}}},
        "app_state": {
            "staking": {"params": {"bond_denom": "stake", "unbonding_time": "1814400s"}},
            "distribution": {"params": {"community_tax": "0.020000000000000000", "withdraw_addr_enabled": True}},
            "evm": {"params": {"evm_denom": "atest"}},
            "mint": {"params": {"mint_denom": "atest", "inflation_min": "0.07", "inflation_max": "0.20", "inflation_rate_change": "0.13"},
                     "minter": {"inflation": "0.13", "annual_provisions": "10.0"}},
            "gov": {"params": {"min_deposit": [{"denom": "stake", "amount": "1"}], "expedited_min_deposit": [{"denom": "stake", "amount": "2"}]}},
            "bank": {"denom_metadata": [], "balances": [
                {"address": f"yoke1test{i}", "coins": [{"denom": "yoke", "amount": str(app.TEST_ACCOUNT_YOKES)}]}
                for i in range(app.NODES)],
                "supply": [{"denom": "yoke", "amount": str(app.NODES * app.TEST_ACCOUNT_YOKES)}]},
            "erc20": {"native_precompiles": [], "token_pairs": []},
            "feemarket": {"params": {"no_base_fee": False}},
            "genutil": {"gen_txs": [{"body": {"messages": [{"@type": "/cosmos.staking.v1beta1.MsgCreateValidator", "value": {"denom": "yoke", "amount": "100000000"}}]}} for _ in range(app.NODES)]},
        },
    }


class NativeYESDevnetTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name)

    def write(self, genesis):
        for i, path in enumerate(app.genesis_paths(self.out)):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(genesis, sort_keys=True))
            (path.parent / "app.toml").write_text(
                'minimum-gas-prices = "0.000006yoke"\n[evm]\nevm-chain-id = 84532026\n'
            )
            other_peers = ",".join(
                f"testpeer{j}@127.0.0.1:{app.LEGACY_P2P_PORT_START + j}"
                for j in range(app.NODES) if j != i
            )
            (path.parent / "config.toml").write_text(
                f'[rpc]\nladdr = "tcp://0.0.0.0:{app.RPC_PORT_START + i}"\n'
                '[mempool]\ntype = "flood"\nsize = 5000\n'
                '[consensus]\ntimeout_commit = "5s"\ncreate_empty_blocks = true\ncreate_empty_blocks_interval = "0s"\n'
                f'[p2p]\ntype = "flood"\nladdr = "tcp://0.0.0.0:{app.LEGACY_P2P_PORT_START + i}"\n'
                f'persistent_peers = "{other_peers}"\n'
            )

    def test_native_yes_consistency(self):
        original = sample()
        configured = app.customize(original)
        self.assertEqual(original["app_state"]["staking"]["params"]["bond_denom"], "stake")
        self.write(configured)
        result = app.verify(self.out, check_toml=False)
        self.assertTrue(result["passed"])
        self.assertEqual(result["test_supply_yoke"], str(4000 * 10**18))

    def test_canonical_yes_image_metadata(self):
        g = app.customize(sample())
        metadata = g["app_state"]["bank"]["denom_metadata"][0]
        self.assertEqual(metadata["uri"], app.YES_IMAGE_URI)
        self.assertEqual(metadata["name"], "Yokefellow Empowerment System (local test)")
        self.write(g)
        self.assertTrue(app.verify(self.out, check_toml=False)["passed"])
        metadata["uri"] = ""
        self.write(g)
        with self.assertRaisesRegex(ValueError, "metadata"):
            app.verify(self.out, check_toml=False)

    def test_block_gas_limit_preserves_other_consensus_parameters(self):
        original = sample()
        configured = app.customize(original)
        self.assertEqual(original["consensus"]["params"]["block"]["max_gas"], "-1")
        self.assertEqual(configured["consensus"]["params"]["block"],
                         {"max_bytes": "22020096", "max_gas": "30000000"})
        self.assertEqual(configured["consensus"]["params"]["evidence"],
                         original["consensus"]["params"]["evidence"])
        self.write(configured)
        result = app.verify(self.out, check_toml=False)
        self.assertEqual(result["block_max_gas"], 30_000_000)
        configured["consensus"]["params"]["block"]["max_gas"] = "-1"
        self.write(configured)
        with self.assertRaisesRegex(ValueError, "30 million"):
            app.verify(self.out, check_toml=False)

    def test_legacy_genesis_block_params(self):
        g = sample()
        g["consensus_params"] = g.pop("consensus")["params"]
        self.assertEqual(app.customize(g)["consensus_params"]["block"]["max_gas"], "30000000")

    def test_validator_timing_and_empty_blocks_verified(self):
        self.write(app.customize(sample()))
        app.configure_mempool(self.out)
        app.configure_ports(self.out)
        report = app.verify(self.out)
        self.assertEqual(report["commit_timeout"], "5s")
        self.assertTrue(report["empty_blocks"])
        path = self.out / "node3/evmd/config/config.toml"
        original = path.read_text()
        path.write_text(original.replace('timeout_commit = "5s"', 'timeout_commit = "2s"'))
        with self.assertRaisesRegex(ValueError, "five-second"):
            app.verify(self.out)
        path.write_text(original.replace("create_empty_blocks = true", "create_empty_blocks = false"))
        with self.assertRaisesRegex(ValueError, "empty blocks"):
            app.verify(self.out)

    def test_native_rewards_genesis_uses_only_the_direct_treasury_fee(self):
        original = sample()
        configured = app.customize(original)
        state = configured["app_state"]
        treasury = state["bank"]["balances"][0]["address"]
        app.configure_test_rewards(configured, treasury)
        self.assertEqual(state["yokefellow_yes"], {"treasury": treasury})
        self.assertEqual(state["distribution"]["params"]["community_tax"], "0.000000000000000000")
        self.assertTrue(state["distribution"]["params"]["withdraw_addr_enabled"])
        self.assertEqual(state["staking"]["params"]["unbonding_time"], "1814400s")
        self.assertEqual(original["app_state"]["distribution"]["params"]["community_tax"], "0.020000000000000000")
        self.write(configured)
        report = app.verify(self.out, check_toml=False)
        self.assertTrue(report["native_reward_policy_enabled"])
        self.assertEqual(report["reward_treasury"], treasury)
        self.assertEqual(report["staking_unbonding_time"], "1814400s")

    def test_native_reward_genesis_rejects_second_tax_and_unknown_treasury(self):
        configured = app.customize(sample())
        state = configured["app_state"]
        with self.assertRaisesRegex(ValueError, "funded genesis"):
            app.configure_test_rewards(configured, "unknown")
        app.configure_test_rewards(configured, state["bank"]["balances"][0]["address"])
        state["distribution"]["params"]["community_tax"] = "0.010000000000000000"
        self.write(configured)
        with self.assertRaisesRegex(ValueError, "community tax"):
            app.verify(self.out, check_toml=False)

    def test_explicit_authorities_preserve_bank_supply(self):
        g = app.customize(sample())
        state = g["app_state"]
        state["auth"] = {"accounts": []}
        state["evm"]["params"]["active_static_precompiles"] = [app.EXCHANGE]
        original_bank = copy.deepcopy(state["bank"])
        admin, treasury = app.configure_authority_accounts(g, "0x" + "11"*20, "0x" + "22"*20)
        self.assertNotEqual(admin, treasury)
        self.assertEqual(state["bank"], original_bank)
        app.configure_test_rewards(g, treasury)
        state["yokefellow_exchange"] = {"Config": {"authority": admin, "treasury": treasury}}
        state["bank"]["denom_metadata"].append(app.test_usd_metadata())
        for b in state["bank"]["balances"]:
            b["coins"].insert(0, {"denom": app.TEST_USD_DENOM, "amount": str(app.TEST_USD_ATOMS)})
        state["bank"]["supply"].insert(0, {"denom": app.TEST_USD_DENOM, "amount": str(app.NODES * app.TEST_USD_ATOMS)})
        self.write(g)
        result = app.verify(self.out, check_toml=False)
        self.assertEqual(result["reward_treasury"], treasury)
        self.assertEqual(result["exchange_authority"], admin)
        self.assertEqual(result["exchange_treasury"], treasury)
        self.assertEqual(result["test_supply_yoke"], str(4000 * 10**18))
        state["yokefellow_exchange"]["Config"]["authority"] = state["bank"]["balances"][1]["address"]
        self.write(g)
        with self.assertRaisesRegex(ValueError, "exchange authority"):
            app.verify(self.out, check_toml=False)

    def test_authority_validation_precedes_genesis_generation(self):
        for a, t in ((None, None), ("0x"+"11"*20, "0x"+"11"*20),
                     ("0x"+"00"*20, "0x"+"22"*20)):
            with self.assertRaises(ValueError):
                app.generate(self.out/"nonexistent", self.out/"new", enable_test_exchange=True, admin=a, treasury=t)
            self.assertFalse((self.out/"new").exists())
        g = app.customize(sample())
        g["app_state"]["auth"] = {"accounts": []}
        existing = app.evm_to_yoke("0x"+"11"*20)
        g["app_state"]["bank"]["balances"][0]["address"] = existing
        with self.assertRaisesRegex(ValueError, "separate"):
            app.configure_authority_accounts(g, "0x"+"11"*20, "0x"+"22"*20)

    def test_fast_governance_is_explicit_and_preserves_other_params(self):
        original = sample()
        p = original["app_state"]["gov"]["params"]
        p.update(voting_period="172800s", expedited_voting_period="86400s",
                 max_deposit_period="172800s", quorum="0.334", threshold="0.5",
                 expedited_threshold="0.667", burn_vote_veto=True)
        standard = app.customize(original)
        fast = app.customize(original, fast_governance=True)
        before = standard["app_state"]["gov"]["params"]
        after = fast["app_state"]["gov"]["params"]
        self.assertEqual(before["voting_period"], "172800s")
        self.assertEqual(after, {**before, **app.FAST_GOVERNANCE})
        self.assertEqual(original["app_state"]["gov"]["params"]["expedited_voting_period"], "86400s")
        self.write(fast)
        self.assertEqual(app.verify(self.out, check_toml=False)["governance_periods"], app.FAST_GOVERNANCE)

    def test_randomness_activation_report(self):
        g = app.customize(sample())
        self.write(g)
        self.assertFalse(app.verify(self.out, check_toml=False)["randomness_verifier_enabled"])
        g["app_state"]["evm"]["params"]["active_static_precompiles"] = [app.RANDOMNESS_VERIFIER]
        for path in app.genesis_paths(self.out):
            path.write_text(json.dumps(g, sort_keys=True))
        self.assertTrue(app.verify(self.out, check_toml=False)["randomness_verifier_enabled"])

    def test_disagreed_genesis_rejected(self):
        g = app.customize(sample())
        self.write(g)
        p = app.genesis_paths(self.out)[2]
        altered = copy.deepcopy(g)
        altered["app_state"]["bank"]["balances"][0]["coins"][0]["amount"] = "1"
        p.write_text(json.dumps(altered, sort_keys=True))
        with self.assertRaisesRegex(ValueError, "genesis files differ"):
            app.verify(self.out, check_toml=False)

    def test_unapproved_minting_rejected(self):
        g = app.customize(sample())
        g["app_state"]["mint"]["params"]["inflation_max"] = "0.20"
        self.write(g)
        with self.assertRaisesRegex(ValueError, "inflation"):
            app.verify(self.out, check_toml=False)

    def test_wrong_bond_denom_rejected(self):
        g = app.customize(sample())
        g["app_state"]["staking"]["params"]["bond_denom"] = "stake"
        self.write(g)
        with self.assertRaisesRegex(ValueError, "staking"):
            app.verify(self.out, check_toml=False)

    def test_wrong_allocations_rejected(self):
        g = app.customize(sample())
        g["app_state"]["bank"]["balances"][0]["coins"][0]["amount"] = "1"
        self.write(g)
        with self.assertRaisesRegex(ValueError, "allocations"):
            app.verify(self.out, check_toml=False)

    def test_wrong_governance_denom_rejected(self):
        g = app.customize(sample())
        g["app_state"]["gov"]["params"]["min_deposit"][0]["denom"] = "stake"
        self.write(g)
        with self.assertRaisesRegex(ValueError, "Governance"):
            app.verify(self.out, check_toml=False)

    def test_wrong_gentx_denom_rejected(self):
        g = app.customize(sample())
        g["app_state"]["genutil"]["gen_txs"][0]["body"]["messages"][0]["value"]["denom"] = "stake"
        self.write(g)
        with self.assertRaisesRegex(ValueError, "Validator genesis"):
            app.verify(self.out, check_toml=False)

    def test_nullable_governance_deposit_params(self):
        g = app.customize(sample())
        g["app_state"]["gov"]["deposit_params"] = None
        self.write(g)
        self.assertTrue(app.verify(self.out, check_toml=False)["passed"])

    def test_resume_patches_when_replacement_is_substring(self):
        f = self.out / "go.go"
        f.write_text("sdk.NewCoin(TEST_DENOM, accTokens),\n\t\tsdk.NewCoin(sdk.DefaultBondDenom, accStakingTokens),")
        app.replace_once(
            f,
            "sdk.NewCoin(TEST_DENOM, accTokens),\n\t\tsdk.NewCoin(sdk.DefaultBondDenom, accStakingTokens),",
            "sdk.NewCoin(TEST_DENOM, accTokens),",
            resume=True,
        )
        self.assertEqual(f.read_text(), "sdk.NewCoin(TEST_DENOM, accTokens),")

    def test_resume_accepts_exact_already_applied_value(self):
        f = self.out / "go.go"
        f.write_text("evm.EVMChainID = 84532026")
        app.replace_once(
            f, "evm.EVMChainID = evmtypes.DefaultEVMChainID",
            "evm.EVMChainID = 84532026", resume=True,
        )
        self.assertEqual(f.read_text(), "evm.EVMChainID = 84532026")

    def test_resume_rejects_unrecognized_source(self):
        f = self.out / "go.go"
        f.write_text("unknown source")
        with self.assertRaisesRegex(ValueError, "pinned source"):
            app.replace_once(f, "old source", "new source", resume=True)

    def test_comet_mempool_mode_repair_and_reverification(self):
        self.write(app.customize(sample()))
        with self.assertRaisesRegex(ValueError, "mempool.type = app"):
            app.verify(self.out)
        app.configure_mempool(self.out)
        with self.assertRaisesRegex(ValueError, "P2P port conflicts"):
            app.verify(self.out)
        app.configure_ports(self.out)
        self.assertTrue(app.verify(self.out)["passed"])
        for i in range(app.NODES):
            config = (self.out / f"node{i}/evmd/config/config.toml").read_text()
            self.assertIn('[mempool]\ntype = "app"', config)
            self.assertIn('[p2p]\ntype = "flood"', config)
        app.configure_mempool(self.out)  # Idempotent, no reset.
        self.assertTrue(app.verify(self.out)["passed"])

    def test_comet_mempool_invalid_node_does_not_partially_write(self):
        self.write(app.customize(sample()))
        last = self.out / "node3/evmd/config/config.toml"
        last.write_text(last.read_text().replace('type = "flood"', 'type = "bogus"', 1))
        with self.assertRaisesRegex(ValueError, "Unknown CometBFT"):
            app.configure_mempool(self.out)
        first = (self.out / "node0/evmd/config/config.toml").read_text()
        self.assertIn('[mempool]\ntype = "flood"', first)

    def test_p2p_ports_do_not_overlap_rpc_and_preserve_genesis(self):
        self.write(app.customize(sample()))
        app.configure_mempool(self.out)
        baseline = [p.read_bytes() for p in app.genesis_paths(self.out)]
        app.configure_ports(self.out)
        self.assertTrue(app.verify(self.out)["passed"])
        for i in range(app.NODES):
            config = (self.out / f"node{i}/evmd/config/config.toml").read_text()
            self.assertIn(f'laddr = "tcp://0.0.0.0:{app.P2P_PORT_START + i}"', config)
            self.assertIn(f'laddr = "tcp://0.0.0.0:{app.RPC_PORT_START + i}"', config)
            self.assertNotIn(f'tcp://0.0.0.0:{app.LEGACY_P2P_PORT_START + i}"', config)
        self.assertEqual(baseline, [p.read_bytes() for p in app.genesis_paths(self.out)])
        app.configure_ports(self.out)
        self.assertTrue(app.verify(self.out)["passed"])

    def test_p2p_repair_rejects_bad_peer_without_partial_changes(self):
        self.write(app.customize(sample()))
        bad = self.out / "node3/evmd/config/config.toml"
        bad.write_text(bad.read_text().replace(":36656", ":39999"))
        with self.assertRaisesRegex(ValueError, "Unrecognized local P2P port"):
            app.configure_ports(self.out)
        first = (self.out / "node0/evmd/config/config.toml").read_text()
        self.assertIn(f'tcp://0.0.0.0:{app.LEGACY_P2P_PORT_START}"', first)

    def test_source_drift_rejected(self):
        f = self.out / "go.go"
        f.write_text("expected once")
        with self.assertRaisesRegex(ValueError, "source drift"):
            app.replace_once(f, "missing", "new")
        self.assertEqual(f.read_text(), "expected once")


if __name__ == "__main__":
    unittest.main()
