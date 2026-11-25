#!/usr/bin/env python3
"""Import public drand DKG configuration into a reviewed Yokefellow release.

No private key material is read or generated. This validates structure and
matches a manually authenticated validator/beacon roster; it is not proof of
independent control or a substitute for DKG and on-chain proof verification.
"""
import argparse
import hashlib
import json
import re
import tomllib
from pathlib import Path

SCHEME = "bls-unchained-g1-rfc9380"
DRAND_VERSION = "2.1.8"
BEACON_ID = "yokefellow"
MAX_U64 = (1 << 64) - 1
MAX_U32 = (1 << 32) - 1


def require(ok, message):
    if not ok:
        raise ValueError(message)


def positive_int(value, limit, label):
    require(type(value) is int and 0 < value <= limit, f"invalid {label}")
    return value


def hex_bytes(value, size, label):
    require(isinstance(value, str) and re.fullmatch(r"[0-9a-fA-F]{" + str(size * 2) + "}", value),
            f"invalid {label}")
    value = value.lower()
    require(int(value, 16) != 0, f"zero {label}")
    return value


def threshold(n):
    require(n >= 4, "at least four committee members required")
    return 2 * n // 3 + 1


def read_committee(group, roster, delay_seconds, confirmations, mode):
    require(mode in ("development", "production"), "unknown mode")
    require(group.get("SchemeID") == SCHEME, "wrong BLS scheme")
    require(group.get("ID") == BEACON_ID, "wrong beacon ID")
    require(roster.get("beacon_id") == BEACON_ID and roster.get("drand_version") == DRAND_VERSION,
            "roster version or beacon ID mismatch")
    nodes, members = group.get("Nodes"), roster.get("members")
    require(isinstance(nodes, list) and isinstance(members, list) and len(nodes) == len(members),
            "committee roster does not match DKG group")
    n = len(nodes)
    t = positive_int(group.get("Threshold"), n, "threshold")
    require(t == threshold(n), "threshold does not match candidate supermajority policy")
    require(isinstance(group.get("Period"), str) and re.fullmatch(r"[1-9][0-9]*s", group["Period"]),
            "period must be whole seconds")
    period = positive_int(int(group["Period"][:-1]), MAX_U32, "period")
    genesis = positive_int(group.get("GenesisTime"), MAX_U64, "genesis time")
    transition = group.get("TransitionTime", genesis)
    require(type(transition) is int and genesis <= transition <= MAX_U64, "invalid transition")
    positive_int(delay_seconds, MAX_U32, "minimum delay")
    require(delay_seconds >= period, "minimum delay shorter than period")
    positive_int(confirmations, 65535, "confirmations")
    require(confirmations >= 3, "too few confirmations")
    key = group.get("PublicKey")
    require(isinstance(key, dict), "DKG has no public group key")
    coefficients = key.get("Coefficients")
    require(isinstance(coefficients, list) and len(coefficients) == t, "wrong public polynomial size")
    coeffs = [hex_bytes(x, 96, "G2 coefficient") for x in coefficients]
    entries = {}
    validators, domains, keys, indexes, addresses = set(), set(), set(), set(), set()
    for m in members:
        address = m.get("address")
        validator = m.get("validator_id")
        control = m.get("control_domain")
        require(all(isinstance(x, str) and x.strip() == x and x for x in (address, validator, control)),
                "missing reviewed member identity")
        require(address not in entries and validator not in validators, "duplicate validator or endpoint")
        pub = hex_bytes(m.get("beacon_public_key"), 96, "member G2 key")
        require(pub not in keys, "duplicate beacon identity")
        entries[address] = (validator, control, pub)
        validators.add(validator)
        domains.add(control)
        keys.add(pub)
    if mode == "production":
        require(len(domains) == n, "shared operator control not admitted in production")
    public_members = []
    for node in nodes:
        address = node.get("Address")
        index = node.get("Index")
        require(type(index) is int and 0 <= index < 2**32 and index not in indexes,
                "duplicate or invalid share index")
        require(address in entries and address not in addresses, "unexpected group member")
        require(node.get("SchemeName") == SCHEME, "member scheme mismatch")
        validator, control, pub = entries[address]
        require(hex_bytes(node.get("Key"), 96, "group member key") == pub, "roster identity mismatch")
        signature = hex_bytes(node.get("Signature"), 48, "member proof of possession")
        indexes.add(index)
        addresses.add(address)
        public_members.append({"index": index, "validator_id": validator, "control_domain": control,
                               "address": address, "beacon_public_key": pub, "identity_signature": signature})
    public_members.sort(key=lambda x: x["index"])
    return {
        "schema": "yokefellow.randomness-committee.v1",
        "mode": mode, "release_approved": False,
        "drand_version": DRAND_VERSION, "scheme": SCHEME, "beacon_id": BEACON_ID,
        "members": public_members, "threshold": t, "member_count": n,
        "maximum_unavailable": n - t, "distinct_declared_control_domains": len(domains),
        "genesis_time": genesis, "transition_time": transition, "period_seconds": period,
        "public_coefficients": coeffs,
        "coordinator_parameters": {
            "publicKey": "0x" + coeffs[0], "firstRoundTime": genesis, "periodSeconds": period,
            "minimumDelaySeconds": delay_seconds, "minimumConfirmations": confirmations,
        },
    }


def validate_reshare(previous, candidate):
    require(previous.get("schema") == candidate["schema"], "previous schema mismatch")
    for field in ("mode", "scheme", "beacon_id", "genesis_time", "period_seconds"):
        require(previous.get(field) == candidate[field], f"reshare changes {field}")
    require(previous["coordinator_parameters"] == candidate["coordinator_parameters"],
            "reshare must preserve coordinator key and schedule")
    require(candidate["transition_time"] > previous["transition_time"], "reshare transition must advance")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--group", required=True, type=Path, help="public DKG group TOML")
    parser.add_argument("--roster", required=True, type=Path, help="reviewed public validator roster JSON")
    parser.add_argument("--mode", choices=("development", "production"), required=True)
    parser.add_argument("--delay-seconds", required=True, type=int)
    parser.add_argument("--confirmations", required=True, type=int)
    parser.add_argument("--previous", type=Path, help="previous public manifest for resharing")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    group_bytes, roster_bytes = args.group.read_bytes(), args.roster.read_bytes()
    result = read_committee(tomllib.loads(group_bytes.decode()), json.loads(roster_bytes),
                            args.delay_seconds, args.confirmations, args.mode)
    if args.previous:
        validate_reshare(json.loads(args.previous.read_text()), result)
    result["group_file_sha256"] = hashlib.sha256(group_bytes).hexdigest()
    result["roster_file_sha256"] = hashlib.sha256(roster_bytes).hexdigest()
    # Never overwrite an existing committee manifest.
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2, sort_keys=True)
        f.write("\n")


if __name__ == "__main__":
    main()
