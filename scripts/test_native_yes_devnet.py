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
        "app_state": {
            "staking": {"params": {"bond_denom": "stake"}},
            "evm": {"params": {"evm_denom": "atest"}},
            "mint": {"params": {"mint_denom": "atest", "inflation_min": "0.07", "inflation_max": "0.20", "inflation_rate_change": "0.13"},
                     "minter": {"inflation": "0.13", "annual_provisions": "10.0"}},
            "gov": {"params": {"min_deposit": [{"denom": "stake", "amount": "1"}], "expedited_min_deposit": [{"denom": "stake", "amount": "2"}]}},
            "bank": {"denom_metadata": [], "balances": [
                {"address": f"yoke1test{i}", "coins": [{"denom": "ayes", "amount": str(app.TEST_ACCOUNT_AYES)}]}
                for i in range(app.NODES)],
                "supply": [{"denom": "ayes", "amount": str(app.NODES * app.TEST_ACCOUNT_AYES)}]},
            "erc20": {"native_precompiles": [], "token_pairs": []},
            "feemarket": {"params": {"no_base_fee": False}},
            "genutil": {"gen_txs": [{"body": {"messages": [{"@type": "/cosmos.staking.v1beta1.MsgCreateValidator", "value": {"denom": "ayes", "amount": "100000000"}}]}} for _ in range(app.NODES)]},
        },
    }


class NativeYESDevnetTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name)

    def write(self, genesis):
        for path in app.genesis_paths(self.out):
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(genesis, sort_keys=True))
            (path.parent / "app.toml").write_text(
                '[evm]\nevm-chain-id = 84532026\nminimum-gas-prices = "0.000006ayes"\n'
            )

    def test_native_yes_consistency(self):
        original = sample()
        configured = app.customize(original)
        self.assertEqual(original["app_state"]["staking"]["params"]["bond_denom"], "stake")
        self.write(configured)
        result = app.verify(self.out, check_toml=False)
        self.assertTrue(result["passed"])
        self.assertEqual(result["test_supply_ayes"], str(4000 * 10**18))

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

    def test_source_drift_rejected(self):
        f = self.out / "go.go"
        f.write_text("expected once")
        with self.assertRaisesRegex(ValueError, "source drift"):
            app.replace_once(f, "missing", "new")
        self.assertEqual(f.read_text(), "expected once")


if __name__ == "__main__":
    unittest.main()
