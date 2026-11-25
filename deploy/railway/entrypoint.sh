#!/bin/sh
set -eu
[ "${RAILWAY_VOLUME_MOUNT_PATH:-}" = /data ] || { echo "Attach persistent /data volume"; exit 1; }
[ -n "${YF_GENESIS_BASE64:-}" ] || { echo "Set exact public fast-devnet genesis"; exit 1; }
chown yokefellow:yokefellow /data
chmod 700 /data
umask 077
exec gosu yokefellow python3 -u /opt/yokefellow/deploy/railway/replay.py \
  --home /data/node --old /opt/yokefellow/genesis/evmd \
  --new /opt/yokefellow/upgrade-v1/evmd --tusd /opt/yokefellow/upgrade-tusd/evmd --atomic-yes /opt/yokefellow/upgrade-atomic-yes/evmd --bind 0.0.0.0
