#!/usr/bin/env python3
"""Offline verification of signed Yokefellow genesis submissions. Never starts a node."""
import argparse
import base64
import hashlib
import ipaddress
import json
from pathlib import Path
import re
import subprocess

DENOM = "yoke"
GAS = "2000000"
FEE = "200000000000000000"
OP_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,63}\Z")
CHAIN = re.compile(r"yokefellow-(?:testnet-)?[0-9]+\Z")
HEX = re.compile(r"[a-f0-9]{64}\Z")
ADDR = re.compile(r"0x[a-fA-F0-9]{40}\Z")
PEER_MODES = {"inbound", "outbound-only", "sentry"}
C = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
COLLECTION = ("manifest.json", "roster.json", "genesis-unsigned.json")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "Duplicate JSON key")
        result[key] = value
    return result


def read_json(path, max_bytes=4_000_000):
    data = Path(path).read_bytes()
    require(len(data) <= max_bytes, "JSON file exceeds size limit")
    return json.loads(data, object_pairs_hook=no_duplicate_keys)


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha(value):
    require(isinstance(value, str) and HEX.fullmatch(value), "Invalid SHA-256")
    return value


def integer(value):
    require(isinstance(value, str) and re.fullmatch(r"0|[1-9][0-9]*", value), "Expected decimal integer string")
    return int(value)


def bech32(raw, prefix):
    require(len(raw) == 20, "Expected 20-byte address")
    data = [(int.from_bytes(raw, "big") >> i) & 31 for i in range(155, -1, -5)]
    check = 1
    for val in [ord(c) >> 5 for c in prefix] + [0] + [ord(c) & 31 for c in prefix] + data + [0] * 6:
        top = check >> 25
        check = ((check & 0x1ffffff) << 5) ^ val
        for i, gen in enumerate((0x3b6a57b2, 0x26508e6d, 0x1ea119fa, 0x3d4233dd, 0x2a1462b3)):
            if (top >> i) & 1:
                check ^= gen
    return prefix + "1" + "".join(C[x] for x in data + [((check ^ 1) >> i) & 31 for i in range(25, -1, -5)])


# Keccak-256, not NIST SHA3-256. Read-only signature verification.
MASK = (1 << 64) - 1
RC = (0x1, 0x8082, 0x800000000000808a, 0x8000000080008000, 0x808b, 0x80000001,
      0x8000000080008081, 0x8000000000008009, 0x8a, 0x88, 0x80008009, 0x8000000a,
      0x8000808b, 0x800000000000008b, 0x8000000000008089, 0x8000000000008003,
      0x8000000000008002, 0x8000000000000080, 0x800a, 0x800000008000000a,
      0x8000000080008081, 0x8000000000008080, 0x80000001, 0x8000000080008008)
R = (0, 1, 62, 28, 27, 36, 44, 6, 55, 20, 3, 10, 43, 25, 39, 41, 45, 15, 21, 8, 18, 2, 61, 56, 14)


def rol(x, n):
    return ((x << n) | (x >> (64 - n))) & MASK


def keccak(data):
    state = [0] * 25
    p = bytearray(data)
    p.append(1)
    while len(p) % 136:
        p.append(0)
    p[-1] |= 128
    for off in range(0, len(p), 136):
        for i in range(17):
            state[i] ^= int.from_bytes(p[off+i*8:off+i*8+8], "little")
        for rc in RC:
            c = [state[x] ^ state[x+5] ^ state[x+10] ^ state[x+15] ^ state[x+20] for x in range(5)]
            d = [c[(x-1) % 5] ^ rol(c[(x+1) % 5], 1) for x in range(5)]
            for i in range(25):
                state[i] ^= d[i % 5]
            b = [0] * 25
            for x in range(5):
                for y in range(5):
                    b[y + 5*((2*x+3*y) % 5)] = rol(state[x+5*y], R[x+5*y])
            for x in range(5):
                for y in range(5):
                    state[x+5*y] = b[x+5*y] ^ ((~b[(x+1) % 5+5*y]) & b[(x+2) % 5+5*y])
            state[0] ^= rc
    return b"".join(x.to_bytes(8, "little") for x in state)[:32]


