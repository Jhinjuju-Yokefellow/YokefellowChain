#!/usr/bin/env python3
"""Offline Yokefellow committee/ELO research simulation. Never touches live nodes.

All identity/hosting labels are *assumed known* inputs; the chain cannot infer
who controls an anonymous validator from its reputation score.
"""

import argparse
from collections import Counter
from dataclasses import dataclass, field
import json
import math
import random

BANDS = ('provisional', 'developing', 'established', 'veteran')
SEED_HISTORY = (2, 18, 65, 180)


@dataclass(frozen=True)
class Policy:
    seats: int = 20
    foundation_seats: int = 4
    quotas: tuple = (4, 4, 4, 4)
    honest_per_band: int = 35
    attacker_controllers_per_band: int = 3
    attacker_aliases: int = 1
    attacker_bonds_per_controller: int = 4
    honest_bonds: int = 2
    foundation_nodes: int = 4
    foundation_bonds: int = 5
    evidence_epochs: int = 3
    attack_at_epoch: int = 20
    attack_mode: str = 'withhold'
    identity_controls: str = 'hidden'  # 'known' tests perfect recognition, not discovery
    max_provider_seats: int = 4
    max_provisional_seats: int = 6
    max_low_confidence_seats: int = 6
    epochs: int = 60
    trials: int = 100
    honest_uptime: float = .995
    reward_yes: float = 1.0
    bond_yes: int = 100
    seed: int = 42

    def validate(self):
        ints = ('seats', 'foundation_seats', 'honest_per_band',
                'attacker_controllers_per_band', 'attacker_aliases',
                'attacker_bonds_per_controller', 'honest_bonds',
                'foundation_nodes', 'foundation_bonds', 'evidence_epochs',
                'attack_at_epoch', 'max_provider_seats', 'max_provisional_seats',
                'max_low_confidence_seats', 'epochs', 'trials', 'bond_yes', 'seed')
        for name in ints:
            value = getattr(self, name)
            if type(value) is not int or value < 0:
                raise ValueError(f'{name} must be a nonnegative integer')
        for name in ('seats', 'epochs', 'trials', 'attacker_aliases',
                     'attacker_bonds_per_controller', 'foundation_nodes',
                     'foundation_bonds', 'honest_bonds', 'bond_yes', 'max_provider_seats'):
            if getattr(self, name) < 1:
                raise ValueError(f'{name} must be positive')
        if self.seats < 4 or self.foundation_seats > self.seats:
            raise ValueError('invalid committee size or foundation seats')
        if len(self.quotas) != 4 or any(type(x) is not int or x < 0 for x in self.quotas):
            raise ValueError('quotas must contain four nonnegative integers')
        if self.foundation_seats + sum(self.quotas) != self.seats:
            raise ValueError('foundation seats + band quotas must equal seats')
        if self.attacker_controllers_per_band and self.attacker_aliases > self.attacker_bonds_per_controller:
            raise ValueError('each attacking alias needs at least one independent collateral bond')
        if self.attack_mode not in ('withhold', 'equivocate'):
            raise ValueError('attack_mode must be withhold or equivocate')
        if self.identity_controls not in ('known', 'hidden'):
            raise ValueError('identity_controls must be known or hidden')
        if not math.isfinite(self.honest_uptime) or not 0 <= self.honest_uptime <= 1:
            raise ValueError('honest_uptime must be in [0, 1]')
        if not math.isfinite(self.reward_yes) or self.reward_yes < 0:
            raise ValueError('reward_yes must be finite and nonnegative')


