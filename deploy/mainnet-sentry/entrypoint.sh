#!/bin/sh
set -eu
# Fail closed if the persistent volume is missing.
mountpoint -q /data || { echo "Persistent /data volume required" >&2; exit 78; }
install -d -o 10001 -g 10001 -m 700 /data/yokefellow
# evmd constructs its application before parsing --home; use a writable cwd.
cd /data/yokefellow
export HOME=/data/yokefellow
exec gosu 10001:10001 python3 -u /opt/yokefellow/entrypoint.py
