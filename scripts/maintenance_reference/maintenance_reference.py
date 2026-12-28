"""Draft acceptance reference. No SDK integration, consensus auth, wallet, or assets.

Caller provides a hypothetical authenticated finalize observation, normalized
stake weights, membership and already-incurred fault state. Real consensus logic
must derive and validate these; this module deliberately has no network access.
"""
from dataclasses import dataclass, field

# Owner-approved Testnet-2 acceptance floor; not native activation or mainnet policy.
TESTNET2_MIN_ACTIVE = 13


class Rejected(ValueError):
    """Policy rejection; native implementation must revert atomically."""


@dataclass(frozen=True)
class Observation:
    height: int
    power: dict[str, int]
    signed: frozenset[str]

    def validate(self):
        if self.height < 1 or not self.power or any(type(p) is not int or p <= 0 for p in self.power.values()):
            raise Rejected("invalid finalized observation")
        if not self.signed <= self.power.keys():
            raise Rejected("unknown signer")


def transition_safe(obs: Observation, removals: set[str], min_active: int) -> bool:
    """Illustrative strict >2/3 current signing-set gate; no count-only shortcut.

    Reserve accepted-but-not-effective removals in the same transition. Does not
    credit incoming validators. The native implementation additionally needs
    operator-approved power floors/caps, actual transition membership and data
    freshness checks to prevent sequential shrinkage and prove liveness.
    """
    obs.validate()
    if min_active < 1 or not removals <= obs.power.keys():
        raise Rejected("invalid safety inputs")
    remaining = obs.power.keys() - removals
    retained_signed_power = sum(obs.power[v] for v in obs.signed & remaining)
    return len(remaining) >= min_active and 3 * retained_signed_power > 2 * sum(obs.power.values())



def transition_snapshots_safe(obs: Observation, scheduled_sets: list[dict[str, int]],
                              projected: dict[str, int], removals: set[str],
                              min_active: int) -> bool:
    """Conservative v1 reference for the delayed-set and end-block safety gate.

    `scheduled_sets` are authoritative power maps already scheduled to sign
    during the transition. `projected` is the candidate post-removal set after
    all block transactions and governance effects. `obs` is the latest actual
    finalized previous-commit observation, including absent members. All inputs
    are hypothetical here; the native implementation must derive them from
    consensus-backed state and reject stale or missing history.

    Do not credit an entrant until it appears in an observed set and signs.
    Never credit more than the lesser of the observed and scheduled powers.
    Count only observed retained members toward the active-validator floor.
    Check each set's own total power, not only the latest snapshot.
    """
    obs.validate()
    snapshots = [obs.power, *scheduled_sets, projected]
    if min_active < 1 or not scheduled_sets:
        raise Rejected("missing transition snapshots or invalid floor")
    if any(not snapshot or any(type(p) is not int or p <= 0 for p in snapshot.values())
           for snapshot in snapshots):
        raise Rejected("invalid transition snapshot")
    if not removals <= set().union(*(snapshot.keys() for snapshot in snapshots)):
        raise Rejected("unknown removal")
    if removals & projected.keys():
        raise Rejected("post-removal projection still includes a reserved removal")
    for power in snapshots:
        present = power.keys() - removals
        witnessed = present & obs.power.keys()
        if len(witnessed) < min_active:
            return False
        signed_power = sum(min(power[v], obs.power[v]) for v in witnessed & obs.signed)
        if 3 * signed_power <= 2 * sum(power.values()):
            return False
    return True


@dataclass
class Validator:
    operator: str
    phase: str = "active"
    generation: int = 0
    report_height: int | None = None
    removal_height: int | None = None
    jailed: bool = False
    tombstoned: bool = False
    self_bond_eligible: bool = True
    missed_before_report: int = 0
    signed_before_report: int = 0
    penalties_already_applied: int = 0


@dataclass
class AcceptanceReference:
    validators: dict[str, Validator]
    min_active: int  # Explicit policy input; mainnet has not been selected.
    observation: Observation
    max_guard_heights: int = 2  # Fixture only; derive the real bound from consensus timing.
    pending: set[str] = field(default_factory=set)

    def _owner(self, validator: str, signer: str, generation: int) -> Validator:
        if validator not in self.validators:
            raise Rejected("unknown validator")
        v = self.validators[validator]
        if signer != v.operator or generation != v.generation:
            raise Rejected("unauthorized or stale request")
        if v.jailed or v.tombstoned or not v.self_bond_eligible:
            raise Rejected("faulted or ineligible validator")
        return v

    def report(self, validator: str, signer: str, generation: int, committed_height: int):
        v = self._owner(validator, signer, generation)
        if v.phase != "active" or validator not in self.observation.power:
            raise Rejected("not active or already reported")
        if self.max_guard_heights < 1 or committed_height != self.observation.height + 1:
            raise Rejected("stale or uncommitted transition observation")
        next_pending = self.pending | {validator}
        # Treat pending accepted removals as reservations, not separate requests
        # each allowed to spend the same transition quorum.
        if not transition_safe(self.observation, next_pending, self.min_active):
            raise Rejected("insufficient transition power")
        v.generation += 1
        v.report_height = committed_height
        v.phase = "removal_pending"
        self.pending.add(validator)

    def removal_observed(self, validator: str, committed_height: int, active_members: set[str]):
        v = self.validators[validator]
        if v.phase != "removal_pending" or v.report_height is None or committed_height <= v.report_height or validator in active_members:
            raise Rejected("removal not confirmed")
        v.phase = "maintenance"
        v.removal_height = committed_height
        self.pending.remove(validator)

    def resume(self, validator: str, signer: str, generation: int):
        v = self._owner(validator, signer, generation)
        if v.phase != "maintenance" or v.removal_height is None:
            raise Rejected("maintenance removal not confirmed")
        v.phase = "recovery_pending"

    def recovery_observed(self, validator: str, active_members: set[str], *, eligibility_confirmed: bool):
        v = self.validators[validator]
        if v.phase != "recovery_pending" or not eligibility_confirmed or v.jailed or v.tombstoned or not v.self_bond_eligible:
            raise Rejected("recovery cannot be confirmed")
        v.phase = "active" if validator in active_members else "eligible_standby"
        # Intentionally leave historical signed/missed/penalty counters alone.
        # Active-set admission must never grant a renewed grace window.

    def downtime_assessment_protected(self, validator: str, assessment_height: int) -> bool:
        """Candidate boundary: protection only after the accepted report commits.

        Native timing (including delayed previous-block votes) must be proved.
        This is not a hook and never mutates or clears already-incurred penalties.
        This reference treats a fault jail as overriding protection.
        """
        v = self.validators[validator]
        return (not v.jailed and not v.tombstoned and v.phase == "removal_pending"
                and v.report_height is not None
                and v.report_height < assessment_height <= v.report_height + self.max_guard_heights)

    @staticmethod
    def double_sign_exempt(*_args) -> bool:
        return False


def participation_opportunity(*, finalized_height: bool, otherwise_eligible: bool | None,
                              signed: bool, voluntary_absence: bool) -> tuple[int, int] | None:
    """Return (eligible, signed), or None for ambiguous eligibility requiring review.

    Never infer opportunities from wall time or turn maintenance into signed credit.
    voluntary_absence applies only after effective exclusion; actual transitional
    votes are recorded without alteration.
    Actual rank and generation are derived by the native collector; this accepts
    only the candidate boolean outcome of that computation.
    """
    if not finalized_height:
        return (0, 0)
    if otherwise_eligible is None:
        return None
    if not otherwise_eligible:
        return (0, 0)
    return (1, int(signed and not voluntary_absence))
