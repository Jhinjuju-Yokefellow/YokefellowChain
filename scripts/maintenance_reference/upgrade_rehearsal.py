#!/usr/bin/env python3
"""CI-only RC.3 -> maintenance-v1 process-level upgrade on 14 fresh loopback validators.

Never accept a live home, genesis, peer, signer, RPC endpoint, or upgrade height.
All fixture keys and ledger databases are destroyed; publish only the tested executable.
"""
import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import tomllib
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "deploy/node"))
import mainnet_genesis as mg
from node import set_toml
from network_profile import NETWORKS, GENTX_GAS, GENTX_FEE
from verify_mainnet_candidate import hex_address

NET = NETWORKS["testnet"]
PLAN = "yokefellow-validator-maintenance-v1"
N = 14
ATOM = 10**18
MIN_GAS = "100000000000yoke"


def cli(binary, *args):
    # Never print CLI stderr from key creation or transaction signing.
    result = subprocess.run([str(binary), *map(str, args)], text=True,
                            capture_output=True, timeout=90)
    if result.returncode:
        raise RuntimeError(f"CLI {args[:2]} failed (exit {result.returncode})")
    return result.stdout.strip()


def wait_for(label, condition, seconds=180):
    end = time.monotonic() + seconds
    last = ""
    while time.monotonic() < end:
        try:
            value = condition()
            if value:
                return value
        except (OSError, ValueError, KeyError, RuntimeError) as exc:
            last = type(exc).__name__
        time.sleep(1)
    raise RuntimeError(f"Timeout waiting for {label}: {last}")


def get(url):
    with urlopen(url, timeout=4) as response:
        return json.load(response)


