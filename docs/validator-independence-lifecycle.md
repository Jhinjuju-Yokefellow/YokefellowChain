# Validator Independence Program lifecycle — implementation specification

Review candidate, not an activated protocol or funding authorization. Applies to the existing fixed yokefellow_founding module, V3 genesis funding registry, mandatory settlement, signed voluntary buyout and governance exclusion in rc.2. Preserve these behaviors. No new issuance or general deposit access to the module.

## Current code boundaries

- founding_funding.go initializes exactly 4–11 supported delegations at genesis and a separate company validator. Registry v3 is fixed at initialization.
- founding_settlement.go uses live delegation shares for buyout and checks actual matured unbonding events. The module's normal deposit restriction permits only the distribution module and staking not-bonded pool. New funding cannot use an ordinary transfer.
- founding_governance.go excludes live shares held by the fixed module, so subsequent delegations from that same module must remain excluded automatically. Test this rather than infer it.
- Settlement refuses jailed or unbonded validators; exit handling must account for their outstanding reward entitlement separately. Do not merely remove the registry entry: matured return events require recognized validator membership.

## Proposed admission and recovery interfaces

### Admission

1. Verify operator independence and signed program agreement off-chain; operator creates a standard validator using their own wallet and consensus key. It need not already be in the active set.
2. Record an operator-signed acceptance of exact amount, validator address, unique request ID and expiry. Treasury or separately approved governance authority authorizes the exact allocation against a separately funded, capped admission budget. Final choice of authority and cap pending; default disabled until agreed. No arbitrary treasury debit by operator.
3. Atomically move only available authorized treasury YES to the fixed module through a dedicated funding operation; maintain the ordinary bank-send rejection, with no global treasury whitelist or mint/burn permissions. Delegate to the approved validator via staking keeper. Require valid non-tombstoned validator and live self-bond at least the chain minimum, unique request ID, no concurrent supported allocation for the same validator, and company/module exclusions. Require registry and budget state updates in the same cache transaction.
4. Confirm amount and share changes, total supply unchanged, and no unrelated balance consumed. Failure rolls back funding, stake and registration. New entries are included in reward settlement, governance exclusion and return recognition. Limit and paginate registry processing to avoid unbounded consensus work.
5. Post-genesis target amount is configurable under an approved cap; the earlier 100,000 YES example is not approved. Initial genesis limits stay unchanged; no guaranteed active-set seat, no compulsory replenishment. Decide whether recovered principal is transferred back to treasury as today and later reauthorized (recommended) or dedicated to a capped revolving reserve.

### Recovery

Proposed states: active, exit requested, recovering, closed. Retain historical entries and generation IDs until pending unbonding and reward accounting are reconciled. Keep operator-owned stake and public delegations separate.

- Voluntary: signed request by the actual operator wallet, bound to validator and generation. No authority over any other validator. Recovery removes only program-owned shares. It does not require validator shutdown and does not withdraw operator-owned stake.
- Temporary downtime: normal slashing/jailing. Do not recall solely due to a routine jail or ordinary withdrawal.
- Prolonged abandonment: objective eligibility threshold, notice and cure period, evidence, review and narrowly authorized recovery. Authority, threshold and cure period pending policy approval. No unrestricted recall.
- Permanent disqualification: verify consensus tombstone or other agreed permanent condition through the relevant keeper. Permit recovery under an approved narrowly scoped rule. Do not make all jailing equivalent to tombstoning.

Before exit, reconcile actual net accrued program rewards so no distribution-hook payout is lost or double-counted. Active and jailed/inactive exit paths need explicit final-reward policy; do not assume the ordinary active-only settlement can run for all validators. Decide whether final replacement is bonded before recovery or an alternative allocation applies when that is impossible. Freeze new program replacement operations while recovering, but ordinary owner and public staking remain available.

Undelegate only the remaining program shares, using current keeper share values, in an atomic cache transaction. If maximum unbonding entries are exhausted, retain an exit-pending state and retry deterministically after capacity becomes available; never mark recovered before successful keeper operation. Standard slashing and unbonding apply. Reconcile only actual successful matured return events; do not return nominal original amounts. Preserve historical registration while events remain pending; close only when program shares, pending returns and reward liabilities have been reconciled. Never double count slash losses or issue replacements for them.

## Test matrix before new release

- Signed acceptance/expiry, replay, wrong signer, wrong validator, duplicate request, unapproved or exceeded budget, insufficient treasury balance, unauthorized module transfer, atomic failure rollback, supply conservation.
- Active and inactive admission, validator cap, existing ordinary delegation, self-bond below minimum, company and tombstone exclusion; governance quorum and inherited votes with new funding; normal delegator override.
- Voluntary exit, repeated exit, ordinary jail, abandonment cure, tombstone, partial/full buyout, pending unbonding limit, insufficient shares, slash during bond and unbonding, accrued rewards with inactive validator, distribution hook order, retry and restart, final return accounting.
- No seizure of operator/public stake, no unbounded per-block processing, no changed genesis constraints, no unauthorized treasury sweep; preserve signed buyout and restake paths.
- Execute keeper-level tests, signed transaction tests, fresh-chain tests with actual binary and independent consensus rehearsal. Verify state migration/export/import if necessary. Document exact release hashes. No launch from this specification alone.

## Blockers for executable protocol

Finalize authorized admission budget and signer/governance authority; define abandonment and final accrued rewards on inactive exit; validate SDK keeper APIs and migration constraints. Then implement and run the matrix on a separate candidate. This specification does not implement the native admission or early recovery transaction.
