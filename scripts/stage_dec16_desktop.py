#!/usr/bin/env python3
"""Stage the December 16 desktop bootstrap. No consensus startup or wallet operations."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "deploy/node"))
import node

OLD = "ce7e52d35f04390ab6e2d4ec4cae5655c5a7dd421d84d6abd5fa7880a38b5461"
NEW = "6e7d4be534e626d222457792d0496bfb203cf75c9b231cefb57f1fb89b54003e"
GENESIS = "e22c38e8d2f3ef83267b0e0f4ec7c52e601239bb1844f79060f4cde81e29cd3a"
NODES = [(None, 0, "validator", "yf-validator-1"),
         ("validator-2", 1, "validator", "yf-validator-2"),
         ("validator-3", 2, "validator", "yf-validator-3"),
         ("validator-4", 3, "validator", "yf-validator-4"),
         ("sentry-1", 4, "sentry", "yf-sentry-1"),
         ("rpc-1", 5, "rpc", "yf-rpc-1")]

def require(ok, message):
    if not ok:
        raise ValueError(message)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--binary", required=True, type=Path)
    p.add_argument("--genesis", required=True, type=Path)
    p.add_argument("--min-gas-prices", required=True)
    p.add_argument("--apply", action="store_true",
                   help="Install prepared services and apply narrow Linux firewall; never start")
    a = p.parse_args()
    node.root()
    node.require_hash(a.binary, NEW)
    node.require_hash(a.genesis, GENESIS)
    old = node.BIN / OLD / "evmd"
    node.require_hash(old, OLD)
    g = node.read_json(a.genesis)
    require(g["chain_id"] == "yokefellow-1", "Wrong chain")
    require(g["app_state"]["bank"]["supply"] == [{"denom":"yoke","amount":"4000240000000000000000000"}],
            "Unexpected supply")
    txs = g["app_state"]["genutil"]["gen_txs"]
    require(len(txs) == 4, "Expected four gentxs")
    records = {}
    for name, slot, role, moniker in NODES:
        conf = Path("/etc/yokefellow") if name is None else Path("/etc/yokefellow/instances") / name
        parent = Path("/var/lib/yokefellow") if name is None else Path("/var/lib/yokefellow-instances") / name
        user = "yokefellow" if name is None else "yf-" + name
        require(conf.is_dir() and not conf.is_symlink() and conf.stat().st_uid == 0
                and not conf.stat().st_mode & 0o022, "Unsafe configuration directory")
        if name:
            require(node.read_json(conf/"instance.json") == {"name":name,"slot":slot}, "Slot mismatch")
        installed = (conf/"node.json").exists()
        meta = conf / ("enrolled-public-identity.json" if installed else "prepared.json")
        home = parent / ("node" if installed else ".prepared")
        require(meta.is_file() and not meta.is_symlink() and meta.stat().st_uid == 0
                and not meta.stat().st_mode & 0o022, "Unsafe identity metadata")
        r = node.read_json(meta)
        require(r["role"] == role and r["moniker"] == moniker and r["chain_id"] == "yokefellow-1"
                and r["evm_chain_id"] == 9653 and r["binary_sha"] in (OLD, NEW),
                "Prepared release or identity mismatch: " + moniker)
        require(home.is_dir() and not home.is_symlink() and not home.stat().st_mode & 0o077, "Unsafe home")
        require(not any(x.is_symlink() for x in home.rglob("*")), "Symlink in node home")
        require(str(node.read_json(home/"data/priv_validator_state.json")["height"]) == "0", "Signing history exists")
        require(all(x.name == "priv_validator_state.json" for x in (home/"data").iterdir()),
                "Unexpected consensus data; refusing reuse")
        actual_id = node.run("runuser","-u",user,"--",old,"comet","show-node-id","--home",home,
                             capture_output=True,text=True).stdout.strip()
        actual_pub = node.read_json(home/"config/priv_validator_key.json")["pub_key"]
        require(actual_id == r["node_id"] and actual_pub == r["consensus_public_key"], "Identity mismatch")
        if installed:
            s = node.read_json(conf/"node.json")
            require(s["binary_sha"] == NEW and s["genesis_sha"] == GENESIS and s["role"] == role
                    and s["bootstrap_local"] and s["min_gas_prices"] == a.min_gas_prices,
                    "Existing installed release differs; refusing overwrite")
            node.require_hash(Path(s["binary"]), NEW)
            node.require_hash(home/"config/genesis.json", GENESIS)
        else:
            require(not (parent/"node").exists(), "Unexpected installed home")
        unit = "yokefellow-node.service" if name is None else "yokefellow-node-"+name+".service"
        require(subprocess.run(["systemctl","is-active","--quiet",unit]).returncode != 0,
                "Node service running; refusing transition")
        records[moniker] = (r, conf, installed)
        if role == "validator":
            matches = [t for t in txs if t["body"]["messages"][0]["description"]["moniker"] == moniker]
            require(len(matches) == 1, "Genesis moniker mismatch")
            t = matches[0]; m = t["body"]["messages"][0]
            require(m["pubkey"]["key"] == actual_pub["value"] and t["body"]["memo"].startswith(actual_id+"@")
                    and m["value"] == {"denom":"yoke","amount":"1000000000000000000000000"}
                    and m["min_self_delegation"] == "1000000000000000000", "Genesis identity or stake mismatch")
    require(len({r[0]["node_id"] for r in records.values()}) == 6, "Duplicate node IDs")
    require(len({r[0]["consensus_public_key"]["value"] for r in records.values()}) == 6, "Duplicate signing keys")
    print("PASS: six existing identities, four genesis bonds, release and genesis fingerprints", flush=True)
    if not a.apply:
        print("Dry run only. No changes."); return
    require(shutil.which("nft") is not None, "Install nftables first")
    # Refuse to alter pre-existing tables, including tables from earlier deployments.
    node.run("nft", "list", "tables", capture_output=True, text=True)
    for name, _, _, _ in NODES:
        table = "yokefellow" if name is None else "yf_" + name.replace("-", "_")
        existing = subprocess.run(["nft","list","table","inet",table], capture_output=True)
        require(existing.returncode != 0, "Firewall table already exists: " + table + "; inspect before proceeding")
    binary = node.install_binary(a.binary, NEW)
    with tempfile.TemporaryDirectory(prefix="yf-release-pair-") as td:
        h = Path(td); cfg = h/"config"; cfg.mkdir()
        shutil.copyfile(a.genesis, cfg/"genesis.json")
        shutil.chown(h, "yokefellow", "yokefellow"); shutil.chown(cfg, "yokefellow", "yokefellow")
        shutil.chown(cfg/"genesis.json", "yokefellow", "yokefellow")
        node.run("runuser","-u","yokefellow","--",binary,"genesis","validate-genesis","--home",h)
    print("PASS: new executable validates exact local genesis", flush=True)
    for moniker, (r, conf, installed) in records.items():
        if installed: continue
        if r["binary_sha"] == OLD:
            backup = conf/("prepared-before-"+OLD+".json")
            if backup.exists():
                require(node.read_json(backup) == r, "Identity backup mismatch")
            else:
                node.put_json(backup, r)
            node.put_json(conf/"prepared.json", dict(r, binary_sha=NEW))
    def peer(moniker, slot):
        return records[moniker][0]["node_id"]+"@127.0.0.1:"+str(26656+100*slot)
    for name, slot, role, moniker in NODES:
        if records[moniker][2]: continue
        cmd = [sys.executable, str(ROOT/"deploy/node/node.py")]
        if name: cmd += ["--instance",name,"--slot",str(slot)]
        cmd += ["install","--prepared","--bootstrap-local","--role",role,"--moniker",moniker,
                "--binary",str(binary),"--binary-sha",NEW,"--genesis",str(a.genesis.resolve()),
                "--genesis-sha",GENESIS,"--chain-id","yokefellow-1","--evm-chain-id","9653",
                "--min-gas-prices",a.min_gas_prices]
        if role == "validator":
            cmd += ["--peer",peer("yf-sentry-1",4),"--sentry-ip","127.0.0.1"]
        elif role == "sentry":
            for v in range(1,5):
                m = "yf-validator-"+str(v)
                cmd += ["--peer",peer(m,v-1),"--private-peer-id",records[m][0]["node_id"]]
            cmd += ["--peer",peer("yf-rpc-1",5)]
        else:
            cmd += ["--peer",peer("yf-sentry-1",4)]
        subprocess.run(cmd, check=True)
    # A single atomic nft transaction; never flush or replace other firewall tables.
    # Reapplication is refused if these tables already exist; inspect before retry.
    rules = [conf/"firewall.nft" for _, conf, _ in records.values()]
    for path in rules:
        require(path.is_file() and not path.is_symlink(), "Missing firewall")
    with tempfile.TemporaryDirectory(prefix="yf-firewall-") as td:
        combined = Path(td)/"rules.nft"
        combined.write_text("\n".join(p.read_text() for p in rules))
        node.run("nft","-c","-f",combined)
        node.run("nft","-f",combined)
    print("PASS: six installed services and Linux firewall applied; no services started.")
    print("Windows/router ingress, firewall persistence, external tests and final launch approval remain separate.")

if __name__ == "__main__":
    main()
