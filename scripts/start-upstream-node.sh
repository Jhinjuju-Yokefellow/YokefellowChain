#!/usr/bin/env bash
set -euo pipefail

# Run only the pinned upstream evmd example in a dedicated disposable HOME.
# This does NOT build a Yokefellow-specific YES chain.
UPSTREAM="$HOME/cosmos-evm"
LAB_HOME="$HOME/.yokefellowchain-lab"
PIN="b700a9e3c674efde774304da7528bc75c6652582"

if [[ ! -d "$UPSTREAM/.git" || ! -x "$UPSTREAM/build/evmd" || ! -f "$UPSTREAM/local_node.sh" ]]; then
  echo "Missing built pinned source at $UPSTREAM; build it with make build first." >&2
  exit 1
fi
head="$(git -C "$UPSTREAM" rev-parse HEAD)"
if [[ "$head" != "$PIN" ]]; then
  echo "Refusing unknown upstream revision: $head" >&2
  exit 1
fi
if [[ "$LAB_HOME" == "$HOME" || "$LAB_HOME" == "/" ]]; then
  echo "Refusing unsafe lab HOME path" >&2
  exit 1
fi
mkdir -p "$LAB_HOME"
# Preserve upstream exactly as pinned. Remove its optional empty TRACE argument
# from a temporary copy (the upstream launcher references an unset TRACE).
sed 's/evmd start "\$TRACE" \\/evmd start \\/' \
  "$UPSTREAM/local_node.sh" > "$LAB_HOME/launch-evmd.sh"

echo "Experiment: upstream Cosmos EVM, NOT native YES"
echo "Chain ID: 9001"
echo "State: $LAB_HOME/.evmd"
echo "Existing Anvil chain, Yokefellow Network and databases: untouched"
echo "Upstream test mnemonics are PUBLIC. Never send real funds to them."
echo "Press Ctrl+C to stop."
cd "$UPSTREAM"
HOME="$LAB_HOME" PATH="$UPSTREAM/build:$PATH" CHAIN_ID=9001 \
  bash "$LAB_HOME/launch-evmd.sh" --no-install
