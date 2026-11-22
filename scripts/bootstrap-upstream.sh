#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
UPSTREAM="${ROOT}/.sandbox/cosmos-evm"
REF="b700a9e3c674efde774304da7528bc75c6652582"

command -v git >/dev/null || { echo 'Git is required.' >&2; exit 1; }
if [[ -e "$UPSTREAM" ]]; then
  echo "Refusing to overwrite existing path: $UPSTREAM" >&2
  exit 1
fi
mkdir -p "${ROOT}/.sandbox"
git clone https://github.com/cosmos/evm.git "$UPSTREAM"
git -C "$UPSTREAM" checkout --detach "$REF"
ACTUAL="$(git -C "$UPSTREAM" rev-parse HEAD)"
[[ "$ACTUAL" == "$REF" ]] || { echo "Unexpected commit: $ACTUAL" >&2; exit 1; }
cat <<DONE
Pinned upstream checkout created at:
  $UPSTREAM
  $ACTUAL

This step only downloaded source. It did not start a blockchain,
configure a native YES denomination, install dependencies, or deploy contracts.
Use upstream README/toolchain instructions to build and test evmd first.
DONE
