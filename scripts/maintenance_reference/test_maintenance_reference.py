import unittest
from maintenance_reference import (AcceptanceReference, Observation, Rejected,
                                   Validator, participation_opportunity, transition_safe,
                                   TESTNET2_MIN_ACTIVE, transition_snapshots_safe)


class MaintenanceAcceptance(unittest.TestCase):
    def setUp(self):
        self.names = {f"v{i}" for i in range(18)}
        self.vals = {v: Validator(v, missed_before_report=4999, signed_before_report=100, penalties_already_applied=1) for v in self.names}
        self.obs = Observation(10001, dict.fromkeys(self.names, 750000), frozenset(self.names))
        self.ref = AcceptanceReference(self.vals, TESTNET2_MIN_ACTIVE, self.obs)

    def pause(self, name="v0"):
        self.ref.report(name, name, 0, 10002)

    def test_owner_and_generation(self):
        with self.assertRaises(Rejected):
            self.ref.report("v0", "v1", 0, 10002)
        with self.assertRaises(Rejected):
            self.ref.report("v0", "v0", 7, 10002)
        self.assertEqual(self.vals["v0"].phase, "active")

    def test_replay_and_stale_observation(self):
        with self.assertRaises(Rejected):
            self.ref.report("v0", "v0", 0, 10003)
        self.pause()
        with self.assertRaises(Rejected):
            self.pause()
        self.assertEqual(self.vals["v0"].generation, 1)

    def test_no_retroactive_protection(self):
        self.assertFalse(self.ref.downtime_assessment_protected("v0", 10002))
        self.pause()
        self.assertFalse(self.ref.downtime_assessment_protected("v0", 10002))
        self.assertTrue(self.ref.downtime_assessment_protected("v0", 10003))
        self.assertEqual(self.vals["v0"].penalties_already_applied, 1)

    def test_transition_guard_expires_without_removal_confirmation(self):
        self.pause()
        self.assertTrue(self.ref.downtime_assessment_protected("v0", 10004))
        self.assertFalse(self.ref.downtime_assessment_protected("v0", 10005))

    def test_serialized_quorum_reservations(self):
        for i in range(5):
            self.pause(f"v{i}")
        with self.assertRaises(Rejected):
            self.pause("v5")
        self.assertEqual(len(self.ref.pending), 5)
        self.assertEqual(self.vals["v5"].phase, "active")

    def test_stake_weighted_not_headcount(self):
        p = dict.fromkeys(self.names, 1)
        p["v0"] = 100
        obs = Observation(1, p, frozenset(p))
        self.assertFalse(transition_safe(obs, {"v0"}, TESTNET2_MIN_ACTIVE))

    def test_absent_request_does_not_double_subtract_signing_power(self):
        obs = Observation(1, self.obs.power, frozenset(self.names - {"v0", "v1", "v2", "v3", "v4"}))
        self.assertTrue(transition_safe(obs, {"v0"}, 4))
        self.assertFalse(transition_safe(obs, {"v5"}, TESTNET2_MIN_ACTIVE))

    def test_testnet2_floor_after_effective_removals(self):
        # An updated 13-validator set has its own voting-power denominator, but
        # the count floor independently blocks the next voluntary exit.
        remaining = self.names - {f"v{i}" for i in range(5)}
        obs = Observation(10005, {v: self.obs.power[v] for v in remaining}, frozenset(remaining))
        self.assertEqual(len(remaining), TESTNET2_MIN_ACTIVE)
        self.assertTrue(transition_safe(obs, set(), TESTNET2_MIN_ACTIVE))
        self.assertFalse(transition_safe(obs, {"v5"}, TESTNET2_MIN_ACTIVE))

    def test_snapshot_gate_accepts_safe_five_equal_power_exits(self):
        remove = {f"v{i}" for i in range(5)}
        projected = {v: p for v, p in self.obs.power.items() if v not in remove}
        self.assertTrue(transition_snapshots_safe(self.obs, [self.obs.power], projected, remove, TESTNET2_MIN_ACTIVE))

    def test_snapshot_gate_rejects_unobserved_replacement_credit(self):
        remove = {f"v{i}" for i in range(6)}
        projected = {v: p for v, p in self.obs.power.items() if v not in remove}
        projected["new"] = 750000
        self.assertFalse(transition_snapshots_safe(self.obs, [self.obs.power], projected, remove, TESTNET2_MIN_ACTIVE))

    def test_snapshot_gate_rejects_increased_unwitnessed_power(self):
        remove = {"v0"}
        scheduled = dict(self.obs.power)
        scheduled["v1"] = 100 * 750000
        projected = {v: p for v, p in scheduled.items() if v not in remove}
        self.assertTrue(transition_safe(self.obs, remove, TESTNET2_MIN_ACTIVE))
        self.assertFalse(transition_snapshots_safe(self.obs, [scheduled], projected, remove, TESTNET2_MIN_ACTIVE))

    def test_snapshot_gate_rechecks_post_transaction_projection(self):
        remove = {f"v{i}" for i in range(4)}
        projected = {v: p for v, p in self.obs.power.items() if v not in remove}
        self.assertTrue(transition_snapshots_safe(self.obs, [self.obs.power], projected, remove, TESTNET2_MIN_ACTIVE))
        # A later transaction or governance action concentrates enough projected
        # power in an entrant that the earlier request must not gain protection.
        projected["new"] = 100 * 750000
        self.assertFalse(transition_snapshots_safe(self.obs, [self.obs.power], projected, remove, TESTNET2_MIN_ACTIVE))

    def test_snapshot_gate_requires_scheduled_set_evidence(self):
        projected = {v: p for v, p in self.obs.power.items() if v != "v0"}
        with self.assertRaises(Rejected):
            transition_snapshots_safe(self.obs, [], projected, {"v0"}, TESTNET2_MIN_ACTIVE)


    def test_minimum_count_floor(self):
        self.assertFalse(transition_safe(self.obs, {"v0", "v1"}, 17))

    def test_no_resume_before_actual_exclusion(self):
        self.pause()
        with self.assertRaises(Rejected):
            self.ref.resume("v0", "v0", 1)
        with self.assertRaises(Rejected):
            self.ref.removal_observed("v0", 10004, self.names)
        self.ref.removal_observed("v0", 10004, self.names - {"v0"})
        self.assertEqual(self.vals["v0"].phase, "maintenance")
        self.assertFalse(self.ref.downtime_assessment_protected("v0", 10005))

    def test_recovery_preserves_prior_history(self):
        self.pause()
        self.ref.removal_observed("v0", 10004, self.names - {"v0"})
        self.ref.resume("v0", "v0", 1)
        self.ref.recovery_observed("v0", self.names, eligibility_confirmed=True)
        v = self.vals["v0"]
        self.assertEqual((v.phase, v.missed_before_report, v.signed_before_report, v.penalties_already_applied), ("active", 4999, 100, 1))
        self.assertFalse(self.ref.downtime_assessment_protected("v0", 10005))

    def test_capacity_standby_not_active(self):
        self.pause()
        self.ref.removal_observed("v0", 10004, self.names - {"v0"})
        self.ref.resume("v0", "v0", 1)
        self.ref.recovery_observed("v0", self.names - {"v0"}, eligibility_confirmed=True)
        self.assertEqual(self.vals["v0"].phase, "eligible_standby")

    def test_fault_overrides_report_and_resume(self):
        self.vals["v1"].jailed = True
        with self.assertRaises(Rejected):
            self.pause("v1")
        self.pause()
        self.vals["v0"].tombstoned = True
        self.assertFalse(self.ref.downtime_assessment_protected("v0", 10003))
        self.ref.removal_observed("v0", 10004, self.names - {"v0"})
        with self.assertRaises(Rejected):
            self.ref.resume("v0", "v0", 1)
        self.assertFalse(self.ref.double_sign_exempt("v0", 10005))

    def test_participation_independence(self):
        self.assertEqual(participation_opportunity(finalized_height=True, otherwise_eligible=True, signed=False, voluntary_absence=True), (1, 0))
        self.assertEqual(participation_opportunity(finalized_height=False, otherwise_eligible=True, signed=False, voluntary_absence=True), (0, 0))
        self.assertEqual(participation_opportunity(finalized_height=True, otherwise_eligible=False, signed=False, voluntary_absence=True), (0, 0))
        self.assertIsNone(participation_opportunity(finalized_height=True, otherwise_eligible=None, signed=False, voluntary_absence=True))
        self.assertEqual(participation_opportunity(finalized_height=True, otherwise_eligible=True, signed=True, voluntary_absence=False), (1, 1))


if __name__ == "__main__":
    unittest.main()
