#!/usr/bin/env python3
"""Offline Yokefellow committee experiment: identities, claims, bonds, penalties.

Research model ONLY. Not chain consensus, cryptographic proof verification,
operator identification, an implemented slashing module, or YES monetary policy.
All quantities are illustrative integers in YES, with no minting or burning.
"""
import argparse
from collections import Counter
from dataclasses import dataclass, field
import json
import math
import random

BANDS = ('provisional', 'developing', 'established', 'veteran')
HISTORY_LIMIT = 20
PENALTY_HISTORY_LIMIT = 1000


@dataclass(frozen=True)
class Policy:
    seats: int = 20
    foundation_seats: int = 4
    quotas: tuple = (4, 4, 4, 4)
    honest_per_band: int = 35
    honest_public_nodes: int = 0  # nonzero specifies exact public population across four seed bands
    adversaries_per_band: int = 3
    attacker_aliases: int = 4
    attacker_history: str = 'band'  # band, established, veteran synthetic histories
    attacker_bonds_per_controller: int = 4
    attacker_principal_budget_yes: int = 0  # zero preserves legacy population
    attacker_extra_budget_yes: int = 576  # fixed unpledged cash in budget mode
    honest_bonds: int = 2
    foundation_nodes: int = 4
    foundation_bonds: int = 5
    bond_yes: int = 100
    evidence_epochs: int = 4
    detection_delay: int = 1
    challenge_epochs: int = 2
    slash_scope: str = 'operator'  # 'assignment' is a research-only control case
    # Limited performance charges are separate from malicious confiscation.
    miss_penalty_multiplier: int = 3  # base multiplier; 0 = historical control
    penalty_schedule: str = 'fixed'  # fixed or rolling
    miss_penalty_max_steps: int = 5  # rolling penalty capped at this many base charges
    penalty_history_window: int = 100  # independent of ELO and cooldown history
    performance_reserve_yes: int = 12  # additional YES per bond: reserve, or unpledged wallet in bond mode
    penalty_source: str = 'reserve'  # reserve or bond
    bond_repair: str = 'none'  # none or wallet (explicit simulated redeposit policy)
    penalty_scope: str = 'stall'  # stall = missed duty during stalled epoch; miss = every miss
    cooldown_mode: str = 'performance'  # consecutive, rolling, or static control
    miss_history_window: int = HISTORY_LIMIT  # last completed duty observations, including current miss
    miss_cooldown_base: int = 2
    miss_cooldown_cap: int = 16
    attack_epoch: int = 20
    attack_mode: str = 'withhold'  # withhold or equivocate
    attack_strategy: str = 'always'  # always or quorum (selective coordinated strike)
    attack_threshold: int = 0  # 0 = minimum withheld votes needed to block finality
    identity_proof_epoch: int = 25
    identity_proof_fraction: float = 0.0  # independent, verified evidence assumed
    max_provider_seats: int = 4
    max_provisional_seats: int = 6
    max_low_confidence_seats: int = 6
    honest_uptime: float = 0.995
    reward_yes: int = 1
    epochs: int = 60
    trials: int = 100
    seed: int = 42
    enforcement: bool = True

    def validate(self):
        for name in ('seats', 'foundation_seats', 'honest_per_band',
                     'honest_public_nodes', 'adversaries_per_band', 'attacker_aliases', 'attacker_bonds_per_controller',
                     'honest_bonds', 'foundation_nodes', 'foundation_bonds', 'bond_yes',
                     'attacker_principal_budget_yes', 'attacker_extra_budget_yes',
                     'evidence_epochs', 'detection_delay', 'challenge_epochs',
                     'miss_cooldown_base', 'miss_cooldown_cap', 'miss_history_window',
                     'miss_penalty_multiplier', 'miss_penalty_max_steps', 'penalty_history_window',
                     'performance_reserve_yes',
                     'attack_epoch', 'attack_threshold', 'identity_proof_epoch',
                     'max_provider_seats', 'max_provisional_seats',
                     'max_low_confidence_seats', 'reward_yes', 'epochs', 'trials', 'seed'):
            value = getattr(self, name)
            if type(value) is not int or value < 0:
                raise ValueError(f'{name} must be a nonnegative integer')
        for name in ('seats', 'attacker_aliases', 'attacker_bonds_per_controller',
                     'honest_bonds', 'foundation_bonds', 'bond_yes', 'foundation_nodes',
                     'epochs', 'trials', 'max_provider_seats'):
            if getattr(self, name) == 0:
                raise ValueError(f'{name} must be positive')
        if self.seats < 4 or self.foundation_seats > self.seats:
            raise ValueError('invalid committee size or foundation seats')
        if len(self.quotas) != 4 or any(type(q) is not int or q < 0 for q in self.quotas):
            raise ValueError('quotas must have four nonnegative integers')
        if self.foundation_seats + sum(self.quotas) != self.seats:
            raise ValueError('reserved and bracket quotas must sum to committee seats')
        if self.adversaries_per_band and self.attacker_aliases > self.attacker_bonds_per_controller:
            raise ValueError('each adversarial alias needs one real X collateral commitment')
        if self.attacker_principal_budget_yes:
            maximum = 4*self.adversaries_per_band*self.attacker_aliases
            count, remainder = divmod(self.attacker_principal_budget_yes, self.bond_yes)
            if (self.penalty_source != 'bond' or self.attacker_bonds_per_controller != self.attacker_aliases
                    or remainder or not 1 <= count <= maximum):
                raise ValueError('budget experiment requires bond funding, one bond per alias and an exactly divisible budget within configured alias capacity')
        if self.slash_scope not in ('operator', 'assignment'):
            raise ValueError('slash_scope must be operator or assignment')
        if self.attack_mode not in ('withhold', 'equivocate'):
            raise ValueError('attack_mode must be withhold or equivocate')
        if self.attacker_history not in ('band', 'established', 'veteran'):
            raise ValueError('attacker_history must be band, established or veteran')
        if self.attack_strategy not in ('always', 'quorum'):
            raise ValueError('attack_strategy must be always or quorum')
        if self.attack_strategy == 'quorum' and self.attack_mode != 'withhold':
            raise ValueError('quorum coordination only models non-slashable withholding')
        if self.attack_threshold > self.seats:
            raise ValueError('attack_threshold cannot exceed committee size')
        if self.penalty_scope not in ('stall', 'miss'):
            raise ValueError('penalty_scope must be stall or miss')
        if self.miss_penalty_multiplier and (self.miss_penalty_multiplier <= 1 or not self.reward_yes):
            raise ValueError('enabled penalty must exceed a positive duty reward')
        if self.penalty_source not in ('reserve', 'bond'):
            raise ValueError('penalty_source must be reserve or bond')
        if self.bond_repair not in ('none', 'wallet'):
            raise ValueError('bond_repair must be none or wallet')
        if self.penalty_schedule not in ('fixed', 'rolling'):
            raise ValueError('penalty_schedule must be fixed or rolling')
        if not 1 <= self.penalty_history_window <= PENALTY_HISTORY_LIMIT:
            raise ValueError(f'penalty_history_window must be between 1 and {PENALTY_HISTORY_LIMIT}')
        if not 1 <= self.miss_penalty_max_steps <= HISTORY_LIMIT:
            raise ValueError('miss_penalty_max_steps must be between 1 and history limit')
        if self.penalty_schedule == 'rolling' and (self.penalty_source != 'bond' or self.penalty_scope != 'miss'):
            raise ValueError('rolling penalty requires bond funding and every-miss accountability')
        if self.penalty_source == 'reserve':
            if self.bond_repair != 'none':
                raise ValueError('bond repair requires bond penalties')
            if self.performance_reserve_yes < self.miss_penalty_yes():
                raise ValueError('performance reserve per bond must cover one penalty')
        elif self.max_miss_penalty_yes() >= self.bond_yes:
            raise ValueError('bounded bond penalty must be less than one full bond')
        if self.cooldown_mode not in ('performance', 'rolling', 'static'):
            raise ValueError('cooldown_mode must be performance, rolling or static')
        if not 1 <= self.miss_history_window <= HISTORY_LIMIT:
            raise ValueError(f'miss_history_window must be between 1 and {HISTORY_LIMIT}')
        if self.miss_cooldown_base > self.miss_cooldown_cap:
            raise ValueError('miss cooldown cap must not be below its base')
        for name in ('identity_proof_fraction', 'honest_uptime'):
            f = getattr(self, name)
            if not math.isfinite(f) or not 0 <= f <= 1:
                raise ValueError(f'{name} must be between 0 and 1')
        if type(self.enforcement) is not bool:
            raise ValueError('enforcement must be a boolean')

    def miss_penalty_yes(self):
        return self.reward_yes * self.miss_penalty_multiplier

    def max_miss_penalty_yes(self):
        return self.miss_penalty_yes() * (self.miss_penalty_max_steps if self.penalty_schedule == 'rolling' else 1)

    def duty_penalty_yes(self, record, *, prospective=False):
        """For a recorded miss, or a hypothetical next miss without mutating history."""
        if self.penalty_schedule == 'fixed':
            return self.miss_penalty_yes()
        if prospective:
            outcomes = record.penalty_recent + [0]
            streak = record.consecutive_misses + 1
        else:
            if not record.penalty_recent or record.penalty_recent[-1] != 0 or record.consecutive_misses < 1:
                raise ValueError('rolling penalty requires recorded missed duty')
            outcomes = record.penalty_recent
            streak = record.consecutive_misses
        misses = max(streak, outcomes[-self.penalty_history_window:].count(0))
        return self.miss_penalty_yes() * min(misses, self.miss_penalty_max_steps)


