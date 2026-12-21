# Validator Independence Program lifecycle — RC4 candidate

The RC4 candidate retains the restricted, fixed `yokefellow_founding` module. It is for isolated rehearsal only. See the [native interface](validator-independence-native-candidate.md) for exact signed transaction formats, typed governance admission and read-only status; see the [rehearsal guide](validator-independence-rehearsal.md) for acceptance tests.

## Funding and admission

- Genesis: 4–19 independent supported validators and one separate company validator. Each supported validator has 1 YES operator-owned self-bond and 749,999 YES program-owned delegation. The company self-bonds 750,000 YES. No guaranteed active-set seat, extra issuance, or universal million-YES minimum.
- Standard subsequent supported position: 75,000 YES total, including at least 1 YES operator-owned self-delegation. Amount is based on actual owned bond; do not displace ordinary public delegations. Treasury may seed the revolving reserve with 1,000,000 YES of existing issued funds, with separately authorized additional contributions and recovered capital.
- Treasury admission requires operator-signed exact amount, unique request, pool and expiry plus treasury authorization. Governance admission uses operator consent and execution of the registered typed proposal against a separately funded governance reserve. Admission requires a verified independent operator, live eligible self-bond and actual available funds; no automatic entitlement.
- Ordinary transfers to the no-signer module are blocked. Explicit funding uses the scoped protocol interface. Actual matured principal is credited into its originating pool, not minted or paid into an unrestricted wallet. Neither authority may spend the other's pool. No automatic slashing-loss replacement.
- Program stake carries consensus and staking reward weight but is excluded from native governance votes and quorum. Other eligible stake follows ordinary Cosmos governance.

## Settlement, departure and recovery

- Standard commission is applied before the 50/50 net program reward split: half operator compensation, half operator-owned replacement bonded stake. Matching principal can unbond only after successful replacement bonding; standard slashing and unbonding apply. Personal and ordinary third-party stake remain separate. Signed voluntary buyout is supported.
- Operator may sign departure at any time. Freeze new program buyouts during exit, honor final actual net rewards where safe, then recover only remaining program shares. Temporary keeper failures are retried; if permanent tombstoning precludes safe replacement, the replacement reward portion is paid liquid. Operator-owned and third-party stake are not seized.
- Abandonment predicate: 14 observed days of continuous jailing on a progressing chain, followed by delivery and recording of treasury-signed notice, and 7 additional observed days to cure. Chain gaps exceeding 60 seconds do not advance the clock. Recovery clears the clock and notice. Ordinary transient jail or active-set ranking alone does not justify recovery. Verified tombstoning permits earlier recovery. Notice digest is not proof of actual notice delivery.
- Actual keeper maturity events and slash-adjusted amounts determine released capital. Pending unbonding is not spendable; duplicate credit and inappropriate nominal replacement are prohibited. Closed generations retain history. Former operators may apply again after review.

## Verification and ongoing limits

Historical [RC3 offline verification](https://github.com/Jhinjuju-Yokefellow/YokefellowChain/actions/runs/49672449314) passed at source `b0b0bd0dd8c8169520a1b1a7fd9d83a8d83e7e92`. Evidence covers policy, eight genesis configurations, executable build, keeper and signed transaction regression fixtures and installer tests. Independent consensus, correlated failure domains, live operational custody, actual longer-period notice, and permanent authorization remain separate acceptance gates. No independent security audit or permanent genesis is implied.
