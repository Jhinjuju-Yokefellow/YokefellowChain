#!/usr/bin/env python3
"""Population-scale lottery research using the actual resilience selection policy.

Each case runs independent duty-window simulations with the existing reward,
bond, penalty, reputation and retry rules. Recovery is a separate availability
probe, not implemented chain finality. Results are emitted one JSON line per case.
"""
import argparse
from collections import Counter
from math import comb
import json

import committee_resilience_sim as model

FOUNDATION = 12
SIZES = (200, 500, 1000, 5000, 10000)
SHARES = (5, 10, 20, 30, 40)
BANDS = (*model.base.BANDS, 'foundation')


def uniform_tail(public, attackers, draws=32, threshold=14):
    """Exact ideal uniform lottery control, not the actual bracket policy."""
    if not 0 <= attackers <= public or not 0 <= draws <= public:
        raise ValueError('invalid uniform lottery population')
    lower = max(threshold, draws-(public-attackers), 0)
    upper = min(draws, attackers)
    return sum(comb(attackers,k)*comb(public-attackers,draws-k)
               for k in range(lower,upper+1))/comb(public,draws)


def make_policy(nodes, share=None, *, bond=100, trials=5, epochs=100,
                seed=42, outage=False, fixed_principal=4800, fixed_cash=576,
                penalty_window=20, attack_epoch=20):
    if type(nodes) is not int or nodes < 80:
        raise ValueError('population must support 80 configured roles')
    if share is None:
        attackers, remainder = divmod(fixed_principal,bond)
        if remainder or attackers < 1:
            raise ValueError('fixed budget must fund a whole positive number of bonds')
        principal, cash = fixed_principal, fixed_cash
    else:
        if type(share) is not int or not 1 <= share <= 90:
            raise ValueError('attacker share must be an integer percentage from 1 to 90')
        attackers = nodes*share//100
        principal, cash = attackers*bond, attackers*12
    honest_public = nodes-FOUNDATION-attackers
    if honest_public < 1:
        raise ValueError('need at least one honest public operator')
    if not 0 <= attack_epoch < epochs:
        raise ValueError('attack epoch must be within run')
    return model.Policy(
        seats=40, foundation_seats=8, quotas=(8,8,8,8),
        foundation_nodes=FOUNDATION, honest_public_nodes=honest_public,
        adversaries_per_band=(attackers+15)//16, attacker_aliases=4,
        attacker_bonds_per_controller=4, attacker_principal_budget_yes=principal,
        attacker_extra_budget_yes=cash, bond_yes=bond, trials=trials,
        epochs=epochs, seed=seed, attack_epoch=attack_epoch,
        penalty_source='bond', bond_repair='wallet', penalty_scope='miss',
        miss_penalty_multiplier=5, penalty_schedule='rolling',
        penalty_history_window=penalty_window, cooldown_mode='rolling',
        recovery_probe=1, reserve_seats=20, authority_seats=20,
        outage_probability=.10 if outage else 0, outage_providers=6 if outage else 0,
        outage_duration=3)


