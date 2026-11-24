# Rolling performance cooldown experiment

The consecutive-miss cooldown remains the default comparison control (`--cooldown-mode performance`). Select `--cooldown-mode rolling` to retain intermittent misses within the last 20 assigned duty outcomes. Both modes preserve the three-reward missed-duty charge, existing ELO rules, operator-wide malicious confiscation, bond principal, and independent evidence deadline.

In rolling mode, let m be the larger of the current consecutive-miss streak and the missed duties in the most recent W observations (including the just-recorded miss). Then:

```text
W = miss_history_window (default 20, allowed 1..20)
extra = min(miss_cooldown_cap, miss_cooldown_base * 2^(m-1))
lock_until = max(previous_lock_until, liability_until + extra)
```

The default base is 2 and cap 16. The ordinary assignment lock is 5 epochs with the existing evidence-window settings. A sequence of misses alternating with successes gives:

| Miss in recent history | Consecutive-rule total lock | Rolling-rule total lock |
|---:|---:|---:|
| 1 | 7 | 7 |
| 2 | 7 | 9 |
| 3 | 7 | 13 |
| 4 | 7 | 21 |

This is a failure count in a fixed assignment window, not a percentage penalty on an inexperienced operator with few observations. The consecutive streak remains a floor, even if the window is short. A successful duty displaces one older observation, and misses eventually age out through work. Idle epochs do not erase duty history; already applied locks never shorten. Only the affected commitment's release is extended; other unlocked funded commitments remain eligible. No additional confiscation, separate suspension, or knowledge of malicious intent is introduced.

## Run paired comparisons

```bash
python3 -m unittest discover -s scripts -p 'test_evidence_slashing_sim.py' -v
python3 -m unittest discover -s scripts -p 'test_committee_resilience_sim.py' -v
```

From the repository root, run matched 40-seat cases (200 trials, 100 epochs each):

```bash
for mode in performance rolling; do
  python3 scripts/committee_resilience_sim.py --foundation-nodes 12 --seats 40 --foundation-seats 8 --trials 200 --epochs 100 --honest-per-band 15 --cooldown-mode "$mode"
  python3 scripts/committee_resilience_sim.py --foundation-nodes 12 --seats 40 --foundation-seats 8 --trials 200 --epochs 100 --outage-probability .10 --outage-providers 6 --outage-duration 3 --cooldown-mode "$mode"
done
```

The first pair is the concentrated-adversary scenario. The second pair keeps the ordinary population and adds shared-provider outages, checking that stronger cooldowns do not inadvertently destabilize an honest population. The same paired options work on the baseline or compromised-reserved-node scenario. Optionally repeat with `--miss-history-window 10` in rolling mode to compare history length without changing ELO's 20-observation history.

## Read results

- `post_attack_unresolved_stall_rate`, `conflicting_certificate_probe_rate`, `mean_filled_seats`, `undersized_epochs`, and `mean_adversarial_seats_after_activation` measure safety exposure and liveness together.
- `honest_rolling_escalations` and `adversarial_rolling_escalations` count new lock extensions that are longer than the consecutive rule would have applied on the same observed history.
- `*_rolling_extra_lock_epochs` measures incremental lock duration beyond the consecutive rule on that history; it is not the number of distinct idle epochs.
- `*_additional_lock_epochs`, `*_capped_cooldowns`, and `*_cooldown_extensions` describe total cooldown effects.
- `*_performance_lock_exclusion_rate` counts the share of funded operator-epochs in which all sufficiently funded bonds are unavailable and at least one would otherwise have cleared its independent evidence deadline and has no pending claim. Operators who have been banned or cannot fund the minimum reserve are excluded from the denominator. Classification uses simulated ground truth, including eventually compromised operators; the actual cooldown rule does not know attacker identity.
- `economy_mean_yes_per_trial` distinguishes honest and attacker charges and rewards. The 3x charge remains unchanged.

A reduction in attacker seats accompanied by honest collateral exhaustion or greater unresolved stalls is not automatically an improvement. These experiments do not prove safe finality or establish real-world fault attribution.
