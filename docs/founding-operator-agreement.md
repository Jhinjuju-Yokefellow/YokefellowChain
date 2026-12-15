# Yokefellow Founding Operator Agreement

**Consolidated agreement and schedules | 15 December 2026**

**Unsigned review and execution template.** This packet consolidates the common founding terms, Schedule A (individual operator terms) and Schedule B (optional infrastructure services). Complete the relevant schedules, resolve the stated legal-review fields and obtain both parties' authorized signatures before execution. An unsigned copy is not an offer, funding commitment, final allocation or authorization to launch. The approved release, actual genesis, executed agreement and agreed schedules must match before permanent network startup. Keep completed schedules, private operator information and negotiated costs outside this public repository.

## 1. Parties and scope

Yokefellow Inc. (Yokefellow) and the independently controlled operator identified in Schedule A (Operator) are the parties. The agreement becomes effective only upon execution by authorized representatives and on the effective date recorded in Schedule A. Optional additional infrastructure services are separately agreed in Schedule B. The operator controls its own validator, signing keys, staking wallet, staff and infrastructure. Participation is conditional on verification, readiness and explicit founding selection. Acceptance for technical onboarding alone is not a founding seat. No exclusivity or guaranteed active-set position; normal stake-weighted consensus applies.

## 2. Founding allocation

- Up to eleven independent supported operators, plus one separate company-owned validator.
- Each supported operator: 1 YES operator-owned self-bond, 999,999 YES protocol-owned delegation and 10 YES liquid operating balance. Initial total bond: 1,000,000 YES. Company self-bond: 1,000,000 YES; no company buyout.
- Initial commission 10%, maximum 20%, maximum daily change one percentage point; minimum self-delegation 1 YES. Retain the initial 1 YES self-bond and separate 10 YES operating balance. An operator may use available personally owned liquid YES to restore the minimum self-delegation after slashing; there is no automatic top-up or reimbursement.
- The founding delegation is not a gift, personal debt, cash loan or operator-owned balance; custody belongs to the dedicated protocol module. No discretionary wallet withdrawal, minting, or burning privilege. Funding is credited against existing first-year treasury issuance.
- No promise of minimum return, YES price, liquidity, fixed USDT payment, reimbursement or duration of buyout.

## 3. Rewards, ownership and governance

Normal commission applies first. The actual net YES rewards attributable to the program delegation are divided equally: operator compensation and operator-owned replacement stake. Matching program principal can begin unbonding only after successful replacement bonding, using actual stake shares and integer rounding. Standard unbonding and slashing apply. Other personal rewards and third-party commissions are not subject to the mandatory split. Voluntary operator-funded replacement is available in the candidate. Verified infrastructure awards from the existing giveaway allocation may be paid to the operator's own wallet and, at the operator's election, applied to voluntary buyout. Awards are compensation for completed contributions, not a transfer of protocol delegation or a grant of governance votes. Governance eligibility follows actual operator-owned bonding. Operator-owned stake remains the operator's property, subject to chain staking rules. No additional contractual lockup or compulsory personal contribution applies under the founding arrangement.

Protocol-owned program delegations have consensus and reward weight but are excluded from governance vote weight and quorum under rc.2. Operator-owned replacement and ordinary eligible bonded stake follow normal Cosmos rules. Initial governance concentration, including company-owned stake, must be disclosed; governance-controlled upgrades remain possible.

### 3.1 Future platform Congress representation

Validator and infrastructure service-provider roles are to receive qualification-based representation in the future platform Congress. See the [representation design](platform-congress-infrastructure-representation.md). This is separate from native consensus and bonded-YES governance, does not guarantee an individual appointment or election, and creates no present legislative authority. The existing bicameral chamber sizes, one-seat-one-vote rule, verified electorate, constitutional activation gates and qualification requirements remain applicable. No admission, delegation, buyout, infrastructure award or service contract automatically confers congressional office.

## 4. Slashing and operator duties

The chain may slash bonded stake and applicable unbonding stake, and jail or tombstone validators under the staking and slashing rules. This can reduce both operator-owned stake and the program's principal; actual slash-adjusted balances govern settlement. Operators are responsible for secure key custody, independent signing, avoiding double-signing, uptime, monitoring, timely upgrades, incident notification and safe recovery. Never share a signing key or launch two signers using the same key. Yokefellow is responsible for accurate release coordination and its own infrastructure and custody.

Agreed commercial principle: no automatic personal debt or obligation to restore slashed program principal merely because a protocol penalty occurred. No automatic treasury replenishment of losses. A separate review is required for intentional misconduct, fraud or material breach; any liability, remedies and dispute terms must be expressly agreed in the signed contract. Exact slashing parameters and unbonding duration must be copied from the verified final genesis into the signed technical schedule, not inferred from SDK defaults.