@dataclass
class Record:
    assignments: int = 0
    successes: int = 0
    misses: int = 0
    proven_faults: int = 0
    last_epoch: int = 0
    recent: list = field(default_factory=list)
    consecutive_misses: int = 0
    penalty_recent: list = field(default_factory=list)

    def observe(self, outcome, epoch):
        if outcome not in ('success', 'miss'):
            raise ValueError('invalid observation')
        self.assignments += 1
        self.last_epoch = epoch
        self.recent.append(1 if outcome == 'success' else 0)
        self.recent[:] = self.recent[-HISTORY_LIMIT:]
        self.penalty_recent.append(self.recent[-1])
        if len(self.penalty_recent) > PENALTY_HISTORY_LIMIT:
            del self.penalty_recent[:-PENALTY_HISTORY_LIMIT]
        if outcome == 'success':
            self.successes += 1
            self.consecutive_misses = 0
        else:
            self.misses += 1
            self.consecutive_misses += 1

    def lower_bound(self):
        n = self.assignments
        if n == 0:
            return 0.0
        z = 1.96
        p = self.successes / n
        return max(0.0, (p + z*z/(2*n) - z*math.sqrt((p*(1-p) + z*z/(4*n))/n))
                   / (1 + z*z/n))

    def score(self, epoch):
        confidence = self.lower_bound()
        recent = sum(self.recent)/len(self.recent) if self.recent else 0
        experience = min(1, math.log1p(self.assignments)/math.log1p(180))
        inactive = max(0, epoch - self.last_epoch - 12)
        return max(0.0, 400 + 350*confidence + 100*recent + 150*experience
                   - 6*inactive - 12*self.misses - 250*self.proven_faults)

    def band(self, epoch):
        bound = self.lower_bound()
        score = self.score(epoch)
        if self.assignments >= 120 and bound >= .92 and score >= 850:
            return 'veteran'
        if self.assignments >= 45 and bound >= .85 and score >= 760:
            return 'established'
        if self.assignments >= 12 and bound >= .72 and score >= 680:
            return 'developing'
        return 'provisional'

    def low_confidence(self):
        return self.assignments < 12 or self.lower_bound() < .70


def seed_record(n):
    record = Record()
    for t in range(n):
        record.observe('success', -n + t)
    record.last_epoch = 0
    return record


@dataclass
class Bond:
    name: str
    owner: str
    principal: int
    lock_until: int = 0
    liability_until: int = 0  # separate malicious-evidence deadline; never extended by downtime
    pending: int = 0

    def available(self, epoch, required):
        return self.principal >= required and self.lock_until <= epoch and not self.pending