class Fixture:
    def __init__(self, home, index, old, new):
        self.home = home
        self.signer = home.parent / f"signer-{index}"
        self.old, self.new = old, new
        self.p2p = 30000 + index * 10
        self.port = self.p2p + 1
        self.api = self.p2p + 2
        self.rpc = f"tcp://127.0.0.1:{self.port}"
        self.process = None
        self.log = None
        self.index = index
        self.moniker = f"fixture-{index}" if index < N-1 else "fixture-company"

    def init(self, terms):
        cli(self.old, "init", self.moniker, "--chain-id", NET.chain_id, "--home", self.home)
        cli(self.old, "init", f"signer-{self.index}", "--chain-id", NET.chain_id, "--home", self.signer)
        key = mg.read(self.home / "config/priv_validator_key.json")
        self.cons = key["address"].lower()
        self.pub = key["pub_key"]["value"]
        self.node_id = cli(self.old, "comet", "show-node-id", "--home", self.home)
        cli(self.old, "keys", "add", "fixture", "--algo", "eth_secp256k1",
            "--keyring-backend", "test", "--home", self.signer, "--output", "json")
        self.wallet = cli(self.old, "keys", "show", "fixture", "--address",
                          "--keyring-backend", "test", "--home", self.signer)
        self.address = hex_address(self.wallet)
        self.operator = mg.address(self.address, "yokevaloper")
        self.cons_bech = mg.address("0x" + self.cons, "yokevalcons")
        self.company = self.index == N-1
        v = terms["company_validator" if self.company else "validator"]
        self.allocation = {"address": self.address, "amount_yoke": v["total_yoke"]}
        self.identity = dict(moniker=self.moniker, node_id=self.node_id,
                             consensus_public_key=self.pub, operator_address=self.address,
                             funding_role="company" if self.company else "supported",
                             bond_yoke=v["self_bond_yoke"],
                             target_bond_yoke=v["target_bond_yoke"],
                             commission=v["commission"], min_self_delegation=v["min_self_delegation"])

    def gentx(self, unsigned):
        (self.signer / "config/genesis.json").write_text(json.dumps(unsigned))
        out = self.home / "fixture-gentx.json"
        v = self.identity
        cli(self.old, "genesis", "gentx", "fixture", v["bond_yoke"]+"yoke",
            "--home", self.signer, "--keyring-backend", "test", "--chain-id", NET.chain_id,
            "--moniker", self.moniker, "--node-id", self.node_id,
            "--pubkey", json.dumps({"@type": "/cosmos.crypto.ed25519.PubKey", "key": self.pub}),
            "--ip", "127.0.0.1", "--p2p-port", self.p2p,
            "--commission-rate", "0.10", "--commission-max-rate", "0.20",
            "--commission-max-change-rate", "0.01", "--min-self-delegation", v["min_self_delegation"],
            "--gas", GENTX_GAS, "--fees", str(GENTX_FEE)+"yoke", "--output-document", out)
        return out

    def configure(self, nodes, genesis):
        (self.home / "config/genesis.json").write_text(json.dumps(genesis))
        config = self.home / "config/config.toml"
        app = self.home / "config/app.toml"
        set_toml(config, {
            ("mempool", "type"): "app",
            ("p2p", "laddr"): f"tcp://127.0.0.1:{self.p2p}",
            ("p2p", "persistent_peers"): ",".join(f"{n.node_id}@127.0.0.1:{n.p2p}" for n in nodes if n != self),
            ("p2p", "seeds"): "",
            ("p2p", "pex"): False,
            ("p2p", "addr_book_strict"): False,
            ("p2p", "allow_duplicate_ip"): True,
            ("p2p", "external_address"): "",
            ("rpc", "laddr"): self.rpc,
            ("rpc", "unsafe"): False,
            ("consensus", "timeout_commit"): "2s",
            ("consensus", "create_empty_blocks"): True,
            ("statesync", "enable"): False,
            ("instrumentation", "prometheus"): False,
        })
        # Disable optional listener if present; versions vary on its placement.
        c = tomllib.loads(config.read_text())
        if "pprof_laddr" in c.get("rpc", {}):
            set_toml(config, {("rpc", "pprof_laddr"): ""})
        set_toml(app, {
            ("", "minimum-gas-prices"): MIN_GAS,
            ("", "pruning"): "nothing",
            ("api", "enable"): self.index == 0,
            ("api", "address"): f"tcp://127.0.0.1:{self.api}",
            ("grpc", "enable"): False,
            ("grpc-web", "enable"): False,
            ("json-rpc", "enable"): False,
            ("evm", "evm-chain-id"): NET.evm_id,
        })

    def start(self, binary, label):
        if self.process and self.process.poll() is None:
            raise RuntimeError("Refusing duplicate fixture signer")
        self.log = (self.home / f"{label}.log").open("w")
        env = dict(os.environ, GOMAXPROCS="2", GOMEMLIMIT="300MiB")
        self.process = subprocess.Popen([str(binary), "start", "--home", str(self.home),
            "--chain-id", NET.chain_id, "--evm.evm-chain-id", str(NET.evm_id),
            "--minimum-gas-prices", MIN_GAS], cwd=self.home,
            env=env, stdout=self.log, stderr=subprocess.STDOUT)

    def stop(self):
        if self.process:
            if self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=5)
            self.process = None
        if self.log:
            self.log.close()
            self.log = None

    def rpc_result(self, path):
        result = get(f"http://127.0.0.1:{self.port}/{path}")
        if result.get("error"):
            raise RuntimeError("RPC error")
        return result["result"]

    def height(self):
        status = self.rpc_result("status")
        if status["node_info"]["network"] != NET.chain_id:
            raise RuntimeError("Unexpected chain identity")
        return int(status["sync_info"]["latest_block_height"])

    def block(self, height):
        return self.rpc_result(f"block?height={height}")

    def validators(self, height=None):
        path = "validators?per_page=100" + (f"&height={height}" if height else "")
        return {v["address"].lower(): int(v["voting_power"]) for v in self.rpc_result(path)["validators"]}

    def query(self, binary, *args):
        return json.loads(cli(binary, "query", *args, "--node", self.rpc, "--home", self.signer, "--output", "json"))

    def send(self, binary, signer, *args):
        tx = json.loads(cli(binary, "tx", *args, "--from", "fixture",
              "--home", signer.signer, "--keyring-backend", "test", "--chain-id", NET.chain_id,
              "--node", self.rpc, "--gas", "3000000", "--fees", "300000000000000000yoke",
              "--broadcast-mode", "sync", "--yes", "--output", "json"))
        if int(tx.get("code", 0)):
            raise RuntimeError("Broadcast rejected: " + str(tx.get("raw_log", ""))[:500])
        h = tx["txhash"]
        receipt = wait_for("transaction " + h, lambda: self.rpc_result("tx?hash=0x"+h), 90)
        if int(receipt["tx_result"].get("code", 0)):
            raise RuntimeError("Committed transaction failed: " + str(receipt["tx_result"].get("log", ""))[:500])
        return receipt

    def status(self):
        status = get(f"http://127.0.0.1:{self.api}/yokefellow/validator-maintenance/v1/status")
        if not status.get("enabled") or status.get("minimum_active") != 13:
            raise RuntimeError("Maintenance handler not active")
        return status