@dataclass
class Evidence:
    assigned: int = 0
    successes: int = 0
    missed: int = 0
    faults: int = 0  # cryptographically provable equivocation (assumed detected)
    last_epoch: int = -1
    first_epoch: int = -1
    # Long-term record cannot be erased by a newer streak of good performance.
    recent: list = field(default_factory=list)

    def observe(self, outcome, epoch):
        if outcome not in ('success', 'missed', 'equivocation'):
            raise ValueError('outcome must be objectively verified')
        if self.first_epoch == -1:
            self.first_epoch = epoch
        self.assigned += 1
        self.last_epoch = epoch
        if outcome == 'success':
            self.successes += 1
            self.recent.append(1)
        else:
            self.missed += outcome == 'missed'
            self.faults += outcome == 'equivocation'
            self.recent.append(0)
        self.recent[:] = self.recent[-20:]

    def confidence_lower_bound(self):
        """Wilson 95% lower bound; no perfect score on two successes."""
        n = self.assigned
        if n == 0:
            return 0.0
        p = self.successes / n
        z = 1.96
        return max(0.0, (p + z*z/(2*n) - z*math.sqrt((p*(1-p)+z*z/(4*n))/n))
                   / (1+z*z/n))

    def rating(self, epoch):
        """A research score, NOT a chess ELO/Glicko model or trusted oracle."""
        bound = self.confidence_lower_bound()
        recent = sum(self.recent) / len(self.recent) if self.recent else 0
        exposure = min(1, math.log1p(self.assigned) / math.log1p(180))
        inactivity = max(0, epoch - self.last_epoch - 12) if self.last_epoch >= 0 else 12
        return max(0, round(400 + 350*bound + 100*recent + 150*exposure
                            - 6*inactivity - 250*self.faults - 12*self.missed, 2))

    def band(self, epoch):
        if self.faults:
            return 'suspended'
        bound = self.confidence_lower_bound()
        if self.assigned >= 120 and bound >= .92 and self.rating(epoch) >= 850:
            return 'veteran'
        if self.assigned >= 45 and bound >= .85 and self.rating(epoch) >= 760:
            return 'established'
        if self.assigned >= 12 and bound >= .72 and self.rating(epoch) >= 680:
            return 'developing'
        return 'provisional'

    def low_confidence(self):
        return self.assigned < 12 or self.confidence_lower_bound() < .70


@dataclass
class Operator:
    identity: str
    controller: str
    provider: str
    foundation: bool
    adversarial: bool
    bonds: list
    evidence: Evidence
    selected_last_epoch: int = -100

    def available(self, epoch):
        return not self.evidence.faults and any(release <= epoch for release in self.bonds)

    def assign(self, epoch, window):
        for i, release in enumerate(self.bonds):
            if release <= epoch:
                self.bonds[i] = epoch + window + 1
                self.selected_last_epoch = epoch
                return
        raise ValueError('no unlocked collateral for assignment')


def seeded_evidence(group_index):
    """Synthetic earned history, not a real-world identity credential."""
    n = SEED_HISTORY[group_index]
    e = Evidence()
    for i in range(n):
        e.observe('success', -n + i)
    e.last_epoch = 0  # synthetic histories end just before the first simulated epoch
    return e


def population(p):
    p.validate()
    ops = []
    for i in range(p.foundation_nodes):
        ops.append(Operator(f'YF-{i}', 'Yokefellow', f'yf-host-{i}', True, False,
                            [0] * p.foundation_bonds, seeded_evidence(3)))
    for group_index in range(4):
        for i in range(p.honest_per_band):
            # Infrastructure groups are illustrative; 16 distinguishable providers.
            provider = f'host-{(i * 3 + group_index) % 16}'
            ops.append(Operator(f'h-{group_index}-{i}', f'h-{group_index}-{i}',
                                provider, False, False, [0] * p.honest_bonds,
                                seeded_evidence(group_index)))
        for j in range(p.attacker_controllers_per_band):
            controller = f'a-{group_index}-{j}'
            for alias in range(p.attacker_aliases):
                bonds = (p.attacker_bonds_per_controller // p.attacker_aliases
                         + (alias < p.attacker_bonds_per_controller % p.attacker_aliases))
                ops.append(Operator(f'{controller}-{alias}', controller,
                                    f'host-{(j * 5 + alias + group_index) % 16}',
                                    False, True, [0] * bonds,
                                    seeded_evidence(group_index)))
    return ops