## 5. Departure, recovery and later admission

Operators may voluntarily exit the support arrangement at any time with no compulsory service period, and may continue validating on their own stake. Under the supported native protocol, recover supported capital after 14 days of observed continuous jailing on the progressing chain followed by a recorded notice and a further 7 days of observed cure time, or earlier upon verified permanent tombstoning. Recovery clears the inactivity clock and notice; chain gaps exceeding 60 seconds do not advance the clock. Temporary jail alone, or falling outside the active validator set, does not authorize recall. Evidence of abandonment outside this objective predicate requires separately agreed review and a lawful technical path. Settle actual outstanding net rewards under the existing 50/50 rule where safe and technically possible; if permanent disqualification prevents replacement bonding, pay that portion to the operator in liquid YES. Cap replacement by remaining eligible principal and avoid duplicate release. Recover only remaining program-owned shares through standard unbonding and slashing; never seize operator-owned or public stake. Credit actual matured principal, net of applicable slashing and rounding, to the original treasury or governance revolving reserve within the dedicated no-signer protocol module. Do not pay nominal principal or count unbonding funds as available. A treasury-signed notice includes a digest of delivered notice evidence; the digest alone is not proof of delivery. The signed operator schedule must specify contact, notice delivery, escalation and dispute procedure. The candidate retries failed settlement atomically; final reward and recovery remain subject to keeper rules. No unilateral operator access to program principal, and no claim that the exit transaction is available in rc.2.

Post-genesis standard supported total bond is 100,000 YES (1 YES self-bond plus 99,999 YES protocol delegation for a minimum-self-bond validator). The initial revolving treasury allocation is 1,000,000 YES, separate from giveaway-funded infrastructure compensation, supplemented by recovered principal and explicitly authorized future treasury contributions. Hybrid admission uses operator-signed consent specifying amount, generation, expiry and funding pool. The treasury signer authorizes treasury-funded admissions; a passed native blockchain governance proposal authorizes admission from its separately earmarked pool. The latter requires explicit funding before use and cannot debit the company reserve. Returned principal is credited to the original pool. No extra issuance or guaranteed seat; admission requires verified independence, consent, available funding and tested native operations. Former operators may reapply following fresh review; voluntary departure alone is not disqualifying. Reserve and later applicants must not enter the genesis roster by virtue of acceptance alone. See [lifecycle policy](validator-independence-lifecycle.md).

## 6. Optional infrastructure schedule

Core validator operations are distinct from optional public services. Each operator and Yokefellow must agree a written schedule specifying public endpoints/service types, availability target, capacity and traffic assumptions, monitoring, data retention, security/rate limits, incident contacts, dependencies, start date and termination. Priority for launch review: protected validator networking; independent public RPC/API; reliable explorer/indexing and state sync. Snapshots, IBC relaying and other services may be staged according to demand. Public endpoints must not expose the validator signer or privileged administration.

Record whether each service is included in the founding arrangement, separately compensated, or not committed. No fixed fiat or token payment is implied. Selected network transaction-fee policy: 60% validators and delegators, 20% network infrastructure, and 20% treasury. The separate 5% annual issuance allocation for validator rewards and the separate 2% platform service fee are unchanged. The infrastructure share is carved out of the previous 80% validator/delegator allocation, not charged in addition to it. Unspent collected infrastructure fees remain in the dedicated infrastructure reserve; no provider has an entitlement to the entire reserve. The approved recipient, unique award ID, amount and verified funding availability govern each payout. Service-specific scope, availability evidence, distribution mechanics, accounting, and missed-service handling are established through approved service schedules and a verified implementation. This is the selected policy for a verified release. The implementation is on the development candidate; activate only through verified and authorized release coordination. This agreement alone does not activate network routing. Prefer objective service verification and a capped budget over paying for unverified capacity; never pay twice for a service covered by another commitment unless expressly agreed.

### 6.1 Giveaway-funded contribution rewards — year-one planning ceiling selected

Use a capped portion of the planned giveaway share of existing treasury issuance to compensate verified infrastructure and other ecosystem contributions, including founding and later supported operators. This is distinct from the reusable delegation principal and the selected 20% infrastructure share of native transaction fees. No change to issuance, no fixed fiat guarantee, and no commitment against unreleased supply. The year-one planning ceiling is 3,000,000 YES, carved from the proposed giveaway allocation; see the [infrastructure contribution budget](infrastructure-contribution-budget.md) for proposed service envelopes and first 90-day limit. Service-specific YES rates, actual commitments and funding availability require approval before any service is commissioned. Any budget reserved for this program reduces the giveaway balance available for other purposes.

