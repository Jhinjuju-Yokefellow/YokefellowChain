# R4 participation: mainnet implementation acceptance

This is a mainnet-only engineering work item. The Python evaluator and fixtures
are an executable reference for proposed Schedule C measurement semantics, NOT
an activated recovery mechanism. Do not change the published RC.3 testnet
executable or confirmed testnet identities for this work.

## Deterministic window proposal for Schedule C

Evaluate the rolling last 30 complete UTC calendar days at the first finalized
commit observation on a new UTC day. A fresh enrollment or successful cure starts
a new observation epoch; use only complete days within that epoch. The exact
midnight case can begin that day; otherwise the first full day begins at the next
UTC midnight. Commit height must advance consecutively and time must be
nondecreasing. More than one finalized height in the same UTC second is valid.
Network-wide stalls create no extra missed votes. Only actual eligible
opportunities count. A zero-opportunity window cannot establish breach.
Maintain bounded 31 day counters per supported program generation, using integer
comparison (100 * signed versus percentage * eligible). A missing, replayed,
unauthenticated or inconsistent observation blocks performance recovery pending
independent reconciliation, not an automatic exoneration or automatic penalty.

At less than 98%, warn. At less than 95%, require verified formal notice,
not merely its hash. The fresh cure has a new denominator, starts no earlier
than confirmed delivery, and evaluates actual eligible opportunities in the
following seven calendar days. If the cure contains no eligible opportunities,
there is insufficient evidence to authorize recovery. A successful 99% cure
clears previous counters. A subsequent breach below 95% on a complete separate
new 30-day window can enter recovery review. This model does not automatically
withdraw funds. Record the exact time alignment and the independently reviewed
notices in Schedule C before activation.

## Native changes and gates

1. Capture CometBFT finalized previous-height commit vote records using the
   existing consensus application boundary. Bind validator consensus identity,
   program generation, eligible set, commit height and timestamp; distinguish
   absent vote flags from signed votes. Do not infer a vote from RPC status or
   signing-info window counters. Capture prior-height staking eligibility before
   slashing or validator-set updates. For jailed validators, count a missed
   opportunity only with evidence of otherwise eligible power/rank. Ambiguous
   jail vs rank exclusion fails closed; do not approximate with wall time.
2. Port the reference thresholds, bounded counters, replay checks and cure
   state to deterministic Go policy and persist under a new versioned store
   key; never alter existing inactivity/tombstone clocks. Keep all computations
   consensus-deterministic. Record proof references for every evaluation,
   generation, and notice. Expose read-only metrics/status without private
   identity or contract content. Measure compute/storage overhead at 100
   supported positions and test migration on archived state.
3. Require verified formal notice delivery and authorized, generation-scoped
   recovery. Precisely define how both treasury and governance-funded reserve
   cases obtain the corresponding authorization; do not expand a general
   treasury wallet withdrawal. A digest alone is not delivery proof. Keep
   stale, replayed, mismatched-generation or incomplete evidence ineligible.
4. Reuse only the existing native exit phase, final net reward settlement,
   fixed module unbonding, slash-adjusted maturity and original-pool reserve
   accounting. Verify that public delegations and operator-owned shares are
   preserved, supply unchanged, pending principal is unavailable, and no
   automatic top-up or fiat debt is possible. No new slashing operation.
5. Add native keeper, signed-transaction and multi-node tests against the
   reference fixtures and both funding pools. Test transient jail, absence
   at rank cutoff, zero opportunities, stalls, missing/duplicate evidence,
   delayed confirmed delivery, rounding, old generation, cure reset, recovery
   authority, reward settlement, partial slashing, mature return, and duplicate
   claims. Independent security review and exact genesis validation required.
6. Build a separately versioned mainnet candidate and verify the final
   executable and genesis; do not reuse the December testnet RC.3 checksum
   or the previously verified RC.4 mainnet checksum for changed native code.
   The 30-day and seven-day rules must be tested with deterministic time
   fixtures as well as live consensus; a short rehearsal cannot prove a
   month of observed performance. The signed agreement and accepted Schedule C
   remain separate from authorization to start mainnet.

Run the reference checks with Python 3.11+:
`python -m unittest discover -s scripts/participation_reference -v`
