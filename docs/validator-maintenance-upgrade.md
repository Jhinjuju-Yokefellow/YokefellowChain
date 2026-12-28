# Validator maintenance and outage recovery — proposed native upgrade

**Status: RC.3 baseline gate passed; native testnet onboarding and maintenance handler drafts under review; native build, multi-node upgrade and activation not yet complete.**

Baseline result: [run 52333692670](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/runs/52333692670) at source `b6f58661afcdc606f674f4574615906d0608707c`. The verified RC.3 and separately rebuilt executable differed byte-for-byte, but had matching native dependency lists, 18 initialized validators with 13,500,000 total voting power, identical InitChain response and validator-set digests, and identical response/app-state digests across four committed offline blocks, including one missed signature. Native regression checks passed in the originating build. This establishes equivalence within the tested fixture, not byte reproduction or a comprehensive proof of all behavior.

Working upgrade-name proposal: `yokefellow-validator-maintenance-v1`.

## Scope and release boundaries

The approved December 28 Testnet-2 rehearsal stays on the exact RC.3 artifact
(`v1.0.0-testnet.rc.3`, source commit
`5cad034480f06bc609cf887730688eb9f5219b8d`, executable SHA-256
`5be95e41101ea9afba729f6d10fdf776a56aabecd7a5ce278f1f2d415c7fa4ad`).
The approved genesis SHA-256 is
`59704af44b8d33eb2ae6aeddde91282dc4ea78cc8f8e2be0ceb8ea5e507764fd`.
Do not rebuild, replace, start, reset, modify or re-sign that genesis for this
work. The release line is `work/publish-testnet-rc3`, which descends from the
exact RC.3 source and includes the reviewed slashing configuration policy.
The default `main` branch diverges from that source line; do not build an
upgrade from its older application overlay. PR #3 is the separate mainnet
participation/recovery workstream. Coordinate with it; do not merge it by
accident or turn a voluntary outage into automatic withdrawal of program funds.

Before changing native code, reproduce the exact release-line build in a clean,
isolated pinned upstream worktree with its actual CI overlay and independently
compare its native functionality to the verified artifact, especially founding
InitChain funding, independence, keeper integrations, and existing upgrades.
The repository's retrieved application overlay and source-copy list need to be
reconciled with the archived RC.3 artifact (which demonstrably initializes the
full bonded founding set): do not assume the visible overlay alone implements
all of the artifact's behavior. Record source commit, dependency lock, build
recipe, overlay list, expected behaviors and verified artifact provenance.
If reproducibility or functional parity cannot be established, stop before
proposing any upgrade. No release workflow is triggered by this reference draft.

## Operator-facing intent

- **Enter maintenance / report outage.** An authenticated validator operator
  submits a native transaction from their operator wallet through any healthy
  authorized RPC, not their consensus key or a privileged administrator. They
  can do this when a host is unreachable. No error details, private endpoint,
  secret, credential or infrastructure access is required on-chain.
- The operator gets an explicit pending confirmation, effective removal height,
  and eventual `maintenance` status. Do not advise stopping the signer until
  the actual consensus set excludes it when planned maintenance is possible.
  A transaction that has not finalized is not protection; if consensus is halted,
  an outage cannot be registered until the chain can finalize transactions again.
- **Resume validation.** After the node is synced and safe to sign, the operator
  submits a recovery transaction. The chain checks ownership, staking eligibility,
  minimum self-delegation, jail/tombstone and evidence constraints, and returns
  the validator to ordinary stake-ranked eligibility. At validator capacity the
  status may be eligible/standby instead of active; it does not guarantee a slot.
  No new queue or preferential reservation is assumed in v1.
- No ongoing protocol validation rewards after actual removal from consensus;
  preserve already-earned rewards, stake ownership, shares, pending unbondings,
  withdrawal rights and original funding reserves. Handle delayed last-commit
  reward distribution according to the actual signed height, not UI timing.
