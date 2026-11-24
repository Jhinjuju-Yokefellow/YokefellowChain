# Coordinated withholding and long-con ELO attacks (offline research)

This research mode uses the existing `scripts/evidence_slashing_sim.py` and preserves the approved model:

- ELO and verified service history sort participants into reputation qualification bands.
- **Unlocked, sufficient, per-assignment YES collateral controls lottery eligibility**. Reliable performance releases collateral normally; missed duty lengthens the bond's cooldown.
- Missed voting is never proof of malice. It can incur a limited performance charge without full collateral confiscation, even if the simulation knows the simulated actor's intent.
- Only objectively proven malicious acts modeled separately (equivocation or fraudulent independence attestation) can seize **all collateral pledged by the offending operator**.
- Every committee identity has at most one vote. The 20-seat example reserves four Yokefellow seats; these are experiment settings, not real constitutional rules.

## New attack strategies

`--attack-strategy always`: original baseline. After `--attack-epoch`, every selected malicious operator withholds (or equivocates if `--attack-mode equivocate` is selected).

`--attack-strategy quorum`: **coordinated, selective, NON-slashable withholding**. The group observes which of its identities are selected and **performs genuine successful work until enough of them are elected at once**. From `--attack-epoch` onward, those elected operators withhold together *only* when the configured coalition threshold is met. There is no signature equivocation and no slashable evidence in this scenario. Their reliability histories and bond cooldowns are impacted by missed votes; limited performance fines can apply without full confiscation.

With 20 equal-vote seats and a strict modeled threshold of 14 votes to finalize, **7 non-voting seats can prevent finality** even if the other 13 vote. Thus `--attack-threshold 0` (automatic default) means 7 for a 20-seat committee. You can explicitly adjust `--attack-threshold N` for stress experiments. This counting is **not** a representation of variable CometBFT voting power, stake weight, signatures, timeouts or real network conditions.

A targeted coordinated withholding scenario is supported only with `--attack-mode withhold`. Equivocation remains under `--attack-strategy always` because cryptographic evidence makes it a different security problem.

## Reproducible commands

Run this from the YokefellowChain repository in WSL:

```bash
cd /mnt/c/Users/spyok/YokefellowChain
git switch work/chain-devnet-foundation
git pull --ff-only
python3 -m unittest discover -s scripts -p 'test_evidence_slashing_sim.py' -v
```

**Compare continuous disruption with selective long-con disruption:**

```bash
python3 scripts/evidence_slashing_sim.py --attack-mode withhold --attack-strategy always
python3 scripts/evidence_slashing_sim.py --attack-mode withhold --attack-strategy quorum
```

**Increase adversarial concentration to probe a difficult committee:** each group has 15 honest identities and 12 attacker aliases before selection. The 48 adversarial bonds and YES principal remain unchanged.

```bash
python3 scripts/evidence_slashing_sim.py --attack-mode withhold --attack-strategy quorum --honest-per-band 15 --trials 200 --epochs 100
```

**Change attacker identities without printing more YES:**

```bash
python3 scripts/evidence_slashing_sim.py --attack-mode withhold --attack-strategy quorum --attacker-aliases 1
python3 scripts/evidence_slashing_sim.py --attack-mode withhold --attack-strategy quorum --attacker-aliases 4
```

For each controller, `--attacker-bonds-per-controller 4` funds a total of four X-YES commitments, whether spread over one or four identities. The attacker still has to generate historically plausible qualification records.

**Move *all* malicious identities to a hard-earned reputation class** (synthetically seeded; history acquisition costs not yet modeled):

```bash
python3 scripts/evidence_slashing_sim.py --attack-strategy quorum --attack-mode withhold --attacker-history band
python3 scripts/evidence_slashing_sim.py --attack-strategy quorum --attack-mode withhold --attacker-history veteran
```

`--attacker-history band` retains the original 2, 18, 65 and 180 successful duty records by class. `established` gives every adversarial alias 65 successful duties; `veteran` gives every adversarial alias 180. All remain hypothetical and require independent proof of historical service before any real system can adopt them.

You can also delay attack activation, for instance `--attack-epoch 40 --epochs 100`.

## Read the JSON

