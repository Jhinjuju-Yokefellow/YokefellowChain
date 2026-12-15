# Validator Independence Program lifecycle — implementation specification

Review candidate, not an activated protocol or funding authorization. Applies to the existing fixed yokefellow_founding module, V3 genesis funding registry, mandatory settlement, signed voluntary buyout and governance exclusion in rc.2. Preserve these behaviors. No new issuance or general deposit access to the module.

## Current code boundaries

- founding_funding.go initializes exactly 4–11 supported delegations at genesis and a separate company validator. Registry v3 is fixed at initialization.
- founding_settlement.go uses live delegation shares for buyout and checks actual matured unbonding events. The module's normal deposit restriction permits only the distribution module and staking not-bonded pool. New funding cannot use an ordinary transfer.
- founding_governance.go excludes live shares held by the fixed module, so subsequent delegations from that same module must remain excluded automatically. Test this rather than infer it.
- Settlement refuses jailed or unbonded validators; exit handling must account for their outstanding reward entitlement separately. Do not merely remove the registry entry: matured return events require recognized validator membership.

## Policy decisions — approved direction, December 15, 2026

- Standard post-genesis total supported bond: 100,000 YES (1 YES operator-owned self-bond and up to 99,999 YES protocol-owned delegation for a new validator with exactly the minimum self-bond). Do not take or replace existing personal or public stake. Admission is not an entitlement to an active validator seat.
- Initial revolving treasury funding allocation: 1,000,000 YES from the existing treasury share, separate from the 3,000,000 YES giveaway-funded infrastructure budget. Combine new treasury funding with actual recovered founding/program principal. Returned principal is reusable after completed unbonding, slashing and reconciliation. No extra issuance or automatic replenishment of slashing losses. The initial allocation is not a lifetime gross deployment limit: recycling may support multiple successive cohorts. Additional treasury contributions require explicit authorization.
- Hybrid admission: Yokefellow authorizes its own initial treasury funding and selects verified operators; governance may later authorize separately funded program allocations under approved rules. No restriction on ordinary independently funded validators. Neither authorization path may spend the other's assets without valid authority.
- Voluntary departure at any time; no compulsory service period. Operator retains owned capital and may continue validating. Separate service agreements retain their own terms.
- Abandonment: 14 days of continuous inactivity, then a 7-day notice and opportunity to cure; recover only after reviewed proof of the condition and failed cure. Ordinary transient jail alone is insufficient. Verified permanent disqualification permits earlier recovery.
- Final net rewards after ordinary commission: honor the existing 50/50 compensation and replacement split where technically possible; cap replacement by actual eligible principal and pay any excess to the operator. If replacement cannot be safely performed because of permanent disqualification, pay that portion to the operator as liquid YES instead, then recover remaining program principal. No duplicate reward or principal release.
- Former operators may reapply after fresh review. Voluntary departure is not a disqualification; fraud, deliberate misconduct or unresolved serious security failures may justify denial.

## Proposed admission and recovery interfaces

### Admission

1. Verify operator independence and signed program agreement off-chain; operator creates a standard validator using their own wallet and consensus key. It need not already be in the active set.
2. Record an operator-signed acceptance of exact amount, validator address, unique request ID and expiry. Yokefellow's authorized treasury signer approves the exact allocation from its funded revolving budget; a later governance-authorized route may allocate separately authorized funds. Initial allocation is 1,000,000 YES. Keep admission disabled until the authority, consent and budget checks are implemented and verified. No arbitrary treasury debit by operator.
3. Atomically move only available authorized treasury YES to the fixed module through a dedicated funding operation; maintain the ordinary bank-send rejection, with no global treasury whitelist or mint/burn permissions. Delegate to the approved validator via staking keeper. Require valid non-tombstoned validator and live self-bond at least the chain minimum, unique request ID, no concurrent supported allocation for the same validator, and company/module exclusions. Require registry and budget state updates in the same cache transaction.
4. Confirm amount and share changes, total supply unchanged, and no unrelated balance consumed. Failure rolls back funding, stake and registration. New entries are included in reward settlement, governance exclusion and return recognition. Limit and paginate registry processing to avoid unbounded consensus work.
5. Standard post-genesis target is 100,000 YES total supported bond. Initial genesis limits stay unchanged; no guaranteed active-set seat, no compulsory replenishment. Recovered principal returns to the authorized treasury as today, then becomes reusable only through reconciled revolving-budget accounting and a new authorized admission. Track available, reserved, bonded, unbonding, recovered and slashed amounts separately; prevent duplicate return credits and counting founding recoveries as new issuance. The initial 1,000,000 YES allocation plus separately authorized funding/recovered founding capital bounds actual available funds, not cumulative lifetime turnover. Any future support-size changes require explicit approval.

