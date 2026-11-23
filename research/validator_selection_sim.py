#!/usr/bin/env python3
"""Deterministic, dependency-free *research* simulator; not consensus software.

The experiment tests a stratified rotating committee where each selected
identity consumes one equal bond per assignment. Bonds unlock after a hold,
so an operator must commit fresh available collateral to work again.
It deliberately allows an attacker to control many apparent identities.
"""
from __future__ import annotations

import argparse
import math
import random
from dataclasses import dataclass, field

TIERS = ("new", "developing", "established", "veteran")
QUOTAS = (0.10, 0.25, 0.40, 0.25)


@dataclass
class Operator:
    name: str
    owner: str
    tier: str
    bonds: int = 8
    locked_until: list[int] = field(default_factory=list)
    assignments: int = 0

    def ready(self, round_number: int) -> bool:
        self.locked_until = [r for r in self.locked_until if r > round_number]
        return self.bonds > len(self.locked_until)

    def assign(self, round_number: int, hold_rounds: int) -> None:
        assert self.ready(round_number)
        self.locked_until.append(round_number + hold_rounds)
        self.assignments += 1


def reputation(successes: int, assignments: int) -> int:
    """Illustrative confidence-weighted score, NOT Elo or proof of correctness."""
    if not (0 <= successes <= assignments):
        raise ValueError("successes must be between zero and assignments")
    accuracy = successes / (assignments + 25)  # sparse records get less credit
    experience = math.log1p(assignments) / math.log1p(10000)
    return round(1000 + 850 * accuracy + 250 * min(1, experience))


def committee_size(ready_count: int, fraction: float, ceiling: int) -> int:
    """Illustrative sizing rule; actual BFT thresholds require independent review."""
    if ready_count < 4:
        return 0
    return min(ready_count, ceiling, max(4, math.ceil(ready_count * fraction)))


def select_committee(candidates: list[Operator], size: int, rng: random.Random) -> list[Operator]:
    """Reserved tier shares, unbiased sampling within a tier, then fallback fill."""
    if not 0 <= size <= len(candidates):
        raise ValueError("invalid committee size")
    counts = [math.floor(size * q) for q in QUOTAS]
    for i in sorted(range(len(TIERS)), key=lambda i: -(size * QUOTAS[i] - counts[i])):
        if sum(counts) >= size:
            break
        counts[i] += 1

    picked: list[Operator] = []
    for tier, count in zip(TIERS, counts):
        group = [c for c in candidates if c.tier == tier]
        picked.extend(rng.sample(group, min(len(group), count)))
    if len(picked) < size:
        selected_names = {c.name for c in picked}
        remaining = [c for c in candidates if c.name not in selected_names]
        picked.extend(rng.sample(remaining, size - len(picked)))
    assert len({c.name for c in picked}) == len(picked)
    return picked


def population(fake_identities: int, bonds_per_identity: int = 8) -> list[Operator]:
    """90 honest operators plus N identities under one adversarial controller."""
    if fake_identities < 1 or bonds_per_identity < 1:
        raise ValueError("population inputs must be positive")
    honest = [
        Operator(f"honest-{i}", f"independent-{i}", TIERS[i % 4], bonds_per_identity)
        for i in range(90)
    ]
    attacker = [
        Operator(f"attacker-{i}", "same-attacker", "new", bonds_per_identity)
        for i in range(fake_identities)
    ]
    return honest + attacker


def simulate(fake_identities: int, rounds: int = 500, seed: int = 7,
             hold_rounds: int = 6, fraction: float = 0.20,
             ceiling: int = 100, bonds_per_identity: int = 8) -> dict:
    if rounds < 1 or hold_rounds < 1 or not 0 < fraction <= 1 or ceiling < 4:
        raise ValueError("invalid simulation parameters")
    if bonds_per_identity < 1:
        raise ValueError("bonds_per_identity must be positive")
    rng = random.Random(seed)
    operators = population(fake_identities, bonds_per_identity)
    attacker_seats = 0
    all_seats = 0
    compromised = 0
    empty = 0
    peak_attacker_fraction = 0.0
    for r in range(rounds):
        ready = [op for op in operators if op.ready(r)]
        size = committee_size(len(ready), fraction, ceiling)
        if not size:
            empty += 1
            continue
        committee = select_committee(ready, size, rng)
        attacks = sum(op.owner == "same-attacker" for op in committee)
        attacker_seats += attacks
        all_seats += size
        peak_attacker_fraction = max(peak_attacker_fraction, attacks / size)
        # Conservative research flag: more than one-third controlled by one owner.
        if attacks * 3 > size:
            compromised += 1
        for op in committee:
            op.assign(r, hold_rounds)
    return {
        "fake_identities": fake_identities,
        "rounds": rounds,
        "committee_assignments": all_seats,
        "attacker_assignments": attacker_seats,
        "attacker_share": round(attacker_seats / all_seats, 4) if all_seats else 0,
        "rounds_attacker_over_one_third": compromised,
        "rounds_without_committee": empty,
        "peak_attacker_share": round(peak_attacker_fraction, 4),
        "assumptions": "Illustrative stratified sampling, NOT live BFT, identity proof, or a security guarantee",
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fake-identities", type=int, nargs="+", default=[1, 10, 50, 100])
    p.add_argument("--rounds", type=int, default=500)
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--hold-rounds", type=int, default=6)
    args = p.parse_args()
    import json
    for n in args.fake_identities:
        print(json.dumps(simulate(n, rounds=args.rounds, seed=args.seed,
                                  hold_rounds=args.hold_rounds), sort_keys=True))


if __name__ == "__main__":
    main()
