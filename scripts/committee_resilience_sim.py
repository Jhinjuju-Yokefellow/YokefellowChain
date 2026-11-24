#!/usr/bin/env python3
"""Committee resilience and certificate research using the existing YES economy."""
import argparse
from collections import Counter
from dataclasses import dataclass, asdict, replace
import hashlib
import json
import random

import evidence_slashing_sim as base
import committee_handoff as handoff
import reserve_recovery as recovery


@dataclass(frozen=True)
class Policy(base.Policy):
    attack_strategy: str = 'quorum'
    band_policy: str = 'flexible'  # flexible spillover, or strict quotas
    attacker_motivation: str = 'destructive'  # or economic
    disruption_value_yes: int = 20  # assumed external benefit per successful stall
    retry_rounds: int = 2
    check_replacement: int = 1
    recovery_probe: int = 0  # optional preselected reserve and separate authority diagnostic
    reserve_seats: int = 20
    authority_seats: int = 20
    compromised_foundation_nodes: int = 0
    outage_probability: float = 0.0  # chance of starting a shared-provider outage per epoch
    outage_providers: int = 0
    outage_duration: int = 3  # entire epochs, including retries

    def validate(self):
        super().validate()
        if self.attack_mode != 'withhold' or self.attack_strategy != 'quorum':
            raise ValueError('resilience experiments use quorum withholding; certificate tests are separate probes')
        if self.band_policy not in ('flexible', 'strict'):
            raise ValueError('band_policy must be flexible or strict')
        if self.attacker_motivation not in ('destructive', 'economic'):
            raise ValueError('attacker_motivation must be destructive or economic')
        for name in ('disruption_value_yes', 'retry_rounds', 'check_replacement',
                     'compromised_foundation_nodes', 'outage_providers', 'outage_duration',
                     'recovery_probe', 'reserve_seats', 'authority_seats'):
            n = getattr(self, name)
            if type(n) != int or n < 0:
                raise ValueError(name + ' must be a nonnegative integer')
        if self.recovery_probe not in (0, 1) or min(self.reserve_seats, self.authority_seats) < 4:
            raise ValueError('invalid reserve recovery configuration')
        if self.check_replacement not in (0, 1):
            raise ValueError('check_replacement must be 0 or 1')
        if self.compromised_foundation_nodes > self.foundation_nodes:
            raise ValueError('compromised reserved nodes exceed foundation population')
        if not 0 <= self.outage_probability <= 1:
            raise ValueError('outage_probability must be between 0 and 1')
        if self.outage_probability and (not self.outage_providers or not self.outage_duration):
            raise ValueError('enabled outages need positive provider count and duration')
        if self.compromised_foundation_nodes and self.identity_proof_fraction:
            raise ValueError('do not treat compromised foundation nodes as fraudulent registration aliases')


def quorum(n):
    return 2*n//3 + 1


def should_attack(p, adversaries, records=None):
    """Economic case compares hypothetical external benefit with immediate cost.

    No such benefit is credited to the YES ledger. This is not a strategic
    equilibrium or a prediction of attacker behavior.
    """
    if adversaries < (p.attack_threshold or p.seats - quorum(p.seats) + 1):
        return False
    if p.attacker_motivation == 'destructive':
        return True
    if p.penalty_schedule == 'rolling':
        if records is None or len(records) != adversaries:
            raise ValueError('rolling economic attack requires each selected attacker history')
        cost = sum(p.reward_yes + p.duty_penalty_yes(record, prospective=True)
                   for record in records)
    else:
        cost = adversaries * (p.reward_yes + p.miss_penalty_yes())
    return p.disruption_value_yes > cost


@dataclass(frozen=True)
class Block:
    height: int
    parent: str
    name: str
    sender: str
    receiver: str
    amount: int


@dataclass(frozen=True)
class Vote:
    member: str
    committee: str
    height: int
    block: str


