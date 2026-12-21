# YokefellowChain

Yokefellow is an independent EVM-compatible Layer 1 built with Cosmos SDK, Cosmos EVM and CometBFT. YES (Yokefellow Empowerment System) is the native asset for fees, staking and application economies. Mainnet is in preparation, not launched.

## Start here
- [Founding validator independence program](docs/founding-independence-program.md): up to nineteen treasury-supported operators, proposed 50/50 buyout, verification and staged genesis safety gates.
- [RC3 pre-release](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/releases/tag/v1.0.0-rc.3): Linux amd64, verified binary and technical documentation for isolated rehearsal; [verification](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/runs/49672449314).
- [Explorer and production operations](deploy/explorer/README.md): read-only explorer, monitoring and infrastructure preparation.
- [Founding validator onboarding package](docs/founding-validator-package.md): proposed terms, operator enrollment, offline gentx instructions, and tentative rehearsal and launch coordination.
- [Founding validator brief](docs/founding-validators.md): network purpose, specifications, incentives, expectations and enrollment.
- [Mainnet release and genesis](docs/mainnet-release.md): source, builds, candidate status, genesis assembly and launch sequence.
- [Linux node operations](deploy/node/README.md): installer, sentries, RPC, upgrades, monitoring and recovery.
- [Protocol source](chain/source/evmd/): native issuance, rewards, supply accounting, exchange and randomness.
- [Development and historical reference](docs/history.md): research, devnet procedures and prior documentation; not mainnet instructions.

## Repository map

| Component | Location |
| --- | --- |
| Chain application and native modules | `chain/source/evmd/` |
| Mainnet identity and input schema | `chain/mainnet/` |
| Build and genesis tooling | `scripts/bootstrap-upstream.sh`, `scripts/mainnet_prepare.py`, `scripts/mainnet_genesis.py` |
| Linux deployment | `deploy/node/` |
| Platform contract runtime and Network API | [YokefellowNetwork](https://github.com/Jhinjuju-Yokefellow/YokefellowNetwork) |
| Website | [Yokefellow1](https://github.com/Jhinjuju-Yokefellow/Yokefellow1) |

The application is built from an exact upstream revision with versioned overlays, not a separate homemade consensus protocol. Development simulation research is not active consensus. See [release status](docs/mainnet-release.md) before installing or signing anything. This repository is public; the permanent network is still in pre-genesis preparation. See the [public release checklist](docs/public-release-checklist.md) and [security policy](SECURITY.md). The pinned upstream license and attribution are preserved in [LICENSE](LICENSE) and [NOTICE](NOTICE).

## License

The chain source and tooling in this repository, including original Yokefellow contributions, are intended for distribution under the Apache License 2.0 (see [LICENSE](LICENSE)). Retain applicable upstream notices; third-party dependencies remain under their respective licenses. This applies to the chain repository only and does not grant rights to the separately maintained platform, website, applications or Yokefellow trademarks. Public source availability is not an authorization to start the permanent network.
