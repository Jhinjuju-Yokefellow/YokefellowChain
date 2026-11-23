# Reputation-stratified rotating committees — research experiment

**Status: exploratory simulation only. No consensus or production protocol has been implemented.**

This tests the Yokefellow hypothesis that an operator's established validation
reputation, equal collateral *per assignment*, and reserved selection quotas
across experience bands might make a single reputable validator economically
preferable to registering many new validator identities.

## Run

Requires Python 3.10+; no third-party dependencies.

```sh
python research/validator_selection_sim.py
python -m unittest discover -s research -p 'test_*.py'
```

The script simulates 90 honest identities and 1, 10, 50 or 100 identities
controlled by one adversary. Each identity has the same bond inventory. Each
short assignment locks one bond for a configurable number of rounds. No
identity may hold more than one seat in a given committee. Committees scale
with eligible identities within an illustrative maximum and reserve seats by
tier (10% new, 25% developing, 40% established, 25% veteran).

Output measures the adversary's share of assigned seats and the number of
committees where one controller obtains over one-third of seats. This is a
**warning threshold**, not an exact claim about whether an actual BFT protocol
can be attacked: that requires its specific quorum, network and timing rules.

## Critical limitations

- There is **no verified uniqueness** or independent operator proof.
- Elo-like reputation is illustrative and not yet based on cryptographically
  verifiable real consensus duties. A rating is not proof of honesty.
- Tier quotas do not themselves stop Sybil attacks. An attacker can acquire
  numerous identities in a tier and compete for that tier's reserved seats.
- The simulation assumes the attacker cannot forge the history of veteran
  identities. A later scenario must test purchased, bribed or compromised
  experienced validators and attacks that acquire ratings honestly.
- The model does not yet simulate transaction volume, rewards, gas fees,
  collateral valuation, opportunity costs, censorship, randomness bias,
  network outages, delayed handoff, liveness, quorum intersection or slashing.
- Fixed bonds do **not** prove security: a well-funded attacker may willingly
  lose them. Short epoch length does not fix hostile ownership concentration.
- All seat allocations are placeholders; not approved network parameters.

## Next experiments (before touching production code)

1. Track one economic owner across multiple identities; separate number of
   identities, total funds and machines in scenarios.
2. Model a *fixed total collateral budget* (not the current per-identity
   allowance) to compare one reputable identity versus splitting its budget.
3. Use measured assignment rewards and lock durations to model profits under
   honest operation, fake identity creation and collusion.
4. Simulate adversarial newcomers, captured veterans, reputation farming,
   strategic downtime and predictable committee scheduling.
5. Formalize randomly selected committee safety, handoff and quorum overlap.
6. Integrate selection into a pinned existing consensus implementation only
   after simulations and independent protocol review.

The experiment is intentionally isolated from `chain/`,
`YokefellowNetwork` and `YokefellowV2`. No live chain or YES
issuance occurs when running it.
