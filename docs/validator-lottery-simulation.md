# Validator lottery — isolated research simulator

**Status: experimental model only.** Nothing here changes CometBFT, on-chain staking, node software, genesis, balances, or the running `yokefellow-dev-1` devnet.

This implements the first **Stage B** experiment described in Yokefellow's founding consensus proposal. It tests seat allocation, honest downtime, adversarial committee representation, and overlapping collateral commitments. It does **not** establish safety, cost, or a real Sybil-resistant admission policy.

## Model and assumptions

- Reserve an explicit number of **equal-vote** seats for Yokefellow-operated validators. The default is four of 20, an **illustrative mature-network experiment**, not a launch requirement or constitutional commitment. Launch may begin with Yokefellow controlling all seats.
- Allocate other seats among four ELO-like brackets: provisional, developing, established and veteran. Default: four per bracket. **Ratings and band mobility are not computed yet**; membership is a controlled input for stress testing.
- Draw eligible operator identities uniformly at random **inside each quota**, with no repeat identity in one committee. This uses seeded Python pseudorandom numbers, **not cryptographic consensus randomness**.
- One bond is `X` test YES. Each accepted assignment locks one independent bond for its service epoch plus `U` subsequent evidence epochs. An operator with another uncommitted bond can work in the next epoch, but cannot use it to buy a second simultaneous vote. Unselected lottery entrants do not lock their stake.
- Honest selected nodes vote with a configurable uptime probability. In the liveness stress test, **all adversarial selected nodes withhold their votes**, and earn no simulated completion reward. This is not a model of double-signing or arbitrary Byzantine attack strategies.
- Thresholds use **the planned committee size**, with finality requiring more than two-thirds and a boundary flag when attacker seats exceed one-third. A flagged committee is a *potentially unsafe composition*, not proof of a safety failure. Empty seats remain empty; quotas are not silently reassigned.
- Rewards are an illustrative YES amount per completed assignment; this is a budget estimate, **not minting, slashing, transfers, or a guaranteed yield**. The model does not yet implement evidence adjudication, malicious double-sign penalties, reputation updates, a challenge mechanism, or fees.
- Each attacking controller has a fixed quantity of collateral commitments. `--sybils-per-attacker` splits **the same bonds** across more identities. Every alias must have at least one X deposit. This tests how additional IDs affect draw frequency without inventing additional YES capital. The model assumes these registrations have already passed eligibility checks; it does not prove operator independence.
- A Yokefellow-reserved seat is assumed company-controlled and honest; stress tests of compromises, network correlated failures, and shared hosting are future work.

## Run

From the repository root (Python 3.10+, no dependencies):

```bash
python3 -m unittest discover -s scripts -p 'test_validator_lottery_sim.py' -v
python3 scripts/validator_lottery_sim.py
```

Each run produces JSON with the selected distribution, locked capital assumptions, vacant seats, rate of >1/3 adversarial committees, voting stalls, and a hypothetical reward total. Given the same settings and seed, reports are repeatable.

### Compare equal-collateral Sybil splits

```bash
python3 scripts/validator_lottery_sim.py --sybils-per-attacker 1
python3 scripts/validator_lottery_sim.py --sybils-per-attacker 4
```

The default setup has 20 seats (four Yokefellow, four per public bracket), 30 honest identities and three attacking controllers per bracket, 100 illustrative YES per bond, and four bonds per attacking controller. Both commands therefore give the same adversarial stake: **48 X commitments** across all four brackets. The first command creates 12 adversarial identities; the second creates 48. This intentionally tests whether more identities can help an attacker even if their capital is fixed.

Other examples:

```bash
# All-company committee for a proposed founding stage; adjust nodes and bonds.
python3 scripts/validator_lottery_sim.py --seats 4 --yokefellow-seats 4 --yokefellow-nodes 4

# Different ELO quotas; must add up to planned committee size.
python3 scripts/validator_lottery_sim.py --seats 20 --yokefellow-seats 4 --band-quotas 2,4,6,4

# Scarce collateral or longer misconduct-review windows.
python3 scripts/validator_lottery_sim.py --evidence-epochs 8 --honest-bonds 1
```

Run `python3 scripts/validator_lottery_sim.py --help` for all parameters. Do not interpret example YES values, percentages, ratings, or epochs as authorized monetary or consensus policy.

## Research priorities after this first test

1. Make ELO calculations and band migration explicitly auditable, with evidence confidence and gaming resistance; simulate newcomers flooding provisional seats.
2. Test controller identity assumptions, honest/malicious mixes in every bracket, shared machines, and company compromise; measure committee capture *across* repeated epochs and distinct trials.
3. Simulate penalties for unavailable signing separately from provable equivocation, challenge adjudication, slashable locked commitments, capital depletion, reserve replenishment, and rational incentives.
4. Model real network requirements: sync cost, disk, bandwidth, hardware tiers, committee rotation latency, heterogeneous proposer/attestor work and separate RPC/archive assignments.
5. Test fixed-budget YES issuance, fee allocation and validator service payments against network expenses before determining production parameters.
6. Independently verify the selector design and attack model before any consensus implementation or public launch decision.