For each service, agree a YES-denominated award ceiling, covered period or milestone, acceptance evidence, recipient wallet, payout cadence, and whether the service is already included in the founding arrangement. Pay only accepted services from available, released and reserved giveaway balances. Record a unique service/period identifier, independent evidence or reviewed acceptance, approved amount, payment transaction and disposition; prevent duplicate claims and payment from both fee and giveaway budgets for the same covered work. Unused reservations return to the available giveaway budget. A missed service does not confiscate previously earned awards or operator-owned stake; handle disputes and breach under the written schedule.

Operators may retain earned liquid YES or voluntarily apply it to buyout using the existing signed operator authorization. Do not automatically sign or spend for an operator. Buyout is limited to actual slash-adjusted supported principal, successful bonding, applicable unbonding limits and ordinary staking rules. If the award exceeds remaining supported principal, the excess remains operator-owned. Matching released protocol principal is credited to its original no-signer revolving reserve after actual unbonding completion, less actual losses; it is not counted as fresh giveaway budget or immediately available cash. Later redeployment is governed by the separately accounted 1,000,000 YES initial revolving allocation plus authorized funding and actual recovered principal; no duplicate credits. No guarantee of unchanged consensus power during intervening staking changes.

For example, a validator with 1 YES self-bond and 99,999 YES program delegation receives a verified 20,000 YES award from the giveaway balance and voluntarily bonds it through buyout. Subject to successful settlement and no slashing or rounding loss, the validator then has 20,001 YES operator-owned bonded and 79,999 YES protocol-owned bonded, with 20,000 YES program principal in unbonding. Total bonded stake remains 100,000 YES and eligible operator-owned governance weight increases to 20,001 YES. The 100,000 YES standard support level is selected; the 20,000 YES infrastructure award is illustrative only.

Launch implementation may use a private reviewed service ledger, existing treasury transfers and signed voluntary buyout, subject to production verification. Native post-genesis admission and recovery are implemented in the new offline-verified development candidate but not published or deployed. The 60/20/20 native fee split, separate no-signer infrastructure reserve, and treasury-signed award payment path are included in the new implementation candidate; release verification and activation remain required. See [native fee settlement](infrastructure-fee-routing.md). Automated service verification and direct principal ownership conversion are not implemented and must not be represented as available. Service acceptance and funding-source reconciliation remain subject to individual signed schedules and reviewed ledger records. Publish aggregate budget and payment accounting without disclosing private operational details.

## 7. Verification and readiness checklist

- Organization, beneficial control, affiliates, shared staff/keys/hosting/funding, public track record, compliance eligibility and private contacts reviewed.
- Operator separately verifies wallet control using a fresh challenge; public addresses and consensus identity checked for uniqueness; no secrets exchanged.
- Infrastructure region and provider/failure domain reviewed; aim for diversity, record exceptions; trusted sentries or reviewed secure alternative; backups, safe signing-state recovery, monitoring and escalation verified.
- Founding seat explicitly selected. Agreement and service schedule signed; approved binary/archive fingerprints and template distributed privately through authenticated coordination.
- Operator verifies public allocation and actual terms; offline signed gentx, transaction and template hashes submitted through private onboarding; assembler and signature validation pass.
- Independent rehearsal passes with fresh test identities and approved software; no permanent consensus keys copied. Confirm independent voting power, peer connectivity, monitoring, restart/recovery and incident procedure.
- Operators independently verify final genesis and binary hashes. Explicit coordinated go/no-go required; no start authorization implied by application, enrollment, rehearsal or date.

## 8. Tentative coordination dates

December 27–28, 2026: proposed readiness rehearsal. January 5, 2027: proposed genesis. Confirm exact UTC schedule, approved operators and at least seven days' proposed notice before rehearsal; if readiness gates fail, reschedule. Do not incur nonrecoverable expenses in reliance on these dates without agreement.

## 9. Notices, disputes, amendment and execution

The parties record the legal identities, authority to sign, independently controlled validator and approved technical terms in Schedule A. They designate an agreed written notice channel, incident and escalation contacts, and methods for recording actual delivery. For program abandonment, the 14-day observed-jail predicate and the additional seven-day notice and cure period in Section 5 apply; neither a routine outage nor a notice digest alone is sufficient. Disputes about service acceptance, payment, termination or alleged breach are recorded and escalated to the designated representatives before any further remedy is pursued under the agreed legal terms. The parties may not use a contractual dispute to circumvent custody, consensus, slashing or valid protocol recovery restrictions. Amendments and additional service commitments require documented approval of both parties; any change to native rules additionally requires the appropriate network process. Termination of optional services does not by itself terminate a validator's independence program or confiscate earned YES. Neither party may require disclosure or surrender of the other's private keys.