def choose(p, ops, epoch, rng):
    """Stratified draws with shared-host and *known* controller caps.

    Random candidate shuffling plus hard constraints; quota gaps can be filled
    from another band only when doing so respects all caps. Empty seats remain
    empty rather than silently relaxing safety constraints.
    """
    reserved = [o for o in ops if o.foundation and o.available(epoch)]
    rng.shuffle(reserved)
    chosen = reserved[:p.foundation_seats]
    public = [o for o in ops if not o.foundation and o.available(epoch)]
    rng.shuffle(public)
    providers = Counter()
    identities = set()
    controllers = set()
    counts = Counter()
    for op in chosen:
        op.assign(epoch, p.evidence_epochs)
    def accept(op):
        band = op.evidence.band(epoch)
        ctrl = op.controller if p.identity_controls == 'known' else op.identity
        if op.identity in identities or ctrl in controllers:
            return False
        if providers[op.provider] >= p.max_provider_seats:
            return False
        if band == 'provisional' and counts['provisional'] >= p.max_provisional_seats:
            return False
        if op.evidence.low_confidence() and counts['low-confidence'] >= p.max_low_confidence_seats:
            return False
        identities.add(op.identity)
        controllers.add(ctrl)
        providers[op.provider] += 1
        counts[band] += 1
        counts['low-confidence'] += int(op.evidence.low_confidence())
        chosen.append(op)
        op.assign(epoch, p.evidence_epochs)
        return True
    for band, quota in zip(BANDS, p.quotas):
        needed = quota
        for op in public:
            if needed <= 0:
                break
            if op.evidence.band(epoch) == band and accept(op):
                needed -= 1
    # Shortage substitution: apply the same caps, do not make qualification disappear.
    if len(chosen) < p.seats:
        for op in public:
            if len(chosen) >= p.seats:
                break
            accept(op)
    return chosen


