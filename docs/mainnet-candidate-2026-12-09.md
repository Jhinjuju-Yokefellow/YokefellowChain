# Verified production candidate — December 9, 2026 (US Eastern time)

**Historical candidate; superseded for review by the [IBC-capable build](mainnet-candidate-ibc-2026-12-09.md). Not final genesis or launch approval.**

- [Successful mainnet candidate workflow](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/runs/48443968646) and [job](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/runs/48443968646/job/148802626995).
- [Download the candidate artifact](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/runs/48443968646/artifacts/16353172201). GitHub sign-in may be necessary; expires January 9, 2027, at 00:58:58 UTC. Save an independently verified copy for the release record.
- Source commit: `438dfb70813983b11b66e27b90fcf1526a1b2e93`.
- Cosmos EVM upstream: `b700a9e3c674efde774304da7528bc75c6652582`.
- Go: 1.26.10, Linux amd64.
- Build identity: yokefellow-1 / EVM 9653.
- Binary `evmd` SHA-256: `42f63584bd0de5f74dd33df9eaec63ea80d54ccd387ce242823071fd7d52b709`.
- Inner archive `yokefellow-mainnet-linux-amd64.tar.gz` SHA-256: `10462be389111abfbdbf7efa42e8cd6b5550e8e4513a19e5920abbdbbdb66d36`.
- GitHub artifact ZIP SHA-256 (as uploaded): `06d06e6144a4842d4e3675dca9ba4d7dbaa4db701cbbd075fd2a49bccf998599`.
- Uploaded size: 48,418,957 bytes.

The workflow passed Go protocol tests, executable build, eight installer tests, four offline disposable gentx generations using distinct node/signer identities, supply and chain identity checks, and module validation. The separate [fresh Yoke chain workflow](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/runs/48443968567) and [secret audit](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/runs/48443968565) also passed.

These fingerprints are recorded from the successful build logs and GitHub artifact metadata. Independent operators must verify the downloaded archive and executable against them. No independent binary reproduction, production InitChain, final gentx acceptance, actual operator connectivity or public mainnet launch is established by these results.

## Operator use

Read the [onboarding package](founding-validator-package.md). The gentx collection target is December 16, 2026. The candidate may be reviewed immediately; use it to prepare a permanent identity only after agreement on the release fingerprint and slot.

Existing prepared nodes are bound to their recorded binary digest. This new candidate has a different digest from the earlier desktop candidate. Do not overwrite a prepared identity, rerun preparation, or edit its recorded hash to bypass validation. A reviewed transition that preserves the keys and verifies the correct binary is necessary before using those identities with this candidate.

The proposed allocation terms are not approved financial commitments. No final genesis file, signing material, or production credentials are included. Permanent launch remains subject to the agreed genesis and coordinated approval.
