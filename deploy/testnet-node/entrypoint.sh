#!/bin/sh
set -eu
mountpoint -q /data || { echo "Dedicated persistent /data volume required" >&2; exit 78; }
# Reject the existing mainnet/devnet volumes and unrelated data.
python3 - <<'PY'
from pathlib import Path
for entry in Path('/data').iterdir():
    if entry.name not in {'lost+found','yokefellow-testnet'} or entry.is_symlink():
        raise SystemExit('Refusing non-testnet or mixed volume')
PY
install -d -o 10001 -g 10001 -m 700 /data/yokefellow-testnet
cd /data/yokefellow-testnet
export HOME=/data/yokefellow-testnet
exec gosu 10001:10001 python3 -u /opt/yokefellow/entrypoint.py
