# Yokefellow committee research v3 — evidence, collateral, and linked identities

**Status: offline research only, not a chain implementation or approved policy.** This module extends the series of isolated research tools; neither `scripts/evidence_slashing_sim.py` nor its tests touch the running `yokefellow-dev-1` devnet, genesis, real wallets, staking, CometBFT, or YES supply. The earlier `validator_lottery_sim.py` and `reputation_committee_sim.py` remain unchanged.

## What is modeled

- **Balanced committee:** four public experience/confidence groups, variable reserved Yokefellow seats, randomized draws, provider caps, and distinct identity slots. Simulation uses seeded PRNG, not secure on-chain randomness.
- **ELO-like evidence:** successes, missed work, Wilson confidence, recent work, time spent operating, and inactivity. Reputations begin with synthetic histories (2 / 18 / 65 / 180 successful jobs). This does **not** model the real time or cost of acquiring an established identity or objectively authenticate reports.
- **Per-assignment collateral:** exactly one bond of X illustrative YES is selected per identity per epoch. The bond remains locked through the post-work evidence window, and a pending claim extends the hold until adjudicated. A second available bond can support another **future** assignment but cannot buy a second simultaneous vote for one identity.
- **Evidence pipeline:** observation -> configurable detection delay -> filed claim (freezes bond) -> challenge/adjudication delay -> upheld, rejected, or expired. The simulator **assumes externally supplied true/false evidence validity**; it does not verify signatures, prove human identity, or design an impartial dispute process.
- **Provable equivocation (double-sign):** default 100% seizure of the implicated assignment bond, ban of that identity, and reduction in the attacker's remaining available bond capital. Other bonds remain collateral of the banned identity; the simulator does not pretend to seize unrelated deposits.
- **Repeated missed assigned votes:** default two successive misses lead to a simulated objective availability claim, default 10% seizure of the implicated bond after review and temporary suspension. Missed votes are not proof of intentional sabotage. In a real protocol, the evidence rules must distinguish observable missed duties from network-wide partitions, and provide appeal and guardrails.
- **Proven false identity attestation:** *optional hypothetical independent proof*. When such proof is assumed available, duplicate identities that falsely claimed independence are sanctioned and their registered bonds seized, while a primary legitimate identity remains. Other identities under the same controller are no longer secretly counted as independent. **No general common-control detector exists in this model.** Merely sharing an IP, hosting provider, or ELO history must not lead to seizure.
- **YES conservation:** seized collateral is credited to an illustrative network security fund; zero YES burns or minting. Once a partially slashed bond falls below X, it cannot be reused automatically. No replenishment or purchase of additional YES is modeled.

A validator whose assignment ended cannot remove collateral while an eligible, timely submitted claim is unresolved. If proof arrives after the liability window is over, the model flags it as expired; this is why the evidence window and detection latency matter.

## Run

Python 3 standard library only:

```bash
cd /mnt/c/Users/spyok/YokefellowChain
git switch work/chain-devnet-foundation
git pull --ff-only
python3 -m unittest discover -s scripts -p 'test_evidence_slashing_sim.py' -v
```

Compare exactly the same 48 attacker collateral commitments split across different identities:

```bash
python3 scripts/evidence_slashing_sim.py --attacker-aliases 1 --enforcement off
python3 scripts/evidence_slashing_sim.py --attacker-aliases 4 --enforcement off
python3 scripts/evidence_slashing_sim.py --attacker-aliases 4 --enforcement on
```

Simulate a verified false-independent-identity claim for every multi-alias controller:

```bash
python3 scripts/evidence_slashing_sim.py --attacker-aliases 4 --identity-proof-fraction 1
```

**Caution:** a proof fraction of 1 means an ideal oracle supplies valid independent evidence for *every* duplicate identity. It is a deliberately optimistic stress comparison, not a usable real-world identification algorithm.

Switch from repeated missed votes to evidence of signed equivocation:

```bash
python3 scripts/evidence_slashing_sim.py --attacker-aliases 4 --attack-mode equivocate
```

Check evidence window failures:

```bash
python3 scripts/evidence_slashing_sim.py --evidence-epochs 1 --detection-delay 3
```

Inspect `metrics.post_attack_exposure_rate`, `metrics.post_attack_stall_rate`, `metrics.claims_expired`, `metrics.upheld_equivocations`, `metrics.upheld_repeated_misses`, `metrics.upheld_false_attestations`, and `capital_yes.mean_seized_per_trial`. No rate is a real-world probability estimate.

## Illustrative reproducible comparison

100 trials, 60 epochs per trial, 20 equal-vote seats with four reserved Yokefellow seats; a coordinated withholding attack starts at epoch 20. Each attacker controller has four X commitments, 12 controllers total (48 bonds, 4,800 illustrative YES across the four groups). The number of adversarial identities changes; their total initial stake does not.

| Case | Attack-phase committee composition with >=7 malicious seats | Attack-phase stalled epochs | Average seized YES per independent trial |
|---|---:|---:|---:|
| 12 adversarial identities, no enforcement | 0.025% | 0.05% | 0 |
| 48 adversarial identities, no enforcement | 1.875% | 2.55% | 0 |
| 48 identities, repeated-miss enforcement | 0.80% | 1.025% | 408.5 |
| 48 identities, plus idealized proof of duplicate false attestations | 0.45% | 0.50% | 3,704.8 |

These outcomes are not proof of security. In particular, identifying common control is still an unsolved external dependency, and the first phase assumes attackers earned good reputations in the past.

## Safety boundaries / next engineering questions

1. **Evidence validity must be authenticated on-chain** before taking funds: signatures, heights, contradictory votes, uniqueness, expiration, and opportunity to contest. False or unproven accusations cannot justify confiscation.
2. **Unavailable vs malicious:** validators can miss duties due to network partitions or outages. The proposed partial penalty requires separately justified rules, not an inference of intent.
3. **Collateral/finality:** a short evidence window can let provable misconduct escape penalty. An indefinitely long window makes honest participation capital-intensive. Run sensitivity studies across both.
4. **Common-control attacks:** ELO does not prove independence. An ideal identity-proof oracle in this simulation must not be mistaken for a deployed Sybil detector; evaluate realistic limits and privacy.
5. **Economic safety:** estimate cost of history farming, adversary capital, YES price, possible theft/gain, low-traffic reward budget, and honest node operating costs. This simulator assumes attackers continue with no profit motive.
6. **Committee safety:** the current toy model does not execute Byzantine consensus, handle key rotations, model multi-party collusion among honest-seeming controllers, or prove CometBFT-compatible epoch rotation.
7. **Protocol boundary:** production rules require separate specification, adversarial security audit, and controlled testnet implementation. Do not merge illustrative slash rates, company seat allocation, bonds, or ratings into live staking from this experiment.
