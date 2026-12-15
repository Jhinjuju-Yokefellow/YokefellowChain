# Mainnet sentry container

This deployment uses the published Linux amd64 release candidate, verified against the pinned archive and binary SHA-256 hashes. It does not compile a new blockchain binary.

Attach a persistent volume at /data, run exactly one replica and expose only TCP 26656 through the Railway TCP proxy. No wallet or staking keys are imported. Default behavior is pre-genesis preparation only: the container generates and preserves its own non-voting node identity and prints the public node ID. It does not start consensus or listen on the public port.

Activation requires explicit YF_START_APPROVED=YES, YF_GENESIS_URL, YF_GENESIS_SHA256, YF_PERSISTENT_PEERS, YF_PRIVATE_PEER_IDS, YF_EXTERNAL_ADDRESS and YF_MIN_GAS_PRICES. Use only the agreed final genesis, known peers and protected validator IDs. Do not expose a validator address to public discovery. Do not change an initialized genesis. Resource limits and storage growth must be assessed under actual workload.

No public RPC, API, staking or validator service is provided by this container.

Activation fails closed if a scheduled upgrade marker exists, an unapproved home contains chain state, the sentry's consensus public key occurs in genesis, peer identities are malformed or protected validator dial addresses are configured, or free persistent storage is below 10 GiB. The 10 GiB floor is only an initial gate, not a capacity guarantee; the current unpruned policy requires continued disk monitoring and larger storage for sustained operation. Preparation-only mode is unaffected. A reviewed new image is required after an upgrade marker. Build runs focused guard tests; actual multi-node connectivity and consensus require separate readiness testing.
