#!/usr/bin/env python3
"""Review testnet signatures using two independent archival Comet RPC nodes.

Run against separately operated RPCs through local SSH tunnels. This is
reviewer evidence, not a trustless cross-chain proof. No signing or payments.
"""
import argparse
import base64
import datetime as dt
import hashlib
import json
import re
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

CHAIN = "yokefellow-testnet-2"
HEX = re.compile(r"[0-9a-f]{64}")
DAY = 86400

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()

def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def rpc_origin(value):
    u = urlsplit(value)
    if u.scheme != "http" or u.hostname not in ("127.0.0.1", "::1") or not u.port or u.username or u.password or u.path not in ("", "/") or u.query or u.fragment:
        raise ValueError("Use a local tunnel to a private Comet RPC")
    return value.rstrip("/")

def public_address(key):
    raw = base64.b64decode(key, validate=True)
    if len(raw) != 32 or not any(raw) or base64.b64encode(raw).decode() != key:
        raise ValueError("Invalid Ed25519 consensus key")
    return hashlib.sha256(raw).hexdigest()[:40].upper()

def fetch(origin, height):
    with urllib.request.urlopen(f"{origin}/commit?height={height}", timeout=20) as resp:
        result = json.load(resp)["result"]
    if result.get("canonical") is not True:
        raise ValueError(f"Height {height} has no canonical commit yet")
    h, c = (result["signed_header"][k] for k in ("header", "commit"))
    if h["chain_id"] != CHAIN or int(h["height"]) != height or int(c["height"]) != height:
        raise ValueError("Wrong testnet chain or height")
    block = c["block_id"]["hash"].lower()
    parent = h["last_block_id"]["hash"].lower()
    if not HEX.fullmatch(block) or (height > 1 and not HEX.fullmatch(parent)):
        raise ValueError("Invalid block reference")
    # Both independently operated RPCs must agree on the entire signed header.
    return h, c, block, parent

def compare(origins, height, address):
    a, b = [fetch(origin, height) for origin in origins]
    if a != b:
        raise ValueError(f"RPC disagreement at height {height}")
    h, c, block, parent = a
    when = int(dt.datetime.fromisoformat(h["time"].replace("Z", "+00:00")).timestamp())
    signed = any(s.get("block_id_flag") in (2, "2", "BLOCK_ID_FLAG_COMMIT") and s.get("validator_address", "").upper() == address and s.get("signature") for s in c["signatures"])
    return [height, block, parent, when, int(signed)]

def collect(origins, anchor, key, first, last):
    origins = [rpc_origin(x) for x in origins]
    if len(set(origins)) != 2 or not HEX.fullmatch(anchor) or not (1 <= first <= last <= first + 1999):
        raise ValueError("Two distinct local RPCs, trusted block-one hash and up to 2000 consecutive heights required")
    addr = public_address(key)
    if compare(origins, 1, addr)[1] != anchor:
        raise ValueError("Testnet genesis anchor mismatch")
    rows = [compare(origins, height, addr) for height in range(first, last + 1)]
    return {"chain_id": CHAIN, "anchor": anchor, "consensus_key": key, "records": rows}

