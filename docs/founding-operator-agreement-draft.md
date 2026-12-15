# Founding operator agreement and onboarding — working draft (2026-12-15)

**For review only. Not an offer, signed agreement, funding commitment, final allocation, or authorization to launch.** The release candidate, actual genesis, executed agreement, and agreed service schedules must match before permanent network startup. Private operator information and negotiated costs do not belong in this public repository.

## 1. Parties and scope

Yokefellow Inc. and the independently controlled operator identified in a signed operator schedule. The operator controls its own validator, signing keys, staking wallet, staff and infrastructure. Participation is conditional on verification, readiness and explicit founding selection. Acceptance for technical onboarding alone is not a founding seat. No exclusivity or guaranteed active-set position; normal stake-weighted consensus applies.

## 2. Proposed founding allocation (existing candidate)

- Up to eleven independent supported operators, plus one separate company-owned validator.
- Each supported operator: 1 YES operator-owned self-bond, 999,999 YES protocol-owned delegation and 10 YES liquid operating balance. Proposed initial total bond: 1,000,000 YES. Company self-bond: 1,000,000 YES; no company buyout.
- Initial commission 10%, maximum 20%, maximum daily change one percentage point; minimum self-delegation 1 YES. Review a self-bond buffer before final approval.
- The founding delegation is not a gift, personal debt, cash loan or operator-owned balance; custody belongs to the dedicated protocol module. No discretionary wallet withdrawal, minting, or burning privilege. Funding is credited against existing first-year treasury issuance.
- No promise of minimum return, YES price, liquidity, fixed USDT payment, reimbursement or duration of buyout.

## 3. Rewards, ownership and governance

Normal commission applies first. The actual net YES rewards attributable to the program delegation are divided equally: operator compensation and operator-owned replacement stake. Matching program principal can begin unbonding only after successful replacement bonding, using actual stake shares and integer rounding. Standard unbonding and slashing apply. Other personal rewards and third-party commissions are not subject to the mandatory split. Voluntary operator-funded replacement is available in the candidate. Verified infrastructure awards from the existing giveaway allocation may be paid to the operator's own wallet and, at the operator's election, applied to voluntary buyout. Awards are compensation for completed contributions, not a transfer of protocol delegation or a grant of governance votes. Governance eligibility follows actual operator-owned bonding. Operator-owned stake remains the operator's property, subject to chain staking rules. No extra lockup or compulsory personal contribution is proposed here.

Protocol-owned program delegations have consensus and reward weight but are excluded from governance vote weight and quorum under rc.2. Operator-owned replacement and ordinary eligible bonded stake follow normal Cosmos rules. Initial governance concentration, including company-owned stake, must be disclosed; governance-controlled upgrades remain possible.

### 3.1 Future platform Congress representation

Validator and infrastructure service-provider roles are to receive qualification-based representation in the future platform Congress. See the [representation design](platform-congress-infrastructure-representation.md). This is separate from native consensus and bonded-YES governance, does not guarantee an individual appointment or election, and creates no present legislative authority. The existing bicameral chamber sizes, one-seat-one-vote rule, verified electorate, constitutional activation gates and qualification requirements remain applicable. No admission, delegation, buyout, infrastructure award or service contract automatically confers congressional office.

## 4. Slashing and operator duties

The chain may slash bonded stake and applicable unbonding stake, and jail or tombstone validators under the staking and slashing rules. This can reduce both operator-owned stake and the program's principal; actual slash-adjusted balances govern settlement. Operators are responsible for secure key custody, independent signing, avoiding double-signing, uptime, monitoring, timely upgrades, incident notification and safe recovery. Never share a signing key or launch two signers using the same key. Yokefellow is responsible for accurate release coordination and its own infrastructure and custody.

Proposed commercial treatment: no automatic personal debt or obligation to restore slashed program principal merely because a protocol penalty occurred. No automatic treasury replenishment of losses. A separate review is required for intentional misconduct, fraud or material breach; any liability, remedies and dispute terms must be expressly agreed in the signed contract. Exact slashing parameters and unbonding duration must be copied from the verified final genesis into the signed technical schedule, not inferred from SDK defaults.

## 5. Departure, recovery and later admission — proposed changes, NOT available in rc.2

Operators may voluntarily exit the support arrangement at any time with no compulsory service period, and may continue validating on their own stake. Recover supported capital after 14 consecutive days of verified inactivity followed by a recorded 7-day notice and cure period, or earlier for verified permanent disqualification. Ordinary temporary jail does not by itself authorize recall. Settle actual outstanding net rewards under the existing 50/50 rule where safe and technically possible; if permanent disqualification prevents replacement bonding, pay that portion to the operator in liquid YES. Cap replacement by remaining eligible principal and avoid duplicate release. Recover only remaining program-owned shares through standard unbonding and slashing; never seize operator-owned or public stake. Return actual matured principal to the authorized treasury for reconciled reuse. No unilateral operator access to program principal. Exact authorization interfaces, evidence, notice enforcement, review procedures and inactive-exit implementation remain pending. No claim that the exit transaction is available in rc.2.

Post-genesis standard supported total bond is 100,000 YES (1 YES self-bond plus 99,999 YES protocol delegation for a minimum-self-bond validator). The initial revolving treasury allocation is 1,000,000 YES, separate from giveaway-funded infrastructure compensation, supplemented by recovered principal and explicitly authorized future treasury contributions. Hybrid admission begins with Yokefellow authorization of its own funded allocations, with separately authorized governance allocations as the network matures. No extra issuance or guaranteed seat; admission requires verified independence, consent, available funding and tested native operations. Former operators may reapply following fresh review; voluntary departure alone is not disqualifying. Reserve and later applicants must not enter the genesis roster by virtue of acceptance alone. See [lifecycle policy](validator-independence-lifecycle.md).

