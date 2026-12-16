#!/usr/bin/env bash
# Repackage one exact, successful offline verification artifact without rebuilding consensus code.
set -euo pipefail
: "${RUNNER_TEMP:?}" "${GITHUB_SHA:?}" "${GITHUB_RUN_ID:?}" "${GITHUB_REPOSITORY:?}"
build_sha=b0b0bd0dd8c8169520a1b1a7fd9d83a8d83e7e92
build_run=49672449314
old="${RUNNER_TEMP}/rc3-input"
out="${RUNNER_TEMP}/rc3-output"
name=yokefellow-mainnet-rc3-linux-amd64
oldname=yokefellow-independence-rehearsal-linux-amd64
pkg="$out/$name"
mkdir -p "$pkg" "$pkg/deploy" "$pkg/docs" "$pkg/chain/mainnet" "$pkg/scripts"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
git merge-base --is-ancestor "$build_sha" "$GITHUB_SHA"
# No unverified protocol/installer/helper/config changes between build and packaging.
while IFS= read -r path; do
  case "$path" in
    docs/*|README.md|chain/mainnet/founding-terms.proposed.json|.github/workflows/validator-independence-verify.yml|.github/workflows/package-rc3.yml|scripts/package_rc3.sh) ;;
    *) echo "Unexpected difference from verified binary: $path" >&2; exit 1 ;;
  esac
done < <(git diff --name-only "$build_sha" "$GITHUB_SHA")
# Verify the downloaded artifact and its inner per-file checksums.
(cd "$old" && sha256sum -c SHA256SUMS)
mkdir -p "$old/extracted"
python3 - "$old/$oldname.tar.gz" "$old/extracted" <<'PY'
import pathlib, sys, tarfile
with tarfile.open(sys.argv[1], 'r:gz') as t:
    assert all(m.name.split('/')[0] == 'yokefellow-independence-rehearsal-linux-amd64' for m in t.getmembers())
    t.extractall(sys.argv[2], filter='data')
PY
original="$old/extracted/$oldname"
(cd "$original" && sha256sum -c SHA256SUMS >/dev/null)
export ORIGINAL="$original" PACKAGE="$pkg" BUILD_SHA="$build_sha" BUILD_RUN="$build_run"
python3 - <<'PY'
import hashlib, json, os, pathlib
p = pathlib.Path(os.environ['ORIGINAL'])
m = json.loads((p/'manifest.json').read_text())
assert m['source_commit'] == os.environ['BUILD_SHA'], m
assert str(m['workflow_run']) == os.environ['BUILD_RUN'], m
assert m['status'] == 'OFFLINE_VERIFIED_REHEARSAL_ONLY_NOT_GENESIS_APPROVAL'
assert m['chain_id'] == 'yokefellow-1' and m['evm_chain_id'] == 9653 and m['architecture'] == 'linux-amd64'
assert hashlib.sha256((p/'evmd').read_bytes()).hexdigest() == m['binary_sha256']
assert (p/'evmd').read_bytes()[:4] == b'\x7fELF'
PY
install -m 755 "$original/evmd" "$pkg/evmd"
# Exact verified installer and checked helper sources; do not copy any old archive docs.
cp -r deploy/node "$pkg/deploy/"
find "$pkg/deploy/node" -name __pycache__ -type d -prune -exec rm -rf {} +
cp LICENSE NOTICE "$pkg/"
cp docs/rc3-release-notes.md docs/founding-validator-package.md docs/founding-validators.md docs/founding-independence-program.md docs/mainnet-release.md docs/validator-independence-native-candidate.md docs/validator-independence-rehearsal.md docs/validator-independence-lifecycle.md docs/infrastructure-fee-routing.md docs/ibc-asset-registration.md "$pkg/docs/"
cp chain/mainnet/profile.json chain/mainnet/genesis-input.example.json chain/mainnet/founding-terms.proposed.json "$pkg/chain/mainnet/"
cp scripts/mainnet_genesis.py scripts/native_yes_devnet.py scripts/verify-localnet.py "$pkg/scripts/"
printf '%s\n' '# Yokefellow v1.0.0-rc.3' '' 'Offline-verified isolated rehearsal only; do not start permanent mainnet.' '' 'Start with [release notes and verification instructions](docs/rc3-release-notes.md).' > "$pkg/README.md"
# Smoke-check complete distributable, including previously omitted assembler import.
"$pkg/evmd" version --long
PYTHONDONTWRITEBYTECODE=1 python3 "$pkg/scripts/mainnet_genesis.py" --help
PYTHONDONTWRITEBYTECODE=1 python3 "$pkg/scripts/verify-localnet.py" --help
PYTHONDONTWRITEBYTECODE=1 python3 "$pkg/deploy/node/node.py" --help
python3 - <<'PY'
import hashlib, json, os, pathlib
p=pathlib.Path(os.environ['PACKAGE'])
old=pathlib.Path(os.environ['ORIGINAL'])
old_manifest=json.loads((old/'manifest.json').read_text())
digest=hashlib.sha256((p/'evmd').read_bytes()).hexdigest()
assert digest == old_manifest['binary_sha256']
# Release snapshot allowlist. The technical documentation is copied only by explicit path.
for f in p.rglob('*'):
    assert not f.is_symlink(), f
    assert not any(x in f.name.lower() for x in ('founding-operator-agreement','infrastructure-service-agreement','infrastructure-contribution-budget','platform-congress','keyring','priv_validator_key','priv_validator_state','node_key','.env','.pem','.docx','.pdf')), f
    assert f.name != 'genesis.json', f
for f in p.glob('docs/*.md'):
    t=f.read_text()
    assert 'December 16' not in t, f
    assert '80% to Cosmos distribution' not in t, f
    assert '3,000,000 YES' not in t, f
manifest={
    'version':'v1.0.0-rc.3',
    'status':'OFFLINE_VERIFIED_REHEARSAL_ONLY_NOT_GENESIS_APPROVAL',
    'chain_id':'yokefellow-1','evm_chain_id':9653,'architecture':'linux-amd64',
    'source_commit':os.environ['BUILD_SHA'],
    'workflow_run':os.environ['BUILD_RUN'],
    'packaging_commit':os.environ['GITHUB_SHA'],
    'packaging_workflow_run':os.environ['GITHUB_RUN_ID'],
    'binary_sha256':digest,
    'original_artifact_id':16943260501,
    'verification':'Exact verified binary; eight founding genesis sizes, policy, keeper and signed transaction regression fixtures, build and installer tests. Archive integrity and helper CLI smoke checks. Independent-node rehearsal, final genesis and permanent startup approval pending.',
}
(p/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps(manifest,indent=2))
PY
(cd "$pkg" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS && sha256sum -c SHA256SUMS)
(cd "$out" && tar --sort=name --owner=0 --group=0 --numeric-owner -czf "$name.tar.gz" "$name" && sha256sum "$name.tar.gz" > SHA256SUMS && sha256sum -c SHA256SUMS)
# Create release notes with actual fingerprints; no claims of live readiness.
cp docs/rc3-release-notes.md "$out/release-notes.md"
printf '\n## Verified fingerprints\n\n- Archive SHA-256: `%s`\n- Binary SHA-256: `%s`\n- Packaging source: `%s`\n' "$(cut -d ' ' -f1 "$out/SHA256SUMS")" "$(sha256sum "$pkg/evmd" | cut -d ' ' -f1)" "$GITHUB_SHA" >> "$out/release-notes.md"
