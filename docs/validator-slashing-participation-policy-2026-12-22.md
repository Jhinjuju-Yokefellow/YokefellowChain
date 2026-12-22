# Validator performance and slashing launch policy — 2026-12-22

## Rehearsal and intended mainnet genesis

Both genesis templates must use:

- `signed_blocks_window`: 10000
- `min_signed_per_window`: 0.50
- `slash_fraction_downtime`: 0.0001 (0.01%)
- `slash_fraction_double_sign`: 0.05 (5%)

Keep the existing 600-second downtime jail duration and other reviewed parameters. This is a configuration-only change; the published testnet RC.3 binary SHA-256 remains `5be95e41101ea9afba729f6d10fdf776a56aabecd7a5ce278f1f2d415c7fa4ad`. Do not rotate or resubmit a compatible never-started testnet signing identity solely because of these configuration changes. An updated genesis template produces a new fingerprint and must be distributed through the authenticated coordinator process before gentx submission. If any prior gentx evidence is fingerprint-bound, require a revised acknowledgment or resubmission only for that evidence after reviewing compatibility, not an identity resubmission. No chain start is authorized by these changes.

Local regression tests passed. Both archived mainnet and rehearsal RC.3 executables accepted fresh isolated genesis with the four updated values through their native `genesis validate-genesis` command. Full five-validator unsigned template assembly was exercised on both profiles; the policy changed only the reviewed slashing fields. This is offline validation, not approval of a final populated genesis or an independent network test.

## Mainnet release acceptance: extended participation

Separate eligibility for **program-owned** delegation from protocol slashing. Target >=99% over 30 days; warning below 98%; confirmed notice below 95% over a complete rolling 30-day observation period. Fresh seven-day cure begins on verified receipt of notice and requires >=99% signing. Failed cure, or a distinct breach below 95% in a complete subsequent 30-day observation period after successful cure, requires authorized recovery of all remaining program-owned stake using existing reward settlement, standard unbonding and actual matured principal credit to the originating reserve. Do not count the same historical misses twice. No new slashing, no personal debt, no confiscation of operator-owned or public stake, no automatic top-up.

Implementation must be verified before mainnet activation; existing abandonment/tombstone rules remain independent. The current RC.3 code does not perform this extended performance withdrawal. Preserve the existing typed governance/treasury pool authorization boundary, verified receipt (not a notice digest alone), consent, generation and anti-replay constraints. Use authenticated finalized consensus evidence; count actual expected signing opportunities, not assumed seconds per block. A chain halt does not create missed votes; missing evidence must fail closed. Count time jailed while otherwise eligible as nonparticipation, not ordinary loss of active-set rank. Specify the exact bounded deterministic accumulator/window semantics, epoch reset after successful cure, ambiguity resolution for jailed vs rank-excluded operators, and test against synthetic and independent evidence before enabling recovery. The notice and withdrawal must be operationally and contractually linked to the accepted agreement and launch record. Do not implement or publish an irreversible recovery command without regression tests for rounding, chain stalls, replay, false positives, partial windows, distinct breaches, post-exit settlement, both funding pools, and protection of independent stake.

## Release/distribution

The December 28, 2026, 15:00 UTC rehearsal remains a coordinated hold pending approved full signed genesis and operator go/no-go. Distribute the official unsigned genesis template/funding plan and exact SHA-256 via the existing private coordinator channels. Distribute final assembled genesis only after all approved gentx and binary checks, independently verify its fingerprint on each node, and wait for explicit start authorization. The contractual electronic signing work is separate from testnet public identity confirmation and native gentx signing. No private signing keys should ever be requested or exchanged.
