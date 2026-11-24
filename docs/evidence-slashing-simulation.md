# Yokefellow committee research — ELO, collateral cooldown and malicious slashing

**Offline research only.** The model in `scripts/evidence_slashing_sim.py` is a simulator, not a change to CometBFT, Cosmos staking, the native YES money supply, or the running `yokefellow-dev-1` devnet.

## Agreed division of responsibilities

- **ELO / evidence-backed reputation** places an operator in a committee-selection bracket. Reliability evidence affects their score and classification; ELO is not a multiplier for consensus voting power.
- **Available X-YES assignment collateral** is the practical eligibility gate. Each eligible identity can receive at most one seat in a committee even with multiple bonds.
- **Successful assignment:** its committed bond is held through the standard `U`-epoch evidence-liability window, then may fund another assignment. Another independent unlocked commitment may support work sooner.
- **Missed assignment:** its committed bond is locked **longer** than the standard evidence window, slowing its availability for future assignments. Consecutive misses increase the added cooldown, capped by a configurable limit. A subsequent success resets the streak for *future* assignments; it does not immediately unlock previously delayed collateral.
- **Missed duties can incur limited performance charges, but do not trigger full malicious confiscation or separately ban an operator.** They still harm the chain, so the resulting cooldown reduces the operator's opportunities to receive new work and earn rewards. Observations also affect reputation.
- **Only adjudicated, proven malicious protocol violations** can seize collateral and disqualify the responsible identity. The two experimental categories are provable equivocation (double-signing) and *proven fraudulent independent-identity attestation*. Unverified suspicions, shared hosting, or missed votes are not sufficient.
- **100% of the offending operator's pledged YES collateral is confiscated by default**, including other locked commitments and unlocked-but-still-pledged commitments—not only the action's bond. Funds in the user's unrelated wallet, unpledged YES, and collateral of other operators are outside the confiscation scope.
- **A timely claim freezes every pledged bond belonging to the accused operator until the finding is resolved.** Rejected or superseded claims release their evidence holds; independently established linked-identity fraud can implicate other registered operators only with adequate evidence.
- **Seized YES is moved to an illustrative network security fund, never burned or reissued.** Model accounting checks original bonded YES = remaining bond principal + seized YES.

The cooldown is what regulates repeated participation. There is no additional "eligible in 40% of lotteries" throttle or separate downtime-based suspension.

### Critical distinction: collateral release versus evidence liability

Each assigned commitment tracks two independent deadlines:

| Field | Purpose |
|---|---|
| `liability_until` | End of the standard misconduct-evidence filing window, `assignment epoch + U + 1` |
| `lock_until` | Earliest time that particular bond can be reused; standard evidence lock **plus** any performance cooldown |
| `pending` | An outstanding timely challenge freezes *all* the accused operator's pledged bonds until verdict |

Extending `lock_until` for poor performance **does not silently extend `liability_until`** for malicious-proof claims. An accusation detected after the liability deadline is marked expired in this simplified model, even if the performance cooldown remains longer. A timely challenge can hold collateral beyond either scheduled date while it is adjudicated.

The simulated evidence pipeline is observation -> detection -> challenge -> assumed valid/invalid adjudication -> possible malicious slash. **Actual cryptographic verification, appeal rights, identity proofs, and decentralized adjudication remain unimplemented.**

## Experimental cooldown function

For `n` consecutive missed assigned duties, extra lock time is:

```text
extra_epochs = min(max_cooldown, base_cooldown * 2^(n - 1))
lock_until  = max(lock_until, liability_until + extra_epochs)
```

Illustrative defaults: `base_cooldown = 2`, `max_cooldown = 16` epochs. The first through fifth misses add **2, 4, 8, 16, 16** epochs. They do **not** deduct YES.

This exponential curve is a tunable test assumption, **not approved chain policy**. Future research should compare gradual, capped, and reliability-window formulas without making home operators economically vulnerable to occasional network failures.

## Run from WSL

```bash
cd /mnt/c/Users/spyok/YokefellowChain
git switch work/chain-devnet-foundation
git pull --ff-only
python3 -m unittest discover -s scripts -p 'test_evidence_slashing_sim.py' -v
```

Compare the **same attacker identities and YES collateral** with ordinary collateral recycling versus performance cooldown:

```bash
python3 scripts/evidence_slashing_sim.py --attack-mode withhold --cooldown-mode static
python3 scripts/evidence_slashing_sim.py --attack-mode withhold --cooldown-mode performance
```

Both runs use default `--identity-proof-fraction 0`. Neither can fully confiscate an operator's collateral solely for withholding votes. Set `--miss-penalty-multiplier 0` on both to reproduce cooldown-only economics. The `--cooldown-mode static` flag is a research control case, not the preferred Yokefellow design.

Compare different cooldown strengths:

```bash
python3 scripts/evidence_slashing_sim.py --miss-cooldown-base 1 --miss-cooldown-cap 8
python3 scripts/evidence_slashing_sim.py --miss-cooldown-base 2 --miss-cooldown-cap 16
python3 scripts/evidence_slashing_sim.py --miss-cooldown-base 4 --miss-cooldown-cap 32
```

