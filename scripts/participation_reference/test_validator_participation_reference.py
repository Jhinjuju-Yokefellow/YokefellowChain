import unittest
from validator_participation_reference import Participation, DAY

class ParticipationTests(unittest.TestCase):
    def blocks(self, state, start, days, signed_daily=100, eligible_daily=100):
        # Synthetic consecutive finalized heights and deterministic UTC timestamps.
        if state.last_height is None:
            height = 1
        else:
            height = state.last_height + 1
        for d in range(start, start+days):
            for i in range(eligible_daily):
                state.observe(height, d*DAY+i*60, eligible=True,
                              signed=i<signed_daily, authenticated=True)
                height += 1
        return height

    def boundary(self, state, day):
        state.observe(state.last_height+1, day*DAY, eligible=False,
                      signed=False, authenticated=True)

    def breach(self):
        s=Participation("genesis")
        self.blocks(s, 0, 30, 94)
        self.boundary(s,30)
        self.assertEqual(s.phase,"notice_required")
        return s

    def notice(self,s):
        s.confirm_notice(generation="genesis",receipt_digest="a"*64,
                         confirmed_delivery=True,timestamp=s.last_time+1)

    def test_thresholds_and_partial_window(self):
        for rate,expected in [(99,"observing"),(98,"observing"),(97,"warning"),
                              (95,"warning"),(94,"notice_required")]:
            with self.subTest(rate=rate):
                s=Participation("genesis");self.blocks(s,0,29,rate)
                self.assertEqual(s.phase,"observing")
                self.blocks(s,29,1,rate);self.boundary(s,30)
                self.assertEqual(s.phase,expected)

    def test_missing_evidence_blocks_recovery(self):
        s=Participation("genesis")
        s.observe(1,0,eligible=True,signed=False,authenticated=True)
        with self.assertRaises(ValueError):
            s.observe(3,DAY,eligible=True,signed=False,authenticated=True)
        self.assertFalse(s.recovery_review_required())
        self.assertEqual(s.phase,"evidence_blocked")

    def test_multiple_blocks_same_utc_second_and_height_replay(self):
        s=Participation("genesis")
        s.observe(1,0,eligible=True,signed=True,authenticated=True)
        s.observe(2,0,eligible=True,signed=False,authenticated=True)
        self.assertEqual(s.counts[0],(1,2))
        with self.assertRaises(ValueError):s.observe(2,0,eligible=True,signed=True,authenticated=True)
        self.assertFalse(s.recovery_review_required())

    def test_rank_exclusion_and_stall_do_not_invent_misses(self):
        s=Participation("genesis")
        s.observe(1,0,eligible=True,signed=True,authenticated=True)
        s.observe(2,29*DAY,eligible=False,signed=False,authenticated=True)
        self.boundary(s,30)
        self.assertEqual(s.period,(0,30*DAY,1,1))
        self.assertFalse(s.recovery_review_required())

    def test_notice_must_be_verified_and_generation_bound(self):
        s=self.breach()
        for generation,verified in [("old",True),("genesis",False)]:
            with self.assertRaises(ValueError):
                s.confirm_notice(generation=generation,receipt_digest="a"*64,
                                 confirmed_delivery=verified,timestamp=s.last_time+1)
        self.notice(s)
        with self.assertRaises(ValueError):self.notice(s)

    def test_failed_fresh_cure(self):
        s=self.breach();self.notice(s)
        self.blocks(s,31,6,98);self.boundary(s,37)
        self.assertEqual(s.phase,"cure")
        self.boundary(s,38)
        self.assertTrue(s.recovery_review_required())

    def test_success_resets_then_distinct_breach(self):
        s=self.breach();self.notice(s)
        self.blocks(s,31,6,99);self.boundary(s,37);self.boundary(s,38)
        self.assertEqual(s.phase,"observing")
        self.assertFalse(s.recovery_review_required())
        # First day after cure is already observed at its boundary;
        # add an eligible vote sequence starting one second after it.
        h=s.last_height+1
        for i in range(100):
            s.observe(h+i,38*DAY+1+i*60,eligible=True,signed=i<94,authenticated=True)
        self.blocks(s,39,29,94);self.assertFalse(s.recovery_review_required())
        self.boundary(s,68);self.assertTrue(s.recovery_review_required())

    def test_no_cure_votes_no_recovery(self):
        s=self.breach();self.notice(s);self.boundary(s,38)
        self.assertEqual(s.phase,"insufficient_cure_evidence")
        self.assertFalse(s.recovery_review_required())

    def test_bounded_history(self):
        s=Participation("generation-1")
        self.blocks(s,0,85,100,100)
        self.assertLessEqual(len(s.counts),31)

if __name__=="__main__":unittest.main()
