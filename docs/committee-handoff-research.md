# Committee handoff and 40-seat resilience stress tests

The existing 40-seat flexible-bracket experiment is the next baseline, not a final security parameter. The approved economic model remains unchanged: three-reward performance charges, cooldowns, and full confiscation for proven malicious violations.

## Explicit committee authorization

`scripts/committee_handoff.py` models an old-committee quorum certificate binding the chain, activation height, last finalized parent, exact old committee, exact successor committee and increasing committee version. A successor must have enough members to reach its configured strict quorum. Signer identities abstract authenticated signatures; membership, parent and height are assumed to come from trusted consensus state.

Two kinds of handoff are distinguished:

- **Checkpoint:** authorize the successor for the next height from a finalized checkpoint. The old committee signs the bound proposal. The model assumes the checkpoint was verified externally.
- **Same-height retirement:** an old-committee quorum explicitly promises not to finalize the unresolved height under the old committee. An honest signer who already cast a finality vote at that height cannot approve retirement. An honest retirement signer cannot sign a different successor, or finalize under the old committee. A signer shared with the successor first verifies the handoff certificate before voting there.

For a committee of n configured seats and quorum q = floor(2n/3)+1, two quorums overlap in at least 2q-n identities. If fewer than this number are Byzantine, a valid old finality certificate and valid retirement certificate cannot coexist under the modeled honest signing rules. For 40 seats, q=27 and the intersection is 14.

**This is deliberately conservative:** a blocking coalition may also prevent an old-quorum retirement certificate. If the old committee has already cast too many finality votes, retirement may be impossible even when a successor is available. Timeout alone never authorizes a successor. A committee with sufficient adversarial overlap can violate the assumed signer discipline. No universal emergency recovery protocol is established here.

The resilience simulation reports these certificate probes, not actual sequential block execution. Each epoch is an independent duty-window experiment; an unresolved epoch does not simulate a chain whose next block is actually finalized. There is no implemented cross-height consensus lock protocol, real signature verification, durable storage, or EVM transition execution.

## Run the regression tests

```bash
python3 -m unittest discover -s scripts -p 'test_committee_handoff.py' -v
python3 -m unittest discover -s scripts -p 'test_committee_resilience_sim.py' -v
python3 -m unittest discover -s scripts -p 'test_evidence_slashing_sim.py' -v
```

## Four matched 40-seat scenarios

Use the same 12 foundation nodes, 8 reserved seats, flexible quotas, seed, reward parameters and 200 trials of 100 epochs. The concentrated population changes honest public operators from 35 to 15 per bracket, not adversarial bonds. The provider failure experiment changes only outage parameters. The compromise experiment reclassifies six existing foundation operators and their pledged funds as adversarial, without creating any funds.

```bash
python3 scripts/committee_resilience_sim.py --foundation-nodes 12 --seats 40 --foundation-seats 8 --trials 200 --epochs 100
python3 scripts/committee_resilience_sim.py --foundation-nodes 12 --seats 40 --foundation-seats 8 --trials 200 --epochs 100 --honest-per-band 15
python3 scripts/committee_resilience_sim.py --foundation-nodes 12 --seats 40 --foundation-seats 8 --trials 200 --epochs 100 --outage-probability .10 --outage-providers 6 --outage-duration 3
python3 scripts/committee_resilience_sim.py --foundation-nodes 12 --seats 40 --foundation-seats 8 --trials 200 --epochs 100 --compromised-foundation-nodes 6
```

Outages select synthetic hosting groups, persist for the specified number of epochs and affect every selected node in those groups, including same-committee retries and replacement candidates. A 0.10 start probability applies only when no outage is active. These are correlated availability faults, not a complete network-partition model. Existing missed-duty penalties still apply to observed misses in stalled epochs; the model cannot establish real-world fault attribution during a partition.

A combined adverse case can be run by adding both outage and compromise options to the concentrated-population scenario. Compromised reserved nodes participate normally before attack activation; the simulator treats them as adversarial afterward. Identity-fraud oracle experiments cannot be combined with compromised foundation nodes in this version, so legitimate shared foundation ownership is not misclassified as fraudulent registration.

## Interpret the new output

- `retirement_approvals`: total old-member retirement approvals in stalled-height diagnostic probes.
- `retirement_authorized`: number of probes with a valid old-quorum retirement certificate.
- `retirement_and_candidate_quorum`: probes with both a retirement certificate and a successor voting quorum. This is a conditional witness, not an actual finalized replacement.
- `timeout_only_conflict_capacity`: successor quorum is possible but the old committee could still form a quorum if delayed votes arrive. This is an upper-bound conflict diagnostic, not evidence of an actual conflicting finalization.
- `old_quorum_intersection_exposure`: stalled probes where the adversarial count reaches the old-quorum intersection threshold.
- `replacement_authorized` remains zero in this duty-window simulator. Actual handoff verification and honest-signing tests live in the separate certificate model.
- `provider_outage_misses`, `outage_epochs`, `compromised_reserved_assignments`: stress-specific exposure.
- Compare unresolved stall rate, conflicting certificate probes, filled seats, reserved-seat shortfall and honest versus attacker fines.

The central question is not merely whether a fresh committee is available. It is whether its authority can be proven without letting two different committees finalize incompatible histories.