- A finalized accepted request precedes any new protected downtime assessment;
  no previously applied slash, jail, tombstone, evidence, or penalty is reversed.
  Double-signing remains slashable, including historical evidence while paused.
  No separate fiat liability, new token mint, automatic stake return or automatic
  recovery of program-owned delegation is introduced by maintenance.
- Reported outages count as missed opportunities under the separate 30-day
  participation standard while otherwise eligible. Chain stalls generate no
  synthetic missed votes. Ordinary exclusion by stake rank is not inactivity.

## Proposed consensus state and authorization

The Testnet-2 draft preserves the existing audited-design native authorization pattern: a single SDK-signed one-atomic-yoke self-transfer with the versioned memo `yokefellow:maintenance:v1:report:GENERATION` or `yokefellow:maintenance:v1:resume:GENERATION`, plus a committed read-only status API. Typed SDK messages remain a later interface refinement. The sender is derived from the native message and SDK ante authorization; the memo cannot name a different operator. Do not treat these draft commands as live or release-authorized. Signer must be derived by the
SDK from the canonical operator account, matching the validator operator address;
no service key can act as that operator. Define an outage generation, committed
request height/time, removal-effective height, resume request and effective
re-admission height, and a small enumerated reason (planned/emergency, optional).
Reject invalid, ambiguous, duplicate, stale-generation, cross-operator, ordinary
jailed, tombstoned, insufficient-self-bond and replayed requests. Test direct SDK
transactions, authz/MsgExec nesting, EVM staking-precompile entrypoints and every
other path that could bypass authoritative eligibility checks. A transparent
transaction receipt is not a substitute for committed membership observation.

Suggested lifecycle, derived from authoritative consensus-set changes:

`ACTIVE -> REMOVAL_PENDING -> MAINTENANCE -> RECOVERY_PENDING -> ACTIVE`

A recovery candidate that does not rank into the active set becomes
`ELIGIBLE_STANDBY` (not a forced active position). Fault jail and tombstone are
orthogonal and take precedence; reporting or resuming must never clear them.
Mempool acceptance and a user's button click are not lifecycle transitions.

### Native integration and the hard part

RC.3 uses the Cosmos SDK staking/slashing/distribution/evidence keepers in
`chain/source/evmd/app.go`, with distribution before slashing in BeginBlock,
staking set updates in EndBlock, and `chain/source/evmd/upgrades.go` for named
upgrade handlers. Existing independence/settlement code uses jail/bonded status
for decisions; a maintenance status must not accidentally signal abandonment,
confiscation, or ordinary fault cure. Check `founding_settlement.go`,
`independence.go`, `independence_query.go`, `export.go`, codec registration, and
all actual build overlay entrypoints.

Pinned SDK v0.54.3 behavior reviewed in `x/slashing/keeper/infractions.go`,
`hooks.go`, `unjail.go`, and `x/staking/keeper/val_state_change.go`: signature
processing skips jailed validators, downtime jail clears ring counters, and the
bonded hook resets the signing start height. The normal unjail message enforces
self-bond, jail timer and tombstone, not a custom maintenance generation.
**Therefore simply exposing a jail/unjail button is not an acceptable design.**
Prefer an explicit maintenance eligibility predicate and a narrowly scoped
native downtime transition guard, distinct from fault jail. Determine the
appropriate upstream overlay/keeper injection or small reviewed SDK patch at
the pinned dependency before implementation; do not rely on ante-only checks,
RPC flags, custom precompile bypasses or UI enforcement.

- Specify the exact committed-block order. If BeginBlock has already applied a
  downtime or other fault penalty at H, a report at H cannot undo it. For an
  accepted report at H, only subsequent downtime assessments during the bounded
  removal transition may be protected; the actual historical vote records remain
  unchanged. Demonstrate handling of prior-height commits processed after H,
  delayed validator-set updates and recovery activation with keeper-level tests.
  Never turn a rejected or merely broadcast report into protection. The exact
  transition boundary must be proven against the pinned CometBFT version.
