#!/usr/bin/env python3
"""Isolated, dependency-free Yokefellow committee lottery research model.

NOT chain consensus, production randomness, a validated ELO calculation, or
an implementation of staking/slashing. No network, keys or on-chain writes.
"""

import argparse
from collections import Counter
from dataclasses import dataclass
import json
import math
import random

BANDS = ("provisional", "developing", "established", "veteran")


@dataclass(frozen=True)
class Config:
    seats: int = 20
    yokefellow_seats: int = 4
    quotas: tuple[int, int, int, int] = (4, 4, 4, 4)
    honest_per_band: int = 30
    attackers_per_band: int = 3  # independent adversarial controllers per band
    sybils_per_attacker: int = 1  # identities per controller, NOT extra collateral
    attacker_bonds: int = 4  # total X commitments per adversarial controller
    honest_bonds: int = 1
    yokefellow_nodes: int = 4
    yokefellow_bonds: int = 4
    bond_yes: int = 100  # illustrative, NOT approved mainnet policy
    evidence_epochs: int = 3
    reward_yes: float = 1.0  # illustrative service budget, NOT minted YES
    honest_uptime: float = 0.995
    yokefellow_uptime: float = 0.995
    epochs: int = 50
    trials: int = 200
    seed: int = 42

    def validate(self):
        integer_nonnegative = (
            "seats", "yokefellow_seats", "honest_per_band", "attackers_per_band",
            "evidence_epochs", "epochs", "trials", "seed",
        )
        for field in integer_nonnegative:
            if not isinstance(getattr(self, field), int) or getattr(self, field) < 0:
                raise ValueError(f"{field} must be a nonnegative integer")
        for field in ("honest_bonds", "attacker_bonds", "yokefellow_bonds", "bond_yes",
                      "yokefellow_nodes", "sybils_per_attacker"):
            if not isinstance(getattr(self, field), int) or getattr(self, field) < 1:
                raise ValueError(f"{field} must be a positive integer")
        if self.seats < 4 or self.yokefellow_seats > self.seats:
            raise ValueError("seats must be >= 4 and yokefellow_seats <= seats")
        if len(self.quotas) != 4 or any(type(q) is not int or q < 0 for q in self.quotas):
            raise ValueError("quotas must contain four nonnegative integers")
        if sum(self.quotas) + self.yokefellow_seats != self.seats:
            raise ValueError("yokefellow seats plus ELO bracket quotas must equal seats")
        if self.epochs < 1 or self.trials < 1:
            raise ValueError("epochs and trials must be positive")
        if self.attackers_per_band and self.sybils_per_attacker > self.attacker_bonds:
            raise ValueError("each Sybil identity requires at least one X YES commitment; increase attacker_bonds or reduce sybils")
        for field in ("honest_uptime", "yokefellow_uptime"):
            x = getattr(self, field)
            if not math.isfinite(x) or not 0 <= x <= 1:
                raise ValueError(f"{field} must be between 0 and 1")
        if not math.isfinite(self.reward_yes) or self.reward_yes < 0:
            raise ValueError("reward_yes must be finite and nonnegative")


