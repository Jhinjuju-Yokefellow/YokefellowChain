# Yokefellow committee research — ELO, collateral cooldown and malicious slashing

**Offline research only.** The model in `scripts/evidence_slashing_sim.py` is a simulator, not a change to CometBFT, Cosmos staking, the native YES money supply, or the running `yokefellow-dev-1` devnet.

## Agreed division of responsibilities

- **ELO / evidence-backed reputation** places an operator in a committee-selection bracket. Reliability evidence affects their score and classification; ELO is not a multiplier for consensus voting power.
- **Available X-YES assignment collateral** is the practical eligibility gate. Each eligible identity can receive at most one seat in a committee even with multiple bonds.
- **Successful assignment:** its committed bond is held through the standard `U`-epoch evidence-liability window, then may fund another assignment. Another independent unlocked commitment may support work sooner.
- **Missed assignment:** its committed bond is locked **longer** than the standard evidence window, slowing its availability for future assignments. Consecutive misses increase the added cooldown, capped by a configurable limit. A subsequent success resets the streak for *future* assignments; it does not immediately unlock previously delayed collateral.
- **Missed duties, poor connections, and equipment failures never directly slash YES or separately ban an operator.** They still harm the chain, so the resulting cooldown reduces the operator's opportunities to receive new work and earn rewards. Observations also affect reputation.
- **Only adjudicated, proven malicious protocol violations** can seize collateral and disqualify the responsible identity. The two experimental categories are provable equivocation (double-signing) and *proven fraudulent independent-identity attestation*. Unverified suspicions, shared hosting, or missed votes are not sufficient.
- **Seized YES is moved to an illustrative network security fund, never burned or reissued.** Model accounting checks original bonded YES = remaining bond principal + seized YES.

The cooldown is what regulates repeated participation. There is no additional "eligible in 40% of lotteries" throttle or separate downtime-based suspension.

### Critical distinction: collateral release versus evidence liability

Each assigned commitment tracks two independent deadlines:

| Field | Purpose |
|---|---|
| `liability_until` | End of the standard misconduct-evidence filing window, `assignment epoch + U + 1` |
| `lock_until` | Earliest time that particular bond can be reused; standard evidence lock **plus** any performance cooldown |
| `pending` | An outstanding timely challenge still freezes collateral until a verdict |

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

Both runs use default `--identity-proof-fraction 0`. Neither can seize collateral solely for withholding votes. The `--cooldown-mode static` flag is a research control case, not the preferred Yokefellow design.

Compare different cooldown strengths:

```bash
python3 scripts/evidence_slashing_sim.py --miss-cooldown-base 1 --miss-cooldown-cap 8
python3 scripts/evidence_slashing_sim.py --miss-cooldown-base 2 --miss-cooldown-cap 16
python3 scripts/evidence_slashing_sim.py --miss-cooldown-base 4 --miss-cooldown-cap 32
```

Proven malicious violations still have distinct consequences:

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

The JSON reports `miss_cooldowns_extended`, `additional_lock_epochs`, `post_attack_stall_rate`, `post_attack_exposure_rate`, `claims_submitted`, `upheld_equivocations`, `upheld_false_attestations`, and `cumulative_seized_across_trials`.

**Do not use previously documented percentage results for the former missed-duty slashing model:** that model has been deliberately replaced. Rerun comparable scenarios with this revised policy before drawing quantitative conclusions.

## Security assumptions and limitations

1. Ratings use an illustrative Wilson confidence, recency and experience formula with **seeded operator histories**, not verified lifetimes or a certified ELO system. The ELO bracket approach still needs adversarial evaluation.
2. The committee is sampled using seeded Python PRNG, not unpredictable, bias-resistant on-chain randomness. Foundation seats, committee sizes and quotas are research parameters.
3. The visible operator-controller labels and hosting-provider groups are simulated metadata. Real-world Sybil resistance, fabricated reputation histories, and hidden coordination remain open problems.
4. Withholding may be malicious in intent but is **not cryptographic proof of malicious protocol conduct**. No slash occurs without qualifying evidence. This deliberately favors avoiding wrongful confiscation over recovering economic damage from an undetectable attacker.
5. Longer cooldowns could reduce available validator numbers and liveness, particularly for honest home computers. Analyze shortage and correlated outages in addition to attack rates.
6. Actual penalty percentages, YES amounts, evidence windows, fraud rules, collateral custody and dispute resolution require explicit agreement, protocol design and independent security review.
7. All work here is offline. No live deposits, YES issuance, YES burning, transfers, validator set changes or node configuration changes are performed.
