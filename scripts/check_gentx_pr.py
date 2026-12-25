#!/usr/bin/env python3
"""Check only PR data, using verifier and release metadata from the trusted base."""
import base64
import json
import os
from pathlib import Path
import re
import shutil
import tarfile
import tempfile
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from verify_gentx_submission import load_network, read_json, require, sha, sha256, verify

MAX_ARCHIVE = 300_000_000
SUBMISSION = re.compile(r"genesis/(yokefellow-(?:testnet-)?[0-9]+)/submissions/([a-z0-9][a-z0-9-]{0,63})/(gentx|receipt)\.json\Z")


def api(path):
    # Only calls constructed by the trusted script; never a URL supplied by a PR.
    req = Request("https://api.github.com" + path, headers={
        "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    })
    with urlopen(req, timeout=30) as response:
        data = response.read(1_000_001)
    require(len(data) <= 1_000_000, "API response exceeds limit")
    return json.loads(data)


def pr_files(pr):
    base = pr["base"]["repo"]["full_name"]
    head = pr["head"]["repo"]["full_name"]
    require(re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", base) and re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", head), "Invalid repository")
    files = api(f"/repos/{base}/pulls/{int(pr['number'])}/files?per_page=3")
    require(len(files) == 2, "A gentx PR must add precisely gentx.json and receipt.json")
    parsed = []
    for entry in files:
        m = SUBMISSION.fullmatch(entry["filename"])
        require(entry["status"] == "added" and m, "PR may add only its new submission files; code and roster changes are not allowed")
        require(re.fullmatch(r"[a-f0-9]{40}", entry["sha"]), "Invalid blob SHA")
        parsed.append((m.groups(), entry["sha"]))
    (chain, operator, _), _ = parsed[0]
    require({p[0] for p in parsed} == {(chain, operator, "receipt"), (chain, operator, "gentx")}, "PR must add both files for exactly one operator")
    data = {}
    for (_, _, kind), blob_sha in parsed:
        blob = api(f"/repos/{head}/git/blobs/{blob_sha}")
        require(blob["encoding"] == "base64" and blob["size"] <= 128_000, "Submission blob exceeds limit or is not base64")
        content = base64.b64decode(blob["content"].replace("\n", ""), validate=True)
        # Git blob hash binds the fetched bytes to the PR file listing.
        import hashlib
        require(hashlib.sha1(f"blob {len(content)}\0".encode() + content).hexdigest() == blob_sha, "Blob checksum mismatch")
        require(len(content) == blob["size"], "Blob size mismatch")
        data[kind] = content
    return chain, operator, data


def approved_binary(network, temp):
    manifest = read_json(network / "manifest.json", 64_000)
    url = manifest["binary_archive_url"]
    parsed = urlparse(url)
    require(parsed.scheme == "https" and parsed.netloc == "github.com" and parsed.path.startswith("/Jhinjuju-Yokefellow/YokefellowChain/releases/download/"), "Use a pinned asset in the official release repository")
    require(not parsed.query and not parsed.fragment, "Use an explicit release asset URL")
    archive = temp / "release.tar.gz"
    with urlopen(Request(url, headers={"User-Agent": "Yokefellow-gentx-verification"}), timeout=60) as response, archive.open("wb") as out:
        total = 0
        while chunk := response.read(1024 * 1024):
            total += len(chunk)
            require(total <= MAX_ARCHIVE, "Release archive exceeds limit")
            out.write(chunk)
    require(sha256(archive) == sha(manifest["binary_archive_sha256"]), "Release archive checksum mismatch")
    binary = temp / "evmd"
    with tarfile.open(archive, "r:gz") as tar:
        members = [m for m in tar.getmembers() if m.name == manifest["binary_archive_member"]]
        require(len(members) == 1 and members[0].isfile() and 0 < members[0].size <= MAX_ARCHIVE, "Invalid approved executable archive member")
        with tar.extractfile(members[0]) as source, binary.open("wb") as output:
            shutil.copyfileobj(source, output)
    require(sha256(binary) == sha(manifest["binary_sha256"]), "Executable checksum mismatch")
    binary.chmod(0o700)
    return binary


def main():
    with open(os.environ["GITHUB_EVENT_PATH"]) as f:
        pr = json.load(f)["pull_request"]
    chain, operator, files = pr_files(pr)
    # Reject a stale event if the submission or target changed while fetching blobs.
    latest = api(f"/repos/{pr['base']['repo']['full_name']}/pulls/{int(pr['number'])}")
    require(latest["head"]["sha"] == pr["head"]["sha"] and latest["base"]["sha"] == pr["base"]["sha"], "PR changed; rerun verification on its current revision")
    network = Path("genesis") / chain
    require(network.is_dir(), "No coordinator-approved network collection in base branch")
    require(not (network / "submissions" / operator).exists(), "Operator already has a merged submission; contact coordinator for replacement")
    with tempfile.TemporaryDirectory(prefix="yf-gentx-check-") as name:
        temp = Path(name)
        binary = approved_binary(network, temp)
        for kind, content in files.items():
            (temp / (kind + ".json")).write_bytes(content)
        result = verify(load_network(network, binary), binary, temp / "gentx.json", temp / "receipt.json", operator)
        # This confirms only technical validation. No peer or operational approval.
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