- Preserve the native slashing ring/counter, signing history, start/grace-window
  eligibility and fault eligibility across voluntary transitions; no repeated
  maintenance/rebond reset or new 10,000-block grace period. It may be necessary
  to maintain a versioned effective-obligation cursor, rather than reusing wall
  height to approximate missed obligations. Actual downtime sanctions and ordinary
  jail behavior remain unchanged for validators outside accepted maintenance.
- Native evidence retains full historical stake/consensus-key mappings and
  slashing authority even if a validator is removed. Do not filter evidence or
  synthesize signed votes for an inactive validator. A fault-based jail or
  tombstone received during maintenance overrides recovery.
- Capture immutable prior-commit facts and deterministic counterfactual rank
  eligibility for paused validators before exclusion. Feed PR #3's separate
  participation semantics each actual finalized eligible opportunity as missed;
  record ambiguous rank, faults, or missing/untrusted evidence as blocked review,
  not fabricated observations. Do not count an absent validator twice, and never
  count downtime during chain-wide halts. The 30-day program rules, formal notice
  and seven-day cure are separate from this upgrade's downtime protection.

### Network safety — proposed acceptance gate

Do not permit unlimited simultaneous voluntary exits. At the current equal-power
18-member rehearsal set, 13 signers are required for strict >2/3 consensus;
future power is stake-weighted, not a fixed node count. At acceptance use the
actual current consensus powers and authenticated recent finalized commit signed
power, reserve each accepted removal in deterministic transaction order, and
check that the remaining committed signers still represent strictly >2/3 of
**the relevant transition signing set**. Do not credit a new or returning signer
until its active-set membership and vote are observed. An already absent operator
need not reduce observed signing power, but must pass all other eligibility gates.
Evaluate count and power floors/caps against deterministic projected membership,
not off-chain heartbeats. Include constraints against repeated sequential exits
shrinking the set into an unsafe concentration. The owner approved a minimum of **13 active validators for Testnet-2** on
December 28, 2026, in addition to the stake-weighted transition gate. At the
initial 18-member set, no more than five accepted voluntary removals may be
projected simultaneously; after effective removals the same count floor applies.
This is a Testnet-2 acceptance policy, not an active native rule or a mainnet
parameter. Pending or unobserved entrants do not count toward satisfying the
floor. Additional cumulative paused-power constraints, observation freshness,
minimum pause/resume interval and anti-abuse limits still require review and
adversarial multi-node tests.
If capacity or safety gate rejects a report, say so clearly; never falsely promise
protection. A halted chain cannot accept requests. No policy can guarantee liveness
if arbitrary additional operators fail after their latest observed vote.

### Pinned SDK integration candidate (review before native implementation)

Source inspection of SDK v0.54.3 confirms that the application can wrap the
existing staking and slashing AppModules, rather than fork the SDK dependency
or overload fault jailing. This is the implemented draft path, pending compilation and native/multi-node verification:

- Preserve the staking module's services, genesis, migrations and normal
  EndBlock logic. Place the maintenance exclusion and final safety recheck
  immediately **inside a wrapper of staking AppModule.EndBlock**, after all
  transactions and the preceding governance EndBlock, before
  `ApplyAndReturnValidatorSetUpdates`. Remove paused validators from the power
  index at this authority boundary, including any index entries recreated by
  stake changes or precompile calls. Re-add on recovery only if ordinary
  staking and fault eligibility still hold. Verify no other post-genesis
  consensus-set update path bypasses this boundary.
