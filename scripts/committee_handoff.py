"""Conservative committee handoff model, using authenticated-signature abstractions.

A checkpoint transition activates a successor only for the next height.
A same-height retirement certificate is deliberately more restrictive: honest
members who have cast a finality vote cannot retire that height. Timeout alone
is never authorization. This is a research model, not a consensus protocol.
"""
from dataclasses import dataclass, asdict
import hashlib
import json


def quorum(n):
    if type(n) is not int or n < 1:
        raise ValueError('invalid configured committee size')
    return 2*n//3 + 1


@dataclass(frozen=True)
class Committee:
    version: int
    seats: int
    members: tuple

    def __post_init__(self):
        if (type(self.version) is not int or self.version < 0 or
                type(self.seats) is not int or self.seats < 1 or
                len(self.members) > self.seats or
                len(set(self.members)) != len(self.members) or
                any(not isinstance(x, str) or not x for x in self.members)):
            raise ValueError('invalid committee')

    def digest(self):
        data = [self.version, self.seats, sorted(self.members)]
        return hashlib.sha256(json.dumps(data, separators=(',', ':')).encode()).hexdigest()


@dataclass(frozen=True)
class Handoff:
    chain: str
    mode: str  # checkpoint or retire
    height: int  # first height at which the successor is authorized
    parent: str  # hash of last finalized block
    previous: str
    successor: str

    def digest(self):
        return hashlib.sha256(json.dumps(asdict(self), sort_keys=True,
                                        separators=(',', ':')).encode()).hexdigest()


@dataclass(frozen=True)
class Approval:
    member: str
    proposal: str


def valid_handoff(old, new, proposal, approvals, *, chain, height, parent,
                  mode, finalized_checkpoint):
    """Verify old quorum, precise domain and configured successor.

    Inputs chain/height/parent/new must come from trusted consensus state or
    deterministic selection, not from an untrusted proposal. Approval identities
    abstract verified signatures. This checks certificates, not signer behavior.
    """
    if (not chain or not parent or type(height) is not int or height < 1 or
            mode not in ('checkpoint', 'retire') or
            (mode == 'checkpoint' and not finalized_checkpoint) or
            new.version != old.version+1 or new.seats != old.seats or
            len(new.members) < quorum(new.seats)):
        return False
    expected = Handoff(chain, mode, height, parent, old.digest(), new.digest())
    if proposal != expected:
        return False
    signers = set()
    for approval in approvals:
        if (approval.member not in old.members or approval.member in signers or
                approval.proposal != proposal.digest()):
            return False
        signers.add(approval.member)
    return len(signers) >= quorum(old.seats)


class HonestSigner:
    """Persisted per-height promises in the model; no restart/key-storage model."""
    def __init__(self, identity):
        self.identity = identity
        self.final_votes = {}
        self.handoffs = {}
        self.activations = {}

    def activate(self, old, new, proposal, approvals, *, chain, height, parent,
                 mode, finalized_checkpoint):
        if not valid_handoff(old, new, proposal, approvals, chain=chain, height=height,
                             parent=parent, mode=mode, finalized_checkpoint=finalized_checkpoint):
            return False
        key = (chain, height)
        target = (new.digest(), parent)
        # The research signer never accepts a conflicting same-height activation.
        if key in self.activations and self.activations[key] != target:
            return False
        if key in self.handoffs and self.handoffs[key] != proposal.digest():
            return False
        if key in self.final_votes and self.final_votes[key][:2] != target:
            return False
        self.activations[key] = target
        return True

    def final_vote(self, chain, committee, height, parent, block):
        key = (chain, height)
        value = (committee.digest(), parent, block)
        if key in self.activations and self.activations[key] != value[:2]:
            return False
        if key in self.handoffs and key not in self.activations:
            return False
        if key in self.final_votes and self.final_votes[key] != value:
            return False
        if self.identity not in committee.members:
            return False
        self.final_votes[key] = value
        return True

    def approve(self, old, proposal):
        key = (proposal.chain, proposal.height)
        if (self.identity not in old.members or proposal.previous != old.digest()
                or proposal.mode not in ('checkpoint', 'retire')
                or key in self.final_votes or key in self.activations
                or (key in self.handoffs and
                    self.handoffs[key] != proposal.digest())):
            return None
        self.handoffs[key] = proposal.digest()
        return Approval(self.identity, proposal.digest())


def probe(old_members, new_members, seats, voted, malicious, unavailable,
          next_voters, height=1, parent='checkpoint'):
    """Bounded diagnostic, not a state-changing replacement.

    Voted members already cast finality votes. Responsive nonvoters may sign
    irrevocable retirement; persistently unavailable/withholding members do not.
    Every candidate successor must separately have its configured quorum.
    """
    old = Committee(0, seats, tuple(old_members))
    new = Committee(1, seats, tuple(new_members))
    voted, malicious, unavailable = map(set, (voted, malicious, unavailable))
    next_voters = set(next_voters)
    if not voted <= set(old.members) or not next_voters <= set(new.members):
        raise ValueError('votes outside committee')
    proposal = Handoff('research', 'retire', height, parent, old.digest(), new.digest())
    approvals = []
    for member in old.members:
        if member in unavailable or member in malicious:
            continue
        signer = HonestSigner(member)
        if member in voted:
            signer.final_vote('research', old, height, parent, 'A')
        approval = signer.approve(old, proposal)
        if approval:
            approvals.append(approval)
    q = quorum(seats)
    authorized = valid_handoff(old, new, proposal, approvals, chain='research',
                               height=height, parent=parent, mode='retire',
                               finalized_checkpoint=False)
    candidate_quorum = len(next_voters) >= q
    # Withheld or delayed old votes may arrive later. A timeout itself cannot
    # rule out an old finality certificate; the upper bound is all old members.
    timeout_conflict_possible = candidate_quorum and len(old.members) >= q
    # Any old quorum intersects a retirement quorum in at least 2q-N seats.
    # A malicious overlap of this size can break the assumed signer discipline.
    intersection = 2*q-seats
    return {
        'retirement_approvals': len(approvals),
        'retirement_authorized': int(authorized),
        'retirement_and_candidate_quorum': int(authorized and candidate_quorum),
        'timeout_only_conflict_capacity': int(timeout_conflict_possible),
        'old_quorum_intersection_exposure': int(len(malicious & set(old.members)) >= intersection),
    }
