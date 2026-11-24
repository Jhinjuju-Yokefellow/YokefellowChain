# Population-scale lottery and reserve availability

The primary committee remains 40 seats (8 foundation, 32 public), with 20-seat reserve and 20-seat independent authority probes. Each of the five target registered populations includes 12 foundation nodes. The scale harness uses the existing selection, collateral, penalty, retry and recovery research models, not a uniform lottery in place of the actual policy.

## Cases

- Fixed attacker capital: 4,800 YES pledged and 576 YES liquid, 48 funded malicious identities at 100 YES per bond. Honest public nodes increase to achieve exact registered population.
- Growing attacker share: 5%, 10%, 20%, 30% and 40% of total registered nodes, with one funded bond and 12 liquid YES per malicious identity. Exact public population is distributed across four initial history brackets. For nonintegral counts, round down and report actual share.
- Optional shared-provider outages: same synthetic provider grouping and outage policy as previous research.
- Optional larger collateral: `--bond-yes 400` changes the number of funded identities in the fixed-capital case without changing the pledged/cash budgets. In share mode the number of attacker identities stays fixed and total attack capital grows.

The controller allocation spreads funded identities across controllers and brackets before adding aliases. All malicious controllers are assumed perfectly coordinated and know when they collectively reach the blocking threshold. That is a worst-case assumption, not a claim that real attackers have perfect knowledge. No user transaction fees are modeled or modified. Validator collateral is separate from end-user transaction pricing.

## Run

```bash
python3 -m unittest discover -s scripts -p 'test_population_scale_sim.py' -v
python3 scripts/population_scale_sim.py --mode fixed --trials 5 --epochs 100 | tee scale-fixed.jsonl
python3 scripts/population_scale_sim.py --mode shares --trials 5 --epochs 100 | tee scale-shares.jsonl
```

The default sizes are 200, 500, 1000, 5000, 10000. These are screening runs with 400 post-activation draws per case. They can reveal eligibility and selection failures, but cannot estimate extremely rare probabilities. Select individual cases for larger trial counts:

```bash
python3 scripts/population_scale_sim.py --nodes 1000 10000 --mode shares --shares 20 30 40 --trials 20 --epochs 200
python3 scripts/population_scale_sim.py --nodes 1000 10000 --mode fixed --outage --trials 5 --epochs 100
```

## Interpretation

The exact hypergeometric control assumes 32 uniformly sampled public seats and 14 malicious seats sufficient to block a full primary committee. The real selection uses reputation brackets, provider limits, collateral availability and known-controller restrictions. Do not equate the uniform baseline with empirical attack rates.

The eligibility diagnostic records registered and eligible operator counts by current bracket before primary selection, after claims and collateral replenishments. Eligibility means at least one available fully funded bond. It is not a guarantee of selection; bracket quotas, provider limits and known-controller limits can still exclude a candidate. It separately reports synthetic provider-online counts, minimum eligible counts, below-quota epochs, peak eligible malicious share and beginning/middle/end snapshots.

Reputation currently decays with elapsed epochs since the last duty. Larger pools naturally select individual operators less often, so this may produce a substantial provisional-band bottleneck. The experiment deliberately retains this behavior so it can expose the problem. No reputation-policy fix is assumed.

Reserve and authority availability are counterfactual diagnostics; they have no extra simulated bond locks or compensation, and no actual chain recovery. A separate authority can itself cause stalls. The provider model still has 16 public synthetic hosting groups regardless of registered population, so large counts are not evidence of infrastructure independence. Longer trial horizons and larger replication counts are necessary before drawing security conclusions.
