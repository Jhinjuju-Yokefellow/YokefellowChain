# Committee resilience research

Run the original tests plus the new isolated model:

```bash
python3 -m unittest discover -s scripts -p 'test_evidence_slashing_sim.py' -v
python3 -m unittest discover -s scripts -p 'test_committee_resilience_sim.py' -v
```

The model retains the existing rating, assignment bond, cooldown, three-reward performance fine, reserve, and proven malicious confiscation accounting. Its quorum rule is more than two-thirds of the configured equal-weight seats, even when the committee is undersized. This deliberately does not lower the threshold after failed recruitment.

## Compare committee size without changing the operator population

The following commands hold the same 12 foundation nodes, public population, bond amounts and attacker funding fixed. Only committee seats and proportional reserved seats change. The prefunded reward budget scales with the maximum assignment count.

```bash
python3 scripts/committee_resilience_sim.py --foundation-nodes 12 --seats 20 --foundation-seats 4
python3 scripts/committee_resilience_sim.py --foundation-nodes 12 --seats 40 --foundation-seats 8
python3 scripts/committee_resilience_sim.py --foundation-nodes 12 --seats 60 --foundation-seats 12
```

A larger committee can improve sampling against a minority but can also consume too many available collateral commitments. Compare `mean_filled_seats`, `undersized_epochs`, `reserved_seat_shortfall` and unresolved stalls together.

## Compare diversity on the same committee size

```bash
python3 scripts/committee_resilience_sim.py --foundation-nodes 12 --seats 40 --foundation-seats 8 --max-provider-seats 4
python3 scripts/committee_resilience_sim.py --foundation-nodes 12 --seats 40 --foundation-seats 8 --max-provider-seats 2
python3 scripts/committee_resilience_sim.py --foundation-nodes 12 --seats 40 --foundation-seats 8 --max-provider-seats 2 --band-policy strict
```

Flexible bands fill vacancies from other qualified bands; strict bands forbid spillover. Both enforce the provider cap and known-controller limit. Hidden controller links remain hidden. Synthetic provider labels are not proof of operator independence. No device or location surveillance is assumed. Strict quotas can increase vacancies; a favorable result caused by reduced participation is not automatically an improvement.

## Retry and replacement

```bash
python3 scripts/committee_resilience_sim.py --retry-rounds 0
python3 scripts/committee_resilience_sim.py --retry-rounds 3
```

Retries keep the original committee, candidate block and already valid votes. They allow temporarily unavailable operators to complete the same assignment; no extra reward or fine is imposed for each retry. Persistent withholding cannot be repaired merely by retries.

A replacement probe measures whether previously unselected, eligible identities could fill a fresh committee and form a quorum. It does not lock collateral, charge fines, pay rewards, or authorize that committee. A timeout cannot invalidate prior votes. A replacement protocol needs a sound, independently verifiable reconfiguration and finality rule. The simulator intentionally refuses to authorize replacement simply because a timeout occurred. Independent random availability draws do not represent a prolonged partition.

## Safety and economic probes

For each attack-phase committee, a separate certificate probe considers two competing, individually valid toy payments from the same parent balance. Malicious votes can occur in both certificates; honest votes occur in at most one. Votes must bind the exact block digest, committee domain, height, and distinct eligible identities. A second probe attempts an invalid overspend. Invalid transitions are rejected even if every selected adversarial signer supports them. These probes assume authenticated vote identities and an adversarial split of honest votes; they are not executed network attacks, a real signature protocol, an EVM or a proof of Byzantine safety.

The minimum adversarial overlap between two strict quorums of size q in a committee of n seats is 2q-n. On 20 seats, q=14, 7 absences can stall finality, and 8 double-signing members can make conflicting certificates possible under the assumed split. A quorum of adversaries alone requires 14 seats. Certificate probe results are independent counterfactuals and do not cause reward or slashing changes to the withholding simulation.

```bash
python3 scripts/committee_resilience_sim.py --attacker-motivation destructive
python3 scripts/committee_resilience_sim.py --attacker-motivation economic --disruption-value-yes 20
python3 scripts/committee_resilience_sim.py --attacker-motivation economic --disruption-value-yes 40
```

The economic case triggers a coordinated strike only if the hypothetical external disruption value exceeds the coalition's immediate missed rewards plus performance fines. This external value is not paid by the protocol and does not enter YES conservation. Destructive attackers ignore that comparison. Neither case models operating costs, opportunity costs of locked collateral, capital raising or long-term attack planning.

## Interpret the results

Compare initial and unresolved stall rates, conflicting valid certificate probes, attacker-only quorums, invalid-transition rejections, replacement candidate quorums, filled seats, attacker and honest fines, and economic declines. Committee security must improve without simply excluding all participants or assuming attackers are motivated only by profit. All outputs are experimental counterexamples or frequencies under synthetic assumptions.