@dataclass
class Operator:
    identity: str
    controller: str
    provider: str
    foundation: bool
    malicious: bool
    record: Record
    bonds: list
    banned: bool = False
    performance_reserve: int = 0  # additional pledged YES, shared across own bonds
    reserve_target: int = 0
    minimum_reserve: int = 0
    reward_wallet: int = 0  # earned but unpledged YES

    def available_bond(self, epoch, required):
        if self.banned or self.performance_reserve < self.minimum_reserve:
            return None
        return next((b for b in self.bonds if b.available(epoch, required)), None)


@dataclass
class Claim:
    kind: str
    operator: str
    bond: str
    observed: int
    detected: int
    resolves: int
    valid: bool = True  # simulated external cryptographic/attestation proof
    status: str = 'awaiting_detection'
    frozen_bonds: tuple = ()  # exactly the bond names frozen when claim was filed


def population(p):
    p.validate()
    ops = []
    allocation = None
    if p.attacker_principal_budget_yes:
        # Spread the fixed affordable identities across brackets and controllers
        # before adding more aliases to any controller. No unbacked identities.
        count = p.attacker_principal_budget_yes // p.bond_yes
        slots = [(group, j, alias) for alias in range(p.attacker_aliases)
                 for j in range(p.adversaries_per_band) for group in range(4)][:count]
        cash, remainder = divmod(p.attacker_extra_budget_yes, count)
        allocation = {slot: cash + int(i < remainder) for i, slot in enumerate(slots)}
    def add(identity, controller, provider, foundation, malicious, n, bonds, cash=None):
        pledged = [Bond(f'{identity}-bond-{i}', identity, p.bond_yes)
                   for i in range(bonds)]
        extra = bonds * p.performance_reserve_yes if cash is None else cash
        reserve = extra if p.penalty_source == 'reserve' else 0
        ops.append(Operator(identity, controller, provider, foundation, malicious,
                            seed_record(n), pledged, performance_reserve=reserve,
                            reserve_target=reserve,
                            minimum_reserve=p.miss_penalty_yes() if p.penalty_source == 'reserve' else 0,
                            reward_wallet=extra-reserve))
    for i in range(p.foundation_nodes):
        add(f'YF-{i}', 'Yokefellow', f'yf-host-{i}', True, False, 180,
            p.foundation_bonds)
    for group, history in enumerate((2, 18, 65, 180)):
        honest_count = (p.honest_public_nodes//4 + int(group < p.honest_public_nodes%4)
                        if p.honest_public_nodes else p.honest_per_band)
        for i in range(honest_count):
            add(f'h-{group}-{i}', f'h-{group}-{i}', f'host-{(i*3+group)%16}',
                False, False, history, p.honest_bonds)
        for j in range(p.adversaries_per_band):
            ctrl = f'a-{group}-{j}'
            for alias in range(p.attacker_aliases):
                slot = (group, j, alias)
                if allocation is not None and slot not in allocation:
                    continue
                amount = (p.attacker_bonds_per_controller//p.attacker_aliases
                          + (alias < p.attacker_bonds_per_controller%p.attacker_aliases))
                attacker_seed = (history if p.attacker_history == 'band' else
                                 65 if p.attacker_history == 'established' else 180)
                add(f'{ctrl}-{alias}', ctrl,
                    f'host-{(j*5+alias+group)%16}', False, True, attacker_seed, amount,
                    None if allocation is None else allocation[slot])
    return ops


