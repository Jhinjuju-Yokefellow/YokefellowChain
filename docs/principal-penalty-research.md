# Fivefold individual penalties from assignment principal

The existing reserve-funded experiments used automatic replenishment of a separate performance reserve. This experiment instead charges the assigned commitment itself: `--penalty-source bond --miss-penalty-multiplier 5 --penalty-scope miss`.

With X=100 YES and reward=1 YES, every missed duty transfers 5 YES from its assigned bond to the fine fund and forfeits the reward. Successful duties are rewarded even when consensus stalls. The usual performance cooldown applies to the missed duty. A 95 YES bond is ineligible for any new assignment even after its cooldown expires; other fully funded unlocked commitments remain eligible. It can be restored only by transferring 5 unpledged YES into that commitment, after the cooldown/evidence lock and pending claims clear. Full adjudicated malicious confiscation still applies to the remaining pledged principal; penalties are never burned or refunded. No independent-identity judgment is inferred from a missed assignment.

`--bond-repair none` (default) does not automatically restore bonds; it measures depletion with existing commitments. `--bond-repair wallet` models an operator choosing to redeposit from available funds immediately when the lock clears. It is not a promise of new funding. Rewards are credited to the wallet in bond mode, never automatically restoring the bond unless the explicit wallet policy is enabled. All top-ups must be fully funded, and neither another bond nor the fine fund supplies them. New bond purchases and external funding during a run are not simulated.

For equal total starting capital, the existing `--performance-reserve-yes 12` is allocated as unpledged wallet money per bond in bond mode, rather than a separate pledged performance reserve. Set it to zero for a no-spare-cash case. Reports distinguish these balances.

## Compare matched scenarios

```bash
for scenario in concentration outage; do
  if [ "$scenario" = concentration ]; then
    extra=(--honest-per-band 15)
  else
    extra=(--outage-probability .10 --outage-providers 6 --outage-duration 3)
  fi
  for mode in reserve none wallet; do
    if [ "$mode" = reserve ]; then
      funding=(--penalty-source reserve)
    else
      funding=(--penalty-source bond --bond-repair "$mode")
    fi
    python3 scripts/committee_resilience_sim.py \
      --foundation-nodes 12 --seats 40 --foundation-seats 8 \
      --trials 200 --epochs 100 --cooldown-mode rolling \
      --miss-penalty-multiplier 5 --penalty-scope miss \
      "${extra[@]}" "${funding[@]}"
  done
done
```

Compare with previous 3x rolling/miss results. Five successful one-YES duties pay back a 5 YES fine; the failed duty also forfeits a reward. The financial break-even completion fraction is 5/6, ignoring overhead. An attacker can still profit by performing many legitimate duties, or fund losses from outside the model.

Review the underfunded bond counts, principal exclusion epochs, actual redeposit transfers, ending principal and wallet balances, adversarial seat exposure, unresolved stalls and honest validator shortages. No automatic replenishment in the none case is a sensitivity test, not a proposed permanent ban. The wallet case represents a finite-capital participant who chooses to fund repairs. Availability loss can harm safety and liveness; the certificate handoff limitation remains unresolved.
