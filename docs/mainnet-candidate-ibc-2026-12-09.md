# Verified mainnet candidate with IBC registration — December 9, 2026 (Eastern)

**Verified build candidate only; not final genesis or launch approval.** Supersedes the earlier December 9 candidate for review.

- [Successful candidate build](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/runs/48457334338)
- [Candidate download](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/runs/48457334338/artifacts/16360486229) (GitHub sign-in may be required; expires January 9, 2027 at 02:39:17 UTC).
- Source commit: `0b3fcf70d7411569f7d37f9c58f843358f82c4b5`
- Upstream: `b700a9e3c674efde774304da7528bc75c6652582`
- Linux amd64, EVM chain 9653, Cosmos yokefellow-1.
- Binary SHA-256: `83783ce1f7cc6b875534ee9973f194b58257f65474927a67553592cea2a2f718`
- Inner tar.gz SHA-256: `6d2e97f8ccf5923cbb986b6337685ff44fee8856fe8d3ae06b626f9771e96967`
- Artifact ZIP SHA-256 (as uploaded): `d0cf66247c64f914d45f67d48f9f9cfa68e5c7fc8c127ed09f2f17ff5949f341`

The build logs and artifact metadata establish these fingerprints, not an independent reproduction. The build passed protocol package tests, typed IBC metadata validation and governance codec round-trip, eight node installer tests, and offline four-gentx module validation. The separate [fresh Yoke regression](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/runs/48457334461) passed. The initial protobuf packaging error was corrected before this build. No live chain was started. Actual governance execution against two connected chains, transfer/return, supply conservation under execution, InitChain and independent operator consensus remain unverified.

See [IBC asset registration](ibc-asset-registration.md) and [founding validator onboarding](founding-validator-package.md). The genesis collection target remains December 16. Preserve existing prepared identities and arrange a verified binary transition before using them with this candidate. Do not use this candidate as final release without the agreed acceptance and approval.
