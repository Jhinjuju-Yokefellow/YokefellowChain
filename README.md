# YokefellowChain

Yokefellow is an independent EVM-compatible Layer 1 built with Cosmos SDK, Cosmos EVM and CometBFT. YES (Yokefellow Empowerment System) is the native asset for fees, staking and application economies.

## Network status — January 1, 2027

| Network | Cosmos chain ID | EVM chain ID | Status |
| --- | --- | --- | --- |
| Testnet-2 | `yokefellow-testnet-2` | `9653002` | Live since December 28, 2026; operator and integration testing |
| Mainnet | `yokefellow-1` | `9653` | Pre-genesis; January 5, 2027 is the provisional launch target |

Testnet-2 uses test YES (TYES), for testing only; it is not mainnet YES. Its initial genesis included 18 validators; this is a historical genesis count, not a live validator count. Mainnet launch remains subject to the final agreed roster, approved binary and genesis, executed agreements, independent readiness and explicit go/no-go. Never reuse live consensus keys or signing state across networks.

## Join or operate Testnet-2

- [Testnet-2 final genesis package](rehearsal/yokefellow-testnet-2/README.md): original December 28 genesis distribution, downloads and verification instructions. Its pre-start status and original peer list are a historical release record, not current network status or fresh startup instructions.
- [Original Testnet-2 binary release (v1.0.0-testnet.rc.3)](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/releases/tag/v1.0.0-testnet.rc.3): the binary at genesis. Confirm the currently approved binary and any required upgrade/replay sequence through operator coordination before installing.
- [Validator applications and coordination](https://yokefellow.io/validators): contact the team for current peer configuration, test-token funding and registration or delegation instructions.
- [Linux node operations](deploy/node/README.md): general installer, networking, systemd, monitoring, upgrades and recovery. Its mainnet and historical devnet examples must not be used verbatim for Testnet-2. Use the approved Testnet-2 release, exact genesis, network-specific home/service/port configuration and reviewed persistent peers.

Final Testnet-2 genesis SHA-256:
```
59704af44b8d33eb2ae6aeddde91282dc4ea78cc8f8e2be0ceb8ea5e507764fd
```

Original Testnet-2 RC.3 `evmd` SHA-256:
```
5be95e41101ea9afba729f6d10fdf776a56aabecd7a5ce278f1f2d415c7fa4ad
```

New operators should verify the official artifacts, establish approved peers, synchronize and independently verify chain identity before registering a validator with a funded testnet staking wallet. For an existing node, preserve its keys, latest signing state, home and configuration; do not repeat genesis enrollment or reinstall merely to update documentation. Keep consensus and operator wallet keys separate and private. Coordinate maintenance, upgrades and any signer recovery before stopping a voting validator; safe participation depends on voting power and the applicable network maintenance rules.

## Explorers and infrastructure contributions

Independent read-only explorers, uptime monitoring, operator guides and other infrastructure contributions are welcome. Contact the team through the [validator coordination channel](https://discord.gg/ykr5cbcfej) to agree on access and scope.

Keep raw validator RPC, admin interfaces and metrics private. Explorers should use specifically approved, restricted query endpoints or protected transport from designated infrastructure; do not expose unrestricted RPC or run a public explorer on a consensus signer. Request supported CometBFT, Cosmos REST or EVM read methods as needed. Use rate limits, TLS and reviewed access controls. See [explorer and production operations](deploy/explorer/README.md) for general design guidance, not a current endpoint list.

## Mainnet preparation

The current planning target is up to 19 independently operated founding validators plus one company validator, with a 750,000 YES initial bond target per founding validator. The final approved roster, funding specification and signed operator agreements govern; this is not a confirmed final genesis allocation. Founding and post-genesis admission are separate from Testnet-2 participation.

**Documentation transition:** The following legacy mainnet documents on this branch describe earlier December candidates (including the former 11-operator program, 1,000,000 YES bond target and December 16 collection date). They are retained for technical and historical reference, not as current enrollment terms or authorization to act:

- [Founding validator independence program](docs/founding-independence-program.md)
- [Founding validator onboarding package](docs/founding-validator-package.md)
- [Founding validator brief](docs/founding-validators.md)
- [Mainnet release and genesis](docs/mainnet-release.md)

Use the current signed terms and release instructions supplied by the coordinator; do not submit gentxs against stale templates or start mainnet from the Testnet-2 artifacts.

## Repository map

| Component | Location |
| --- | --- |
| Chain application and native modules | `chain/source/evmd/` |
| Testnet-2 final genesis release record | [rehearsal/yokefellow-testnet-2](rehearsal/yokefellow-testnet-2/) |
| Mainnet identity and input schema | `chain/mainnet/` |
| Build and genesis tooling | `scripts/bootstrap-upstream.sh`, `scripts/mainnet_prepare.py`, `scripts/mainnet_genesis.py` |
| Linux deployment | `deploy/node/` |
| Explorer reference implementation | `deploy/explorer/` |
| Platform contract runtime and Network API | [YokefellowNetwork](https://github.com/Jhinjuju-Yokefellow/YokefellowNetwork) |
| Development and historical reference | [docs/history.md](docs/history.md) |

The application is built from an exact upstream revision with versioned overlays, not a separate homemade consensus protocol. Development simulation research is not active consensus. The default source branch is not itself a live-network release manifest. See the [public release checklist](docs/public-release-checklist.md) and [security policy](SECURITY.md). The pinned upstream license and attribution are preserved in [LICENSE](LICENSE) and [NOTICE](NOTICE).

## License

The chain source and tooling in this repository, including original Yokefellow contributions, are intended for distribution under the Apache License 2.0 (see [LICENSE](LICENSE)). Retain applicable upstream notices; third-party dependencies remain under their respective licenses. This applies to the chain repository only and does not grant rights to the separately maintained platform, website, applications or Yokefellow trademarks. Public source availability is not an authorization to start the permanent network.
