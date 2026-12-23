#!/usr/bin/env python3
"""Package an approved assembled genesis. Offline preparation; never start nodes."""
import argparse
import datetime as dt
import hashlib
import ipaddress
import json
import re
from pathlib import Path
import subprocess
import tempfile

import mainnet_genesis as assembler
from network_profile import NETWORKS

UTC = dt.timezone.utc
HASH = re.compile(r"[0-9a-f]{64}")
COMMIT = re.compile(r"[0-9a-f]{40}")
PEER = re.compile(r"([0-9a-f]{40})@([A-Za-z0-9.-]+|\[[0-9a-fA-F:]+\]):([0-9]{1,5})")
DNS = re.compile(r"(?=.{1,253}$)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?")
STATUS = "PREPARED_NOT_LAUNCH_AUTHORIZATION"


def digest(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def utc_time(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", value):
        raise ValueError("Require exact UTC time (YYYY-MM-DDTHH:MM:SSZ)")
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))


def read_peers(path, validator_ids):
    entries, ids, endpoints = [], set(), set()
    for raw in Path(path).read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = PEER.fullmatch(line)
        if not m:
            raise ValueError("Use public sentry node_id@host:port, one per line")
        node, host, port = m.groups()
        if node in validator_ids:
            raise ValueError("Never publish a voting validator endpoint; use an approved sentry")
        if node in ids or (host.lower(), int(port)) in endpoints or not 1 <= int(port) <= 65535:
            raise ValueError("Duplicate peer or invalid port")
        try:
            ip = ipaddress.ip_address(host.strip("[]"))
        except ValueError:
            name = host.lower()
            if not DNS.fullmatch(name) or name.endswith((".local", ".internal", ".localhost", ".test", ".invalid", ".example", ".onion")):
                raise ValueError("Use reviewed public DNS or global IP address")
        else:
            if not ip.is_global or ip.is_multicast:
                raise ValueError("Do not publish private, reserved or non-unicast endpoints")
        ids.add(node)
        endpoints.add((host.lower(), int(port)))
        entries.append(line)
    if len(entries) < 2:
        raise ValueError("Supply at least two distinct reviewed public sentries")
    return sorted(entries)


