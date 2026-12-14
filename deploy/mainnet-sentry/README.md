# Mainnet sentry container

This deployment uses the published Linux amd64 release candidate, verified against the pinned archive and binary SHA-256 hashes. It does not compile a new blockchain binary.

Attach a persistent volume at /data, run exactly one replica and expose only TCP 26656 through the Railway TCP proxy. No wallet or staking keys are imported. Default behavior is pre-genesis preparation only: the container generates and preserves its own non-voting node identity and prints the public node ID. It does not start consensus or listen on the public port.

Activation requires explicit YF_START_APPROVED=YES, YF_GENESIS_URL, YF_GENESIS_SHA256, YF_PERSISTENT_PEERS, YF_PRIVATE_PEER_IDS, YF_EXTERNAL_ADDRESS and YF_MIN_GAS_PRICES. Use only the agreed final genesis, known peers and protected validator IDs. Do not expose a validator address to public discovery. Do not change an initialized genesis. Resource limits and storage growth must be assessed under actual workload.

No public RPC, API, staking or validator service is provided by this container.
