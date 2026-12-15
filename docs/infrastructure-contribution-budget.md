# Year-one infrastructure contribution budget — working allocation, December 15, 2026

Status: 3,000,000 YES year-one planning ceiling selected; proposed category envelopes below are subject to service review and approval. This document does not commit funds, approve a provider, alter genesis or authorize payment. Year one is the first 365-day issuance period, not calendar 2027.

## Treasury reconciliation

Reference: current published YES Tokenomics and v1.0.0-rc.2. At maximum founding size (eleven independent operators plus the company validator), the scheduled year-one issuance is 65,871,016.074533234203852910 YES. Validator reserve: 3,293,550.803726661710192645 YES. Treasury share: 62,577,465.270806572493660265 YES. Genesis credit: 12,000,320 YES, leaving 50,577,145.270806572493660265 YES of remaining scheduled treasury issuance. Actual final genesis size may differ. The selected initial post-genesis revolving fund reserves a further 1,000,000 YES from treasury, separate from infrastructure awards. Proposed accounting treatment (not an independently approved sale allocation): reserve the revolving fund before dividing the remaining treasury approximately equally between sale and giveaway uses. At maximum founding size this leaves 49,577,145.270806572493660265 YES for that division. The 3,000,000 YES infrastructure ceiling is carved from the giveaway share, not the sale allocation, staking reserve, or recoverable principal. For accounting, the odd atomic unit can remain on the giveaway side; exact treasury subdivision is subject to approval. Approximate sale allocation: 24,788,572.635403 YES; general giveaway balance after infrastructure reservation: 21,788,572.635403 YES. Recovered program capital is separately reconciled for reuse; it is not new issuance or a new giveaway budget. No sale or liquid funding is assured. Use released and available YES only; no additional issuance.

## Service envelopes

| Service | Year-one ceiling YES | First 90-day ceiling YES | Monthly planning equivalent YES | Priority |
| --- | ---: | ---: | ---: | --- |
| Public RPC and API | 750000 | 187500 | 62500 | Genesis |
| Explorer and indexing | 450000 | 112500 | 37500 | Genesis |
| IBC relaying | 450000 | 112500 | 37500 | Staged external connectivity |
| Snapshots and state synchronization | 150000 | 37500 | 12500 | Early recovery |
| Monitoring and network security | 300000 | 75000 | 25000 | Genesis |
| Developer infrastructure | 300000 | 75000 | 25000 | Staged |
| Contingency and expansion | 600000 | 150000 | 50000 | Reserved, not committed |
| Total | 3000000 | 750000 | 250000 | |

First 90-day ceiling is a proposed authorization envelope, not an obligation. The monthly figure is annual/12 for planning, not a calendar-month emission or entitlement. Reserve commitments and actual payments must both be bounded by the available funded budget; unused balances remain in the giveaway allocation. Reallocation between categories requires recorded approval and does not increase the overall ceiling.

## Service requirements and indicative allocation within each category

- RPC/API: target two independently operated non-voting full-node service bundles with Cosmos RPC, WebSocket, REST and gRPC, plus EVM HTTP/WebSocket JSON-RPC where supported and agreed. Use secure public HTTPS/WSS or reviewed TLS transport, rate limits, health checks and distinct failure domains. Measure current height, chain identity, response quality, throughput and failover; public endpoints must not expose consensus signing or administrative APIs. If equivalent bundles are required, each could have up to half the envelope; negotiate actual rates rather than award the ceiling.
- Explorer/indexing: primary searchable Cosmos/EVM explorer and persistent index; independent secondary explorer/index source or failover capability where useful. Illustrative division 300000/150000 YES annual ceiling. Test indexing lag, canonical transaction lookup, balances, chain identity and recovery. A bounded read-only explorer is not a full archive index; historical retention and EVM coverage must be agreed.
- IBC: reviewed relayer deployment for the planned asset route, independent fallback, packet delivery, acknowledgements, timeout/recovery and monitoring. Illustrative division 300000/150000 YES annual ceiling. Verify counterpart chain, channel, denomination and route before activation; external chain gas requires a separately viable gas funding arrangement. YES awards alone do not guarantee access to counterparty gas or stablecoin liquidity. Do not pay duplicate packet delivery.
- Snapshots/state sync: usable, regularly updated snapshots or state-sync endpoints; independent recovery source and verified restores. Pay only incremental work not included in RPC or another contract. Illustrative division 100000/50000 YES annual ceiling.
- Monitoring/security: independent off-host chain/RPC availability and alerting, incident coordination and explicitly scoped security services. Illustrative division 180000/120000 YES annual ceiling. Core validator self-monitoring is part of validator responsibility; public chain monitoring is a separate contribution. No assumption that this budget buys an independent audit.
- Developer infrastructure: shared testnet, faucet operations, verified developer endpoints, documentation and integration tooling when needed. Illustrative division 150000/150000 YES annual ceiling between test environments and developer tooling. Distinguish general chain services from Yokefellow's company-specific Network API, website, DB and platform executors; those remain separate corporate operating responsibilities unless expressly contracted.
- Contingency: keep 600000 YES uncommitted for unexpected traffic, additional independent capacity, migration, incident recovery and newly identified needs. Release only against documented approval.

## Award workflow

1. Record independently controlled provider, service, scope, included versus additional compensation, start/end, service-level target, monthly or milestone ceiling in YES, wallet, monitoring evidence, incident process and acceptance criteria. Multiple services may be bundled but must have a single reconciled compensation schedule.
2. Reserve the entire approved commitment against the relevant category, first 90-day ceiling where applicable, and available released giveaway funds before commissioning work. No guaranteed fiat conversion or minimum fiat revenue. A service already included in the founding agreement is not paid again unless additional scope is expressly agreed.
3. Verify service against agreed evidence from independent probes or milestone acceptance; record service period, approved YES amount and decision. Prorate or withhold for unmet criteria only as agreed. No payment merely for promises or duplicate claims.
4. Pay verified earned awards from authorized treasury holdings and record transaction hash, finalized confirmation and balance reconciliation. Keep manual approval at launch; no new automatic payout authority implied.
5. Providers may retain earned YES or independently sign voluntary buyout where eligible. Actual protocol-owned principal returns only after normal unbonding and slash-adjusted recovery; recovered capital is not new giveaway issuance.
6. Selected transaction-fee policy: 60% validators and delegators, 20% infrastructure, 20% treasury. The 20% infrastructure share comes from the previous 80% validator/delegator share. The separate 5% annual validator issuance reserve and 2% platform service fee remain unchanged. Fee-funded service compensation requires implemented, verified routing and approved payment mechanics; reconcile overlapping periods with the giveaway-funded budget and never compensate the same work twice. This policy does not change the current release's fee routing or authorize an unfunded service.

## Outstanding

Provider scope, negotiated rates, uptime and throughput targets, verification methods, exact treasury accounting, final funding authorization, dashboard records, and production acceptance remain incomplete. No supplier is approved or guaranteed the indicated envelopes. Initial readiness rehearsal December 27–28, 2026 and genesis January 5, 2027 remain tentative. 
