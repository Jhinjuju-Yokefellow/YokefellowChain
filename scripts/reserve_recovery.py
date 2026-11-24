"""Precommitted reserve recovery with independent authority certificates.

Research model, authenticated signer identities only. The plan is assumed
committed by the previous finalized checkpoint. Work votes are NOT finality.
A stable authority must approve either primary finality or reserve activation.
This is a conservative one-handoff experiment, not a full BFT round protocol.
"""
from dataclasses import dataclass
import hashlib
import json

from committee_handoff import Committee, quorum


def digest(parts):
    return hashlib.sha256(json.dumps(parts, separators=(',', ':')).encode()).hexdigest()


@dataclass(frozen=True)
class Plan:
    chain: str
    height: int
    parent: str
    primary: Committee
    reserve: Committee
    authority: Committee

    def __post_init__(self):
        if not self.chain or type(self.height) is not int or self.height < 1 or not self.parent:
            raise ValueError('invalid checkpoint domain')
        groups = [set(c.members) for c in (self.primary, self.reserve, self.authority)]
        if any(groups[i] & groups[j] for i in range(3) for j in range(i)):
            raise ValueError('work and authority roles must be identity-disjoint')

    def digest(self):
        return digest([self.chain, self.height, self.parent, self.primary.digest(),
                       self.reserve.digest(), self.authority.digest()])


@dataclass(frozen=True)
class WorkVote:
    member: str
    plan: str
    role: str
    block: str


@dataclass(frozen=True)
class Decision:
    plan: str
    phase: str  # primary-final, activate-reserve, reserve-final
    block: str = ''

    def digest(self):
        return digest([self.plan, self.phase, self.block])


@dataclass(frozen=True)
class AuthorityVote:
    member: str
    decision: str


def work_certificate(plan, role, block, votes):
    if role not in ('primary', 'reserve') or not block:
        return False
    committee = getattr(plan, role)
    seen = set()
    for v in votes:
        if (v.member not in committee.members or v.member in seen or
                (v.plan, v.role, v.block) != (plan.digest(), role, block)):
            return False
        seen.add(v.member)
    return len(seen) >= quorum(committee.seats)


def decision_ready(plan, decision, work=(), activation=(), *, valid_block=False):
    """Verify prerequisites against the trusted, checkpoint-bound plan.
    
    valid_block abstracts independent execution/validity checks of the exact
    proposed block. It is a trusted verifier result, not a field of a vote.
    """
    if decision.plan != plan.digest():
        return False
    if decision.phase == 'activate-reserve':
        return not decision.block and not work and not activation
    if decision.phase not in ('primary-final', 'reserve-final') or not valid_block:
        return False
    role = 'primary' if decision.phase == 'primary-final' else 'reserve'
    if not work_certificate(plan, role, decision.block, work):
        return False
    if role == 'primary':
        return not activation
    activate = Decision(plan.digest(), 'activate-reserve')
    return authority_certificate(plan, activate, activation)


def authority_certificate(plan, decision, votes, work=(), activation=(), *, valid_block=False):
    if not decision_ready(plan, decision, work, activation, valid_block=valid_block):
        return False
    seen = set()
    for v in votes:
        if (v.member not in plan.authority.members or v.member in seen or
                v.decision != decision.digest()):
            return False
        seen.add(v.member)
    return len(seen) >= quorum(plan.authority.seats)


class AuthoritySigner:
    """Conservative persisted height lock, including exact plan commitment.

    A signer that voted for primary finality cannot authorize reserve activation
    or reserve finality at that height. A reserve activation vote precludes
    primary finality. No second reserve candidate can be signed. Partial votes
    can block progress; this model does not implement safe BFT view changes.
    """
    def __init__(self, identity):
        self.identity = identity
        self.first = {}
        self.reserve_final = {}

    def sign(self, plan, decision, work=(), activation=(), *,
             recovery_open=False, valid_block=False):
        if (self.identity not in plan.authority.members or
                not decision_ready(plan, decision, work, activation, valid_block=valid_block)):
            return None
        key = (plan.chain, plan.height)
        first = self.first.get(key)
        if decision.phase == 'primary-final':
            if first is not None and first != decision:
                return None
            self.first[key] = decision
        elif decision.phase == 'activate-reserve':
            if not recovery_open or (first is not None and first != decision):
                return None
            self.first[key] = decision
        else:
            activate = Decision(plan.digest(), 'activate-reserve')
            if first is not None and first != activate:
                return None
            old = self.reserve_final.get(key)
            if old is not None and old != decision:
                return None
            self.first[key] = activate
            self.reserve_final[key] = decision
        return AuthorityVote(self.identity, decision.digest())


def probe(plan, primary_voters, reserve_voters, authority_voters, adversaries):
    """One-height counterfactual availability and certificate diagnostic.

    Authority signers observe the same primary outcome and recovery trigger.
    Malicious authority/standby identities may withhold; callers provide
    responsive voters. Delayed primary certificates and partitions are tested
    separately by signer tests, not represented by this synchronous probe.
    """
    for voters, committee in ((primary_voters, plan.primary), (reserve_voters, plan.reserve),
                              (authority_voters, plan.authority)):
        if not set(voters) <= set(committee.members):
            raise ValueError('voter outside precommitted role')
    pd = plan.digest()
    primary = Decision(pd, 'primary-final', 'valid-primary-candidate')
    reserve = Decision(pd, 'reserve-final', 'valid-reserve-candidate')
    activation = Decision(pd, 'activate-reserve')
    pw = tuple(WorkVote(m, pd, 'primary', primary.block) for m in sorted(primary_voters))
    rw = tuple(WorkVote(m, pd, 'reserve', reserve.block) for m in sorted(reserve_voters))
    signers = [AuthoritySigner(m) for m in sorted(authority_voters)]
    def sign(decision, work=(), approvals=(), **kwargs):
        return tuple(v for s in signers
                     if (v := s.sign(plan, decision, work, approvals, **kwargs)) is not None)
    primary_ready = work_certificate(plan, 'primary', primary.block, pw)
    reserve_ready = work_certificate(plan, 'reserve', reserve.block, rw)
    primary_final = False
    activated = False
    reserve_final = False
    if primary_ready:
        votes = sign(primary, pw, valid_block=True)
        primary_final = authority_certificate(plan, primary, votes, pw, valid_block=True)
    else:
        approvals = sign(activation, recovery_open=True)
        activated = authority_certificate(plan, activation, approvals)
        if activated and reserve_ready:
            votes = sign(reserve, rw, approvals, valid_block=True)
            reserve_final = authority_certificate(plan, reserve, votes, rw, approvals, valid_block=True)
    aq = quorum(plan.authority.seats)
    bad = len(set(adversaries) & set(plan.authority.members))
    return {
        'recovery_probes': 1,
        'recovery_primary_work_quorum': int(primary_ready),
        'recovery_reserve_work_quorum': int(reserve_ready),
        'recovery_authority_quorum': int(len(authority_voters) >= aq),
        'recovery_authority_intersection_exposed': int(bad >= 2*aq-plan.authority.seats),
        'recovery_primary_finality_probe': int(primary_final),
        'recovery_reserve_activation_probe': int(activated),
        'recovery_reserve_finality_probe': int(reserve_final),
        'recovery_unresolved_probe': int(not (primary_final or reserve_final)),
        'recovery_primary_blocked_by_authority': int(primary_ready and not primary_final),
    }
