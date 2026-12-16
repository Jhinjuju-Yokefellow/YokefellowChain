# Native infrastructure fee settlement — RC3

Native YES transaction fees: 60% validators/delegators, 20% network infrastructure reserve, 20% treasury. The annual issuance allocation for validator rewards is separately 5%, and the platform service fee is separately 2%. RC3 is an offline-verified rehearsal release; it does not authorize permanent genesis or live payments.

## Consensus accounting and custody

The mainnet candidate (chain ID `yokefellow-1`) splits the actual native YES fee collector balance before adding any vested issuance reserve for standard Cosmos distribution. Integer rounding uses a repeating five-atom cycle: three validator/delegator, one infrastructure, one treasury. The persistent fee remainder carries through empty blocks. Both 20% allocations are exact over completed cycles; the partial-cycle difference is at most one atomic yoke. Every split conserves the original fee amount. No extra minting, burning or community tax is introduced. Disposable legacy development chains keep their existing 80/20 fixture.

The module `yokefellow_infrastructure` is a blocked, no-signer custody account with no mint or burn permission. Only the native fee collector may credit it through the bank keeper. Collected and paid totals are tracked separately in persistent issuance state; spendable proceeds are collected less paid and must be covered by actual native module custody. Excess or unsolicited balances cannot increase the authorized spendable ledger. Unused proceeds remain in the reserve. No use of founding delegation principal or annual validator issuance reserves.

## Service settlement

Record the unique award digest, recipient, actual accepted service, authorized amount and funding source in the agreed private service records. Native settlement does not certify infrastructure uptime or negotiate service compensation. Never issue duplicate payments or debit validator issuance or supported principal.

Only after permanent activation and specific payment authorization, the authorized treasury signer can use the narrowly scoped native transaction authorization: a successful standard SDK single self-transfer of one atomic yoke from the configured treasury, with memo:

`yokefellow:infra:v1:AWARD_SHA256:RECIPIENT_BECH32:AMOUNT_ATOMIC_YOKE`

The award digest is a unique lowercase 64-hex reference to the reviewed service award. The recipient must be an existing nonblocked account, not the treasury or a module; the amount must be positive canonical atomic YES. Ordinary transfers, third-party signers, authz wrappers, duplicates, and awards exceeding available fees are rejected. The module pays directly to the approved recipient. On successful settlement a receipt binds award ID to recipient, amount and height; an on-chain event reports the award and remaining reserve. A failed payout rolls back the fee-reserve transfer and award record; ordinary transaction fees can still apply. Do not publish private service evidence or sign a live payment from this documentation alone.

Award payments are operator-owned liquid YES, with optional signed voluntary buyout if eligible. Infrastructure payout does not grant a consensus or governance seat. The native fee-reserve payout path is distinct from any separately authorized treasury-funded service payments. Public balances and payout events can be reconciled with the service ledger; leave evidence acceptance and unique service-period tracking to the agreed reviewers. The treasury signer must be securely controlled.

## Verification and release

[RC3 offline verification](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/runs/49672449314) passed exact integer fees, eight founding-set sizes, keeper and signed transaction fixtures for fee routing, custody, conservation, approved treasury-signed awards, unauthorized signer, duplicate, excessive and treasury-recipient rejection. RC3 is for disposable independent rehearsal only. Actual collection, accepted services and payment authorization are prerequisites to permanent payout; no live balance or payment is implied.