def agreement(nodes, height):
    def verify():
        fingerprints = []
        for n in nodes:
            if n.height() < height:
                return False
            b = n.block(height)
            fingerprints.append((b["block_id"]["hash"], b["block"]["header"]["app_hash"]))
        if len(set(fingerprints)) != 1:
            raise AssertionError(f"Consensus divergence at height {height}")
        return fingerprints[0]
    return wait_for(f"all {len(nodes)} nodes agree at {height}", verify, 180)


def signer_info(node, binary, operator):
    info = node.query(binary, "slashing", "signing-info", operator.cons_bech)["val_signing_info"]
    # SDK protobuf JSON may omit zero-valued scalars. Require the correct
    # actual signing-info record, then normalize only the scalar defaults.
    assert info["address"] == operator.cons_bech
    for field in ("start_height", "index_offset", "missed_blocks_counter"):
        info[field] = int(info.get(field, 0))
        assert info[field] >= 0
    assert isinstance(info["jailed_until"], str)
    info["tombstoned"] = info.get("tombstoned", False)
    assert isinstance(info["tombstoned"], bool)
    return info


def receipt_event(node, height, event):
    results = node.rpc_result(f"block_results?height={height}")
    events = results.get("finalize_block_events") or results.get("end_block_events") or []
    return any(e["type"] == event for e in events)


