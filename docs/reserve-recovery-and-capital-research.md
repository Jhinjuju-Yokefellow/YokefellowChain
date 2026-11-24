# Fixed capital and independent reserve recovery

## Fixed attacker capital

Set --attacker-principal-budget-yes 4800 --attacker-extra-budget-yes 576 to hold the attacker's initial pledged principal and liquid repair capital constant. Budget mode requires bond-funded penalties, one commitment per registered alias, and a principal budget exactly divisible by the bond requirement. Affordable identities are spread across the configured controller/bracket slots before adding aliases. At 100, 200, 400 and 800 YES, there are 48, 24, 12 and 6 public attacker commitments respectively. Honest commitment counts are unchanged, so honest initial capital increases; this is a capital-access sensitivity experiment, not evidence that ordinary users can afford the higher bond. Compromised foundation members, if enabled, add existing adversarial capital outside this public attacker budget. New identities or external capital inflows after initialization are not modeled.

For matched comparisons use the 20-duty financial history; the 100/200-duty experiments with repeated provider outages showed severe depletion of honest eligibility. This is a control, not a final monetary rule.

```bash
for bond in 100 200 400 800; do
  python3 scripts/committee_resilience_sim.py \
    --foundation-nodes 12 --seats 40 --foundation-seats 8 \
    --honest-per-band 15 --trials 100 --epochs 200 \
    --bond-yes "$bond" --attacker-principal-budget-yes 4800 \
    --attacker-extra-budget-yes 576 \
    --penalty-source bond --bond-repair wallet --penalty-scope miss \
    --miss-penalty-multiplier 5 --penalty-schedule rolling \
    --penalty-history-window 20 --cooldown-mode rolling
done
```

## Reserve authority research

The plan is assumed committed by the previous finalized checkpoint and binds the chain, height, parent and exact primary, reserve and independent authority memberships. Primary and reserve work certificates are not finality certificates. An independent authority quorum either certifies primary finality or activates the reserve. A reserve finality certificate requires the activation certificate, a valid reserve work quorum and an authority quorum. An honest authority signer cannot authorize both primary finality and reserve activation, or two distinct reserve blocks. A timeout merely opens the recovery request. It cannot replace an authorization certificate.

For a configured authority size n and quorum q=floor(2n/3)+1, incompatible authority decisions require at least 2q-n Byzantine authority signers under the modeled durable locks. A 20-member authority has q=14 and intersection 8. A 40-member authority has q=27 and intersection 14. Availability additionally requires enough responsive signers. Disjoint identities do not guarantee independent controllers or hosting infrastructure.

This is an alternative architecture under investigation, not a change to the chain or to the agreed economic model. Signatures, trusted checkpoint and block validity checks are abstractions. The one-handoff signer model conservatively refuses to change an irrevocable decision; partial competing authority votes can themselves stall both paths. A full BFT view-change protocol, actual checkpoint commitments, authenticated signatures, execution verification, and durable state are not implemented. There is no safe universal recovery guarantee under arbitrary faults.

The optional probe chooses all three roles before primary voting from existing funded eligible operators. It excludes primary identities from reserve selection and both work groups from authority selection. Reserve and authority use proportionally allocated reserved seats and the existing provider/bracket caps. Separate RNG ensures the primary run remains unchanged. Active malicious reserve/authority members withhold in the probe even when primary attackers perform work. Honest role availability is sampled independently except for shared provider outages. The probe assumes common observations of the primary outcome; it is not an asynchronous network simulation. It does not reserve extra bonds across epochs, reward standby/authority work, or execute a replacement. Thus even successful probes are availability/certificate diagnostics, not a sustainable economic recovery implementation.

```bash
for scenario in concentration outage; do
  if [ "$scenario" = concentration ]; then
    extra=(--honest-per-band 15)
  else
    extra=(--outage-probability .10 --outage-providers 6 --outage-duration 3)
  fi
  python3 scripts/committee_resilience_sim.py \
    --foundation-nodes 12 --seats 40 --foundation-seats 8 \
    --trials 100 --epochs 200 --recovery-probe 1 \
    --reserve-seats 20 --authority-seats 20 \
    --penalty-source bond --bond-repair wallet --penalty-scope miss \
    --miss-penalty-multiplier 5 --penalty-schedule rolling \
    --penalty-history-window 20 --cooldown-mode rolling "${extra[@]}"
done
```

Compare primary stall rates with the counterfactual recovery unresolved rate, authority quorum, reserve finality probes, primary successes blocked by authority, average filled seats and authority intersection exposure. Reserve and authority committees may be undersized due to the existing collateral locks. A smaller authority introduces a smaller absolute Byzantine threshold. A higher authority size increases capital and population needs. Neither committee size is approved as a final protocol parameter.

Run the evidence slashing, committee resilience, committee handoff and reserve recovery regression tests before experiments.