class ScaleTrial(model.Trial):
    def __init__(self,p,number=0):
        super().__init__(p,number)
        self.eligible_sums = Counter()
        self.eligible_min = {}
        self.eligible_max_bad_fraction = Counter()
        self.snapshots = {}
        self.eligible_samples = 0

    def choose(self,epoch):
        # Called after claims, wallet repair, and outage update, before selection
        # locks the chosen primary bonds. Count unique eligible identities, not
        # available bond units. Provider/known-controller caps still apply later.
        p = self.p
        if epoch >= p.attack_epoch:
            counts = {band: Counter() for band in BANDS}
            for op in self.operators:
                band = 'foundation' if op.foundation else op.record.band(epoch)
                row = counts[band]
                row['registered'] += 1
                row['registered_attacker'] += int(op.malicious)
                if op.available_bond(epoch,p.bond_yes) is not None:
                    row['eligible'] += 1
                    row['eligible_attacker'] += int(op.malicious)
                    online = op.provider not in self.offline_providers
                    row['eligible_provider_online'] += int(online)
                    row['eligible_online_attacker'] += int(online and op.malicious)
                    row['eligible_low_confidence'] += int(not op.foundation and op.record.low_confidence())
            self.eligible_samples += 1
            fields = ('registered','registered_attacker','eligible','eligible_attacker',
                      'eligible_provider_online','eligible_online_attacker','eligible_low_confidence')
            for band,row in counts.items():
                for field in fields:
                    self.eligible_sums[band,field] += row[field]
                n = row['eligible']
                self.eligible_min[band] = min(self.eligible_min.get(band,n),n)
                if n:
                    self.eligible_max_bad_fraction[band] = max(
                        self.eligible_max_bad_fraction[band],row['eligible_attacker']/n)
                self.eligible_sums[band,'empty_epochs'] += int(not n)
                quota = p.foundation_seats if band=='foundation' else p.quotas[model.base.BANDS.index(band)]
                self.eligible_sums[band,'below_quota_epochs'] += int(n<quota)
            if epoch in (p.attack_epoch,(p.attack_epoch+p.epochs-1)//2,p.epochs-1):
                self.snapshots[epoch] = {band: dict(row) for band,row in counts.items()}
        return super().choose(epoch)


def simulate_case(p, share=None):
    p.validate()
    total, sums, max_bad = Counter(), Counter(), Counter()
    minima, snapshots = {}, {}
    sample_count = worst = 0
    funding = None
    for i in range(p.trials):
        t = ScaleTrial(p,i)
        if funding is None:
            registered = len(t.operators)
            attackers = sum(o.malicious for o in t.operators)
            funding = dict(registered_nodes=registered, attacker_nodes=attackers,
                           actual_attacker_fraction=attackers/registered,
                           public_attacker_fraction=attackers/(registered-p.foundation_nodes),
                           attacker_controllers=len({o.controller for o in t.operators if o.malicious}),
                           attacker_pledged_yes=t.adversarial_initial,
                           attacker_liquid_yes=t.initial_attacker_wallet,
                           honest_pledged_yes=t.original_total-t.adversarial_initial,
                           honest_liquid_yes=t.initial_wallet-t.initial_attacker_wallet,
                           prefunded_primary_rewards_yes=t.initial_reward_pool)
        for epoch in range(p.epochs):
            t.tick(epoch)
        total.update(t.stats)
        sums.update(t.eligible_sums)
        sample_count += t.eligible_samples
        worst = max(worst,t.selected_max_attackers)
        for band,n in t.eligible_min.items():
            minima[band] = min(minima.get(band,n),n)
        for band,fraction in t.eligible_max_bad_fraction.items():
            max_bad[band] = max(max_bad[band],fraction)
        for epoch,by_band in t.snapshots.items():
            for band,row in by_band.items():
                snapshots.setdefault(epoch,{}).setdefault(band,Counter()).update(row)
    n=total['attack_epochs']
    all_epochs=total['epochs']
    assert n == sample_count > 0
    def net(group):
        return (total[group+'_rewards_yes']-total[group+'_fines_yes'])/p.trials
    bands={}
    for band in BANDS:
        eligible=sums[band,'eligible']
        bands[band]=dict(
            mean_registered=sums[band,'registered']/n,
            mean_registered_attackers=sums[band,'registered_attacker']/n,
            mean_eligible=eligible/n,
            mean_eligible_attackers=sums[band,'eligible_attacker']/n,
            mean_eligible_provider_online=sums[band,'eligible_provider_online']/n,
            mean_eligible_online_attackers=sums[band,'eligible_online_attacker']/n,
            mean_eligible_low_confidence=sums[band,'eligible_low_confidence']/n,
            eligible_attacker_fraction=sums[band,'eligible_attacker']/eligible if eligible else None,
            maximum_eligible_attacker_fraction=max_bad[band],
            min_eligible=minima[band],
            empty_epochs=sums[band,'empty_epochs'],
            below_quota_epochs=sums[band,'below_quota_epochs'])
    return {
        'case': 'fixed_capital' if share is None else 'growing_attacker_share',
        'target_attacker_percent':share,
        'configuration':dict(trials=p.trials,epochs=p.epochs,seed=p.seed,attack_epoch=p.attack_epoch,
                             primary_seats=p.seats,foundation_seats=p.foundation_seats,
                             reserve_seats=p.reserve_seats,authority_seats=p.authority_seats,
                             bond_yes=p.bond_yes,penalty_history_window=p.penalty_history_window,
                             outage_probability=p.outage_probability),
        'population_and_capital':funding,
        'ideal_uniform_blocking_probability':uniform_tail(
            funding['registered_nodes']-p.foundation_nodes,funding['attacker_nodes']),
        'eligible_bands_after_activation':bands,
        'mean_band_snapshots': {epoch:{band:{k:v/p.trials for k,v in row.items()}
                                    for band,row in by_band.items()} for epoch,by_band in snapshots.items()},
        'primary':dict(post_attack_epochs=n,blocking_opportunities=total['blocking_opportunity_epochs'],
                       blocking_opportunity_rate=total['blocking_opportunity_epochs']/n,
                       worst_attacker_seats=worst,mean_attacker_seats=total['attack_seat_assignments']/n,
                       unresolved_stalls=total['post_attack_unresolved_stalls'],
                       stall_rate=total['post_attack_unresolved_stalls']/n,
                       conflicting_certificate_probes=total['conflicting_valid_certificates'],
                       mean_filled_seats=total['filled']/all_epochs,
                       undersized_epochs=total['undersized_epochs'],
                       deliberate_withholds=total['deliberate_withholds']),
        'recovery_probe':dict(
            mean_reserve_seats=total['recovery_reserve_filled_seats']/all_epochs,
            mean_authority_seats=total['recovery_authority_filled_seats']/all_epochs,
            both_roles_full_epochs=total['recovery_both_roles_full'],
            authority_quorum_epochs=total['recovery_authority_quorum'],
            authority_intersection_exposed_epochs=total['recovery_authority_intersection_exposed'],
            primary_blocked_by_authority=total['recovery_primary_blocked_by_authority'],
            post_attack_reserve_finality_probes=total['post_attack_recovery_reserve_finality_probe'],
            post_attack_unresolved_probes=total['post_attack_recovery_unresolved_probe'],
            post_attack_unresolved_probe_rate=total['post_attack_recovery_unresolved_probe']/n),
        'economy_mean_yes_per_trial':dict(
            attacker_net=net('attacker'),honest_net=net('honest'),
            attacker_fines=total['attacker_fines_yes']/p.trials,
            honest_fines=total['honest_fines_yes']/p.trials,
            attacker_principal_redeposited=total['attacker_principal_redeposited_yes']/p.trials,
            honest_principal_redeposited=total['honest_principal_redeposited_yes']/p.trials),
        'limits': [
            'All attacker controllers coordinate perfectly and know the number of selected malicious identities.',
            'Eligible counts precede quota, provider and known-controller caps; provider-online is a synthetic outage diagnostic, not proof of connectivity.',
            'Current reputation age decay is unchanged, including inactivity from not being selected.',
            'Public provider labels remain 16 synthetic shared groups; larger population does not imply more independent providers.',
            'Recovery is counterfactual; reserve and authority duties do not lock additional bonds or earn rewards, and actual asynchronous finality is not modeled.',
            'No external capital inflow or additional identities during a trial; zero observed attacks does not establish zero risk. Uniform probability is a separate idealized control.',
        ]}


def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--nodes',type=int,nargs='+',default=list(SIZES))
    ap.add_argument('--shares',type=int,nargs='+',default=list(SHARES))
    ap.add_argument('--mode',choices=('fixed','shares','both'),default='both')
    ap.add_argument('--bond-yes',type=int,default=100)
    ap.add_argument('--fixed-principal',type=int,default=4800)
    ap.add_argument('--fixed-cash',type=int,default=576)
    ap.add_argument('--trials',type=int,default=5)
    ap.add_argument('--epochs',type=int,default=100)
    ap.add_argument('--attack-epoch',type=int,default=20)
    ap.add_argument('--seed',type=int,default=42)
    ap.add_argument('--penalty-window',type=int,default=20)
    ap.add_argument('--outage',action='store_true')
    args=ap.parse_args(argv)
    cases=([None] if args.mode in ('fixed','both') else []) + (args.shares if args.mode in ('shares','both') else [])
    for nodes in args.nodes:
        for share in cases:
            p=make_policy(nodes,share,bond=args.bond_yes,trials=args.trials,epochs=args.epochs,
                          seed=args.seed,outage=args.outage,fixed_principal=args.fixed_principal,
                          fixed_cash=args.fixed_cash,penalty_window=args.penalty_window,
                          attack_epoch=args.attack_epoch)
            print(json.dumps(simulate_case(p,share),separators=(',',':')),flush=True)


if __name__=='__main__':
    main()
