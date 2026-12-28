# Testnet-2 combined maintenance and USDC settlement upgrade

**Testnet only. Do not use on mainnet.** This release is the direct upgrade from the existing RC.3 binary, not from either standalone maintenance or settlement upgrade. Do not switch before the approved on-chain plan reaches its height.

- Chain: `yokefellow-testnet-2`
- EVM chain ID: `9653002`
- Genesis SHA-256: `59704af44b8d33eb2ae6aeddde91282dc4ea78cc8f8e2be0ceb8ea5e507764fd`
- Plan: `yokefellow-testnet-maintenance-settlement-v1`
- Existing RC.3 SHA-256: `5be95e41101ea9afba729f6d10fdf776a56aabecd7a5ce278f1f2d415c7fa4ad`
- Combined executable SHA-256: `4b8a6ec63051e7ef58c938c580ce3402da202efdedb4c35359d2821097607581`
- Reviewed operator evidence: [round trip](../rehearsal/ibc/testnet2-live-settlement-evidence-2026-12-28.json), SHA-256 `45faed76db4525fb5dbefb10f0082e079f26f2cd5b66f37486add086c7279d85`

## Verification boundary

The exact archived executable was built at commit `2daa3acfa6ab80995c7d7dd2fd29ca1213b68eab`; the original [build and 14-validator process rehearsal](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/runs/52386514863/job/162040006377) passed its source isolation, native tests, build, archive and process steps, including maintenance safety, recovery and safe registration deferral. Its final standalone IBC fixture failed due to test harness setup. That fixture was corrected without modifying release source. The separate [positive registration gate](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/runs/52391840104/job/162058104335) passed with real two-chain IBC proofs on a disposable synthetic genesis (not the founding genesis); the actual public genesis was separately verified in the process rehearsal. The fixture validates the exact local channel, source chain, voucher and native ERC20 registration without creating monetary supply. No rebuild is used for publication.

The operator-reported live path on Testnet-2 has 500000 voucher atoms, representing 0.5 test USDC, after a successful inbound/return round trip. Live registration at the upgrade height remains to be confirmed. The combined handler safely defers registration if the required route/evidence is invalid; marketplace deployment must wait for actual registration. No mainnet USDC configuration is changed.

## Operator sequence

1. Download the release archive and SHA256SUMS from the release page. Verify the archive (`sha256sum -c SHA256SUMS`), extract it to a separate directory, and verify the executable against the hash above. Do not run it against the live validator home yet.
2. Verify the chain ID, original genesis hash, current binary hash, synchronization, and the approved plan name/height using the chain's RPC or CLI. Vote on the replacement proposal only after reviewing its scope, exact hash, height and live-evidence digest. A release alone does not schedule the upgrade.
3. Remain on RC.3 until the chain reaches the approved upgrade marker. Never reset genesis, validator keys, consensus signing state, or chain data. Do not start two copies of the same validator.
4. At the exact approved marker, use your existing reviewed node supervisor's upgrade procedure (or the equivalent coordinated binary replacement procedure for your service) with the exact name, height, executable path, and SHA-256 above. The Yokefellow supervisor intentionally requires the service to be stopped and the on-disk marker to match before approving a binary switch.
5. Confirm the service is active, blocks resume, synchronization catches up, the expected plan has applied, the maintenance policy is activated, and the exact test USDC native ERC20 pair is registered. If registration is deferred, report the event/reason; do not substitute a different token or create a marketplace before registration is verified.

The maintenance exit must be approved on chain before the operator stops signing; its 13-validator floor and voting-power safety checks are enforced in the upgraded protocol. An unexpected unreported outage is not automatically exempt from slashing.