# Public point arithmetic for ECDSA verification only; not a signing implementation.
P = 0xfffffffffffffffffffffffffffffffffffffffffffffffffffffffefffffc2f
N = 0xfffffffffffffffffffffffffffffffebaaedce6af48a03bbfd25e8cd0364141
G = (0x79be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798,
     0x483ada7726a3c4655da4fbfc0e1108a8fd17b448a68554199c47d08ffb10d4b8)


def point_add(a, b):
    if a is None:
        return b
    if b is None:
        return a
    x, y = a
    u, v = b
    if x == u and (y + v) % P == 0:
        return None
    slope = ((3*x*x * pow(2*y, -1, P)) if a == b else ((v-y)*pow((u-x) % P, -1, P))) % P
    x3 = (slope*slope - x - u) % P
    return x3, (slope*(x-x3)-y) % P


def point_mul(k, p):
    out = None
    while k:
        if k & 1:
            out = point_add(out, p)
        p = point_add(p, p)
        k >>= 1
    return out


def compressed_point(data):
    require(len(data) == 33 and data[0] in (2, 3), "Expected compressed secp256k1 public key")
    x = int.from_bytes(data[1:], "big")
    require(x < P, "Invalid public point")
    rhs = (x**3 + 7) % P
    y = pow(rhs, (P+1)//4, P)
    require(y*y % P == rhs, "Invalid public point")
    if (y & 1) != (data[0] & 1):
        y = P-y
    return x, y


def verify_ecdsa(q, digest, sig):
    require(len(sig) == 65 and sig[64] in (0, 1), "Invalid Ethereum signature encoding")
    r, s = int.from_bytes(sig[:32], "big"), int.from_bytes(sig[32:64], "big")
    require(0 < r < N and 0 < s <= N//2, "Invalid or noncanonical signature")
    inverse = pow(s, -1, N)
    point = point_add(point_mul(int.from_bytes(digest, "big")*inverse % N, G), point_mul(r*inverse % N, q))
    require(point is not None and point[0] % N == r, "Invalid cryptographic signature")


def varint(n):
    out = []
    while n >= 128:
        out.append((n & 127) | 128)
        n >>= 7
    return bytes(out+[n])


def decode_varint(data, pos):
    v, shift = 0, 0
    while True:
        require(pos < len(data) and shift <= 63, "Invalid protobuf varint")
        b = data[pos]
        pos += 1
        v |= (b & 127) << shift
        if not b & 128:
            return v, pos
        shift += 7


def field(n, data):
    return varint((n << 3) | 2) + varint(len(data)) + data


def raw_fields(data):
    pos, values = 0, {}
    while pos < len(data):
        key, pos = decode_varint(data, pos)
        require(key in (10, 18, 26) and key not in values, "Unexpected protobuf TxRaw field")
        size, pos = decode_varint(data, pos)
        require(pos + size <= len(data), "Invalid TxRaw field length")
        values[key] = data[pos:pos+size]
        pos += size
    require(set(values) == {10, 18, 26}, "Incomplete TxRaw")
    return values


def load_network(network, binary):
    manifest = read_json(network / "manifest.json", 64_000)
    require(CHAIN.fullmatch(manifest["chain_id"]) and network.name == manifest["chain_id"], "Wrong chain directory")
    require(sha256(network / "genesis-unsigned.json") == sha(manifest["unsigned_genesis_sha256"]), "Unsigned genesis checksum mismatch")
    require(sha256(binary) == sha(manifest["binary_sha256"]), "Reviewed executable checksum mismatch")
    genesis = read_json(network / "genesis-unsigned.json")
    require(genesis["chain_id"] == manifest["chain_id"] and genesis["app_state"]["genutil"]["gen_txs"] == [], "Expected approved unsigned genesis")
    roster = read_json(network / "roster.json")
    require(roster["chain_id"] == manifest["chain_id"], "Roster chain mismatch")
    roster_file_hash = sha256(network / "roster.json")
    require(sha(manifest["roster_sha256"]) == roster_file_hash, "Roster checksum mismatch")
    validators = {}
    keys, ids, wallets, names = set(), set(), set(), set()
    for record in roster["validators"]:
        op = record["operator_id"]
        require(OP_ID.fullmatch(op) and op not in validators, "Invalid or duplicate operator ID")
        wallet = record["operator_address"].lower()
        require(ADDR.fullmatch(wallet) and int(wallet, 16) != 0 and wallet not in wallets, "Duplicate or invalid wallet")
        key = base64.b64decode(record["consensus_public_key"], validate=True)
        require(len(key) == 32 and any(key) and key not in keys, "Duplicate or invalid consensus key")
        node = record["node_id"]
        require(re.fullmatch(r"[a-f0-9]{40}", node) and node not in ids, "Duplicate or invalid node ID")
        name = record["moniker"]
        require(isinstance(name, str) and name and name.casefold() not in names, "Duplicate or invalid registered moniker")
        require(all(isinstance(a, str) and a.casefold() == name.casefold() for a in record.get("approved_moniker_aliases", [])), "Aliases must be explicitly approved case-only variants")
        names.add(name.casefold())
        keys.add(key); ids.add(node); wallets.add(wallet)
        validators[op] = record
    require(validators, "Empty approved roster")
    return manifest, genesis, validators


def validate_peer(memo, node):
    require(isinstance(memo, str) and memo.startswith(node + "@") and memo.count("@") == 1, "Node ID in signed memo differs from roster")
    endpoint = memo.split("@", 1)[1]
    host, port = endpoint.rsplit(":", 1)
    require(port.isascii() and port.isdecimal() and 1 <= int(port) <= 65535, "Invalid P2P port")
    try:
        ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        require(re.fullmatch(r"[a-zA-Z0-9.-]{1,253}", host) and "." in host, "Invalid P2P hostname")
    return endpoint


def verify(network_data, binary, gentx_path, receipt_path, operator_id):
    manifest, genesis, roster = network_data
    require(operator_id in roster, "Operator is not approved")
    expected = roster[operator_id]
    receipt = read_json(receipt_path, 16_000)
    require(receipt["operator_id"] == operator_id and receipt["chain_id"] == manifest["chain_id"], "Receipt operator or chain mismatch")
    for key in ("unsigned_genesis_sha256", "binary_sha256"):
        require(sha(receipt[key]) == manifest[key], f"Receipt {key} differs from approved release")
    require(sha256(gentx_path) == sha(receipt["gentx_sha256"]), "Gentx SHA-256 mismatch")
    require(receipt["peer_mode"] in PEER_MODES, "Declare reviewed peer mode")
    tx = read_json(gentx_path, 128_000)
    body, auth = tx["body"], tx["auth_info"]
    require(len(body["messages"]) == len(auth["signer_infos"]) == len(tx["signatures"]) == 1, "Expected exactly one message, signer, signature")
    require(body.get("timeout_height", "0") == "0" and not body.get("unordered", False) and body.get("timeout_timestamp") is None and not body.get("extension_options") and not body.get("non_critical_extension_options"), "Unexpected transaction extensions")
    msg, signer = body["messages"][0], auth["signer_infos"][0]
    require(msg["@type"] == "/cosmos.staking.v1beta1.MsgCreateValidator", "Not a create-validator transaction")
    require(msg["description"]["moniker"] in [expected["moniker"]] + expected.get("approved_moniker_aliases", []), "Signed moniker differs from approved display name")
    require(msg["pubkey"] == {"@type": "/cosmos.crypto.ed25519.PubKey", "key": expected["consensus_public_key"]}, "Consensus key mismatch")
    raw_addr = bytes.fromhex(expected["operator_address"][2:])
    account_address = bech32(raw_addr, "yoke")
    require(msg["validator_address"] == bech32(raw_addr, "yokevaloper") and msg.get("delegator_address", "") in ("", account_address), "Validator or delegator address mismatch")
    require(msg["commission"] == expected["commission"] and msg["min_self_delegation"] == expected["min_self_delegation"], "Commission or minimum bond mismatch")
    require(msg["value"] == {"denom": DENOM, "amount": expected["bond_yoke"]}, "Self-bond mismatch")
    require(auth["fee"] == {"amount": [{"denom": DENOM, "amount": FEE}], "gas_limit": GAS, "payer": "", "granter": ""} and auth.get("tip") is None, "Fee or gas differs from approved parameters")
    endpoint = validate_peer(body["memo"], expected["node_id"])
    require(signer["mode_info"] == {"single": {"mode": "SIGN_MODE_DIRECT"}} and signer["sequence"] == "0", "Unexpected sign mode or sequence")
    require(signer["public_key"]["@type"] == "/cosmos.evm.crypto.v1.ethsecp256k1.PubKey", "Invalid signer key type")
    q = compressed_point(base64.b64decode(signer["public_key"]["key"], validate=True))
    require(keccak(q[0].to_bytes(32, "big") + q[1].to_bytes(32, "big"))[-20:] == raw_addr, "Signer is not the approved operator wallet")
    state = genesis["app_state"]
    accounts = [a for a in state["auth"]["accounts"] if a.get("address") == account_address]
    require(len(accounts) == 1 and accounts[0]["account_number"] == "0" and accounts[0]["sequence"] == "0", "Operator account is not a fresh funded genesis account")
    balance = [b for b in state["bank"]["balances"] if b["address"] == account_address]
    require(len(balance) == 1, "Missing or duplicate operator balance")
    coins = [c for c in balance[0]["coins"] if c["denom"] == DENOM]
    require(len(coins) == 1 and integer(coins[0]["amount"]) >= integer(expected["bond_yoke"]) + integer(FEE), "Insufficient genesis balance")
    encoded = subprocess.run([str(Path(binary).resolve()), "tx", "encode", str(gentx_path)], capture_output=True, check=True, timeout=20)
    raw = raw_fields(base64.b64decode(encoded.stdout.strip(), validate=True))
    sig = base64.b64decode(tx["signatures"][0], validate=True)
    require(raw[26] == sig, "Encoded signature differs from submitted JSON")
    # Direct SignDoc: fresh genesis account number 0 is omitted in protobuf.
    doc = field(1, raw[10]) + field(2, raw[18]) + field(3, manifest["chain_id"].encode())
    verify_ecdsa(q, keccak(doc), sig)
    return {"operator_id": operator_id, "signed_moniker": msg["description"]["moniker"], "status": "cryptographically_verified",
            "gentx_sha256": receipt["gentx_sha256"], "peer": endpoint, "peer_mode": receipt["peer_mode"],
            "peer_reachability": "not_tested", "startup_authorized": False}


def registry(network, binary):
    metadata = load_network(network, binary)
    records = []
    submissions = network / "submissions"
    if submissions.exists():
        require(all(p.is_dir() and p.name in metadata[2] for p in submissions.iterdir()), "Unexpected submission directory")
    for op in sorted(metadata[2]):
        directory = submissions / op
        if not directory.exists():
            records.append({"operator_id": op, "status": "pending"})
            continue
        try:
            require({p.name for p in directory.iterdir()} == {"gentx.json", "receipt.json"}, "Unexpected submission files")
            records.append(verify(metadata, binary, directory / "gentx.json", directory / "receipt.json", op))
        except Exception as exc:
            records.append({"operator_id": op, "status": "invalid", "reason": str(exc)[:300]})
    return {"chain_id": metadata[0]["chain_id"], "expected": len(records), "verified": sum(r["status"] == "cryptographically_verified" for r in records),
            "startup_authorized": False, "submissions": records}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--network-dir", type=Path, required=True)
    p.add_argument("--binary", type=Path, required=True)
    p.add_argument("--operator-id")
    p.add_argument("--gentx", type=Path)
    p.add_argument("--receipt", type=Path)
    args = p.parse_args()
    if args.operator_id:
        require(args.gentx and args.receipt, "Supply gentx and receipt together")
        result = verify(load_network(args.network_dir, args.binary), args.binary, args.gentx, args.receipt, args.operator_id)
    else:
        require(not args.gentx and not args.receipt, "Specify operator ID with a single submission")
        result = registry(args.network_dir, args.binary)
    print(json.dumps(result, indent=2))
    if "submissions" in result and any(r["status"] == "invalid" for r in result["submissions"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
