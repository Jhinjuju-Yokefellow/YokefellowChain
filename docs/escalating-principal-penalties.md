# Escalating principal penalties

This experiment changes only the financial penalty schedule, keeping individual accountability, rolling cooldown, full bond threshold, wallet-funded redeposits, equal vote weights, and the existing ELO selection.

Use `--penalty-source bond --penalty-scope miss --penalty-schedule rolling --miss-penalty-multiplier 5 --miss-penalty-max-steps 5 --penalty-history-window 100 --miss-history-window 20`.

After recording a missed duty, the penalty is the base charge times the greater of the consecutive miss streak and the count of misses in the independent financial history (100 assigned duties by default, configurable from 1 to 1000), capped at five base charges. The current missed duty is included. At the reference reward of 1 YES and required bond of 100 YES:

| Recent miss count | Fine | Remaining principal | Total lock (default parameters) |
|---:|---:|---:|---:|
| 1 | 5 | 95 | 7 |
| 2 | 10 | 90 | 9 |
| 3 | 15 | 85 | 13 |
| 4 | 20 | 80 | 21 |
| 5+ | 25 | 75 | 21 |

A full funded bond is required before selection. Restoring a bond costs the exact missing principal in additional unpledged funds and requires the existing lock to expire, with no pending evidence claim. Previously deducted YES stays in the fine fund. Swapping bonds or repairing a bond does not reset the operator history; unrelated operators have their own history. Completed duties earn the ordinary reward regardless of committee success. There is no new penalty for successful work. No missed duty proves malicious intent or causes permanent disqualification. A proven malicious violation still confiscates remaining pledged funds under the existing adjudication rule.

The fixed schedule remains the historical default. Rolling financial penalties are restricted to bond funding and every-miss accountability. The maximum fine must remain strictly below a full assignment bond, so it cannot silently become full confiscation. The economic attacker model uses each selected attacker's prospective next fine plus the missed reward, rather than assuming all pay the same base charge.

## Matched experiments

```bash
python3 -m unittest discover -s scripts -p 'test_evidence_slashing_sim.py' -v
python3 -m unittest discover -s scripts -p 'test_committee_resilience_sim.py' -v
python3 -m unittest discover -s scripts -p 'test_committee_handoff.py' -v

for schedule in fixed rolling; do
  for scenario in concentration outage; do
    if [ "$scenario" = concentration ]; then
      extra=(--honest-per-band 15)
    else
      extra=(--outage-probability .10 --outage-providers 6 --outage-duration 3)
    fi
    python3 scripts/committee_resilience_sim.py \
      --foundation-nodes 12 --seats 40 --foundation-seats 8 \
      --trials 200 --epochs 100 --cooldown-mode rolling \
      --penalty-source bond --bond-repair wallet --penalty-scope miss \
      --miss-penalty-multiplier 5 --penalty-schedule "$schedule" \
      --penalty-history-window 20 \
      "${extra[@]}"
  done
done
```

The fixed control should reproduce the preceding wallet-repair runs: concentrated population 841 unresolved attack-phase stalls and 778 conflicting certificate probes; shared-provider outage population 143 stalls and 3 conflicting certificate probes. These are previously observed simulation outputs, not new execution results.

Compare principal fines, actual redeposits, end-of-run underfunded bonds, principal exclusion epochs, additional rolling penalty YES, maximum-penalty occurrences, mean committee size, withholding fraction, unresolved stalls and honest and attacker net protocol earnings. The experiment does not model additional capital from outside the starting wallets/rewards, and committee recovery remains an independent unsolved safety/liveness question. Financial penalties alone cannot guarantee consensus. Do not interpret the honest/malicious reporting categories as information available to the protocol.

## Longer financial history

The 20-duty ELO history and cooldown history remain unchanged. Financial penalties now default to 100 observations. A 200-duty window can capture isolated misses that were previously forgotten after a sequence of legitimate work. Set `--penalty-history-window 20` to reproduce the original experiment. The 5–25 YES fine schedule is otherwise unchanged. As in earlier experiments, histories are per registered operator; hidden aliases are not automatically linked.

A 100-epoch simulation does not give every operator 100 assignments. In the concentrated scenario, 72 honest operators completed about 3056 duties collectively (about 42.4 per operator). Use a longer horizon, and compare windows at the same horizon and capital, rather than comparing a 100-epoch control to a 1000-epoch treatment.

```bash
for window in 20 100 200; do
  for scenario in concentration outage; do
    if [ "$scenario" = concentration ]; then
      extra=(--honest-per-band 15)
    else
      extra=(--outage-probability .10 --outage-providers 6 --outage-duration 3)
    fi
    python3 scripts/committee_resilience_sim.py \
      --foundation-nodes 12 --seats 40 --foundation-seats 8 \
      --trials 100 --epochs 1000 --cooldown-mode rolling \
      --penalty-source bond --bond-repair wallet --penalty-scope miss \
      --miss-penalty-multiplier 5 --penalty-schedule rolling \
      --penalty-history-window "$window" "${extra[@]}"
  done
done
```

The longer experiments fund the same one-YES duty rewards for all six runs over 1000 epochs. A window of 200 may still not fill for some single-bond operators, particularly if penalties prevent additional assignments. Waiting never clears recorded failures; only completed duty observations can displace them. Compare max-penalty counts, net earnings, actual capital replenishment, funded exclusions, committee shortages and unresolved stall rates. Higher bond principal is an independent variable: increasing `--bond-yes` with unchanged commitment counts increases both sides' starting capital, but does not increase a fixed reward-multiple fine. A fixed-capital comparison instead requires adjusting commitment counts.