class Trial:
    def __init__(self, p, number=0):
        p.validate()
        self.p = p
        self.rng = random.Random(p.seed + number)
        self.operators = population(p)
        self.by_name = {o.identity: o for o in self.operators}
        self.bonds = {b.name: b for o in self.operators for b in o.bonds}
        self.claims = []
        self.known_controllers = set()
        self.stats = Counter()
        self.groups = Counter()
        self.original_total = sum(b.principal for b in self.bonds.values())
        self.adversarial_initial = sum(b.principal for o in self.operators
                                       if o.malicious for b in o.bonds)
        self.treasury_yes = 0  # base bond confiscation for proven malicious conduct
        self.adversarial_slash_yes = 0
        self.initial_reserve = sum(o.performance_reserve for o in self.operators)
        self.initial_attacker_reserve = sum(o.performance_reserve for o in self.operators if o.malicious)
        self.initial_wallet = sum(o.reward_wallet for o in self.operators)
        self.initial_attacker_wallet = sum(o.reward_wallet for o in self.operators if o.malicious)
        self.principal_fines = 0
        self.principal_topups = 0
        self.fine_fund = 0  # bounded missed-duty charges
        self.seized_reserves = 0  # pledged reserves seized for malicious conduct
        self.initial_reward_pool = p.seats * p.epochs * p.reward_yes
        self.reward_pool = self.initial_reward_pool
        self.selected_max_attackers = 0

    def claim(self, kind, operator, bond, observed, valid=True):
        p = self.p
        if kind not in ('equivocation', 'false_attestation'):
            raise ValueError('unknown evidence category')
        if bond.owner != operator.identity:
            raise ValueError('claim must refer to an actual collateral owner')
        c = Claim(kind, operator.identity, bond.name, observed,
                  observed + p.detection_delay,
                  observed + p.detection_delay + p.challenge_epochs, valid)
        self.claims.append(c)
        return c

    def process_claims(self, epoch):
        """Confiscate all pledged collateral of the proven offending operator.

        Filing an eligible claim freezes every pledged bond of that operator.
        Rejected claims unfreeze all bonds; duplicate upheld claims cannot slash
        again. 'Assignment' scope exists only for comparative research.
        """
        for c in self.claims:
            b = self.bonds[c.bond]
            op = self.by_name[c.operator]
            if c.status == 'awaiting_detection' and epoch >= c.detected:
                # Delayed signed misconduct evidence must be filed before U ends.
                # An assumed proven false registration can be claimed while its
                # operator remains pledged. Neither case uses performance cooldown
                # as an excuse to retroactively extend the evidence deadline.
                if op.banned:
                    c.status = 'superseded'
                    self.stats['superseded_claims'] += 1
                    continue
                if (c.kind != 'false_attestation' and epoch >= b.liability_until) or b.principal == 0:
                    c.status = 'expired'
                    self.stats['expired_claims'] += 1
                    continue
                targets = op.bonds if self.p.slash_scope == 'operator' else [b]
                c.frozen_bonds = tuple(target.name for target in targets
                                       if target.principal > 0)
                for name in c.frozen_bonds:
                    self.bonds[name].pending += 1
                c.status = 'challenged'
                self.stats['claims_submitted'] += 1
            if c.status == 'challenged' and epoch >= c.resolves:
                for name in c.frozen_bonds:
                    self.bonds[name].pending -= 1
                if op.banned:
                    c.status = 'superseded'
                    self.stats['superseded_claims'] += 1
                    continue
                if not c.valid:
                    c.status = 'rejected'
                    self.stats['rejected_claims'] += 1
                    continue
                # No partial-slash setting: full 100% seizure of the relevant
                # pledge(s) after *proven malicious* misconduct. Other operators
                # and merely suspected aliases are NOT presumed complicit.
                seized = 0
                for name in c.frozen_bonds:
                    target = self.bonds[name]
                    if target.principal:
                        seized += target.principal
                        target.principal = 0
                        self.stats['bonds_fully_seized'] += 1
                self.treasury_yes += seized
                if op.malicious:
                    self.adversarial_slash_yes += seized
                    self.stats['attacker_base_yes_seized'] += seized
                self.stats['yes_seized'] += seized
                if self.p.slash_scope == 'operator':
                    reserve = op.performance_reserve
                    self.seized_reserves += reserve
                    op.performance_reserve = 0
                    self.stats['reserve_yes_seized'] += reserve
                    if op.malicious:
                        self.stats['attacker_reserve_yes_seized'] += reserve
                self.stats['upheld_' + c.kind] += 1
                self.stats['operators_disqualified'] += 1
                op.banned = True
                op.record.proven_faults += 1
                if c.kind == 'false_attestation':
                    self.known_controllers.add(op.controller)
                c.status = 'upheld'
        assert (self.original_total + self.principal_topups ==
                sum(b.principal for b in self.bonds.values()) + self.treasury_yes + self.principal_fines)
        assert all(b.pending >= 0 for b in self.bonds.values())
        self.assert_economy()

    def assert_economy(self):
        # Prefunded rewards and all pledged funds are conserved, including fines.
        assert (self.original_total + self.principal_topups ==
                sum(b.principal for b in self.bonds.values()) + self.treasury_yes + self.principal_fines)
        assert (self.initial_reserve + self.initial_wallet + self.initial_reward_pool ==
                self.reward_pool + self.fine_fund - self.principal_fines +
                self.seized_reserves + self.principal_topups +
                sum(o.performance_reserve + o.reward_wallet for o in self.operators))
        assert 0 <= self.principal_fines <= self.fine_fund
        assert all(0 <= b.principal <= self.p.bond_yes for b in self.bonds.values())
        assert self.reward_pool >= 0
        assert all(o.performance_reserve >= 0 and o.reward_wallet >= 0 for o in self.operators)

    def credit_reward(self, op):
        amount = self.p.reward_yes
        self.reward_pool -= amount
        # Work earns back the lost reserve before earnings become unpledged.
        replenish = min(amount, max(0, op.reserve_target - op.performance_reserve))
        op.performance_reserve += replenish
        op.reward_wallet += amount - replenish
        self.stats['reserve_yes_earned_back'] += replenish
        self.stats['attacker_rewards_yes' if op.malicious else 'honest_rewards_yes'] += amount

    def charge_missed_duty(self, op, bond=None):
        amount = self.p.duty_penalty_yes(op.record)
        if not amount:
            return
        if self.p.penalty_source == 'bond':
            if bond is None or not any(bond is b for b in op.bonds) or bond.principal < self.p.bond_yes:
                raise ValueError('bond penalty requires the funded assigned bond')
            bond.principal -= amount
            self.principal_fines += amount
            self.fine_fund += amount
            group = 'attacker' if op.malicious else 'honest'
            self.stats[group + '_fines_yes'] += amount
            self.stats[group + '_principal_fines_yes'] += amount
            if self.p.penalty_schedule == 'rolling':
                extra = amount - self.p.miss_penalty_yes()
                self.stats[group + '_rolling_penalty_extra_yes'] += extra
                self.stats[group + '_rolling_penalty_escalations'] += int(extra > 0)
                self.stats[group + '_rolling_penalty_at_cap'] += int(amount == self.p.max_miss_penalty_yes())
            self.stats[group + '_bonds_underfunded'] += 1
            self.stats['performance_fines_count'] += 1
            return
        # Selection requires a funded reserve. One identity has only one duty per epoch.
        assert op.performance_reserve >= amount
        op.performance_reserve -= amount
        self.fine_fund += amount
        self.stats['performance_fines_count'] += 1
        self.stats['attacker_fines_yes' if op.malicious else 'honest_fines_yes'] += amount
        # This experiment automatically re-pledges available past earnings to restore reserve.
        topup = min(op.reward_wallet, max(0, op.reserve_target - op.performance_reserve))
        op.reward_wallet -= topup
        op.performance_reserve += topup
        self.stats['reserve_yes_repledged_from_earnings'] += topup

    def redeposit_bond(self, op, bond, epoch):
        """Explicit wallet-funded repair, after the original lock and evidence obligations.
        No new capital is created, no confiscated YES is returned, and no other
        bond is drained. All-or-nothing repair preserves the required X threshold.
        """
        if self.p.penalty_source != 'bond' or op.banned:
            return False
        if not any(bond is b for b in op.bonds):
            raise ValueError('cannot repair another operator\'s bond')
        deficit = self.p.bond_yes - bond.principal
        if (not deficit or not bond.principal or bond.pending or
                epoch < max(bond.lock_until, bond.liability_until) or op.reward_wallet < deficit):
            return False
        op.reward_wallet -= deficit
        bond.principal += deficit
        self.principal_topups += deficit
        group = 'attacker' if op.malicious else 'honest'
        self.stats[group + '_principal_redeposited_yes'] += deficit
        self.stats[group + '_bonds_restored'] += 1
        return True

    def prepare_bonds(self, epoch):
        if self.p.penalty_source != 'bond':
            return
        for op in self.operators:
            if op.banned:
                continue
            if self.p.bond_repair == 'wallet':
                for bond in op.bonds:
                    self.redeposit_bond(op, bond, epoch)
            group = 'attacker' if op.malicious else 'honest'
            self.stats[group + '_bond_mode_operator_epochs'] += 1
            if not any(b.principal >= self.p.bond_yes for b in op.bonds):
                self.stats[group + '_principal_excluded_epochs'] += 1

    def reveal_fraud(self, epoch):
        """Assumed proven false independent-operator attestations, NOT inference from ELO."""
        if epoch != self.p.identity_proof_epoch or self.p.identity_proof_fraction <= 0:
            return
        grouped = {}
        for o in self.operators:
            if o.malicious:
                grouped.setdefault(o.controller, []).append(o)
        for controller, members in grouped.items():
            if len(members) <= 1 or self.rng.random() >= self.p.identity_proof_fraction:
                continue
            self.stats['controllers_with_assumed_identity_proof'] += 1
            # One registered operator per controller remains legitimate. Other
            # identities falsely asserted independence in this experiment.
            for alias in members[1:]:
                # One proven fraudulent registration applies to all collateral
                # pledged by that offender; don't manufacture duplicate claims.
                self.claim('false_attestation', alias, alias.bonds[0], epoch)

    def choose(self, epoch):
        p = self.p
        foundation = [o for o in self.operators
                      if o.foundation and o.available_bond(epoch, p.bond_yes)]
        self.rng.shuffle(foundation)
        selected = []
        for op in foundation[:p.foundation_seats]:
            selected.append((op, op.available_bond(epoch, p.bond_yes)))
        public = [o for o in self.operators
                  if not o.foundation and o.available_bond(epoch, p.bond_yes)]
        self.rng.shuffle(public)
        hosts = Counter()
        counts = Counter()
        seen = set()
        seen_identity = set()
        def accept(op):
            band = op.record.band(epoch)
            controller = op.controller if op.controller in self.known_controllers else op.identity
            if op.identity in seen_identity or controller in seen:
                return False
            if hosts[op.provider] >= p.max_provider_seats:
                return False
            if band == 'provisional' and counts['provisional'] >= p.max_provisional_seats:
                return False
            if op.record.low_confidence() and counts['low_confidence'] >= p.max_low_confidence_seats:
                return False
            b = op.available_bond(epoch, p.bond_yes)
            if b is None:
                return False
            hosts[op.provider] += 1
            counts[band] += 1
            counts['low_confidence'] += int(op.record.low_confidence())
            seen.add(controller)
            seen_identity.add(op.identity)
            selected.append((op, b))
            return True
        for band, quota in zip(BANDS, p.quotas):
            for op in public:
                if counts[band] >= quota:
                    break
                if op.record.band(epoch) == band:
                    accept(op)
        if len(selected) < p.seats:
            for op in public:
                if len(selected) >= p.seats:
                    break
                accept(op)
        for op, b in selected:
            assert b.available(epoch, p.bond_yes)
            b.liability_until = epoch + p.evidence_epochs + 1
            b.lock_until = b.liability_until
        return selected

    def extend_miss_cooldown(self, op, bond):
        """Delay only the implicated assignment bond, with no additional fine.

        The original performance mode counts consecutive misses. Rolling mode
        counts misses in a bounded history of actual duty outcomes, including
        the current miss. Successful duties gradually displace earlier misses;
        neither inactivity nor one success erases a rolling history. Existing
        locks and the independent evidence deadline are never shortened.
        """
        p = self.p
        if p.cooldown_mode == 'static':
            return
        record = op.record
        if record.consecutive_misses < 1 or not record.recent or record.recent[-1] != 0:
            raise ValueError('miss cooldown requires a recorded missed duty')

        def delay(misses):
            return min(p.miss_cooldown_cap,
                       p.miss_cooldown_base * (1 << min(20, misses - 1)))

        consecutive = delay(record.consecutive_misses)
        misses = record.consecutive_misses
        if p.cooldown_mode == 'rolling':
            # Fixed observation-window count: after a full window this is
            # proportional to failure frequency. New operators get no extra
            # punishment merely because their sample size is small.
            misses = max(record.consecutive_misses,
                         record.recent[-p.miss_history_window:].count(0))
        extra = delay(misses)
        old = bond.lock_until
        bond.lock_until = max(old, bond.liability_until + extra)
        delta = bond.lock_until - old
        if delta:
            group = 'adversarial' if op.malicious else 'honest'
            self.stats['miss_cooldowns_extended'] += 1
            self.stats['additional_lock_epochs'] += delta
            self.stats[group + '_cooldown_extensions'] += 1
            self.stats[group + '_additional_lock_epochs'] += delta
            if extra == p.miss_cooldown_cap:
                self.stats[group + '_capped_cooldowns'] += 1
            # Incremental lock time attributable to the rolling rule rather
            # than the old consecutive rule, on this exact duty history.
            incremental = bond.lock_until - max(old, bond.liability_until + consecutive)
            if incremental > 0:
                self.stats[group + '_rolling_escalations'] += 1
                self.stats[group + '_rolling_extra_lock_epochs'] += incremental

    def tick(self, epoch):
        p = self.p
        self.process_claims(epoch)
        if p.enforcement:
            self.reveal_fraud(epoch)
        self.prepare_bonds(epoch)
        selected = self.choose(epoch)
        self.stats['epochs'] += 1
        self.stats['filled'] += len(selected)
        if len(selected) < p.seats:
            self.stats['undersized_epochs'] += 1
        potential_attackers = sum(o.malicious for o, _ in selected)
        attacking = potential_attackers if epoch >= p.attack_epoch else 0
        self.selected_max_attackers = max(self.selected_max_attackers, attacking)
        finality_votes = 2*p.seats//3 + 1
        # Minimum absences needed to prevent finality if every other seat votes.
        blocking_count = p.seats - finality_votes + 1
        trigger = p.attack_threshold or blocking_count
        attack_now = (epoch >= p.attack_epoch and attacking > 0 and
                      (p.attack_strategy == 'always' or attacking >= trigger))
        if epoch >= p.attack_epoch:
            self.stats['attack_epochs'] += 1
            self.stats['attacker_seats_after_activation'] += attacking
            if attacking >= p.seats//3 + 1:
                self.stats['unsafe_composition_epochs'] += 1
            if attacking >= blocking_count:
                self.stats['blocking_opportunity_epochs'] += 1
            if attack_now:
                self.stats['triggered_attack_epochs'] += 1
            elif attacking:
                self.stats['waiting_epochs'] += 1
        # Two conflicting strict quorum certificates would require at least this
        # many overlapping signers. These are capacity metrics, not attacks executed.
        if epoch >= p.attack_epoch:
            if attacking >= 2 * finality_votes - p.seats:
                self.stats['conflicting_quorum_capacity_epochs'] += 1
            if attacking >= finality_votes:
                self.stats['attacker_only_quorum_capacity_epochs'] += 1
        missed = []
        votes = 0
        for op, bond in selected:
            self.groups['foundation' if op.foundation else op.record.band(epoch)] += 1
            if op.malicious and attack_now:
                outcome = 'equivocation' if p.attack_mode == 'equivocate' else 'miss'
                if outcome == 'miss':
                    self.stats['deliberate_withhold_assignments'] += 1
            else:
                # While waiting, long-con operators do real useful work and
                # maintain their reputation; they receive ordinary duty rewards.
                if op.malicious:
                    self.stats['attacker_honest_participation'] += 1
                outcome = 'success' if self.rng.random() < p.honest_uptime else 'miss'
            if outcome == 'success':
                votes += 1
                self.stats['completed_assignments'] += 1
                op.record.observe('success', epoch)
                self.credit_reward(op)
            elif outcome == 'equivocation':
                self.stats['equivocation_events'] += 1
                op.record.observe('miss', epoch)  # not maliciously proven yet
                self.extend_miss_cooldown(op, bond)
                if p.enforcement:
                    self.claim('equivocation', op, bond, epoch)
            else:
                self.stats['missed_votes'] += 1
                op.record.observe('miss', epoch)
                self.extend_miss_cooldown(op, bond)
                # The limited charge depends on missed work, not presumed intent.
                missed.append((op, bond))
        stalled = votes < finality_votes
        if self.p.penalty_scope == 'miss' or stalled:
            for op, bond in missed:
                self.charge_missed_duty(op, bond)
        if stalled:
            self.stats['stalls'] += 1
            if epoch >= p.attack_epoch:
                self.stats['stalls_after_activation'] += 1
            if attack_now:
                self.stats['stalls_during_triggered_attacks'] += 1
            else:
                self.stats['stalls_without_triggered_attacks'] += 1
        self.assert_economy()
        return selected

    def report(self):
        n = self.stats['epochs']
        attack_n = self.stats['attack_epochs']
        return {
            'research_only': True,
            'policy': {
                'seats': self.p.seats, 'foundation_seats': self.p.foundation_seats,
                'brackets': dict(zip(BANDS, self.p.quotas)),
                'attacker_aliases': self.p.attacker_aliases,
                'attacker_history': self.p.attacker_history,
                'attack_mode': self.p.attack_mode, 'attack_epoch': self.p.attack_epoch,
                'attack_strategy': self.p.attack_strategy,
                'attack_threshold': self.p.attack_threshold,
                'identity_proof_fraction': self.p.identity_proof_fraction,
                'identity_proof_epoch': self.p.identity_proof_epoch,
                'evidence_epochs': self.p.evidence_epochs,
                'detection_delay': self.p.detection_delay,
                'challenge_epochs': self.p.challenge_epochs,
                'slash_scope': self.p.slash_scope,
                'cooldown_mode': self.p.cooldown_mode,
                'miss_history_window': self.p.miss_history_window,
                'miss_penalty_multiplier': self.p.miss_penalty_multiplier,
                'miss_penalty_yes': self.p.miss_penalty_yes(),
                'penalty_schedule': self.p.penalty_schedule,
                'miss_penalty_max_steps': self.p.miss_penalty_max_steps,
                'penalty_history_window': self.p.penalty_history_window,
                'max_miss_penalty_yes': self.p.max_miss_penalty_yes(),
                'performance_reserve_yes_per_bond': self.p.performance_reserve_yes,
                'penalty_scope': self.p.penalty_scope,
                'penalty_source': self.p.penalty_source,
                'bond_repair': self.p.bond_repair,
                'miss_cooldown_base': self.p.miss_cooldown_base,
                'miss_cooldown_cap': self.p.miss_cooldown_cap,
                'enforcement': self.p.enforcement,
            },
            'metrics': {
                'epochs': n,
                'attack_epochs': attack_n,
                'potential_byzantine_exposure_rate_post_attack':
                    round(self.stats['unsafe_composition_epochs']/attack_n, 6) if attack_n else None,
                'liveness_stall_rate_post_attack':
                    round(self.stats['stalls_after_activation']/attack_n, 6) if attack_n else None,
                'undersized_epoch_rate': round(self.stats['undersized_epochs']/n, 6) if n else None,
                'worst_adversarial_seats': self.selected_max_attackers,
                'attack_seat_assignments': self.stats['attacker_seats_after_activation'],
                'blocking_opportunity_epochs': self.stats['blocking_opportunity_epochs'],
                'triggered_attack_epochs': self.stats['triggered_attack_epochs'],
                'waiting_epochs': self.stats['waiting_epochs'],
                'deliberate_withhold_assignments': self.stats['deliberate_withhold_assignments'],
                'attacker_honest_participation': self.stats['attacker_honest_participation'],
                'stalls_during_triggered_attacks': self.stats['stalls_during_triggered_attacks'],
                'stalls_without_triggered_attacks': self.stats['stalls_without_triggered_attacks'],
                'claims_submitted': self.stats['claims_submitted'],
                'claims_superseded': self.stats['superseded_claims'],
                'bonds_fully_seized': self.stats['bonds_fully_seized'],
                'operators_disqualified': self.stats['operators_disqualified'],
                'expired_claims': self.stats['expired_claims'],
                'rejected_claims': self.stats['rejected_claims'],
                'upheld_equivocations': self.stats['upheld_equivocation'],
                'miss_cooldowns_extended': self.stats['miss_cooldowns_extended'],
                'additional_lock_epochs': self.stats['additional_lock_epochs'],
                'honest_cooldown_extensions': self.stats['honest_cooldown_extensions'],
                'adversarial_cooldown_extensions': self.stats['adversarial_cooldown_extensions'],
                'honest_additional_lock_epochs': self.stats['honest_additional_lock_epochs'],
                'adversarial_additional_lock_epochs': self.stats['adversarial_additional_lock_epochs'],
                'honest_capped_cooldowns': self.stats['honest_capped_cooldowns'],
                'adversarial_capped_cooldowns': self.stats['adversarial_capped_cooldowns'],
                'honest_rolling_escalations': self.stats['honest_rolling_escalations'],
                'adversarial_rolling_escalations': self.stats['adversarial_rolling_escalations'],
                'honest_rolling_extra_lock_epochs': self.stats['honest_rolling_extra_lock_epochs'],
                'adversarial_rolling_extra_lock_epochs': self.stats['adversarial_rolling_extra_lock_epochs'],
                'upheld_false_attestations': self.stats['upheld_false_attestation'],
                'proven_linked_controllers': self.stats['controllers_with_assumed_identity_proof'],
                'completed_assignments': self.stats['completed_assignments'],
                'simulated_yes_rewards': self.stats['completed_assignments']*self.p.reward_yes,
                'group_selections': dict(sorted(self.groups.items())),
            },
            'capital_yes': {
                'initial_pledged': self.original_total,
                'initial_attacker_pledged': self.adversarial_initial,
                'initial_performance_reserve': self.initial_reserve,
                'initial_attacker_performance_reserve': self.initial_attacker_reserve,
                'initial_reward_pool': self.initial_reward_pool,
                'initial_unpledged_wallets': self.initial_wallet,
                'initial_attacker_unpledged_wallets': self.initial_attacker_wallet,
                'principal_fines': self.principal_fines,
                'principal_redeposits': self.principal_topups,
                'remaining_pledged': sum(b.principal for b in self.bonds.values()),
                'seized_to_security_fund': self.treasury_yes,
                'seized_from_adversaries': self.adversarial_slash_yes,
                'remaining_adversarial_pledged': sum(b.principal for o in self.operators if o.malicious for b in o.bonds),
            },
        }