Proven malicious violations still have distinct consequences. Compare two **research scenarios with the same starting collateral** to isolate the difference between the old, single-assignment seizure and the new operator-wide confiscation:

```bash
python3 scripts/evidence_slashing_sim.py --attacker-aliases 1 --attack-mode equivocate --slash-scope assignment
python3 scripts/evidence_slashing_sim.py --attacker-aliases 1 --attack-mode equivocate --slash-scope operator
```

`operator` is the new default and intended research policy; `assignment` is kept **only as a historical experimental control**. Each controller has four bonds when `--attacker-aliases 1`, so the scope difference is visible. With four aliases, each alias has one bond, and confiscating all bonds of the proven identity does **not** confiscate other aliases without proof they share responsibility.

```bash
python3 scripts/evidence_slashing_sim.py --attack-mode equivocate --enforcement on
python3 scripts/evidence_slashing_sim.py --attack-mode equivocate --enforcement off
```

Here `--enforcement off` disables **malicious-evidence seizures and identity-fraud claims only**. Performance cooldown stays active unless you separately set `--cooldown-mode static`.

Optional idealized identity-fraud evidence stress test:

```bash
python3 scripts/evidence_slashing_sim.py --attacker-aliases 4 --identity-proof-fraction 1
```

**Warning:** `--identity-proof-fraction 1` assumes perfect external evidence of false identity attestations. The simulator does not actually discover controller identity; ELO, shared IPs, or similar hardware cannot prove common control.

The JSON reports `miss_cooldowns_extended`, `additional_lock_epochs`, `post_attack_stall_rate`, `post_attack_exposure_rate`, `claims_submitted`, `claims_superseded`, `bonds_fully_seized`, `operators_disqualified`, `upheld_equivocations`, `upheld_false_attestations`, and `cumulative_seized_across_trials`.

**Do not use previously documented percentage results for the former missed-duty slashing model:** that model has been deliberately replaced. Rerun comparable scenarios with this revised policy before drawing quantitative conclusions.

## Security assumptions and limitations

1. Ratings use an illustrative Wilson confidence, recency and experience formula with **seeded operator histories**, not verified lifetimes or a certified ELO system. The ELO bracket approach still needs adversarial evaluation.
2. The committee is sampled using seeded Python PRNG, not unpredictable, bias-resistant on-chain randomness. Foundation seats, committee sizes and quotas are research parameters.
3. The visible operator-controller labels and hosting-provider groups are simulated metadata. Real-world Sybil resistance, fabricated reputation histories, and hidden coordination remain open problems.
4. Withholding may be malicious in intent but is **not cryptographic proof of malicious protocol conduct**. Full malicious confiscation requires qualifying evidence. Limited missed-duty charges are separately assessed on observable failure, not motive.
5. Longer cooldowns could reduce available validator numbers and liveness, particularly for honest home computers. Analyze shortage and correlated outages in addition to attack rates.
6. **Collateral custody and withdrawal are not implemented.** This simulator assumes pledged YES stays registered even when a commitment is available to be reassigned. A real chain needs enforceable exit notice/unbonding, evidence-tail liability, valid challenge holds, and protection against stake being withdrawn/redelegated before a verdict. Confiscation cannot seize already-unpledged wallet funds merely by assertion.
7. Actual YES bond amounts, full-seizure scope, evidence windows, fraud rules, exclusions for unrelated delegators and users, appeal rights and collateral custody require a consensus specification and independent security review. Full operator confiscation is a Yokefellow research proposal, not a default Cosmos SDK behavior.
8. All work here is offline. No live deposits, YES issuance, YES burning, transfers, validator set changes or node configuration changes are performed.

## Three-reward performance charge

The default `--miss-penalty-multiplier 3` charges 3 YES per missed duty at a 1 YES reward rate. There is no reward for that missed duty. By default `--penalty-scope stall` charges only operators who miss a duty in a stalled epoch; successful voters are not charged. `--penalty-scope miss` tests charging every miss. Each assignment bond has an experimental additional 12 YES performance reserve (`--performance-reserve-yes 12`), pooled within its operator. The base bond is not reduced by these limited charges. Rewards restore the reserve before becoming unpledged earnings; accumulated earnings are automatically repledged to cover reserve losses. Once the reserve cannot cover a charge, additional funding or earnings from other work are needed; external funding and other work are not modeled. Full malicious confiscation includes the pledged reserve. Rewards are prefunded, charges and seizures transfer to security-fund ledgers, and conservation is asserted.

Compare otherwise identical scenarios:

```bash
python3 scripts/evidence_slashing_sim.py --attack-mode withhold --attack-strategy quorum --miss-penalty-multiplier 0
python3 scripts/evidence_slashing_sim.py --attack-mode withhold --attack-strategy quorum --miss-penalty-multiplier 3
```

The new output separates attacker and honest fines, rewards, and attacker net earnings. `conflicting_quorum_capacity_epochs` counts committees with sufficient adversarial overlap for two conflicting strict quorum certificates (a necessary capacity condition, not an executed safety attack). `attacker_only_quorum_capacity_epochs` counts committees where adversaries alone have enough seats for a quorum. Neither metric establishes acceptance of invalid transactions. Charge attribution and eventual settlement after a stalled epoch are abstract assumptions of the simulator.