def even_quotas(seats: int, yokefellow: int) -> tuple[int, int, int, int]:
    rest = seats - yokefellow
    if rest < 0:
        raise ValueError("yokefellow_seats cannot exceed seats")
    return tuple(rest // 4 + (1 if i < rest % 4 else 0) for i in range(4))


@dataclass
class Operator:
    identity: str
    controller: str
    band: str
    malicious: bool
    locks: list[int]

    def available(self, epoch: int) -> bool:
        return any(release <= epoch for release in self.locks)

    def commit(self, epoch: int, evidence_epochs: int):
        """Service in epoch E; liability covers epochs E+1..E+U."""
        for i, release in enumerate(self.locks):
            if release <= epoch:
                self.locks[i] = epoch + 1 + evidence_epochs
                return
        raise ValueError("selected operator has no available collateral")


def population(c: Config) -> list[Operator]:
    c.validate()
    result = []
    for i in range(c.yokefellow_nodes):
        result.append(Operator(f"yf-{i}", f"yf-{i}", "yokefellow", False,
                               [0] * c.yokefellow_bonds))
    for band in BANDS:
        for i in range(c.honest_per_band):
            result.append(Operator(f"{band}-honest-{i}", f"{band}-honest-{i}",
                                   band, False, [0] * c.honest_bonds))
        for i in range(c.attackers_per_band):
            controller = f"{band}-attacker-{i}"
            for alias in range(c.sybils_per_attacker):
                bonds = c.attacker_bonds // c.sybils_per_attacker
                if alias < c.attacker_bonds % c.sybils_per_attacker:
                    bonds += 1
                result.append(Operator(f"{controller}-alias-{alias}", controller,
                                       band, True, [0] * bonds))
    return result


def draw_epoch(c: Config, operators: list[Operator], epoch: int,
               rng: random.Random) -> list[Operator]:
    """Unbiased per-band draw; no operator identity may hold two seats per epoch."""
    roster = []
    for band, quota in (("yokefellow", c.yokefellow_seats),
                        *zip(BANDS, c.quotas)):
        eligible = [op for op in operators if op.band == band and op.available(epoch)]
        drawn = rng.sample(eligible, min(quota, len(eligible)))
        for op in drawn:
            op.commit(epoch, c.evidence_epochs)
        roster.extend(drawn)
    assert len({op.identity for op in roster}) == len(roster)
    return roster


def simulate(c: Config) -> dict:
    c.validate()
    counts = Counter()
    selected_by_band = Counter()
    committed_by_band = Counter()
    total_bonds = 0
    for op in population(c):
        total_bonds += len(op.locks)
        committed_by_band[op.band] += len(op.locks)
    attacker_bonds = c.attackers_per_band * len(BANDS) * c.attacker_bonds
    byzantine_limit = c.seats // 3 + 1  # > one-third of the planned committee
    finality_votes = 2 * c.seats // 3 + 1  # > two-thirds of planned seats
    max_malicious = 0
    for trial in range(c.trials):
        rng = random.Random(c.seed + trial)
        ops = population(c)
        for epoch in range(c.epochs):
            selected = draw_epoch(c, ops, epoch, rng)
            counts["epochs"] += 1
            counts["seats_filled"] += len(selected)
            counts["seats_unfilled"] += c.seats - len(selected)
            hostile = sum(op.malicious for op in selected)
            max_malicious = max(max_malicious, hostile)
            if hostile >= byzantine_limit:
                counts["byzantine_boundary_exceeded"] += 1
            votes = 0
            for op in selected:
                selected_by_band[op.band] += 1
                if op.malicious:
                    # Explicit stress assumption: every adversarial signer withholds.
                    # This models a coordinated liveness attack, not equivocation.
                    counts["adversarial_assignments"] += 1
                else:
                    uptime = (c.yokefellow_uptime if op.band == "yokefellow"
                              else c.honest_uptime)
                    if rng.random() < uptime:
                        votes += 1
                        counts["completed_assignments"] += 1
                    else:
                        counts["missed_honest_assignments"] += 1
            if votes < finality_votes:
                counts["stalled_epochs"] += 1
            if len(selected) != c.seats:
                counts["undersized_epochs"] += 1
    denominator = counts["epochs"]
    return {
        "research_only": True,
        "model": "ELO bracket quota + uniform lottery; honest uptime; attackers always withhold",
        "configuration": {
            "committee_seats": c.seats,
            "yokefellow_reserved": c.yokefellow_seats,
            "band_quotas": dict(zip(BANDS, c.quotas)),
            "evidence_epochs_after_service": c.evidence_epochs,
            "bond_yes_per_commitment_illustrative": c.bond_yes,
            "reward_yes_per_completed_assignment_illustrative": c.reward_yes,
            "trials": c.trials, "epochs_per_trial": c.epochs, "seed": c.seed,
            "honest_per_band": c.honest_per_band,
            "attackers_per_band": c.attackers_per_band,
            "sybils_per_attacker": c.sybils_per_attacker,
            "attacker_bonds_per_controller": c.attacker_bonds,
            "honest_uptime": c.honest_uptime,
            "yokefellow_uptime": c.yokefellow_uptime,
        },
        "collateral": {
            "all_bonds": total_bonds,
            "total_yes_illustrative": total_bonds * c.bond_yes,
            "attacker_bonds": attacker_bonds,
            "attacker_yes_illustrative": attacker_bonds * c.bond_yes,
            "bonds_by_band": dict(sorted(committed_by_band.items())),
        },
        "metrics": {
            "epochs": denominator,
            "filled_seats": counts["seats_filled"],
            "unfilled_seats": counts["seats_unfilled"],
            "undersized_epoch_rate": round(counts["undersized_epochs"] / denominator, 6),
            "byzantine_boundary_risk_epoch_rate": round(counts["byzantine_boundary_exceeded"] / denominator, 6),
            "worst_adversarial_seats": max_malicious,
            "liveness_stall_epoch_rate": round(counts["stalled_epochs"] / denominator, 6),
            "completed_assignments": counts["completed_assignments"],
            "missed_honest_assignments": counts["missed_honest_assignments"],
            "adversarial_assignments": counts["adversarial_assignments"],
            "gross_illustrative_yes_reward": round(
                counts["completed_assignments"] * c.reward_yes, 6),
            "selected_by_group": dict(sorted(selected_by_band.items())),
        },
        "limits": [
            "Not a security proof; thresholds flag committee exposure, not verified safety violations.",
            "ELO brackets are fixed input groups; scoring, advancement and band gaming are not implemented.",
            "Sybil aliases require fixed collateral, but operator independence is unverified.",
            "No cryptographic lottery, slashing, challenge adjudication, smart contracts or live chain changes.",
            "All rewards are hypothetical amounts, not token issuance or transfers.",
            "An empty seat remains empty; this model does not silently reallocate bracket quotas.",
        ],
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for flag, typ, default in (
        ("seats", int, 20), ("yokefellow-seats", int, 4),
        ("honest-per-band", int, 30), ("attackers-per-band", int, 3),
        ("sybils-per-attacker", int, 1), ("attacker-bonds", int, 4),
        ("honest-bonds", int, 1), ("yokefellow-nodes", int, 4),
        ("yokefellow-bonds", int, 4), ("bond-yes", int, 100),
        ("evidence-epochs", int, 3), ("reward-yes", float, 1),
        ("honest-uptime", float, 0.995), ("yokefellow-uptime", float, 0.995),
        ("epochs", int, 50), ("trials", int, 200), ("seed", int, 42),
    ):
        p.add_argument("--" + flag, type=typ, default=default)
    p.add_argument("--band-quotas", help="provisional,developing,established,veteran; sum with reserved seats equals committee size")
    args = p.parse_args(argv)
    d = vars(args)
    quotas_str = d.pop("band_quotas")
    if quotas_str:
        try:
            quotas = tuple(int(x) for x in quotas_str.split(","))
        except ValueError as exc:
            p.error(f"invalid --band-quotas: {exc}")
    else:
        try:
            quotas = even_quotas(d["seats"], d["yokefellow_seats"])
        except ValueError as exc:
            p.error(str(exc))
    try:
        c = Config(quotas=quotas, **{k: v for k, v in d.items()})
        report = simulate(c)
    except ValueError as exc:
        p.error(str(exc))
    print(json.dumps(report, indent=2, sort_keys=False))


if __name__ == "__main__":
    main()