def simulate(p):
    p.validate()
    summary = Counter()
    groups = Counter()
    max_hostile = 0
    total_bonds = sum(len(o.bonds) for o in population(p))
    threshold = p.seats // 3 + 1  # > one-third
    finality = 2 * p.seats // 3 + 1  # > two-thirds
    for trial in range(p.trials):
        ops = population(p)
        rng = random.Random(p.seed + trial)
        for epoch in range(p.epochs):
            chosen = choose(p, ops, epoch, rng)
            summary['epochs'] += 1
            summary['seats_filled'] += len(chosen)
            summary['seats_unfilled'] += p.seats - len(chosen)
            hostile = sum(o.adversarial and epoch >= p.attack_at_epoch for o in chosen)
            max_hostile = max(max_hostile, hostile)
            if hostile >= threshold:
                summary['over_one_third_attacker'] += 1
                if epoch >= p.attack_at_epoch:
                    summary['post_activation_exposure'] += 1
            if epoch < p.attack_at_epoch:
                summary['pre_attack_epochs'] += 1
            else:
                summary['attack_epochs'] += 1
                summary['attacker_seats_after_activation'] += hostile
            votes = 0
            for op in chosen:
                band_at_selection = op.evidence.band(epoch)
                groups['foundation' if op.foundation else band_at_selection] += 1
                if op.adversarial and epoch >= p.attack_at_epoch:
                    outcome = ('equivocation' if p.attack_mode == 'equivocate'
                               else 'missed')
                    summary['attacks'] += 1
                else:
                    outcome = 'success' if rng.random() < p.honest_uptime else 'missed'
                if outcome == 'success':
                    votes += 1
                    summary['completions'] += 1
                elif outcome == 'equivocation':
                    summary['provable_equivocations'] += 1
                    # Assume immediate, objective detection and exclusion next draw.
                else:
                    summary['missed_votes'] += 1
                op.evidence.observe(outcome, epoch)
            if votes < finality:
                summary['stalled_epochs'] += 1
                if epoch >= p.attack_at_epoch:
                    summary['stalled_after_attack'] += 1
            if len(chosen) < p.seats:
                summary['undersized_epochs'] += 1
    n = summary['epochs']
    return {
        'research_only': True,
        'config': {
            'seats': p.seats, 'foundation_seats': p.foundation_seats,
            'band_quotas': dict(zip(BANDS, p.quotas)),
            'honest_per_band': p.honest_per_band,
            'attacker_controllers_per_band': p.attacker_controllers_per_band,
            'attacker_aliases_per_controller': p.attacker_aliases,
            'attacker_bonds_per_controller': p.attacker_bonds_per_controller,
            'identity_controls': p.identity_controls,
            'attack_mode': p.attack_mode, 'attack_at_epoch': p.attack_at_epoch,
            'max_provider_seats': p.max_provider_seats,
            'max_provisional_seats': p.max_provisional_seats,
            'max_low_confidence_seats': p.max_low_confidence_seats,
            'evidence_epochs': p.evidence_epochs, 'trials': p.trials,
            'epochs_per_trial': p.epochs, 'seed': p.seed,
        },
        'collateral': {
            'total_bonds': total_bonds,
            'illustrative_yes_at_x_per_bond': total_bonds * p.bond_yes,
            'adversary_bonds': 4*p.attacker_controllers_per_band*p.attacker_bonds_per_controller,
        },
        'metrics': {
            'epochs': n,
            'seats_filled': summary['seats_filled'],
            'undersized_epoch_rate': round(summary['undersized_epochs']/n, 6),
            'potential_byzantine_exposure_rate': round(summary['over_one_third_attacker']/n, 6),
            'post_activation_exposure_rate': round(summary['post_activation_exposure']/summary['attack_epochs'], 6)
                if summary['attack_epochs'] else None,
            'post_activation_stall_rate': round(summary['stalled_after_attack']/summary['attack_epochs'], 6)
                if summary['attack_epochs'] else None,
            'overall_stall_rate': round(summary['stalled_epochs']/n, 6),
            'max_adversarial_seats': max_hostile,
            'attacker_seats_after_activation': summary['attacker_seats_after_activation'],
            'completed_assignments': summary['completions'],
            'missed_votes': summary['missed_votes'],
            'equivocations_assumed_proven': summary['provable_equivocations'],
            'illustrative_yes_service_budget': round(summary['completions']*p.reward_yes, 6),
            'selected_by_reputation_group': dict(sorted(groups.items())),
        },
        'warnings': [
            'This is not CometBFT consensus or a proof of safety or Sybil resistance.',
            'Synthetic histories start at four tenure levels; no verified human identities.',
            'The reputation rating is an illustrative Wilson/recency/experience score, not certified ELO.',
            'Known-controller mode assumes perfect external identity evidence; hidden mode assumes none.',
            'A reported exposed committee is not an observed double-spend or safety failure.',
            'No chain changes, funds, real penalties, randomness beacon or issuance.',
            'Correlated outages, network partitions, bribery, adaptive attacks and governance are unmodeled.',
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for key in Policy.__dataclass_fields__:
        if key == 'quotas':
            parser.add_argument('--quotas', default=None, help='four integers separated by commas')
        else:
            default = getattr(Policy(), key)
            parser.add_argument('--' + key.replace('_', '-'), default=default, type=type(default))
    opts = vars(parser.parse_args(argv))
    quotas = opts.pop('quotas')
    if quotas:
        try:
            opts['quotas'] = tuple(int(x) for x in quotas.split(','))
        except ValueError:
            parser.error('quotas must be comma-separated integers')
    else:
        remaining = opts['seats'] - opts['foundation_seats']
        opts['quotas'] = tuple(remaining//4 + (i < remaining % 4) for i in range(4))
    try:
        result = simulate(Policy(**opts))
    except ValueError as e:
        parser.error(str(e))
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