## 6. Optional infrastructure schedule

Core validator operations are distinct from optional public services. Each operator and Yokefellow must agree a written schedule specifying public endpoints/service types, availability target, capacity and traffic assumptions, monitoring, data retention, security/rate limits, incident contacts, dependencies, start date and termination. Priority for launch review: protected validator networking; independent public RPC/API; reliable explorer/indexing and state sync. Snapshots, IBC relaying and other services may be staged according to demand. Public endpoints must not expose the validator signer or privileged administration.

Record whether each service is included in the founding arrangement, separately compensated, or not committed. No fixed fiat or token payment is implied. A proposed infrastructure pool may be carved from the existing 80% transaction-fee validator/delegator allocation; the 20% treasury fee share and separate 5% annual issuance allocation for validators would remain unchanged. The pool percentage, eligible services, availability evidence, distribution formula, accounting and missed-service handling are undecided. No fee routing change is authorized by this draft. Disclose and agree any effect on existing validator/delegator rewards before activation. Prefer objective service verification and a capped budget over paying for unverified capacity; never pay twice for a service covered by another commitment unless expressly agreed.

### 6.1 Giveaway-funded contribution rewards — year-one planning ceiling selected

Use a capped portion of the planned giveaway share of existing treasury issuance to compensate verified infrastructure and other ecosystem contributions, including founding and later supported operators. This is distinct from the reusable delegation principal and the proposed operating fee pool. No change to issuance, no fixed fiat guarantee, and no commitment against unreleased supply. The year-one planning ceiling is 3,000,000 YES, carved from the proposed giveaway allocation; see the [infrastructure contribution budget](infrastructure-contribution-budget.md) for proposed service envelopes and first 90-day limit. Service-specific YES rates, actual commitments and funding availability require approval before any service is commissioned. Any budget reserved for this program reduces the giveaway balance available for other purposes.

For each service, agree a YES-denominated award ceiling, covered period or milestone, acceptance evidence, recipient wallet, payout cadence, and whether the service is already included in the founding arrangement. Pay only accepted services from available, released and reserved giveaway balances. Record a unique service/period identifier, independent evidence or reviewed acceptance, approved amount, payment transaction and disposition; prevent duplicate claims and payment from both fee and giveaway budgets for the same covered work. Unused reservations return to the available giveaway budget. A missed service does not confiscate previously earned awards or operator-owned stake; handle disputes and breach under the written schedule.

Operators may retain earned liquid YES or voluntarily apply it to buyout using the existing signed operator authorization. Do not automatically sign or spend for an operator. Buyout is limited to actual slash-adjusted supported principal, successful bonding, applicable unbonding limits and ordinary staking rules. If the award exceeds remaining supported principal, the excess remains operator-owned. Matching released protocol principal returns to the authorized treasury after unbonding, less actual losses; it is not counted as fresh giveaway budget or immediately available cash. Later redeployment is governed by the separately accounted 1,000,000 YES initial revolving allocation plus authorized funding and actual recovered principal; no duplicate credits. No guarantee of unchanged consensus power during intervening staking changes.

For example, a validator with 1 YES self-bond and 99,999 YES program delegation receives a verified 20,000 YES award from the giveaway balance and voluntarily bonds it through buyout. Subject to successful settlement and no slashing or rounding loss, the validator then has 20,001 YES operator-owned bonded and 79,999 YES protocol-owned bonded, with 20,000 YES program principal in unbonding. Total bonded stake remains 100,000 YES and eligible operator-owned governance weight increases to 20,001 YES. The 100,000 YES standard support level is selected; the 20,000 YES infrastructure award is illustrative only.

Launch implementation may use a private reviewed service ledger, existing treasury transfers and the rc.2 voluntary buyout path, subject to production verification. Automated service verification or payout, direct principal ownership conversion, new post-genesis admission, and fee-pool routing are separate implementation work and must not be represented as available. Publish aggregate budget and payment accounting without disclosing private operational details.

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

## 9. Signed schedules and remaining legal review

Complete the operator legal name, authorized signatories, independent-control disclosures, public validator identity, actual allocation, final protocol parameters, signed service commitments, compensation, departure/recovery, notices, effective date, amendment and termination procedures. Review confidentiality, data handling, regulatory eligibility, applicable law, dispute resolution, liability, tax and contractual remedies with qualified counsel before execution. The approved protocol and signed agreement must not contradict each other. Neither party is authorized to start or fund a permanent validator by this unsigned draft.

## Implementation gates

- Preserve supply and treasury issuance accounting; no extra minting for admission or recovery.
- Test voluntary exit, inactivity and permanent disqualification paths; partial/full replacement, slashing before and during unbonding, failed bond/withdrawal, duplicate and replayed settlement, reward accrual at exit, restarts, unauthorized messages and cross-operator isolation.
- Test later admission, caps, duplicate identities, existing stake and governance exclusion, and ensure ordinary public delegation rights unchanged.
- Verify released giveaway budget accounting, capped reservations, unique service-period awards, evidence approval, duplicate prevention, payment reconciliation and signed voluntary buyout on the approved release. Test slashed principal caps and excess awards; reconcile actual matured principal independently. Test infrastructure fee accounting conservation, zero-fee periods, missing/failed service evidence, overlapping services, rounding and unauthorized payouts before changing fee routing.
- Verify final production release, actual funded initialization, signed gentxs and live independent rehearsal. This is not an independent security audit.