def block_id(block):
    # Bind an authenticated vote to the complete candidate, not its display name.
    data = json.dumps(asdict(block), sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(data.encode('utf-8')).hexdigest()


def valid_transition(block, balances, height, parent):
    return (block.height == height and block.parent == parent
            and type(block.amount) is int and block.amount > 0
            and block.sender != block.receiver
            and balances.get(block.sender, 0) >= block.amount)


def accepts(block, votes, members, committee, seats, balances, height, parent):
    """Toy certificate verifier: signatures are abstract authenticated identities.

    No real signatures, fork choice, rounds, proposer selection or EVM execution.
    Each certificate independently validates its transition against the same parent.
    """
    if len(members) > seats or not valid_transition(block, balances, height, parent):
        return False
    signers = set()
    digest = block_id(block)
    for vote in votes:
        if (vote.member not in members or vote.member in signers
                or vote.committee != committee or vote.height != height
                or vote.block != digest):
            return False
        signers.add(vote.member)
    return len(signers) >= quorum(seats)


def certificate_probe(selected, seats, epoch):
    """Construct bounded synthetic witnesses, not a network attack implementation.

    Two alternative individually valid payments use the same source balance.
    Each honest signer votes for at most one alternative. The test assumes all
    selected attackers equivocate, with adversarially partitioned honest votes.
    This is a counterfactual separate from the withholding strategy and economy.
    """
    committee = 'primary'
    height = epoch + 1
    parent = 'parent'
    balances = {'source': 10}
    members = {o.identity for o, _ in selected}
    malicious = [o.identity for o, _ in selected if o.malicious]
    honest = [o.identity for o, _ in selected if not o.malicious]
    q = quorum(seats)
    bad = malicious[:q]
    needed = max(0, q-len(bad))
    left = Block(height, parent, 'A', 'source', 'left', 10)
    right = Block(height, parent, 'B', 'source', 'right', 10)
    invalid = Block(height, parent, 'INVALID', 'source', 'right', 11)
    def votes(block, names):
        digest = block_id(block)
        return [Vote(x, committee, height, digest) for x in names]
    def verify(block, names):
        return accepts(block, votes(block, names), members, committee, seats,
                       balances, height, parent)
    left_names = bad + honest[:needed]
    right_names = bad + honest[needed:2*needed]
    return {
        'conflicting_valid_certificates': int(verify(left, left_names) and
                                               verify(right, right_names)),
        'invalid_transition_rejected_despite_quorum': int(len(bad) >= q and
                                                            not verify(invalid, bad)),
        'invalid_transition_accepted': int(verify(invalid, bad)),
    }


def select_candidates(trial, epoch, rng, excluded=(), policy=None):
    """Pure candidate selection; no custody changes, no fallback authorization."""
    p = trial.p if policy is None else policy
    excluded = set(excluded)
    pool = [o for o in trial.operators if o.identity not in excluded
            and o.available_bond(epoch, p.bond_yes)]
    foundation = [o for o in pool if o.foundation]
    public = [o for o in pool if not o.foundation]
    rng.shuffle(foundation)
    rng.shuffle(public)
    selected = []
    counts = Counter()
    providers = Counter()
    seen = set()
    controllers = set()
    def accept(o):
        b = o.available_bond(epoch, p.bond_yes)
        band = o.record.band(epoch)
        controller = o.controller if o.controller in trial.known_controllers else o.identity
        if b is None or o.identity in seen or controller in controllers:
            return False
        if providers[o.provider] >= p.max_provider_seats:
            return False
        if not o.foundation:
            if band == 'provisional' and counts['provisional'] >= p.max_provisional_seats:
                return False
            if o.record.low_confidence() and counts['low_confidence'] >= p.max_low_confidence_seats:
                return False
            counts[band] += 1
            counts['low_confidence'] += int(o.record.low_confidence())
        providers[o.provider] += 1
        seen.add(o.identity)
        controllers.add(controller)
        selected.append((o, b))
        return True
    for o in foundation:
        if len(selected) >= p.foundation_seats:
            break
        accept(o)
    for band, limit in zip(base.BANDS, p.quotas):
        for o in public:
            if counts[band] >= limit or len(selected) >= p.seats:
                break
            if o.record.band(epoch) == band:
                accept(o)
    if p.band_policy == 'flexible':
        for o in public:
            if len(selected) >= p.seats:
                break
            accept(o)
    return selected


class Trial(base.Trial):
    def __init__(self, p, number=0):
        super().__init__(p, number)
        # Diagnostic probes must not perturb the primary lottery RNG.
        self.retry_rng = random.Random(p.seed + number + 10000019)
        self.replacement_rng = random.Random(p.seed + number + 20000033)
        self.outage_rng = random.Random(p.seed + number + 30000041)
        self.recovery_rng = random.Random(p.seed + number + 40000063)
        # Mark compromised legitimate operators, not extra identities or bonds.
        compromised = [o for o in self.operators if o.foundation][:p.compromised_foundation_nodes]
        for o in compromised:
            o.malicious = True
        self.adversarial_initial = sum(b.principal for o in self.operators if o.malicious for b in o.bonds)
        self.initial_attacker_reserve = sum(o.performance_reserve for o in self.operators if o.malicious)
        self.initial_attacker_wallet = sum(o.reward_wallet for o in self.operators if o.malicious)
        self.providers = sorted({o.provider for o in self.operators})
        if p.outage_providers > len(self.providers):
            raise ValueError('outage provider count exceeds synthetic provider population')
        self.offline_providers = set()
        self.outage_until = 0

    def update_outage(self, epoch):
        p = self.p
        if epoch >= self.outage_until:
            self.offline_providers.clear()
            if p.outage_probability and self.outage_rng.random() < p.outage_probability:
                self.offline_providers.update(self.outage_rng.sample(self.providers, p.outage_providers))
                self.outage_until = epoch + p.outage_duration
                self.stats['outage_events'] += 1
        self.stats['outage_epochs'] += int(bool(self.offline_providers))

    def choose(self, epoch):
        selected = select_candidates(self, epoch, self.rng)
        for op, bond in selected:
            assert bond.available(epoch, self.p.bond_yes)
            bond.liability_until = epoch + self.p.evidence_epochs + 1
            bond.lock_until = bond.liability_until
        return selected

    def preselect_recovery(self, selected, epoch):
        p = self.p
        def role_policy(size):
            reserved = size*p.foundation_seats//p.seats
            public = size-reserved
            quotas = tuple(public//4 + int(i < public%4) for i in range(4))
            return replace(p, seats=size, foundation_seats=reserved, quotas=quotas)
        prior = {o.identity for o, _ in selected}
        standby = select_candidates(self, epoch, self.recovery_rng, prior,
                                    role_policy(p.reserve_seats))
        prior.update(o.identity for o, _ in standby)
        authority = select_candidates(self, epoch, self.recovery_rng, prior,
                                      role_policy(p.authority_seats))
        plan = recovery.Plan('research', epoch+1, 'assumed-checkpoint-'+str(epoch),
                             handoff.Committee(0,p.seats,tuple(o.identity for o,_ in selected)),
                             handoff.Committee(0,p.reserve_seats,tuple(o.identity for o,_ in standby)),
                             handoff.Committee(0,p.authority_seats,tuple(o.identity for o,_ in authority)))
        return plan, standby, authority

    def record_recovery(self, prepared, participated, active):
        plan, standby, authority = prepared
        # Conservative stress: all active malicious reserve/authority members
        # withhold. Honest availability uses an independent diagnostic RNG.
        def voters(group):
            return {o.identity for o,_ in group if o.provider not in self.offline_providers
                    and not (active and o.malicious)
                    and self.recovery_rng.random() < self.p.honest_uptime}
        adversaries = {o.identity for o in self.operators if active and o.malicious}
        result = recovery.probe(plan, participated, voters(standby), voters(authority), adversaries)
        self.stats.update(result)
        self.stats['recovery_reserve_filled_seats'] += len(standby)
        self.stats['recovery_authority_filled_seats'] += len(authority)
        self.stats['recovery_both_roles_full'] += int(len(standby)==self.p.reserve_seats and len(authority)==self.p.authority_seats)
        if active:
            self.stats['post_attack_recovery_unresolved_probe'] += result['recovery_unresolved_probe']
            self.stats['post_attack_recovery_reserve_finality_probe'] += result['recovery_reserve_finality_probe']

    def tick(self, epoch):
        p = self.p
        self.process_claims(epoch)
        if p.enforcement:
            self.reveal_fraud(epoch)
        self.update_outage(epoch)
        self.prepare_bonds(epoch)
        # Observe eligibility immediately before selection, once per epoch.
        # This counts bond-lock exclusion separately from depleted reserves or bans.
        for o in self.operators:
            if o.banned or o.performance_reserve < o.minimum_reserve:
                continue
            sufficient = [b for b in o.bonds if b.principal >= p.bond_yes]
            if not sufficient:
                continue
            group = 'adversarial' if o.malicious else 'honest'
            self.stats[group + '_funded_operator_epochs'] += 1
            if not any(b.available(epoch, p.bond_yes) for b in sufficient):
                self.stats[group + '_unavailable_bond_operator_epochs'] += 1
                # If every bond is unavailable but at least one would be free
                # absent its extra performance lock, cooldown is binding.
                if any(not b.pending and b.liability_until <= epoch < b.lock_until
                       for b in sufficient):
                    self.stats[group + '_performance_lock_excluded_epochs'] += 1
        selected = self.choose(epoch)
        prepared = self.preselect_recovery(selected, epoch) if p.recovery_probe else None
        active = epoch >= p.attack_epoch
        bad = sum(o.malicious for o, _ in selected) if active else 0
        q = quorum(p.seats)
        opportunity = bad >= p.seats-q+1
        strike = active and should_attack(p, bad, [o.record for o, _ in selected if o.malicious])
        self.stats['epochs'] += 1
        self.stats['attack_epochs'] += int(active)
        self.stats['filled'] += len(selected)
        self.stats['undersized_epochs'] += int(len(selected) < p.seats)
        self.stats['reserved_seat_shortfall'] += max(0, p.foundation_seats -
                                                      sum(o.foundation for o, _ in selected))
        self.stats['attack_seat_assignments'] += bad
        self.stats['post_attack_honest_seat_assignments'] += int(active) * sum(not o.malicious for o, _ in selected)
        self.stats['compromised_reserved_assignments'] += sum(active and o.foundation and o.malicious for o, _ in selected)
        self.stats['provider_outage_assignments'] += sum(o.provider in self.offline_providers for o, _ in selected)
        self.selected_max_attackers = max(self.selected_max_attackers, bad)
        self.stats['blocking_opportunity_epochs'] += int(active and opportunity)
        self.stats['triggered_attack_epochs'] += int(strike)
        self.stats['economic_declines'] += int(active and opportunity and not strike
                                                 and p.attacker_motivation == 'economic')
        if active:
            self.stats.update(certificate_probe(selected, p.seats, epoch))
            self.stats['attacker_only_quorum_epochs'] += int(bad >= q)
        # One primary duty per selected identity. A retry is a continuation of
        # that duty, not a second reward, fine, or assignment.
        participated = set()
        for o, b in selected:
            if (o.provider not in self.offline_providers and not (strike and o.malicious)
                    and self.rng.random() < p.honest_uptime):
                participated.add(o.identity)
        initial_stall = len(participated) < q
        self.stats['initial_stalls'] += int(initial_stall)
        self.stats['post_attack_initial_stalls'] += int(active and initial_stall)
        # Retry the SAME block and SAME committee; a valid vote can be retained.
        # Persistent withholding remains persistent throughout this duty.
        if initial_stall:
            for _ in range(p.retry_rounds):
                self.stats['retry_rounds_used'] += 1
                for o, b in selected:
                    if (o.identity not in participated and o.provider not in self.offline_providers
                            and not (strike and o.malicious)):
                        if self.retry_rng.random() < p.honest_uptime:
                            participated.add(o.identity)
                if len(participated) >= q:
                    self.stats['same_committee_recoveries'] += 1
                    break
        if prepared is not None:
            self.record_recovery(prepared, participated, active)
        stalled = len(participated) < q
        self.stats['unresolved_stalls'] += int(stalled)
        self.stats['post_attack_unresolved_stalls'] += int(active and stalled)
        self.stats['attack_stalls'] += int(strike and stalled)
        if strike and stalled:
            self.stats['assumed_external_disruption_value'] += p.disruption_value_yes
        # A distinct candidate committee is an availability probe, NOT a valid
        # transition. A timeout alone cannot revoke prior votes or authorize it.
        # No rewards, fines or locks are applied to these unassigned candidates.
        if stalled and p.check_replacement:
            prior = {o.identity for o, _ in selected}
            replacement = select_candidates(self, epoch, self.replacement_rng, prior)
            self.stats['replacement_probes'] += 1
            self.stats['replacement_full_committees'] += int(len(replacement) == p.seats)
            next_bad = sum(o.malicious for o, _ in replacement) if active else 0
            next_strike = active and should_attack(p, next_bad, [o.record for o, _ in replacement if o.malicious])
            next_voters = {o.identity for o, _ in replacement
                           if o.provider not in self.offline_providers and
                           not (next_strike and o.malicious) and
                           self.replacement_rng.random() < p.honest_uptime}
            self.stats['replacement_candidate_quorums'] += int(len(next_voters) >= q)
            # Nonvoters may be responsive to a retirement request, but a prior
            # finality vote is irrevocable in this deliberately conservative model.
            unavailable = {o.identity for o, _ in selected
                           if o.provider in self.offline_providers or (strike and o.malicious)}
            malicious = {o.identity for o, _ in selected if active and o.malicious}
            self.stats.update(handoff.probe(
                [o.identity for o, _ in selected], [o.identity for o, _ in replacement],
                p.seats, participated, malicious, unavailable, next_voters,
                height=epoch+1))
            self.stats['replacement_authorized'] += 0  # no state transition in a probe
        for o, bond in selected:
            self.groups['foundation' if o.foundation else o.record.band(epoch)] += 1
            if o.identity in participated:
                o.record.observe('success', epoch)
                self.credit_reward(o)
                self.stats['completed_assignments'] += 1
            else:
                o.record.observe('miss', epoch)
                self.extend_miss_cooldown(o, bond)
                self.stats['provider_outage_misses'] += int(o.provider in self.offline_providers)
                self.stats['deliberate_withholds'] += int(strike and o.malicious)
                if p.penalty_scope == 'miss' or stalled:
                    self.charge_missed_duty(o, bond)
        self.assert_economy()
        return selected


def simulate(p):
    p.validate()
    total = Counter()
    worst = 0
    attacked_trials = 0
    funding = None
    for i in range(p.trials):
        trial = Trial(p, i)
        if funding is None:
            funding = {'assignment_bonds_yes': trial.original_total,
                       'attacker_assignment_bonds_yes': trial.adversarial_initial,
                       'performance_reserves_yes': trial.initial_reserve,
                       'attacker_performance_reserves_yes': trial.initial_attacker_reserve,
                       'prefunded_rewards_yes': trial.initial_reward_pool,
                       'unpledged_wallets_yes': trial.initial_wallet,
                       'attacker_unpledged_wallets_yes': trial.initial_attacker_wallet}
        for epoch in range(p.epochs):
            trial.tick(epoch)
        total.update(trial.stats)
        for group, malicious in (('attacker', True), ('honest', False)):
            ops = [o for o in trial.operators if o.malicious == malicious]
            total[group + '_ending_principal_yes'] += sum(b.principal for o in ops for b in o.bonds)
            total[group + '_ending_wallet_yes'] += sum(o.reward_wallet for o in ops)
            total[group + '_ending_underfunded_bonds'] += sum(0 < b.principal < p.bond_yes for o in ops for b in o.bonds)
        worst = max(worst, trial.selected_max_attackers)
        attacked_trials += int(trial.stats['attack_stalls'] > 0)
    n = total['attack_epochs']
    def rate(key):
        return total[key]/n if n else None
    keys = ('epochs', 'attack_epochs', 'initial_stalls', 'unresolved_stalls',
            'post_attack_initial_stalls', 'post_attack_unresolved_stalls',
            'blocking_opportunity_epochs', 'triggered_attack_epochs',
            'economic_declines', 'same_committee_recoveries', 'retry_rounds_used',
            'replacement_probes', 'replacement_full_committees',
            'replacement_candidate_quorums', 'replacement_authorized',
            'retirement_approvals', 'retirement_authorized', 'retirement_and_candidate_quorum',
            'timeout_only_conflict_capacity', 'old_quorum_intersection_exposure',
            'outage_events', 'outage_epochs', 'provider_outage_assignments',
            'provider_outage_misses', 'compromised_reserved_assignments',
            'conflicting_valid_certificates', 'attacker_only_quorum_epochs',
            'invalid_transition_rejected_despite_quorum', 'invalid_transition_accepted',
            'undersized_epochs', 'reserved_seat_shortfall', 'deliberate_withholds',
            'completed_assignments', 'miss_cooldowns_extended', 'additional_lock_epochs',
            'attack_seat_assignments', 'post_attack_honest_seat_assignments',
            'honest_cooldown_extensions', 'adversarial_cooldown_extensions',
            'honest_additional_lock_epochs', 'adversarial_additional_lock_epochs',
            'honest_capped_cooldowns', 'adversarial_capped_cooldowns',
            'honest_rolling_escalations', 'adversarial_rolling_escalations',
            'honest_rolling_extra_lock_epochs', 'adversarial_rolling_extra_lock_epochs',
            'honest_funded_operator_epochs', 'adversarial_funded_operator_epochs',
            'honest_unavailable_bond_operator_epochs', 'adversarial_unavailable_bond_operator_epochs',
            'honest_performance_lock_excluded_epochs', 'adversarial_performance_lock_excluded_epochs',
            'performance_fines_count', 'operators_disqualified',
            'attacker_principal_fines_yes', 'honest_principal_fines_yes',
            'attacker_bonds_underfunded', 'honest_bonds_underfunded',
            'attacker_principal_redeposited_yes', 'honest_principal_redeposited_yes',
            'attacker_bonds_restored', 'honest_bonds_restored',
            'attacker_bond_mode_operator_epochs', 'honest_bond_mode_operator_epochs',
            'attacker_principal_excluded_epochs', 'honest_principal_excluded_epochs',
            'attacker_rolling_penalty_escalations', 'honest_rolling_penalty_escalations',
            'attacker_rolling_penalty_at_cap', 'honest_rolling_penalty_at_cap',
            'attacker_rolling_penalty_extra_yes', 'honest_rolling_penalty_extra_yes',
            'recovery_probes', 'recovery_primary_work_quorum', 'recovery_reserve_work_quorum',
            'recovery_authority_quorum', 'recovery_authority_intersection_exposed',
            'recovery_primary_finality_probe', 'recovery_reserve_activation_probe',
            'recovery_reserve_finality_probe', 'recovery_unresolved_probe',
            'recovery_primary_blocked_by_authority', 'recovery_reserve_filled_seats',
            'recovery_authority_filled_seats', 'recovery_both_roles_full',
            'post_attack_recovery_unresolved_probe', 'post_attack_recovery_reserve_finality_probe')
    return {
        'configuration': asdict(p),
        'starting_funds_per_trial': funding,
        'metrics': {**{k: total[k] for k in keys},
                    'worst_adversarial_seats': worst,
                    'mean_filled_seats': total['filled']/total['epochs'],
                    'mean_adversarial_seats_after_activation': total['attack_seat_assignments']/n if n else None,
                    'deliberate_withholding_fraction': (total['deliberate_withholds']/total['attack_seat_assignments'] if total['attack_seat_assignments'] else None),
                    **{group + '_performance_lock_exclusion_rate': (
                        total[group + '_performance_lock_excluded_epochs'] /
                        total[group + '_funded_operator_epochs']
                        if total[group + '_funded_operator_epochs'] else None)
                        for group in ('honest', 'adversarial')},
                    'recovery_mean_reserve_seats': total['recovery_reserve_filled_seats']/total['recovery_probes'] if total['recovery_probes'] else None,
                    'recovery_mean_authority_seats': total['recovery_authority_filled_seats']/total['recovery_probes'] if total['recovery_probes'] else None,
                    'post_attack_recovery_unresolved_rate': rate('post_attack_recovery_unresolved_probe') if p.recovery_probe else None,
                    'post_attack_initial_stall_rate': rate('post_attack_initial_stalls'),
                    'post_attack_unresolved_stall_rate': rate('post_attack_unresolved_stalls'),
                    'conflicting_certificate_probe_rate': rate('conflicting_valid_certificates'),
                    'trials_with_attack_stalls': attacked_trials},
        'economy_mean_yes_per_trial': {
            'attacker_rewards': total['attacker_rewards_yes']/p.trials,
            'attacker_fines': total['attacker_fines_yes']/p.trials,
            'honest_fines': total['honest_fines_yes']/p.trials,
            'honest_rewards': total['honest_rewards_yes']/p.trials,
            'honest_net_protocol_earnings': (total['honest_rewards_yes']-total['honest_fines_yes']-total['yes_seized']+total['attacker_base_yes_seized']-total['reserve_yes_seized']+total['attacker_reserve_yes_seized'])/p.trials,
            'attacker_extra_penalty_yes': total['attacker_rolling_penalty_extra_yes']/p.trials,
            'honest_extra_penalty_yes': total['honest_rolling_penalty_extra_yes']/p.trials,
            **{group + '_' + metric: total[group + '_' + metric]/p.trials
               for group in ('attacker', 'honest')
               for metric in ('principal_fines_yes', 'principal_redeposited_yes',
                              'ending_principal_yes', 'ending_wallet_yes', 'ending_underfunded_bonds')},
            'attacker_net_protocol_earnings': (
                total['attacker_rewards_yes']-total['attacker_fines_yes']-
                total['attacker_base_yes_seized']-total['attacker_reserve_yes_seized']
            )/p.trials,
            'assumed_external_disruption_value_not_paid': total['assumed_external_disruption_value']/p.trials},
        'limits': [
            'Certificate probes use authenticated identity abstractions and two valid alternative transfers from one parent; no actual signatures, EVM, locking protocol or network execution.',
            'A successful conflicting-certificate probe is a safety counterexample under its assumed voting split, not an observed attack in the withholding run.',
            'Invalid state transitions must be independently rejected even with a quorum; the toy balance check is not an EVM validity proof.',
            'Replacement candidate quorums measure availability only. Retirement probes require old-quorum promises from responsive nonvoters; no replacement is finalized.',
            'A retirement certificate relies on an honest quorum intersection and durable signer promises. No safe handoff is guaranteed if the old quorum is unavailable or adversarial overlap reaches its threshold.',
            'Retries retain votes on one block. Synthetic provider outages persist across retries and multiple epochs; arbitrary network partitions and delayed messages remain unmodeled.',
            'Compromised reserved nodes reuse existing bonds and are treated as adversarial after attack activation, not as new identities.',
            'Provider labels and seeded histories are hypothetical, not proof of independence. Strict quotas can reduce liveness.',
            'Economic attack decisions compare assumed external value with immediate foregone reward and fine; long-term costs and adversarial incentives remain unmodeled.',
            'Cooldown exclusion rates count operator-epochs, not distinct people. Honest and adversarial categories are simulation ground truth, never input to cooldown decisions.',
            'Bond penalties transfer actual principal to the fine fund; underfunded commitments cannot be selected. Wallet repair uses explicit simulated redeposits of prefunded cash or earned YES, never new issuance or returned fines.',
            'Optional reserve recovery probes preselect identity-disjoint roles from eligible operators before observing votes; a third authority verifies exclusive finality or activation certificates. Extra roles have no simulated collateral locks, rewards or actual chain execution. Synchronous observations are optimistic; malicious reserve and authority members withhold. A compromised authority or split authority votes can defeat the model.',
        ],
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    default = Policy()
    for name in Policy.__dataclass_fields__:
        value = getattr(default, name)
        if name == 'quotas':
            ap.add_argument('--quotas', help='comma-separated bracket quotas')
        elif name == 'enforcement':
            ap.add_argument('--enforcement', choices=('on', 'off'), default='on')
        else:
            ap.add_argument('--'+name.replace('_', '-'), type=type(value), default=value)
    args = vars(ap.parse_args(argv))
    args['enforcement'] = args['enforcement'] == 'on'
    quotas = args.pop('quotas')
    try:
        if quotas:
            args['quotas'] = tuple(int(x) for x in quotas.split(','))
        else:
            public = args['seats']-args['foundation_seats']
            args['quotas'] = tuple(public//4 + int(i < public%4) for i in range(4))
        print(json.dumps(simulate(Policy(**args)), indent=2))
    except ValueError as exc:
        ap.error(str(exc))


if __name__ == '__main__':
    main()
