# Yokefellow mainnet v1.0.0-rc.3

**Offline-verified release candidate for independent rehearsal only. Do not start permanent mainnet.**

- Linux amd64; Cosmos chain ID `yokefellow-1`; EVM chain ID `9653`; native YES, denomination `yoke` (18 decimals).
- Validator Independence Program: authorized treasury and separately funded governance admission, operator consent, voluntary buyout/exit, final reward settlement, objective inactivity/notice/recovery, slash-adjusted revolving reserve reconciliation, and protocol-owned stake excluded from native governance votes and quorum.
- Native YES transaction fee allocation: 60% validators/delegators, 20% network infrastructure reserve, 20% treasury; separately, 5% of scheduled annual issuance funds validator rewards and the platform service fee is 2%. Native infrastructure award payments require scoped authorization and sufficient actual collected fees.
- Eight founding-set configurations, offline keeper and signed transaction regressions, build and installer tests passed via [verification run 49672449314](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/runs/49672449314) at source `b0b0bd0dd8c8169520a1b1a7fd9d83a8d83e7e92`.
- Release archive reuses the exact verified binary; see manifest for binary source and packaging commit. Package includes installer, genesis-input example, genesis assembler and dependency, verification utility, license and technical guides. It includes no final genesis, operator credentials, signed agreements or private commercial drafts.

## Get started

Download `yokefellow-mainnet-rc3-linux-amd64.tar.gz` and `SHA256SUMS` from the [RC3 pre-release](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/releases/tag/v1.0.0-rc.3). Obtain authenticated checksums independently from the coordinator, then run from the directory containing both files:

```bash
sha256sum -c SHA256SUMS
tar -xzf yokefellow-mainnet-rc3-linux-amd64.tar.gz
cd yokefellow-mainnet-rc3-linux-amd64
sha256sum -c SHA256SUMS
./evmd version --long
python3 scripts/mainnet_genesis.py --help
python3 deploy/node/node.py --help
```

Use [founding operator onboarding](founding-validator-package.md), [node operations](../deploy/node/README.md), and the [independent rehearsal guide](validator-independence-rehearsal.md). Proposed rehearsal December 27–28, 2026 and genesis January 5, 2027 remain tentative. Do not generate permanent identities in a disposable rehearsal environment. Independent live consensus, actual final genesis and binary acceptance, operator agreements, security review and coordinated explicit launch authorization remain outstanding.
