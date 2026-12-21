from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


@dataclass
class SRSInput:
    is_correct: bool
    ease_factor: float = 2.5
    interval_days: float = 1.0
    repetitions: int = 0
    lapses: int = 0
    response_time_ms: int | None = None
    confidence: int | None = None  # 1 (guessed) .. 5 (effortless)


@dataclass
class SRSOutput:
    quality: int  # 0..5
    ease_factor: float
    interval_days: float
    repetitions: int
    lapses: int
    next_review_at: datetime
    mastery_delta: float


def derive_quality(
    is_correct: bool,
    response_time_ms: int | None = None,
    confidence: int | None = None,
) -> int:
    """Derive a 0..5 SM-2 quality score from correctness, latency, and learner confidence."""
    if not is_correct:
        if confidence is not None and confidence >= 4:
            # High confidence wrong answer -> strong misconception, schedule soon
            return 1
        return 2 if (response_time_ms and response_time_ms < 12000) else 1

    # Correct answer: start at 4
    q = 4
    if response_time_ms is not None:
        if response_time_ms <= 3500:
            q = 5
        elif response_time_ms >= 15000:
            q = 3

    if confidence is not None:
        if confidence <= 2:
            q = min(q, 3)
        elif confidence == 5 and (response_time_ms is None or response_time_ms <= 6000):
            q = 5
    return max(0, min(5, q))


def compute_next_review(inp: SRSInput, now: datetime | None = None) -> SRSOutput:
    """
    SM-2+ spaced repetition schedule incorporating correctness, response time,
    repeated mistakes (lapses), history, and optional confidence.
    """
    now = now or datetime.now(timezone.utc)
    quality = derive_quality(inp.is_correct, inp.response_time_ms, inp.confidence)

    ef = inp.ease_factor
    reps = inp.repetitions
    lapses = inp.lapses
    interval = inp.interval_days

    if quality < 3:
        # Incorrect: reset repetition streak, increment lapses, penalize ease factor
        reps = 0
        lapses += 1
        ef = max(1.3, ef - 0.20)
        # Repeated mistakes get a shorter re-learning interval (4 hours vs 12 hours)
        interval = 0.17 if lapses >= 2 else 0.5
        mastery_delta = -15.0 if lapses >= 2 else -10.0
    else:
        reps += 1
        # Standard SM-2 ease update with slight lapse damping
        ef = ef + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
        if lapses > 0:
            ef -= min(0.05 * lapses, 0.15)
        ef = max(1.3, min(2.8, ef))

        if reps == 1:
            interval = 1.0
        elif reps == 2:
            interval = 4.0 if quality == 3 else 6.0
        else:
            factor = ef * (0.85 if quality == 3 else 1.0)
            interval = round(interval * factor, 2)

        mastery_delta = 18.0 if quality == 5 else (12.0 if quality == 4 else 6.0)

    next_review_at = now + timedelta(days=interval)
    return SRSOutput(
        quality=quality,
        ease_factor=round(ef, 3),
        interval_days=round(interval, 2),
        repetitions=reps,
        lapses=lapses,
        next_review_at=next_review_at,
        mastery_delta=mastery_delta,
    )


def compute_mastery_level(score: float, attempts: int) -> str:
    """Completion alone never grants mastery; require both multiple attempts and high retention."""
    if attempts == 0:
        return "new"
    if score >= 85.0 and attempts >= 3:
        return "mastered"
    if score >= 60.0 and attempts >= 2:
        return "familiar"
    return "learning"