def package(args, now=None):
    if args.output.exists():
        raise ValueError("Use a new output directory; never overwrite a release")
    clock_override = now
    now = now or dt.datetime.now(UTC)
    network = NETWORKS[args.network]
    spec = assembler.read(args.spec)
    unsigned_data = args.unsigned_template.read_bytes()
    unsigned = json.loads(unsigned_data)
    genesis_data = args.genesis.read_bytes()
    genesis = json.loads(genesis_data)
    built = assembler.build(assembler.read(args.empty_template), spec, network)
    if built != unsigned or hashlib.sha256(unsigned_data).hexdigest() != args.template_sha:
        raise ValueError("Approved unsigned template checksum or contents do not match the specification")
    when = utc_time(genesis["genesis_time"])
    if genesis["genesis_time"] != unsigned["genesis_time"] or when < now + dt.timedelta(hours=24):
        raise ValueError("Genesis must match the approved template and be at least 24 hours in the future at packaging")
    build = assembler.read(args.build_manifest)
    if ((build.get("network"), build.get("chain_id"), build.get("evm_chain_id")) != (network.name, network.chain_id, network.evm_id)
            or build.get("architecture") != "linux-amd64" or not COMMIT.fullmatch(build.get("source_commit", ""))
            or not HASH.fullmatch(args.binary_sha) or build.get("binary_sha256") != args.binary_sha
            or digest(args.binary) != args.binary_sha):
        raise ValueError("Approved binary digest, source or network does not match its verified build manifest")
    if not args.public_peers_reviewed:
        raise ValueError("Confirm the sentries are public, independently reviewed and authorized for distribution")
    peers = read_peers(args.peers, {v["node_id"] for v in spec["validators"]})
    # Re-use the same assembler against the embedded gentxs. This verifies all
    # roster/terms/fee bindings; module validation alone is not a live InitChain test.
    with tempfile.TemporaryDirectory(prefix="yf-release-check-") as tmp:
        temp = Path(tmp)
        paths = []
        for i, tx in enumerate(genesis["app_state"]["genutil"]["gen_txs"]):
            path = temp / f"gentx-{i}.json"
            assembler.write_new(path, tx)
            paths.append(path)
        if assembler.attach(unsigned, spec, paths, network) != genesis:
            raise ValueError("Final genesis differs from approved template plus reviewed gentxs")
        cfg = temp / "config"
        cfg.mkdir()
        (cfg / "genesis.json").write_bytes(genesis_data)
        subprocess.run([str(args.binary.resolve()), "genesis", "validate-genesis", "--home", str(temp)], check=True)
    now = clock_override or dt.datetime.now(UTC)
    if when < now + dt.timedelta(hours=24) or digest(args.binary) != args.binary_sha:
        raise ValueError("Release validation crossed the 24-hour boundary or the binary changed")
    # Only exact public artifacts are copied; no signer homes, spec or build directory.
    peer_data = ("\n".join(peers) + "\n").encode()
    manifest = {
        "schema": "yokefellow.genesis-release.v1", "status": STATUS,
        "network": network.name, "chain_id": network.chain_id, "evm_chain_id": network.evm_id,
        "genesis_time": genesis["genesis_time"], "prepared_at": now.isoformat(timespec="seconds").replace("+00:00", "Z"),
        "genesis_sha256": hashlib.sha256(genesis_data).hexdigest(), "template_sha256": args.template_sha,
        "binary_sha256": args.binary_sha, "source_commit": build["source_commit"],
        "peers_sha256": hashlib.sha256(peer_data).hexdigest(),
        "roster": sorted([{"moniker": v["moniker"], "role": v["funding_role"], "target_bond_yoke": v["target_bond_yoke"]} for v in spec["validators"]], key=lambda v: v["moniker"]),
    }
    guide = f"""# {network.name.title()} genesis release — prepared, not approved to start

- Chain: {network.chain_id} (EVM {network.evm_id})
- Scheduled genesis: {manifest['genesis_time']} (UTC)
- Source commit: {manifest['source_commit']}
- Approved binary SHA-256: {args.binary_sha}
- Approved unsigned template SHA-256: {args.template_sha}

Verify release provenance through the authenticated coordinator and obtain the
official binary archive separately. Run `sha256sum -c SHA256SUMS` from this
directory; verify the downloaded evmd binary against manifest.json. Confirm the
final genesis digest and approved instance/network. Use the official installer
with the existing dedicated prepared identity, reviewed role and peer/sentry
configuration. For Linux, use the exact prepared instance name and slot; the
existing installer requires --prepared, --chain-id {network.chain_id},
--evm-chain-id {network.evm_id}, --min-gas-prices 100000000000yoke and
the approved binary/genesis digests. Supply only the reviewed per-host peer
and sentry arguments (see the official testnet-launch or node operator guide).
Never copy or reset signing keys or state. peers.txt contains
public sentries, NOT private validator endpoints or per-validator firewall rules.

Do not start a signing service until the coordinator explicitly authorizes the
go-ahead. Complete the local preflight audit, confirm clock synchronization,
network/firewall configuration, binary/genesis digests and availability.
Run `sudo python3 deploy/node/preflight.py` from the verified binary package;
check `timedatectl show -p NTPSynchronized --value` (or the host's approved
clock service). Do not expose raw RPC. Report the public moniker, digests and
check results to the coordinator, not keys, private addresses or credentials.
CometBFT v0.39.3 waits before opening its P2P/RPC listeners, so live peer counts
are a post-genesis check, not a pre-genesis gate. After go-ahead, start the
approved service (the systemd unit printed by the installer); confirm peers,
first signed blocks, shared block/app hashes,
actual initialized voting power and health. No automatic transfer or funding.

Publish the unchanged package at least 24 hours before genesis, together with
an independently authenticated checksum. Packaging time is not publication
time. If the deadline or readiness gate is missed, do not authorize startup;
coordinate a revised template and genesis, revalidate all approvals and digests.
Never change genesis after any node has signed or committed blocks.
This package does not attest signature cryptography, actual InitChain funding,
operator availability, live peer connectivity or launch approval.
"""
    # Stage contents on the same filesystem; publish only when all writes succeed.
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".yf-package-", dir=args.output.parent) as stage:
        folder = Path(stage) / "release"
        folder.mkdir()
        (folder / "genesis.json").write_bytes(genesis_data)
        (folder / "peers.txt").write_bytes(peer_data)
        (folder / "STARTUP.md").write_text(guide)
        assembler.write_new(folder / "manifest.json", manifest)
        files = sorted(p.name for p in folder.iterdir())
        (folder / "SHA256SUMS").write_text("".join(f"{digest(folder / name)}  {name}\n" for name in files))
        if args.output.exists():
            raise ValueError("Output already exists")
        folder.rename(args.output)
    return manifest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--network", choices=NETWORKS, required=True)
    for flag in ("empty-template", "unsigned-template", "spec", "genesis", "binary", "build-manifest", "peers", "output"):
        p.add_argument("--" + flag, required=True, type=Path)
    for flag in ("template-sha", "binary-sha"):
        p.add_argument("--" + flag, required=True)
    p.add_argument("--public-peers-reviewed", action="store_true")
    args = p.parse_args()
    try:
        result = package(args)
    except (ValueError, KeyError, OSError, TypeError, subprocess.CalledProcessError) as e:
        p.exit(1, f"Package refused: {e}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