- A report transaction queues a request in transaction order; its message
  response cannot promise protection by itself. Re-evaluate all reserved
  requests at the authoritative staking boundary using the latest actual
  previous-commit votes, already-scheduled transition sets and post-transaction
  projected ranks and powers. Publish an explicit accepted or rejected
  end-block event and persisted result. If the final gate rejects a request,
  leave the validator eligible and leave its slashing state untouched. The
  reference `transition_snapshots_safe` caps observed signed-power credit at
  the lesser of the observed and projected weight and checks every transition
  denominator and the 13 observed-member floor; it rejects missing snapshots.
  An entrant that has never appeared in the finalized commit cannot count
  toward the floor or signed power. This is deliberately conservative.
- Wrap the existing slashing AppModule.BeginBlock using the original vote
  observations, passing a filtered SDK context only to the native downtime
  handler for explicitly protected transitional obligations. Do not alter the
  votes seen by distribution, evidence, staking, or participation accounting.
  Keep a bounded record of the actual transitional vote facts; distinguish
  skipped protected obligations from signed credit. An unresolved expiry
  fails closed. Confirm the exact transition timing against CometBFT.
- Wrap the native slashing staking hook for maintenance-related re-bond
  only. Preserve the pre-report signing bitmap, index offset and missed count;
  preserve remaining effective signing-window grace rather than resetting it
  to a full window or letting it elapse while inactive. Native fault jail
  and tombstone always override the recovery path. The standard slashing
  BeginBlock and staking hooks apply unchanged outside approved maintenance.

The snapshot-gate reference tests deliberately include a same-block stake
change after a report, newly scheduled but not yet witnessed entrants, a
power increase unsupported by a finalized vote, missing snapshot evidence,
and five safe equal-power exits. Actual SDK integration, message signing,
reward effects and CometBFT timing still require native tests.

## Testnet-2 rolling admission rehearsal — owner-approved scope

On December 28, 2026, the owner explicitly directed that new Testnet-2 operators
complete the same verified onboarding as founding rehearsal operators, without
a minimum time in service or signing percentage qualification for receiving
testnet program support. RC.3's native `validQualification` currently requires a
recent 30-day testnet service record and 95% eligible signatures for both
attestation and admission, and its testnet overlay changes the chain identity,
not that threshold. This blocks end-to-end rolling admission within the current
rehearsal. It must not be worked around by fabricating testnet history.

The upgrade should enable an explicit, **Testnet-2-only** onboarding approval
route, gated on the named upgrade having committed successfully. The operator
still completes the same reviewed identity, wallet/consensus-key ownership,
network and peer setup, binary/genesis verification, and agreement process as
the initial rehearsal cohort, synchronizes, registers a standard validator with
the required minimum self-bond, and signs the existing generation-bound funding
consent. An authorized reviewer then records the completed onboarding, linked to
that specific consent; the approved treasury/governance funding path can admit
the validator without a timed service record. Record the approval distinctly
from production qualification evidence; no synthetic signing statistics or
misrepresentation of service. The draft implements a treasury-signed `onboard:ID:DIGEST` attestation under
the existing authenticated `yokefellow:independence:v1:` self-transfer protocol,
bound to a nonzero review digest and specific live consent. The marker remains
unset until the full named maintenance upgrade activates it. This is a native
implementation draft, not a released command or a new operator waiting period. Operator consent, amount recalculation, fund custody,
reserve cap, replay protection, expiry, fault eligibility, approval authority and
ordinary staking rank rules remain unchanged. No automatic grant merely because
someone applied. Do not publish private identity or onboarding evidence.

Apply the testnet exception at both qualification recording and actual admission
(including governance admission); no implicit global weakening. The default on
the old state and every non-Testnet-2 chain remains the original 30-day/95%
qualification rule. Do not modify the permanent chain policy or treat testnet
onboarding approval as mainnet eligibility evidence. Mainnet founding roster and
genesis remain a separate explicit approval.