def simulate(p):
    p.validate()
    combined = Counter()
    groups = Counter()
    max_attacker = 0
    trials_with_coordinated_attacks = 0
    trials_with_attack_stalls = 0
    first = None
    for trial_no in range(p.trials):
        trial = Trial(p, trial_no)
        for epoch in range(p.epochs):
            trial.tick(epoch)
        if first is None:
            first = trial.report()
        trials_with_coordinated_attacks += int(trial.stats['triggered_attack_epochs'] > 0)
        trials_with_attack_stalls += int(trial.stats['stalls_during_triggered_attacks'] > 0)
        combined.update(trial.stats)
        groups.update(trial.groups)
        max_attacker = max(max_attacker, trial.selected_max_attackers)
    n = combined['epochs']
    attack_n = combined['attack_epochs']
    initial = first['capital_yes']
    return {
        'research_only': True,
        'configuration': {**first['policy'], 'trials': p.trials,
                          'epochs_per_trial': p.epochs, 'seed': p.seed,
                          'bond_yes': p.bond_yes,
                          'attackers_per_band': p.adversaries_per_band,
                          'attacker_bonds_per_controller': p.attacker_bonds_per_controller,
                          'attacker_principal_budget_yes': p.attacker_principal_budget_yes,
                          'attacker_extra_budget_yes': p.attacker_extra_budget_yes},
        'metrics': {
            'epochs': n,
            'post_attack_epochs': attack_n,
            'post_attack_exposure_rate': round(combined['unsafe_composition_epochs']/attack_n, 6)
                if attack_n else None,
            'post_attack_stall_rate': round(combined['stalls_after_activation']/attack_n, 6)
                if attack_n else None,
            'conflicting_quorum_capacity_epochs': combined['conflicting_quorum_capacity_epochs'],
            'attacker_only_quorum_capacity_epochs': combined['attacker_only_quorum_capacity_epochs'],
            'undersized_epoch_rate': round(combined['undersized_epochs']/n, 6),
            'worst_adversarial_seats': max_attacker,
            'attack_seat_assignments': combined['attacker_seats_after_activation'],
            'blocking_opportunity_epochs': combined['blocking_opportunity_epochs'],
            'triggered_attack_epochs': combined['triggered_attack_epochs'],
            'trials_with_coordinated_attacks': trials_with_coordinated_attacks,
            'trials_with_attack_stalls': trials_with_attack_stalls,
            'waiting_epochs': combined['waiting_epochs'],
            'deliberate_withhold_assignments': combined['deliberate_withhold_assignments'],
            'attacker_honest_participation': combined['attacker_honest_participation'],
            'stalls_during_triggered_attacks': combined['stalls_during_triggered_attacks'],
            'stalls_without_triggered_attacks': combined['stalls_without_triggered_attacks'],
            'upheld_equivocations': combined['upheld_equivocation'],
            'miss_cooldowns_extended': combined['miss_cooldowns_extended'],
            'additional_lock_epochs': combined['additional_lock_epochs'],
            'honest_cooldown_extensions': combined['honest_cooldown_extensions'],
            'adversarial_cooldown_extensions': combined['adversarial_cooldown_extensions'],
            'honest_additional_lock_epochs': combined['honest_additional_lock_epochs'],
            'adversarial_additional_lock_epochs': combined['adversarial_additional_lock_epochs'],
            'honest_capped_cooldowns': combined['honest_capped_cooldowns'],
            'adversarial_capped_cooldowns': combined['adversarial_capped_cooldowns'],
            'honest_rolling_escalations': combined['honest_rolling_escalations'],
            'adversarial_rolling_escalations': combined['adversarial_rolling_escalations'],
            'honest_rolling_extra_lock_epochs': combined['honest_rolling_extra_lock_epochs'],
            'adversarial_rolling_extra_lock_epochs': combined['adversarial_rolling_extra_lock_epochs'],
            'upheld_false_attestations': combined['upheld_false_attestation'],
            'claims_submitted': combined['claims_submitted'],
            'claims_superseded': combined['superseded_claims'],
            'bonds_fully_seized': combined['bonds_fully_seized'],
            'operators_disqualified': combined['operators_disqualified'],
            'claims_expired': combined['expired_claims'],
            'claims_rejected': combined['rejected_claims'],
            'completed_assignments': combined['completed_assignments'],
            'performance_fines_count': combined['performance_fines_count'],
            'attacker_principal_fines_yes': combined['attacker_principal_fines_yes'],
            **{group + '_' + key: combined[group + '_' + key]
               for group in ('attacker', 'honest')
               for key in ('rolling_penalty_extra_yes', 'rolling_penalty_escalations', 'rolling_penalty_at_cap')},
            'honest_principal_fines_yes': combined['honest_principal_fines_yes'],
            'attacker_bonds_underfunded': combined['attacker_bonds_underfunded'],
            'honest_bonds_underfunded': combined['honest_bonds_underfunded'],
            'attacker_principal_redeposited_yes': combined['attacker_principal_redeposited_yes'],
            'honest_principal_redeposited_yes': combined['honest_principal_redeposited_yes'],
            'attacker_bonds_restored': combined['attacker_bonds_restored'],
            'honest_bonds_restored': combined['honest_bonds_restored'],
            'attacker_bond_mode_operator_epochs': combined['attacker_bond_mode_operator_epochs'],
            'honest_bond_mode_operator_epochs': combined['honest_bond_mode_operator_epochs'],
            'attacker_principal_excluded_epochs': combined['attacker_principal_excluded_epochs'],
            'honest_principal_excluded_epochs': combined['honest_principal_excluded_epochs'],
            'reserve_yes_earned_back': combined['reserve_yes_earned_back'],
            'reserve_yes_repledged_from_earnings': combined['reserve_yes_repledged_from_earnings'],
            'simulated_yes_rewards': combined['completed_assignments']*p.reward_yes,
            'group_selections': dict(sorted(groups.items())),
        },
        'capital_yes': {
            'pledged_at_start_per_trial': initial['initial_pledged'],
            'attacker_pledged_at_start_per_trial': initial['initial_attacker_pledged'],
            'additional_performance_reserve_at_start_per_trial': initial['initial_performance_reserve'],
            'attacker_performance_reserve_at_start_per_trial': initial['initial_attacker_performance_reserve'],
            'prefunded_reward_pool_per_trial': initial['initial_reward_pool'],
            'initial_unpledged_wallets_per_trial': initial['initial_unpledged_wallets'],
            'initial_attacker_unpledged_wallets_per_trial': initial['initial_attacker_unpledged_wallets'],
            'mean_attacker_fines_per_trial': combined['attacker_fines_yes']/p.trials,
            'mean_honest_fines_per_trial': combined['honest_fines_yes']/p.trials,
            'mean_attacker_rewards_per_trial': combined['attacker_rewards_yes']/p.trials,
            'mean_honest_rewards_per_trial': combined['honest_rewards_yes']/p.trials,
            'mean_attacker_net_rewards_after_fines_and_slashing': (combined['attacker_rewards_yes'] - combined['attacker_fines_yes'] - combined['attacker_reserve_yes_seized'] - combined['attacker_base_yes_seized'])/p.trials,
            'cumulative_performance_fines_yes': combined['attacker_fines_yes'] + combined['honest_fines_yes'],
            'cumulative_malicious_reserve_seizure_yes': combined['reserve_yes_seized'],
            'cumulative_seized_across_trials': combined['yes_seized'],
            'mean_seized_per_trial': round(combined['yes_seized']/p.trials, 2),
            'note': 'Trials are independent alternate histories; cumulative amounts are not actual circulation or issuance.'
        },
        'limitations': [
            'This is an offline Monte Carlo research model, NOT CometBFT validator policy.',
            'External cryptographic and identity-fraud proof validity are assumed, not verified by software.',
            'Missed work extends cooldown and can incur a limited performance charge; no malicious finding is implied.',
            'Rolling cooldown and rolling principal penalties count missed assigned duties, not idle epochs. Financial history has its own window; ELO and cooldown history remain unchanged. Neither proves malicious intent. A funded repair preserves the operator history.',
            'Only adjudicated malicious proof allows full confiscation. Bond mode also deducts bounded performance fines from the assigned principal.',
            'Operator-wide seizure is the default; assignment-only slashing is a research control.',
            'No collateral withdrawal/exit transactions exist in this model; real custody must enforce withdrawal liability.',
            'Selective withholding cannot trigger full malicious confiscation; limited fines can apply to misses.',
            'Fines go to a security fund and rewards come from a prefunded pool; no YES is burned or minted.',
            'Bond repair uses only previously prefunded unpledged YES and earned rewards; external capital inflows and other jobs are not simulated. Reserve mode retains the original automatic reserve replenishment.',
            'Stalled-epoch fines assume eventual settlement after consensus resumes; attribution of misses and partitions is not implemented.',
            'Conflicting-quorum capacity is a mathematical exposure metric, not simulated forged blocks or invalid transactions.',
            'Attacker histories are synthetic and assume expensive reputation farming already succeeded.',
            'The quorum strategy assumes perfect coordination after seeing current committee membership.',
            'Withholding threshold counts seats, not real CometBFT voting power or network conditions.',
            'A real protocol must separate absence from malicious intent and allow objective appeals.',
            'Controller links and physical provider labels are not discoverable from ELO or IP alone.',
            'Identity-proof fraction is an oracle assumption, not a Sybil-defense accomplishment.',
            'Synthetic operators start with seeded performance; initial reputation farming cost is omitted.',
            'No minting, burning, live YES, fee accounting, actual slashing or chain writes.',
            'Consensus safety, network partitions and attack profit are not proven.',
        ],
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    for f in Policy.__dataclass_fields__:
        if f == 'quotas':
            ap.add_argument('--quotas', help='comma-separated quotas for four brackets')
        elif f == 'enforcement':
            ap.add_argument('--enforcement', choices=('on', 'off'), default='on')
        else:
            default = getattr(Policy(), f)
            ap.add_argument('--'+f.replace('_', '-'), default=default, type=type(default))
    d = vars(ap.parse_args(argv))
    d['enforcement'] = d['enforcement'] == 'on'
    quotas = d.pop('quotas')
    if quotas:
        try:
            d['quotas'] = tuple(int(v) for v in quotas.split(','))
        except ValueError:
            ap.error('invalid comma-separated quotas')
    else:
        left = d['seats']-d['foundation_seats']
        d['quotas'] = tuple(left//4 + (i < left%4) for i in range(4))
    try:
        print(json.dumps(simulate(Policy(**d)), indent=2))
    except ValueError as exc:
        ap.error(str(exc))


if __name__ == '__main__':
    main()