The governing law and dispute forum, formal liability limits and exceptions, contractual remedies, confidentiality and data-handling obligations, regulatory eligibility and tax treatment must be completed and reviewed with qualified counsel before execution. These matters are recorded in Schedule A; no implied personal debt or reimbursement of ordinary protocol slashing is created. The approved protocol and executed agreement must not contradict one another. Neither party is authorized to fund or start a permanent validator solely by an unsigned copy, operator selection or rehearsal date.


## Schedule A — Individual Operator Schedule

Complete privately for the selected operator. The standard funding model and common terms above are not renegotiated by this schedule. Record the actual public allocation and technical parameters from the approved genesis; do not assume defaults or expose private signing material.

### A.1 Parties, authority and independent control

| Field | Agreed value |
| --- | --- |
| Agreement identifier and version | |
| Yokefellow legal entity | Yokefellow Inc. |
| Yokefellow authorized representative and title | |
| Operator legal name, entity type and jurisdiction | |
| Operator authorized representative and title | |
| Operator application / selection reference | |
| Effective date | |
| Operator beneficial-control and affiliate disclosure reference | |
| Independent staff, signing, wallet, infrastructure and funding verification reference | |
| Eligibility review and approved exception reference, if any | |
| Primary written notice method and addresses | |
| Incident contact and backup escalation contact | |
| Agreed notice delivery evidence / escalation route | |

### A.2 Validator identity and actual allocation

| Field | Agreed value |
| --- | --- |
| Selection category | Founding independent supported operator |
| Cosmos chain ID / EVM chain ID | yokefellow-1 / 9653 |
| Native denomination / precision | yoke (YES) / 18 decimals |
| Validator moniker | |
| Public validator operator address | |
| Public node ID and consensus public key | |
| Operator wallet address and control-verification reference | |
| Operator-owned self-bond | 1 YES |
| Protocol-owned delegation | 999,999 YES |
| Total initial bonded stake | 1,000,000 YES |
| Separate liquid operating balance | 10 YES |
| Initial commission / maximum commission / maximum daily change | 10% / 20% / 1 percentage point |
| Minimum self-delegation | 1 YES |
| Program net reward allocation | 50% compensation / 50% operator-owned replacement stake |
| Active-set eligibility | Normal stake-weighted selection; no guaranteed seat |
| Verified final genesis SHA-256 | |
| Verified approved binary / release SHA-256 | |
| Approved public template and signed gentx transaction reference | |

### A.3 Technical and operational commitments

| Field | Agreed value |
| --- | --- |
| Hosting provider, region and distinct failure domains | |
| Protected validator connectivity / sentry design and approved exceptions | |
| Resource capacity and synchronization evidence | |
| Secure independent signing and recovery-plan verification | |
| Validator monitoring, escalation and maintenance commitments | |
| Verified downtime and double-sign slashing parameters | |
| Signing window, missed-sign threshold and jail duration | |
| Standard unbonding duration and other relevant final genesis parameters | |
| Independent rehearsal, voting power, restart and recovery acceptance | |
| Coordinated genesis date/time (UTC) and go/no-go reference | |
| Optional infrastructure scope | Mark not committed or reference completed Schedule B |

No private key, seed phrase, privileged endpoint or signer credential belongs in this schedule. A schedule may record a secure private reference to evidence rather than publish it.

### A.4 Legal execution details

Complete these fields following the legal review described in Section 9. Do not treat the blank fields as authorization to imply a term or replace an approved legal clause.

| Field | Agreed value / approved annex reference |
| --- | --- |
| Governing law and dispute forum / agreed procedure | |
| Liability limits, exceptions and contractual remedies | |
| Confidentiality and data handling | |
| Regulatory eligibility and applicable tax responsibilities | |
| Additional agreed legal terms, if any | |

### A.5 Signatures

By signing the completed agreement and its applicable schedules, the authorized parties acknowledge the stated protocol limits, the distinction between operator-owned and protocol-owned YES, and the separate conditions for release coordination. Signing does not itself authorize permanent genesis, live payment or discretionary access to the other party's assets.

| Yokefellow Inc. | Independent operator |
| --- | --- |
| Authorized printed name: | Authorized printed name: |
| Title: | Title: |
| Signature: __________________________ | Signature: __________________________ |
| Date: | Date: |

## Schedule B — Optional Infrastructure Service Agreement and Compensation Schedule