Acceptance: before activation the old rules remain; after activation Testnet-2
admits a newly onboarded, registered operator with valid consent and reserve
funding, without elapsed-time or signing-percentage qualification; rejection
continues for unreviewed, mismatched, stale, unfunded, replayed and faulted
requests. The same application on mainnet must reject a testnet onboarding
approval as a substitute for actual qualification. Preserve total supply and
protocol module custody. Demonstrate successful reward settlement and voluntary
maintenance after real admission on disposable test infrastructure.

## UI and CLI workstream

After the native message/query API is stable, implement in the validator workspace
of the Yokefellow website; no fake toggle, privileged API or local-only bypass.
Show current validator role, chain ID, maintenance state, latest finalized report,
actual effective removal/recovery heights, independent participation status, and
clear rejected/pending/confirmed errors. Wallet-sign the native transaction with
explicit chain ID, operation and fee and wait for finalized success. For emergency
access, publish equivalent native CLI operations and a read-only query; do not
require the validator server itself or ask for keys to be uploaded. Suspend the
"maintenance active" success message until confirmed membership exclusion, while
showing pending protection semantics accurately. Confirm readiness/signer safety
before requesting recovery; never start a duplicate consensus signer. At capacity
show standby and actual membership, not false recovery success.

## Upgrade and development acceptance

1. Establish RC.3 baseline source/build parity and regression tests; compare
   economic, staking, slashing, authority and export/import behavior to the known
   artifact in a disposable fixture. Keep rehearsal keys/state untouched.
2. Implement keeper, versioned store state, SDK messages/query, migration and
   activation flag with default inactive on existing state; use context-derived
   deterministic data. Register the named handler in `upgrades.go`; if adding a
   store use the exact named store loader and migrations. Validate idempotent
   once-only activation, exports/imports/snapshot restore and old-state defaults.
3. Test signed entry/resume authorization, fees, atomic failed transactions,
   unprocessed prior commit, precise effective heights, staggered transition,
   already applied downtime slash, double-sign evidence during pause/recovery,
   preservation of counters/grace/penalty clocks, attempted unjail bypass, rank
   exclusion, capacity, time stalls, actual rewards and stake/share conservation,
   30-day independent accounting and bounded state. Test against approved params
   in real SDK/CometBFT fixtures. The Python tests in this branch are **only an
   acceptance reference** for selected policy boundaries; they do not simulate SDK
   membership, authenticate consensus, or implement a native upgrade. The
   illustrative two-height guard is a fixture only, not a selected protocol
   parameter; native expiry and pending-reservation reconciliation require proof.
4. Run a multi-validator disposable-chain upgrade from the reproduced baseline:
   verify pre/post app/block hashes across nodes, unchanged existing ledger and
   original genesis, >2/3 voting power through planned outages, emergency outage
   via a separate RPC, rejection of simultaneous unsafe exits, recovery with
   no real downtime slash and correct new reward accounting. Test node restart,
   unsafe upgrade failure and preservation of signing state. No need to run a
   separate public testnet or change the December 28 rehearsal.
5. Once the actual rehearsal is healthy and all upgrade tests pass, distribute a
   new testnet build with verified executable SHA-256 and source provenance; no
   binary checksum is promised in this draft. Choose upgrade height only from
   actual block pace, on-chain governance status, required voting period and
   operator readiness. Use the existing governance-controlled `x/upgrade`
   procedure in `docs/chain-upgrades.md`; never overwrite the current executable
   early, force heights, rewrite genesis, reset signer state or bypass governance.
   Rehearsal activation and a later mainnet release require distinct approval.

Run the standalone acceptance reference from repository root:

```bash
python3 -m unittest discover -s scripts/maintenance_reference -v
```

The first native candidate compiles only after the successful baseline workflow. No release job is attached. Its keeper test uses the checksummed public 18-validator genesis in a discarded cache with synthetic votes, not live keys or nodes. The record cap (1,024 distinct consensus identities) and queue cap (100 per block) are testnet-only provisional bounds; they do not select mainnet parameters.