def main(old, new, root, settlement=None, combined=False):
    terms = mg.read(ROOT / "chain/mainnet/founding-terms.proposed.json")
    nodes = [Fixture(root / f"node-{i}", i, old, new) for i in range(N)]
    observer, target, second, company = nodes[0], nodes[1], nodes[2], nodes[-1]
    try:
        for n in nodes:
            n.init(terms)
        treasury = root / "treasury"
        cli(old, "init", "fixture-treasury", "--chain-id", NET.chain_id, "--home", treasury)
        cli(old, "keys", "add", "fixture", "--algo", "eth_secp256k1",
            "--keyring-backend", "test", "--home", treasury, "--output", "json")
        treasury_addr = hex_address(cli(old, "keys", "show", "fixture", "--address",
                                       "--keyring-backend", "test", "--home", treasury))
        authority = "0x" + "22"*20
        allocations = [n.allocation for n in nodes] + [
            dict(address=treasury_addr, amount_yoke=terms["treasury_liquid_yoke"]),
            dict(address=authority, amount_yoke=terms["exchange_authority_liquid_yoke"]),
            dict(address=mg.FUNDING_ADDRESS, amount_yoke=str((N-1)*(mg.FOUNDING_BOND-mg.SELF_BOND)))]
        spec = dict(chain_id=NET.chain_id, evm_chain_id=NET.evm_id,
                    genesis_time="2035-01-01T00:00:00Z", treasury=treasury_addr,
                    exchange_authority=authority, funding_account=mg.FUNDING_ADDRESS,
                    funding_model=mg.FUNDING_MODEL, allocations=allocations,
                    validators=[n.identity for n in nodes])
        unsigned = mg.build(mg.read(observer.home / "config/genesis.json"), spec, NET)
        # Deliberately shortened governance only on the disposable chain.
        gov = unsigned["app_state"]["gov"]["params"]
        gov.update(voting_period="20s", expedited_voting_period="10s", max_deposit_period="60s",
                   min_deposit=[{"denom": "yoke", "amount": str(ATOM)}],
                   expedited_min_deposit=[{"denom": "yoke", "amount": str(2*ATOM)}])
        final = mg.attach(unsigned, spec, [n.gentx(unsigned) for n in nodes], NET)
        final["genesis_time"] = (dt.datetime.now(dt.timezone.utc)+dt.timedelta(seconds=10)).isoformat().replace("+00:00", "Z")
        for n in nodes:
            n.configure(nodes, final)
        cli(old, "genesis", "validate-genesis", "--home", observer.home)
        print("Starting 14 disposable loopback validators on exact RC.3", flush=True)
        for n in nodes:
            n.start(old, "rc3")
        agreement(nodes, 5)
        expected = {n.cons: mg.FOUNDING_BOND//ATOM for n in nodes}
        assert observer.validators(5) == expected, "Incorrect genesis consensus power"
        block_one = observer.block(1)["block_id"]["hash"]
        supply = observer.query(old, "bank", "total-supply-of", "yoke")["amount"]["amount"]
        print("RC.3 chain established; all 14 agree", flush=True)

        height = observer.height() + 35
        info_args = ["--upgrade-info", "yokefellow-testnet-usdc-evidence-sha256=" + "a"*64] if combined else []
        receipt = observer.send(old, company, "upgrade", "software-upgrade", PLAN,
                               "--upgrade-height", height, "--title", "Disposable maintenance rehearsal",
                               "--summary", "CI-only; no public upgrade authorization",
                               "--deposit", str(ATOM)+"yoke", "--no-validate", *info_args)
        proposals = observer.query(old, "gov", "proposals")["proposals"]
        assert len(proposals) == 1, "Unexpected proposal count on fresh chain"
        proposal_id = str(proposals[0]["id"])
        observer.send(old, company, "gov", "vote", proposal_id, "yes")
        def passed():
            proposal = observer.query(old, "gov", "proposal", proposal_id)["proposal"]
            return proposal["status"] in ("PROPOSAL_STATUS_PASSED", 3, "3")
        wait_for("governance passage", passed, 120)
        plan = observer.query(old, "upgrade", "plan")["plan"]
        assert plan["name"] == PLAN and int(plan["height"]) == height
        print(f"Governance passed upgrade at {height}", flush=True)

        def upgrade_halt():
            for n in nodes:
                p = n.home / "data/upgrade-info.json"
                if not p.is_file():
                    return False
                info = mg.read(p)
                assert info["name"] == PLAN and int(info["height"]) == height
            return True
        wait_for("all old executables reach governance boundary", upgrade_halt, 240)
        for n in nodes:
            n.stop()
        print("All old signers stopped; preserving original databases", flush=True)
        for n in nodes:
            n.start(new, "maintenance-v1")
        agreement(nodes, height+5)
        applied = observer.query(new, "upgrade", "applied", PLAN)
        assert int(applied["height"]) == height
        assert observer.block(1)["block_id"]["hash"] == block_one
        assert observer.query(new, "bank", "total-supply-of", "yoke")["amount"]["amount"] == supply
        assert observer.validators(height+5) == expected
        wait_for("maintenance status API", observer.status)
        print("Upgrade activated in existing ledger and all validators agree", flush=True)
        if combined:
            assert receipt_event(observer, height, "yokefellow_testnet_usdc_settlement_activated"), "settlement activation missing"
            assert receipt_event(observer, height, "yokefellow_testnet_usdc_registration_deferred"), "missing route must defer, not halt"
            print("Combined plan activated both features; missing live IBC route safely deferred registration", flush=True)


        # Create a real prior missed-vote history before reporting maintenance.
        # This tests preservation of nonzero counters, not only zero defaults.
        initial = signer_info(observer, new, target)
        target.stop()
        online = [n for n in nodes if n != target]
        agreement(online, observer.height()+4)
        missed = signer_info(observer, new, target)
        assert missed["missed_blocks_counter"] > initial["missed_blocks_counter"]
        target.start(new, "pre-maintenance-recovery")
        agreement(nodes, observer.height()+4)
        wait_for("target synchronized before report", lambda: not target.rpc_result("status")["sync_info"]["catching_up"])
        agreement(nodes, observer.height()+3)

        # Pause only after the request is committed and exclusion is observed.
        def pause_request(n, generation):
            return observer.send(new, n, "bank", "send", n.wallet, n.wallet, "1yoke",
                                 "--note", f"yokefellow:maintenance:v1:report:{generation}")
        def record(n, phase):
            r = observer.status()["records"].get(n.cons)
            return r if r and r["phase"] == phase else False
        r = pause_request(target, 0)
        pause_height = int(r["height"])
        assert receipt_event(observer, pause_height, "yokefellow_maintenance_accepted"), "Report not accepted"
        paused = wait_for("observed consensus removal", lambda: record(target, "maintenance"))
        assert paused["generation"] == 1 and paused["removal_observed_height"] > pause_height
        assert observer.validators() == {k:v for k,v in expected.items() if k != target.cons}
        before = signer_info(observer, new, target)
        assert before["missed_blocks_counter"] >= missed["missed_blocks_counter"]
        assert before["missed_blocks_counter"] == paused["prior_missed_blocks"]
        assert before["index_offset"] == paused["prior_index_offset"]
        assert before["start_height"] == paused["prior_start_height"]
        assert before["index_offset"] > 0
        print(f"Recorded protected signing history: {before}", flush=True)
        target.stop()
        online = [n for n in nodes if n != target]
        agreement(online, observer.height()+4)
        # Keep one target offline while testing the floor.
        r = pause_request(second, 0)
        reject_height = int(r["height"])
        assert receipt_event(observer, reject_height, "yokefellow_maintenance_rejected"), "Unsafe second report not explicitly rejected"
        agreement(online, reject_height+3)
        assert second.cons not in observer.status()["records"]
        assert len(observer.validators()) == 13
        after = signer_info(observer, new, target)
        assert after["missed_blocks_counter"] == before["missed_blocks_counter"]
        assert after["index_offset"] == before["index_offset"]
        assert after["start_height"] == before["start_height"]
        print(f"After offline interval: {after}", flush=True)
        assert after["jailed_until"] == before["jailed_until"] and not after.get("tombstoned", False)
        print("13 continue committing; second pause rejected; offline validator not charged misses", flush=True)

        target.start(new, "resumed")
        agreement(nodes, observer.height()+3)
        wait_for("target synchronization", lambda: not target.rpc_result("status")["sync_info"]["catching_up"])
        observer.send(new, target, "bank", "send", target.wallet, target.wallet, "1yoke",
                      "--note", "yokefellow:maintenance:v1:resume:1")
        active = wait_for("observed consensus recovery", lambda: record(target, "active"))
        assert active["generation"] == 1 and active["recovery_observed_height"] > 0
        agreement(nodes, int(active["recovery_observed_height"])+4)
        assert observer.validators() == expected
        recovered = signer_info(observer, new, target)
        assert recovered["missed_blocks_counter"] == before["missed_blocks_counter"]
        assert recovered["index_offset"] > before["index_offset"]
        assert recovered["start_height"] > before["start_height"]
        print(f"Recovered signing history: {recovered}", flush=True)
        assert recovered["jailed_until"] == before["jailed_until"] and not recovered.get("tombstoned", False)
        assert observer.query(new, "bank", "total-supply-of", "yoke")["amount"]["amount"] == supply
        print("PASS: signed governance upgrade, actual binary cutover, 13-validator floor, offline maintenance, recovery, block-one/hash and supply continuity", flush=True)
        if settlement is not None:
            # Only schedule a second plan after the first was applied. The
            # SDK has one pending plan, so a concurrent schedule is unsafe.
            second_plan = "yokefellow-testnet-usdc-settlement-v1"
            assert int(observer.query(new, "upgrade", "applied", PLAN)["height"]) == height
            second_height = observer.height() + 35
            observer.send(new, company, "upgrade", "software-upgrade", second_plan,
                          "--upgrade-height", second_height,
                          "--title", "Disposable Testnet-2 settlement rehearsal",
                          "--summary", "CI-only; no public upgrade authorization",
                          "--deposit", str(ATOM)+"yoke", "--no-validate")
            proposals = observer.query(new, "gov", "proposals")["proposals"]
            assert len(proposals) == 2
            second_id = str(max(int(p["id"]) for p in proposals))
            observer.send(new, company, "gov", "vote", second_id, "yes")
            def second_passed():
                p = observer.query(new, "gov", "proposal", second_id)["proposal"]
                return p["status"] in ("PROPOSAL_STATUS_PASSED", 3, "3")
            wait_for("settlement governance passage", second_passed, 120)
            plan = observer.query(new, "upgrade", "plan")["plan"]
            assert plan["name"] == second_plan and int(plan["height"]) == second_height

            def second_halt():
                for n in nodes:
                    p = n.home / "data/upgrade-info.json"
                    if not p.is_file():
                        return False
                    info = mg.read(p)
                    if info["name"] != second_plan or int(info["height"]) != second_height:
                        return False
                return True
            wait_for("all maintenance executables reach settlement boundary", second_halt, 240)
            for n in nodes:
                n.stop()
            for n in nodes:
                n.start(settlement, "settlement-v1")
            agreement(nodes, second_height+5)
            assert int(observer.query(settlement, "upgrade", "applied", second_plan)["height"]) == second_height
            assert int(observer.query(settlement, "upgrade", "applied", PLAN)["height"]) == height
            assert observer.block(1)["block_id"]["hash"] == block_one
            assert observer.query(settlement, "bank", "total-supply-of", "yoke")["amount"]["amount"] == supply
            assert observer.validators(second_height+5) == expected
            status = wait_for("maintenance retained after settlement", observer.status)
            assert status["records"][target.cons]["phase"] == "active"
            assert status["records"][target.cons]["generation"] == 1
            assert signer_info(observer, settlement, target)["tombstoned"] is False
            # Exercise retained maintenance on the final binary as well.
            r = observer.send(settlement, target, "bank", "send", target.wallet, target.wallet,
                              "1yoke", "--note", "yokefellow:maintenance:v1:report:1")
            assert receipt_event(observer, int(r["height"]), "yokefellow_maintenance_accepted")
            wait_for("maintenance still functions after settlement cutover", lambda: record(target, "maintenance"))
            assert len(observer.validators()) == 13
            observer.send(settlement, target, "bank", "send", target.wallet, target.wallet,
                          "1yoke", "--note", "yokefellow:maintenance:v1:resume:2")
            active = wait_for("final consensus recovery", lambda: record(target, "active"))
            agreement(nodes, int(active["recovery_observed_height"])+4)
            assert observer.validators() == expected
            assert observer.query(settlement, "bank", "total-supply-of", "yoke")["amount"]["amount"] == supply
            print("PASS: RC.3 -> published maintenance -> settlement; both plans applied, existing ledger and active-set continuity", flush=True)

    finally:
        for n in nodes:
            n.stop()
        # Logs and test-only keys stay inside temporary directory and are never uploaded.
        if sys.exc_info()[0]:
            for n in (observer, target):
                for p in sorted(n.home.glob("*.log")):
                    print(f"fixture {n.index} {p.name} last 12 lines:", flush=True)
                    print("\n".join(p.read_text(errors="replace").splitlines()[-12:]), flush=True)


if __name__ == "__main__":
    combined = len(sys.argv) == 4 and sys.argv[3] == "--combined"
    if os.environ.get("GITHUB_ACTIONS") != "true" or "RUNNER_TEMP" not in os.environ or len(sys.argv) not in (3, 4):
        raise SystemExit("CI-only disposable rehearsal; never pass live node data")
    if combined:
        PLAN = "yokefellow-testnet-maintenance-settlement-v1"
    binaries = [Path(p).resolve(strict=True) for p in (sys.argv[1:3] if combined else sys.argv[1:])]
    if len(set(binaries)) != len(binaries):
        raise SystemExit("Require distinct baseline and upgrade executables")
    old, new = binaries[:2]
    settlement = binaries[2] if len(binaries) == 3 else None
    with tempfile.TemporaryDirectory(prefix="yf-upgrade-rehearsal-", dir=os.environ["RUNNER_TEMP"]) as tmp:
        main(old, new, Path(tmp), settlement, combined)
