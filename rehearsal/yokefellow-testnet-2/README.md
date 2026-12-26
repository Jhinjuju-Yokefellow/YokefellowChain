# Yokefellow Testnet-2 — Final Genesis (December 28 rehearsal)

**Status:** Final genesis approved for installation. **Startup is not authorized by publication.**

- Chain ID: `yokefellow-testnet-2`
- EVM chain ID: `9653002`
- Genesis time: **2026-12-28 15:00 UTC (10:00 AM EST)**
- Validator set: 17 independent supported operators and one company validator (18 total)
- Binary: [v1.0.0-testnet.rc.3](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/releases/tag/v1.0.0-testnet.rc.3) (unchanged)
- `evmd` SHA-256: `5be95e41101ea9afba729f6d10fdf776a56aabecd7a5ce278f1f2d415c7fa4ad`

## Download and verify

- [Final genesis operator package](Yokefellow-Testnet2-Final-Genesis-Dec28.zip) — includes genesis, per-operator proposed peer settings, verification evidence, funding plan and installation instructions.
- [Standalone final genesis](genesis.json)
- [SHA256SUMS](SHA256SUMS)
- [Network metadata](network.json)

Final `genesis.json` SHA-256:

```
59704af44b8d33eb2ae6aeddde91282dc4ea78cc8f8e2be0ceb8ea5e507764fd
```

ZIP SHA-256:

```
8d6c466e6489c9c7c1e5df12792ab37e964036e07f459ea66bbac982c346feeb
```

Verify the archive and/or standalone genesis against the published SHA-256 values. After extracting the operator archive, run `sha256sum -c SHA256SUMS` in the extracted directory. Independently check the RC.3 executable digest before installation.

## Operator readiness

1. Keep the validator stopped; preserve your existing testnet consensus and node keys, signing state, prepared node home and port slot. Install the final genesis following the archive README and the existing RC.3 installation instructions. No new gentx is required.
2. Review your proposed peer settings in `peers/<registered-operator-id>.txt` within the archive. The names use lowercase registered operator IDs. These are submitted endpoint candidates, **not confirmed reachable peers**. Known outbound-only/placeholder endpoints and your own node ID are excluded. Coordinate reviewed allowlists or sentry connections; do not expose raw RPC. Confirm at least two usable persistent peers for outbound-only validators.
3. Confirm your moniker, final genesis digest, RC.3 verification, networking mode and readiness in the founding validator coordination channel. Report any endpoint or connectivity issue.
4. Wait for explicit startup authorization. The initial validator set has 18 equal-power validators; consensus requires more than two thirds of voting power (at least 13 of 18), with all 18 expected to participate.

All 18 direct transaction signatures were cryptographically verified. The exact final genesis passed RC.3 validation and isolated InitChain, and the initialized CometBFT state contained the 18 expected keys with 750,000 voting power each. Actual rehearsal peer reachability and live consensus are not yet verified.

Testnet only. No change to the RC.3 executable; no mainnet startup or admission decision. The existing unsigned template has not been replaced.