**Unsigned template.** Complete and approve separately with each provider. Do not publish completed agreements or private evidence in this repository. No authority to spend, launch, or bind either party is conferred by this template. The common agreement above and the [year-one budget](infrastructure-contribution-budget.md) apply. Complete only for expressly committed additional services; mark included work separately.

### Parties and term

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

### Service and compensation schedule

Complete one row per distinct service and compensation period. Identify included services even if no separate award is due. Each separately compensated period must have a reserved YES ceiling before work is commissioned.

| Service ID and budget category | Deliverable / endpoints | Period or milestone | Included / additional | Approved funding source | Maximum YES | Evidence and acceptance criteria |
| --- | --- | --- | --- | --- | ---: | --- |
| | | | | | | |

Year-one ceiling is 3,000,000 YES from the giveaway allocation; proposed first-90-day ceiling is 750,000 YES. These are network-wide ceilings, not a provider entitlement. Divide any reservation crossing day 90 into separate periods. All rates are agreed in YES; no fixed fiat equivalent, market liquidity or price is guaranteed. The selected native transaction-fee allocation is 60% validators and delegators, 20% infrastructure and 20% treasury; the separate annual validator issuance reserve and platform service fee remain unchanged. The infrastructure fee share requires verified activation and is not a guaranteed award. Identify the approved funding source for each compensated period; no duplicate compensation for included work or overlapping fee-funded work. Any out-of-scope expense, including counterparty gas and increased traffic, requires explicit prior approval and identified funding.

### Year-one network-wide giveaway budget planning allocation

The following service envelopes are planning ceilings, not individual fee awards or entitlements. The first-90-day ceiling is a proposed authorization envelope. Actual commitments require agreed service scope, available released funds and recorded reservations; reallocation is by documented approval without increasing the overall ceiling.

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

### Technical service requirements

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

### Acceptance and payment

1. Record signed agreement reference, provider, unique service identifier, period, recipient, scope, evidence criteria, and maximum compensation in the private ledger. Confirm actual available released giveaway funds or collected, uncommitted infrastructure fee proceeds separately before reservation; no unfunded commitment.
2. Review independently collected evidence against agreed criteria. Define partial performance/proration, allowed maintenance windows, disputed results and reviewer before work starts. No automatic forfeiture of already earned amounts. A cancelled unearned commitment may release its ceiling.
3. Authorize only accepted earned YES within the reserved ceiling. Pay using separately controlled treasury signing. For the giveaway allocation, use an approved treasury transfer. For the collected fee reserve, use only the verified, activated native award payment route linked to the unique accepted award digest. The private ledger records evidence and payments and cannot initiate transfers or verify chain finality automatically.
4. Reconcile the actual finalized transaction with approved sender, recipient, amount, chain and award identifier. Record transaction hash and review evidence. Use a separate transfer per award under the initial ledger; no hash reuse. Do not mark unpaid or unfinalized awards paid.
5. Earned YES belongs to the provider. Eligible supported validators may elect to apply their own liquid YES to signed voluntary buyout, subject to actual remaining principal, slashing, unbonding and transaction rules. It is not an automatic bond or promise of governance weight.

### Amendments and termination

Record the agreed scope changes, service failure notices, cure periods, termination, final verified awards, confidential data handling, taxes, regulatory eligibility, liability, dispute resolution and applicable law through this schedule and Schedule A. The relevant scope and financial terms apply only when approved and funded. Infrastructure termination is distinct from protocol-owned delegation recovery. No agreement may grant custody of another party's keys or override consensus rules. Review legal and technical terms before execution.

| Signature | Date |
| --- | --- |
| Yokefellow authorized representative | |
| Provider authorized representative | |


## Schedule C — release and verification conditions

- Preserve supply and treasury issuance accounting; no extra minting for admission or recovery.
- Test voluntary exit, inactivity and permanent disqualification paths; partial/full replacement, slashing before and during unbonding, failed bond/withdrawal, duplicate and replayed settlement, reward accrual at exit, restarts, unauthorized messages and cross-operator isolation.
- Test later admission, caps, duplicate identities, existing stake and governance exclusion, and ensure ordinary public delegation rights unchanged.
- Verify released giveaway budget accounting, capped reservations, unique service-period awards, evidence approval, duplicate prevention, payment reconciliation and signed voluntary buyout on the approved release. Test slashed principal caps and excess awards; reconcile actual matured principal independently. Test infrastructure fee accounting conservation, zero-fee periods, missing/failed service evidence, overlapping services, rounding and unauthorized payouts before changing fee routing.
- Verify final production release, actual funded initialization, signed gentxs and live independent rehearsal. This is not an independent security audit.

