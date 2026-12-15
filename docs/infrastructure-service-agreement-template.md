# Infrastructure service agreement and compensation schedule — template

**Unsigned template.** Complete and approve separately with each provider. Do not publish completed agreements or private evidence in this repository. No authority to spend, launch, or bind either party is conferred by this template. Companion documents: [operator agreement draft](founding-operator-agreement-draft.md) and [year-one budget](infrastructure-contribution-budget.md).

## Parties and term

| Field | Agreed value |
| --- | --- |
| Yokefellow authorized representative | |
| Independent service provider/legal identity and authorized representative | |
| Operator application ID, if applicable | |
| Service schedule ID and version | |
| Actual effective date / service start | |
| End date, renewal and notice requirements | |
| Incident and billing contact | |
| Public YES payment address (verified by provider) | |

## Service and compensation schedule

Complete one row per distinct service and compensation period. Identify included services even if no separate award is due. Each separately compensated period must have a reserved YES ceiling before work is commissioned.

| Service ID and budget category | Specific deliverable/endpoints | Period from genesis | Included or additional | Maximum YES | Evidence and acceptance criteria |
| --- | --- | --- | --- | ---: | --- |
| | | | | | |

Year-one ceiling is 3,000,000 YES from the giveaway allocation; proposed first-90-day ceiling is 750,000 YES. These are network-wide ceilings, not a provider entitlement. Divide any reservation crossing day 90 into separate periods. All rates are agreed in YES; no fixed fiat equivalent, market liquidity or price is guaranteed. The selected native transaction-fee allocation is 60% validators and delegators, 20% infrastructure and 20% treasury; the separate annual validator issuance reserve and platform service fee remain unchanged. The infrastructure fee share requires verified activation and is not a guaranteed award. Identify the approved funding source for each compensated period; no duplicate compensation for included work or overlapping fee-funded work. Any out-of-scope expense, including counterparty gas and increased traffic, requires explicit prior approval and identified funding.

## Technical service requirements

| Requirement | Agreed target and measurement |
| --- | --- |
| Capacity / rate limits / supported interfaces | |
| Independent availability and measurement window | |
| Freshness / indexing lag / data retention | |
| Security, TLS and separation from signing infrastructure | |
| Hosting provider and failure domains | |
| Recovery, escalation and maintenance windows | |
| Evidence source and reviewer | |

Public RPC/API: independently compare chain ID, height and canonical block hash against approved sources; test required Cosmos/EVM endpoints and rate limits. Explorer: test canonical transaction/receipt and account queries, indexing lag and recovery. Snapshots/state sync: verify checksums, height and restore on a non-voting host. IBC: verify counterpart route, channel, packet commitments, acknowledgement/timeout and gas-funding responsibility before commissioning. Monitoring: external alert receipt, outage detection and incident escalation. Developer services: milestone acceptance and reproducibility. Do not transmit private keys or unrestricted admin endpoints.

## Acceptance and payment

1. Record signed agreement reference, provider, unique service identifier, period, recipient, scope, evidence criteria, and maximum compensation in the private ledger. Confirm actual available released giveaway funds separately before reservation.
2. Review independently collected evidence against agreed criteria. Define partial performance/proration, allowed maintenance windows, disputed results and reviewer before work starts. No automatic forfeiture of already earned amounts. A cancelled unearned commitment may release its ceiling.
3. Authorize only accepted earned YES within the reserved ceiling. Pay using separately controlled treasury signing. At launch the private ledger records evidence and external payments; it cannot initiate transfers or verify chain finality automatically.
4. Reconcile the actual finalized transaction with approved sender, recipient, amount, chain and award identifier. Record transaction hash and review evidence. Use a separate transfer per award under the initial ledger; no hash reuse. Do not mark unpaid or unfinalized awards paid.
5. Earned YES belongs to the provider. Eligible supported validators may elect to apply their own liquid YES to signed voluntary buyout, subject to actual remaining principal, slashing, unbonding and transaction rules. It is not an automatic bond or promise of governance weight.

## Amendments and termination

Specify scope changes, service failure notices, cure periods, termination, final verified awards, confidential data handling, taxes, regulatory eligibility, liability, dispute resolution and applicable law in the executed agreement. Infrastructure termination is distinct from protocol-owned delegation recovery. No agreement may grant custody of another party's keys or override consensus rules. Review legal and technical terms before execution.

| Signature | Date |
| --- | --- |
| Yokefellow authorized representative | |
| Provider authorized representative | |
