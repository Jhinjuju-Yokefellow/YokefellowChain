# Validator Independence native candidate — development only

Branch validator-independence-native. Not rc.2, not a release, not funded, not a launch authorization.

## Implemented candidate paths

- Existing V3 genesis unchanged: original 1 million YES supported bonds; standard later supported total bond 100,000 YES, topping up actual operator-owned bond to that amount (up to 99,999 YES at minimum self-bond). Ordinary public delegations remain separate.
- Signed native SDK one-atomic-yoke self-transfer memo prefix `yokefellow:independence:v1:`. Exact command formats below; examples are protocol reference for disposable rehearsal, not instructions to fund live accounts. Authz wrappers, third-party transfers and EVM calls are not this authorization interface.
- Treasury-only seed of exactly 1,000,000 YES of already issued, available YES. Subsequent explicit treasury funding requires a distinct funding ID. No minting, no automatic replenishment after slashing.
- Existing fixed founding module retains actual matured principal as treasury-owned revolving escrow, rather than paying the ordinary treasury wallet and re-depositing. This is a candidate custody implementation choice for the approved reuse policy. Ordinary deposits remain rejected; only the narrow treasury-funded in-process transfer is allowed, in addition to existing distribution/staking flows. The reserve tracks funded, recovered, deployed and available amounts and checks actual liquid module custody. The SDK remains the source of actual bonded shares and pending slash-adjusted unbondings. A public consolidated live bonded/pending/loss query is not yet implemented.
- New consent and admission are generation-bound, expiring, replay-resistant and require two separate authorizations: operator and treasury. No guaranteed active-set position.
- Voluntary exit is operator-signed. Freeze program buyout once exit is requested; settle final actual net YES with 50/50 split where technically possible, bond owned replacement and unbond only protocol shares. Verified tombstone permits earlier automatic exit with the replacement portion paid liquid. Temporary jail settlement retries atomically if keeper rejects replacement.
- Objective candidate abandonment predicate is continuous jailing for 14 days on the progressing chain, followed by treasury-signed notice digest and 7 more days. Normal active-set ranking alone is not abandonment. Gaps exceeding 60 seconds are not credited to inactivity time. Off-chain abandonment of healthy unbonded nodes requires separately reviewed evidence/policy; it is not inferred. Notice hash must correspond to actual notice delivered through agreed operator contact channel; the hash is a record, not proof of delivery.
- At most 100 live/recovering registry entries; one expensive exit attempt per block. Closed generations remain in history; reuse only after all program shares and pending unbondings are gone. Need performance benchmark.
- Actual successful staking EndBlock maturity events, height replay guard and reserve accounting prevent nominal/early/duplicate credit. Existing governance tally excludes all live fixed-module delegation shares, including new admissions; operator and public staking rules are unchanged.

## Command reference

Every command uses the prefix above and standard authenticated single self-transfer. IDs and evidence digests are 64 lowercase hex characters; amount is canonical atomic yoke; expiry is Unix consensus time, at most 30 days.

| Command suffix | Signer |
| --- | --- |
| fund:ID:AMOUNT | Configured treasury |
| consent:ID:AMOUNT:EXPIRY | Actual validator operator |
| revoke:ID | Consent owner |
| admit:ID:VALIDATOR | Configured treasury |
| exit:GENERATION | Actual validator operator |
| notice:VALIDATOR:GENERATION:DIGEST | Treasury |
| recover:VALIDATOR:GENERATION | Treasury |

Genesis allocations initially use generation "genesis"; later generations use the admission ID. No production keys or funds should be used for testing.

## Verification and limits

Four pure policy tests passed locally using Go 1.23.2, with exact Git blobs 430f7a46c8b6164a1b7eaa29138759ee99e74e73 and 28251031eba3477b34d1ce94f52d8cc227b5ee90. No SDK build was run locally: pinned upstream and Go 1.26.10 are unavailable in this environment. Keeper lifecycle, actual maturity and governance regressions and signed SDK departure tests are included for the consolidated public workflow. They have not yet passed. Existing eight-size InitChain and settlement checks are retained with adjusted revolving escrow expectations.

The initial treasury path implements the first phase of hybrid authorization. A separately funded governance authorization mechanism remains outstanding; do not allow governance to debit company funds or use an ordinary deposit bypass. Other outstanding work: more tests for prolonged jail/notice recovery, tombstone, temporary-jail final rewards, maximum unbonding entries, slash-adjusted exit, expired/revoked consent, concurrency/restart and bounded performance; full independently operated rehearsal; dashboard and query support; reviewed legal/operator agreement and audited release approval. No claim of independent security audit, live consensus verification, final release or funded reserve.

This candidate's escrow choice differs from the earlier agreement's direct return-to-treasury language. Review and align the agreement before launch. The 3 million YES infrastructure contribution budget and platform Congress remain distinct from native staking governance.
