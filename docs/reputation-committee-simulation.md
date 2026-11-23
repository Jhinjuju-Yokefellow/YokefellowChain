# Reputation-stratified committee simulation (research v2)

**Non-production, no chain writes.** This is the second, independent research model under \`scripts/reputation_committee_sim.py\`. The earlier \`validator_lottery_sim.py\` remains intact for side-by-side baseline comparison. Neither model changes the existing Cosmos EVM/CometBFT consensus, native YES, validator set, stake, wallets or running devnet.

## What it models

The earlier four *static* ELO categories are now **dynamic evidence-based qualification bands** (provisional, developing, established, veteran). Within a single operator reputation record the model measures:

- Number of **assigned** duties, success count and missed duties.
- Wilson 95% lower confidence bound on demonstrated success; two wins cannot claim perfect reliability.
- Recent successful-duty fraction (last 20), long-term log-scaled experience, missed-duty penalties, and inactivity-related rating decay.
- Cryptographically provable **equivocation** as a separate category; simulated detection excludes a validator even if it was previously a veteran. Mere downtime is not represented as proof of cheating.
- Explicit limits on low-confidence and provisional seats, independent of general band quotas.

The rating is an **illustrative deterministic evidence score**, NOT a formally tested Elo, Glicko, Bayesian reputation system or safe consensus oracle. No rating can prove operator independence. All observations are assumed correctly reported by a hypothetical objective evidence system; actually verifying and authenticating evidence is future protocol work.

### Committee formation

- Fixed number of company-reserved validator seats (default four of 20, a **research illustration**, not launch policy).
- Four public reputation-band quotas; each band draws randomly from eligible unlocked operators.
- One selected identity per committee; at most one public seat per *known* controlling operator when \`--identity-controls known\` is chosen.
- An additional per-host-group seat cap, and caps for low-confidence and provisional reputations.
- If a bracket cannot fill, remaining seats are attempted from eligible other brackets **without loosening caps**. Safety-related constraints can leave a committee undersized; measure the resulting liveness risk.
- Each accepted service assignment locks an independent X-YES collateral commitment for the service epoch and the following evidence epochs. Operators with another unlocked commitment can serve in subsequent epochs. More commitments never grant additional votes to one identity *in the same committee*.
- Selected honest signers succeed with configured uptime probability. Coordinated attacking operators first behave normally, then from \`--attack-at-epoch\` either all **withhold** or (for a separate simulated scenario) **equivocate**, triggering presumed immediate, objective detection and exclusion. The code does not actually slash or verify evidence.
- All selection randomness is Python seeded PRNG for reproducibility, **not a secure verifiable on-chain random draw**.

### Important limits

**Known identity is an assumption, not a feature implemented by ELO.** In \`--identity-controls known\` mode the scheduler receives correct hidden common-control labels. In \`hidden\` mode it cannot detect attacker aliases and treats distinct IDs as distinct entities. Neither the real network nor the current app possesses a general reliable way of proving that two anonymous validators are independently controlled. Network/host labels are also illustrative: cloud providers, IPs and device fingerprints can be spoofed or shared by honest operators.

Initial reputation histories are synthetic, with 2, 18, 65 and 180 successful duties, seeded across four groups. It therefore assumes that long-con adversaries already earned corresponding work histories. It does **not** yet model the cost and elapsed real time of creating those histories, nor a real entry/qualification system. It measures a hypothetical later attack, not a guaranteed real-world attack rate.

Emitted YES rewards are simply budget estimates; no minting, transfers, fee accounting, economic optimization, real stake slashing, appeals or review windows are performed. One malicious signature does not automatically prove that a real chain can detect all types of attacks or remain safe. The >1/3 exposure metric describes committee composition, not an observed chain safety violation.

Other unmodeled threats: adaptive adversary selection, attacks on randomness, network partitions, correlated outages, bribery, hidden common control, shared cloud concentration, chain reorgs and delayed evidence.

## Run locally

Python 3.10+ (standard library only), in the repository root:

\`\`\`bash
git switch work/chain-devnet-foundation
git pull --ff-only
python3 -m unittest discover -s scripts -p 'test_reputation_committee_sim.py' -v
python3 scripts/reputation_committee_sim.py --attacker-aliases 1
python3 scripts/reputation_committee_sim.py --attacker-aliases 4
\`\`\`

**Fixed adversarial budget**: default 3 attacker controllers *per initial band* x 4 bands x 4 collateral commitments/controller = 48 test-only bond commitments, regardless of whether each controller uses 1 or 4 aliases. The default company allocation is 4/20 seats. Each trial runs 60 simulated epochs, with a coordinated long-con attack starting at epoch 20. The public quotas are 4+4+4+4. The exact X YES amount and reward amounts are illustrative, not locked monetary policy.

Run the *same four-alias attack* with and without perfect controller recognition:

\`\`\`bash
python3 scripts/reputation_committee_sim.py --attacker-aliases 4 --identity-controls hidden
python3 scripts/reputation_committee_sim.py --attacker-aliases 4 --identity-controls known
\`\`\`

Compare the JSON fields:
- \`collateral.adversary_bonds\`: confirms fixed total adversarial stake.
- \`metrics.post_activation_exposure_rate\`: proportion of attack-phase epochs with >1/3 adversarial seats, assuming the planned committee size.
- \`metrics.post_activation_stall_rate\`: fraction of attack-phase epochs with fewer than >2/3 success votes.
- \`metrics.undersized_epoch_rate\`: how often caps or lack of eligible participants leave seats unfilled.
- \`metrics.selected_by_reputation_group\`: actual band selections, which can differ from quota targets when substitution is necessary.

Try simulated consensus signing misconduct versus withholding:

\`\`\`bash
python3 scripts/reputation_committee_sim.py --attack-mode withhold
python3 scripts/reputation_committee_sim.py --attack-mode equivocate
\`\`\`

The second variant **assumes** equivocation is detected immediately and permanently suspends that operator. This assumption is unrealistically favorable unless a real evidence handling, challenge, slashing and safety design is implemented.

To simulate a purely founding Yokefellow committee (not the eventual public quotas):

\`\`\`bash
python3 scripts/reputation_committee_sim.py --seats 4 --foundation-seats 4
\`\`\`

## Exit criteria before integrating any of this into consensus

1. Formalize verifiable evidence types, honest missed-duty attribution, privacy/appeals and challenge adjudication.
2. Specify an auditable rating formula and cross-class reputation accounting; simulate ratings from **zero historical experience**, rather than only seeded histories.
3. Model attacker incentives and capital spent earning veteran histories, long-con attacks, hidden common control, Sybil flooding and double-sign evidence delayed beyond an epoch.
4. Stress-test the founder percentage as it falls and independently operated validator admission rises. Reserve seats by constitutional constraints, not arbitrary admin decisions.
5. Stress correlated hosting/network failures and incomplete committees. Check BFT requirements and real CometBFT validator-set update rules.
6. Only then build a production-grade, verifiable random selection mechanism, staking escrow/slashing and protocol code; audit before public operation.

This is a **falsification tool**, not evidence that the proposed committee selection is secure.