- `blocking_opportunity_epochs`: attack-phase committees containing enough attackers to prevent finality **if all other seats sign**. This is capacity, not a committed attack.
- `triggered_attack_epochs`: epochs where the selected strategy actually executes withholding (or evidence-producing equivocation in the legacy strategy).
- `waiting_epochs`: after attack activation, times when attackers were selected but declined to attack because the coalition was too small.
- `attacker_honest_participation`: duty assignments to simulated attackers that continue regular service, including the long-con preparation period.
- `deliberate_withhold_assignments`: actual intentionally missed duty assignments; distinct from random honest outages.
- `stalls_during_triggered_attacks`: finality stalls coinciding with an attacker strike. The model does not attribute a separate causal fraction of these stalls to attackers versus concurrent honest failures.
- `stalls_without_triggered_attacks`: stalls when no coordinated attack was executed; useful to detect background liveness defects.
- `trials_with_coordinated_attacks` and `trials_with_attack_stalls`: count independent trials containing at least one attack or attack-coincident stall.
- `miss_cooldowns_extended`, `additional_lock_epochs`: the cost of missing duties to collateral reuse. No full malicious confiscation results from vote withholding; performance fines are reported separately.
- `capital_yes.cumulative_seized_across_trials`: expected **zero** for pure withholding with no externally alleged identity fraud. If a run shows otherwise, investigate; this field counts only confiscated base bonds, not performance fines.

## Limits, and what is *not* being proven

- Attackers are assumed to know their selected aliases and can perfectly coordinate decisions *after* committee selection. Real network delays, inability to observe all slots, hidden leader selection, or countermeasures are omitted.
- Selection is Python pseudorandom, not a verifiable on-chain lottery. Reputation histories are synthetic, and the price/time of farming high ELO across aliases is not modeled.
- A hostile operator can intentionally fail an assignment without leaving cryptographic proof of intent. This test explicitly assumes the network can observe the miss but cannot validly classify it as slashable malice.
- Current committee risk statistics count equal seats and a simplified 2/3 finality requirement, not actual CometBFT voting power and validator-set transitions.
- Finality stalls can also result from independent honest outages, network partitions, biased selection, insufficient collateral or compromised foundation nodes. This simulation excludes most of these complex causes.
- A `trials_with_attack_stalls` rate is a Monte Carlo frequency under artificial assumptions, **not a real-world probability of chain failure**.
- The attack may fail to trigger under default low attacker concentration; this does **not** prove protection. Increase trials/epochs and test adverse population ratios before interpreting no-trigger output.
- This research mode changes no real node, funds, staking parameters, YES issuance or bridge and is not a consensus security audit.

The key research question is whether **balanced ELO eligibility + collateral reuse costs** sufficiently reduces dangerous committee overlap *before* any punishable signing evidence exists. A simulator can find counterexamples; it cannot prove Byzantine safety.

## Three-reward performance charge

The default `--miss-penalty-multiplier 3` charges 3 YES per missed duty at a 1 YES reward rate. There is no reward for that missed duty. By default `--penalty-scope stall` charges only operators who miss a duty in a stalled epoch; successful voters are not charged. `--penalty-scope miss` tests charging every miss. Each assignment bond has an experimental additional 12 YES performance reserve (`--performance-reserve-yes 12`), pooled within its operator. The base bond is not reduced by these limited charges. Rewards restore the reserve before becoming unpledged earnings; accumulated earnings are automatically repledged to cover reserve losses. Once the reserve cannot cover a charge, additional funding or earnings from other work are needed; external funding and other work are not modeled. Full malicious confiscation includes the pledged reserve. Rewards are prefunded, charges and seizures transfer to security-fund ledgers, and conservation is asserted.

Compare otherwise identical scenarios:

```bash
python3 scripts/evidence_slashing_sim.py --attack-mode withhold --attack-strategy quorum --miss-penalty-multiplier 0
python3 scripts/evidence_slashing_sim.py --attack-mode withhold --attack-strategy quorum --miss-penalty-multiplier 3
```

The new output separates attacker and honest fines, rewards, and attacker net earnings. `conflicting_quorum_capacity_epochs` counts committees with sufficient adversarial overlap for two conflicting strict quorum certificates (a necessary capacity condition, not an executed safety attack). `attacker_only_quorum_capacity_epochs` counts committees where adversaries alone have enough seats for a quorum. Neither metric establishes acceptance of invalid transactions. Charge attribution and eventual settlement after a stalled epoch are abstract assumptions of the simulator.
