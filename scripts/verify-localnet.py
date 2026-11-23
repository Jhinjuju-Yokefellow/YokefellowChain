#!/usr/bin/env python3
"""Read-only verification of a local four-node Cosmos EVM network.

Uses CometBFT HTTP RPC. Does not touch keys, genesis, database, or containers.
"""
import argparse
import json
import sys
import urllib.error
import urllib.request


DEFAULT_ENDPOINTS = (
    "http://127.0.0.1:26657",
    "http://127.0.0.1:26667",
    "http://127.0.0.1:26677",
    "http://127.0.0.1:26687",
)


def get_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=7) as response:
        return json.load(response)


def inspect_node(endpoint: str) -> dict:
    status = get_json(endpoint + "/status")["result"]
    sync = status["sync_info"]
    return {
        "endpoint": endpoint,
        "chain_id": status["node_info"]["network"],
        "height": int(sync["latest_block_height"]),
        "catching_up": bool(sync["catching_up"]),
    }


def block_hash(endpoint: str, height: int) -> str:
    block = get_json(f"{endpoint}/block?height={height}")["result"]
    return block["block_id"]["hash"]


def verify(endpoints: tuple[str, ...], expected_chain_id: str) -> dict:
    nodes = [inspect_node(e) for e in endpoints]
    if len(set(n["chain_id"] for n in nodes)) != 1:
        raise ValueError("Nodes disagree on Cosmos chain ID")
    if nodes[0]["chain_id"] != expected_chain_id:
        raise ValueError(
            f"Expected chain {expected_chain_id}, received {nodes[0]['chain_id']}"
        )
    if any(n["height"] < 1 for n in nodes):
        raise ValueError("At least one node has not produced or received a block")
    if any(n["catching_up"] for n in nodes):
        raise ValueError("At least one node is still catching up")

    # Compare the same height; comparing each node's latest hash can produce
    # false disagreement if RPC responses arrive across a block boundary.
    common_height = min(n["height"] for n in nodes)
    hashes = [block_hash(n["endpoint"], common_height) for n in nodes]
    if len(set(hashes)) != 1:
        raise ValueError(f"Block hash mismatch at height {common_height}: {hashes}")
    return {
        "passed": True,
        "chain_id": expected_chain_id,
        "common_height": common_height,
        "common_block_hash": hashes[0],
        "nodes": nodes,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chain-id", default="local-4221")
    parser.add_argument(
        "--endpoints",
        nargs="+",
        default=list(DEFAULT_ENDPOINTS),
        help="CometBFT RPC URLs, normally the four host-mapped ports",
    )
    args = parser.parse_args()
    try:
        result = verify(tuple(e.rstrip("/") for e in args.endpoints), args.chain_id)
    except (ValueError, KeyError, TypeError, urllib.error.URLError, TimeoutError, OSError) as exc:
        print(json.dumps({"passed": False, "error": str(exc)}, indent=2), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
