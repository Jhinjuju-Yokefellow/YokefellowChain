# Native infrastructure fee settlement — implementation candidate

Selected policy, December 15, 2026: 60% validators/delegators, 20% network infrastructure, 20% treasury. This applies to native YES transaction fees only; the separately funded 5% annual validator issuance reserve, the 50/50 net supported-delegation reward buyout, and the 2% platform fee are not changed. The initial founding allocation, 1 YES self-bond, 999,999 YES protocol delegation and 10 YES operator balance remain unchanged. No permanent genesis or spending is authorized by this development candidate.

## Consensus accounting and custody

The mainnet candidate (chain ID `yokefellow-1`) splits the actual native YES fee collector balance before adding any vested issuance reserve for standard Cosmos distribution. Integer rounding uses a repeating five-atom cycle: three validator/delegator, one infrastructure, one treasury. The persistent fee remainder carries through empty blocks. Both 20% allocations are exact over completed cycles; the partial-cycle difference is at most one atomic yoke. Every split conserves the original fee amount. The treasury still receives the same fifth-atom rounding it previously received. No extra minting, burning or community tax is introduced. Disposable legacy development chains keep their existing 80/20 fixture.

The module `yokefellow_infrastructure` is a blocked, no-signer custody account with no mint or burn permission. Only the native fee collector may credit it through the bank keeper. Collected and paid totals are tracked separately in persistent issuance state; spendable proceeds are collected less paid and must be covered by actual native module custody. Excess or unsolicited balances cannot increase the authorized spendable ledger. Unused proceeds remain in the reserve. No reuse of founding delegation capital, annual staking rewards or the 3,000,000 YES giveaway-funded infrastructure ceiling.

## Service settlement

Use the existing signed infrastructure schedule and private reviewed service ledger. Record scope, period, evidence, accepted amount, recipient, approved funding source and a unique award digest before payment. The contract and ledger remain the source of service eligibility and negotiated rates; the chain does not autonomously certify uptime or prevent a dishonest reviewer from assigning two different IDs to the same work. Never commission unfunded work or pay the same service period from both budgets. When fee income cannot cover additional accepted services, use the separately approved released giveaway balance under its ceiling, or reduce future commitments; never create new YES or debit the validator reserve.

After the infrastructure routing candidate is built, verified and permanently activated, the authorized treasury signer can use the narrowly scoped native transaction authorization: a successful standard SDK single self-transfer of one atomic yoke from the configured treasury, with memo:

`yokefellow:infra:v1:AWARD_SHA256:RECIPIENT_BECH32:AMOUNT_ATOMIC_YOKE`

The award digest is a unique lowercase 64-hex reference to the reviewed service award. The recipient must be an existing nonblocked account, not the treasury or a module; the amount must be positive canonical atomic YES. Ordinary transfers, third-party signers, authz wrappers, duplicates, and awards exceeding available fees are rejected. The module pays directly to the approved recipient. On successful settlement a receipt binds award ID to recipient, amount and height; an on-chain event reports the award and remaining reserve. A failed payout rolls back the fee-reserve transfer and award record; ordinary transaction fees can still apply. Do not publish private service evidence or sign a live payment from this documentation alone.

Award payments are operator-owned liquid YES, with optional signed voluntary buyout if eligible. Infrastructure payout does not grant a consensus or governance seat. The native payout path is independent of the giveaway-funded service ledger's existing manual treasury transfer workflow. Public balances and payout events can be reconciled with the service ledger; leave evidence acceptance and unique service-period tracking to the agreed reviewers. The treasury signer must be securely controlled.

## Verification and release

The existing native verification workflow includes exact integer fee tests, mainnet InitChain for all eight founding-set sizes and actual keeper/signed transaction fixture coverage for fee destinations, protected custody, supply preservation, accepted treasury-signed award, unauthorized signer, duplicate, excessive and treasury-recipient rejection. This source is an implementation candidate until that workflow succeeds. Use the resulting exact binary and checksums for independent rehearsal; the previous package does not include this change. No payment authority, launch approval, or live chain deployment is implied.