def summarize(chunks, excuses, days):
    if days not in (7, 30) or not chunks:
        raise ValueError("Select the seven-day founding or 30-day rolling review")
    identity = {k: chunks[0][k] for k in ("chain_id", "anchor", "consensus_key")}
    if identity["chain_id"] != CHAIN or not HEX.fullmatch(identity["anchor"]):
        raise ValueError("Wrong chain or anchor")
    public_address(identity["consensus_key"])
    rows = []
    for chunk in chunks:
        if any(chunk[k] != v for k, v in identity.items()) or not 1 <= len(chunk["records"]) <= 2000:
            raise ValueError("Inconsistent chunks")
        rows.extend(chunk["records"])
    rows.sort(key=lambda x: x[0])
    for i, (height, block, parent, when, signed) in enumerate(rows):
        if not isinstance(height, int) or height < 1 or not HEX.fullmatch(block) or (height > 1 and not HEX.fullmatch(parent)) or (height == 1 and block != identity["anchor"]) or not isinstance(when, int) or when <= 0 or signed not in (0, 1):
            raise ValueError("Invalid record")
        if i and (height != rows[i-1][0]+1 or parent != rows[i-1][1] or when < rows[i-1][3]):
            raise ValueError("Missing height, duplicate height, broken parent linkage or decreasing time")
    if rows[-1][3]-rows[0][3] < days*DAY:
        raise ValueError("Insufficient elapsed testnet service")
    intervals = []
    for x in excuses:
        lo, hi, reason = x["first"], x["last"], x["reason"]
        if not isinstance(lo, int) or not isinstance(hi, int) or not rows[0][0] <= lo <= hi <= rows[-1][0] or not isinstance(reason, str) or not reason.strip():
            raise ValueError("Invalid documented excused interval")
        intervals.append((lo,hi,reason))
    intervals.sort()
    if any(intervals[i][0] <= intervals[i-1][1] for i in range(1,len(intervals))):
        raise ValueError("Overlapping excused windows")
    j = eligible = signed_count = 0
    for height, _, _, _, signed in rows:
        while j < len(intervals) and height > intervals[j][1]:
            j += 1
        if j < len(intervals) and intervals[j][0] <= height:
            continue
        eligible += 1
        signed_count += signed
    if not eligible or signed_count * 100 < eligible * 95:
        raise ValueError("Fewer than 95 percent eligible block signatures")
    # A long idle chain should not count as verified operating time. Halt
    # recovery can be tested, then collect a fresh continuous service window.
    if any(b[3]-a[3] > 3600 for a,b in zip(rows,rows[1:])):
        raise ValueError("More than one hour without blocks; restart service observation after recovery")
    return {**identity, "version":1,"required_days":days,"first_height":rows[0][0],"last_height":rows[-1][0],"start_unix":rows[0][3],"end_unix":rows[-1][3],"eligible_blocks":eligible,"signed_blocks":signed_count,"excused_blocks":len(rows)-eligible,"records_sha256":digest(rows),"excused_ranges":intervals}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    s = p.add_subparsers(dest="command", required=True)
    a = s.add_parser("collect")
    a.add_argument("--rpc", action="append", required=True)
    a.add_argument("--anchor", required=True)
    a.add_argument("--consensus-key", required=True)
    a.add_argument("--first", type=int, required=True)
    a.add_argument("--last", type=int, required=True)
    a.add_argument("--output", type=Path, required=True)
    a = s.add_parser("summarize")
    a.add_argument("--days", type=int, choices=(7,30), required=True)
    a.add_argument("--excused", type=Path)
    a.add_argument("--output", type=Path, required=True)
    a.add_argument("chunks", type=Path, nargs="+")
    a = s.add_parser("memo")
    a.add_argument("--consent-id", required=True)
    a.add_argument("report", type=Path)
    args = p.parse_args()
    if args.command == "collect":
        result = collect(args.rpc,args.anchor,args.consensus_key,args.first,args.last)
    elif args.command == "summarize":
        result = summarize([json.loads(p.read_text()) for p in args.chunks], json.loads(args.excused.read_text()) if args.excused else [], args.days)
        result["evidence_sha256"] = digest(result)
    else:
        r = json.loads(args.report.read_text())
        sha = r.pop("evidence_sha256")
        if r["chain_id"] != CHAIN or r["required_days"] != 30 or r["end_unix"]-r["start_unix"] < 30*DAY or r["eligible_blocks"] <= 0 or r["signed_blocks"]*100 < r["eligible_blocks"]*95 or not HEX.fullmatch(args.consent_id) or sha != digest(r):
            raise ValueError("Invalid 30-day evidence or consent")
        print(f"yokefellow:independence:v1:qualify:{args.consent_id}:{sha}:{r['start_unix']}:{r['end_unix']}:{r['eligible_blocks']}:{r['signed_blocks']}")
        return
    # Never silently overwrite an archival file.
    with args.output.open("x") as f:
        json.dump(result,f,indent=2)
        f.write("\n")

if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, TypeError) as exc:
        raise SystemExit(str(exc))
