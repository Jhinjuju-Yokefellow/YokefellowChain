import unittest
from dataclasses import replace

import reserve_recovery as r
from committee_handoff import Committee


class RecoveryCertificateTests(unittest.TestCase):
    def setUp(self):
        self.plan = r.Plan('chain', 7, 'parent',
                           Committee(0,4,('p1','p2','p3','p4')),
                           Committee(0,4,('r1','r2','r3','r4')),
                           Committee(0,4,('a1','a2','a3','a4')))
        self.pd = self.plan.digest()
        self.primary = r.Decision(self.pd,'primary-final','A')
        self.activation = r.Decision(self.pd,'activate-reserve')
        self.reserve = r.Decision(self.pd,'reserve-final','B')
        self.pw = tuple(r.WorkVote(m,self.pd,'primary','A') for m in self.plan.primary.members[:3])
        self.rw = tuple(r.WorkVote(m,self.pd,'reserve','B') for m in self.plan.reserve.members[:3])
        self.signers = [r.AuthoritySigner(m) for m in self.plan.authority.members]

    def sign(self, signers, decision, work=(), activation=(), **kwargs):
        return tuple(v for s in signers if (v := s.sign(self.plan,decision,work,activation,**kwargs)) is not None)

    def test_primary_requires_independent_authority(self):
        self.assertTrue(r.work_certificate(self.plan,'primary','A',self.pw))
        self.assertFalse(r.authority_certificate(self.plan,self.primary,(),self.pw,valid_block=True))
        votes = self.sign(self.signers[:3],self.primary,self.pw,valid_block=True)
        self.assertTrue(r.authority_certificate(self.plan,self.primary,votes,self.pw,valid_block=True))
        self.assertFalse(r.authority_certificate(self.plan,self.primary,votes,self.pw,valid_block=False))

    def test_reserve_requires_activation_and_work_quorum(self):
        self.assertFalse(self.sign(self.signers,self.reserve,self.rw,valid_block=True))
        self.assertFalse(self.sign(self.signers,self.activation))
        approvals = self.sign(self.signers[:3],self.activation,recovery_open=True)
        self.assertTrue(r.authority_certificate(self.plan,self.activation,approvals))
        self.assertFalse(self.sign(self.signers,self.reserve,self.rw[:2],approvals,valid_block=True))
        votes = self.sign(self.signers[:3],self.reserve,self.rw,approvals,valid_block=True)
        self.assertTrue(r.authority_certificate(self.plan,self.reserve,votes,self.rw,approvals,valid_block=True))
        self.assertFalse(r.authority_certificate(self.plan,self.reserve,votes,self.rw,approvals[:2],valid_block=True))

    def test_delayed_primary_cannot_finalize_after_activation(self):
        approvals = self.sign(self.signers[:3],self.activation,recovery_open=True)
        self.assertTrue(r.authority_certificate(self.plan,self.activation,approvals))
        primary_votes = self.sign(self.signers,self.primary,self.pw,valid_block=True)
        self.assertEqual(len(primary_votes),1)
        self.assertFalse(r.authority_certificate(self.plan,self.primary,primary_votes,self.pw,valid_block=True))

    def test_primary_finality_prevents_recovery_even_with_late_timeout(self):
        votes = self.sign(self.signers[:3],self.primary,self.pw,valid_block=True)
        self.assertTrue(r.authority_certificate(self.plan,self.primary,votes,self.pw,valid_block=True))
        approvals = self.sign(self.signers,self.activation,recovery_open=True)
        self.assertFalse(r.authority_certificate(self.plan,self.activation,approvals))

    def test_partial_authority_votes_can_block_both_paths(self):
        primary = self.sign(self.signers[:2],self.primary,self.pw,valid_block=True)
        activation = self.sign(self.signers[2:],self.activation,recovery_open=True)
        self.assertFalse(r.authority_certificate(self.plan,self.primary,primary,self.pw,valid_block=True))
        self.assertFalse(r.authority_certificate(self.plan,self.activation,activation))

    def test_domain_binding_duplicate_votes_and_outsiders(self):
        votes = self.sign(self.signers[:3],self.primary,self.pw,valid_block=True)
        for invalid in (votes[:2]+votes[:1], votes[:2]+(r.AuthorityVote('p1',self.primary.digest()),)):
            self.assertFalse(r.authority_certificate(self.plan,self.primary,invalid,self.pw,valid_block=True))
        self.assertFalse(r.authority_certificate(replace(self.plan,parent='other'),self.primary,votes,self.pw,valid_block=True))
        self.assertFalse(r.work_certificate(self.plan,'primary','B',self.pw))
        with self.assertRaises(ValueError):
            replace(self.plan,authority=self.plan.primary)

    def test_authority_intersection_is_explicit_assumption(self):
        # Two Byzantine authority signers can equivocate for both certificates
        # at this size. Work quorum alone is not a safety guarantee.
        honest_primary = self.sign(self.signers[2:3],self.primary,self.pw,valid_block=True)
        honest_activation = self.sign(self.signers[3:],self.activation,recovery_open=True)
        def forged_by_byzantine(decision):
            return tuple(r.AuthorityVote(m,decision.digest()) for m in ('a1','a2'))
        self.assertTrue(r.authority_certificate(self.plan,self.primary,
            forged_by_byzantine(self.primary)+honest_primary,self.pw,valid_block=True))
        self.assertTrue(r.authority_certificate(self.plan,self.activation,
            forged_by_byzantine(self.activation)+honest_activation))

    def test_probe_recovers_without_any_primary_votes(self):
        result = r.probe(self.plan,set(),set(self.plan.reserve.members),
                         set(self.plan.authority.members),set())
        self.assertEqual(result['recovery_reserve_finality_probe'],1)
        self.assertEqual(result['recovery_unresolved_probe'],0)
        self.assertEqual(result['recovery_primary_finality_probe'],0)

    def test_probe_does_not_treat_timeout_as_authority(self):
        result = r.probe(self.plan,set(),set(self.plan.reserve.members),{'a1','a2'},set())
        self.assertEqual(result['recovery_reserve_activation_probe'],0)
        self.assertEqual(result['recovery_unresolved_probe'],1)

    def test_probe_exposes_normal_path_authority_bottleneck(self):
        result = r.probe(self.plan,set(self.plan.primary.members),
                         set(self.plan.reserve.members),{'a1','a2'},{'a3','a4'})
        self.assertEqual(result['recovery_primary_blocked_by_authority'],1)
        self.assertEqual(result['recovery_authority_intersection_exposed'],1)
        self.assertEqual(result['recovery_unresolved_probe'],1)


if __name__ == '__main__':
    unittest.main()
