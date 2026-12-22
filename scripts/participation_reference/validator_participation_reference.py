"""Non-consensus reference evaluator for R4 Schedule C acceptance fixtures.

Inputs are *already authenticated* finalized commit observations. This model neither
authenticates consensus nor accesses wallets, programs, or staking. A separate
native integration must provide complete evidence and independently establish
whether a jailed validator would otherwise have been eligible.
"""
from dataclasses import dataclass, field

DAY = 86400
WINDOW = 30
CURE = 7 * DAY


@dataclass
class Participation:
    generation: str
    # Start after first authenticated observation, at first full UTC day.
    # Once a cure succeeds, previous observations cannot be reused.
    phase: str = "observing"
    last_height: int | None = None
    last_time: int | None = None
    first_day: int | None = None
    counts: dict[int, tuple[int, int]] = field(default_factory=dict)
    period: tuple[int, int, int, int] | None = None
    reviewed_notice: str | None = None
    cure_start: int | None = None
    cure_signed: int = 0
    cure_eligible: int = 0
    after_cure: bool = False

    def observe(self, height: int, timestamp: int, *, eligible: bool,
                signed: bool, authenticated: bool) -> None:
        if self.phase == "evidence_blocked":
            raise ValueError("Evidence gap: independent reconciliation required")
        if (not authenticated or height <= 0 or timestamp < 0 or
            (signed and not eligible) or
            (self.last_height is not None and height != self.last_height + 1) or
            (self.last_time is not None and timestamp < self.last_time)):
            self.phase = "evidence_blocked"
            raise ValueError("Unauthenticated, inconsistent, missing or replayed evidence")
        day = timestamp // DAY
        if self.first_day is None:
            self.first_day = day + (timestamp % DAY != 0)
        # Evaluate completed UTC days only. Empty days from a chain stall
        # contribute no invented votes; height continuity remains mandatory.
        if self.last_time is not None and day > self.last_time // DAY:
            if self.phase in ("observing", "warning"):
                self._evaluate(day)
        if self.phase == "cure" and self.cure_start is not None:
            if timestamp >= self.cure_start + CURE:
                if self.cure_eligible == 0:
                    self.phase = "insufficient_cure_evidence"
                elif 100 * self.cure_signed >= 99 * self.cure_eligible:
                    self.phase = "observing"
                    self.after_cure = True
                    self.first_day = day + (timestamp % DAY != 0)
                    self.counts.clear()
                    self.period = None
                else:
                    self.phase = "recovery_eligible"
            elif timestamp >= self.cure_start and eligible:
                self.cure_eligible += 1
                self.cure_signed += int(signed)
        if eligible and self.phase in ("observing", "warning"):
            old_signed, old_eligible = self.counts.get(day, (0, 0))
            self.counts[day] = (old_signed + int(signed), old_eligible + 1)
        # Keep only the most recent 30 full days plus current day.
        self.counts = {k: v for k, v in self.counts.items() if k >= day - WINDOW}
        self.last_height, self.last_time = height, timestamp

    def _evaluate(self, day: int) -> None:
        assert self.first_day is not None
        start = day - WINDOW
        if start < self.first_day:
            return
        signed = sum(self.counts.get(k, (0, 0))[0] for k in range(start, day))
        eligible = sum(self.counts.get(k, (0, 0))[1] for k in range(start, day))
        self.period = (start * DAY, day * DAY, signed, eligible)
        if eligible == 0:
            self.phase = "observing"
        elif 100 * signed < 95 * eligible:
            self.phase = "recovery_eligible" if self.after_cure else "notice_required"
        elif 100 * signed < 98 * eligible:
            self.phase = "warning"
        else:
            self.phase = "observing"

    def confirm_notice(self, *, generation: str, receipt_digest: str,
                       confirmed_delivery: bool, timestamp: int) -> None:
        # A digest by itself is not proof. In consensus integration,
        # independently verified delivery authorization is mandatory.
        if (self.phase != "notice_required" or generation != self.generation or
            not confirmed_delivery or len(receipt_digest) != 64 or
            any(c not in "0123456789abcdef" for c in receipt_digest) or
            self.last_time is None or timestamp < self.last_time or self.reviewed_notice):
            raise ValueError("Notice not eligible, stale, or receipt unverified")
        self.reviewed_notice = receipt_digest
        self.cure_start = timestamp
        self.cure_signed = self.cure_eligible = 0
        self.phase = "cure"

    def recovery_review_required(self) -> bool:
        """Candidate only: no native action, transfer, slash, or loss here."""
        return self.phase == "recovery_eligible"