### Recovery

Proposed states: active, exit requested, recovering, closed. Retain historical entries and generation IDs until pending unbonding and reward accounting are reconciled. Keep operator-owned stake and public delegations separate.

- Voluntary: signed request by the actual operator wallet, bound to validator and generation. No authority over any other validator. Recovery removes only program-owned shares. It does not require validator shutdown and does not withdraw operator-owned stake.
- Temporary downtime: normal slashing/jailing. Do not recall solely due to a routine jail or ordinary withdrawal.
- Prolonged abandonment: 14 continuous days of inactivity followed by a 7-day recorded notice and cure period. Define objective consensus-state evidence, reset the inactivity clock on verified recovery, and exclude periods when the chain itself cannot operate. Record notice and review; narrowly authorize recovery only after failed cure. No unrestricted recall. Exact on-chain inactivity predicate and notice enforcement require implementation review.
- Permanent disqualification: verify consensus tombstone or other agreed permanent condition through the relevant keeper. Permit recovery under an approved narrowly scoped rule. Do not make all jailing equivalent to tombstoning.

Before exit, reconcile actual net accrued program rewards so no distribution-hook payout is lost or double-counted. Honor the existing 50/50 net reward split with actual replacement capped at remaining principal, before recovering the rest, where safe and technically possible. If permanently disqualified and replacement cannot be performed, pay the replacement portion as liquid YES to the operator rather than strand rewards or attempt unsafe bonding. For temporarily inactive/jailed voluntary exits, implementation must define a safe retry or settlement path consistent with the same entitlement; do not assume the ordinary active-only settlement can run for all validators. Freeze new program replacement operations while recovering, but ordinary owner and public staking remain available.

Undelegate only the remaining program shares, using current keeper share values, in an atomic cache transaction. If maximum unbonding entries are exhausted, retain an exit-pending state and retry deterministically after capacity becomes available; never mark recovered before successful keeper operation. Standard slashing and unbonding apply. Reconcile only actual successful matured return events; do not return nominal original amounts. Preserve historical registration while events remain pending; close only when program shares, pending returns and reward liabilities have been reconciled. Never double count slash losses or issue replacements for them.

## Test matrix before new release

- Signed acceptance/expiry, replay, wrong signer, wrong validator, duplicate request, unapproved or exceeded budget, insufficient treasury balance, unauthorized module transfer, atomic failure rollback, supply conservation.
- Active and inactive admission, validator cap, existing ordinary delegation, self-bond below minimum, company and tombstone exclusion; governance quorum and inherited votes with new funding; normal delegator override.
- Voluntary exit, repeated exit, ordinary jail, abandonment cure, tombstone, partial/full buyout, pending unbonding limit, insufficient shares, slash during bond and unbonding, accrued rewards with inactive validator, distribution hook order, retry and restart, final return accounting.
- No seizure of operator/public stake, no unbounded per-block processing, no changed genesis constraints, no unauthorized treasury sweep; preserve signed buyout and restake paths.
- Execute keeper-level tests, signed transaction tests, fresh-chain tests with actual binary and independent consensus rehearsal. Verify state migration/export/import if necessary. Document exact release hashes. No launch from this specification alone.

## Blockers for executable protocol

Policy direction and initial budget are now selected. Remaining implementation decisions: exact hybrid authorization interface, treasury ledger and revolving-credit accounting, objective inactivity predicate and enforceable notice record, handling temporarily jailed voluntary exits, bounded registry processing, SDK keeper APIs and migration constraints. Implement and run the matrix on a separate candidate. This specification does not implement the native admission or early recovery transaction, fund the reserve, or authorize launch.
