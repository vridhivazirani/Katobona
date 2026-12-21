from collections import defaultdict
from datetime import datetime, timedelta, timezone
import math
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.curriculum import GrammarPoint, Kanji, Vocabulary
from app.models.practice import Exercise, ExerciseAttempt
from app.models.progress import (
    ReviewSchedule,
    StudyPlan,
    StudySession,
    UserGrammarMastery,
    UserKanjiMastery,
    UserLessonProgress,
    UserVocabularyMastery,
)
from app.models.textbook import Lesson


def compute_learning_streak(db: Session, user_id: uuid.UUID) -> int:
    """Compute consecutive active study days ending today or yesterday based on real DB activity."""
    session_dates = db.scalars(
        select(StudySession.started_at).where(StudySession.user_id == user_id)
    ).all()
    attempt_dates = db.scalars(
        select(ExerciseAttempt.created_at).where(ExerciseAttempt.user_id == user_id)
    ).all()

    active_days = {dt.astimezone(timezone.utc).date() for dt in (*session_dates, *attempt_dates) if dt}
    if not active_days:
        return 0

    today = datetime.now(timezone.utc).date()
    cursor = today if today in active_days else (today - timedelta(days=1))
    if cursor not in active_days:
        return 0

    streak = 0
    while cursor in active_days:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


def build_analytics_summary(db: Session, user_id: uuid.UUID) -> dict:
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = today_start - timedelta(days=6)

    # Study sessions
    sessions = db.scalars(
        select(StudySession).where(StudySession.user_id == user_id).order_by(StudySession.started_at.desc())
    ).all()
    total_study_seconds = sum(s.duration_seconds for s in sessions)
    today_study_seconds = sum(s.duration_seconds for s in sessions if s.started_at >= today_start)
    week_study_seconds = sum(s.duration_seconds for s in sessions if s.started_at >= week_start)

    # Daily breakdown for last 7 days
    daily_minutes_map: dict[str, int] = {}
    for i in range(6, -1, -1):
        day = (today_start - timedelta(days=i)).date().isoformat()
        daily_minutes_map[day] = 0
    for s in sessions:
        d = s.started_at.astimezone(timezone.utc).date().isoformat()
        if d in daily_minutes_map:
            daily_minutes_map[d] += max(1, math.ceil(s.duration_seconds / 60)) if s.duration_seconds > 0 else 0

    # Lesson progress
    cg_lessons = db.scalars(
        select(Lesson).where(Lesson.track == "conversation_grammar").order_by(Lesson.order_index)
    ).all()
    progress_rows = {
        p.lesson_id: p
        for p in db.scalars(select(UserLessonProgress).where(UserLessonProgress.user_id == user_id)).all()
    }
    lesson_breakdown = []
    completed_lessons = 0
    for lesson in cg_lessons:
        prog = progress_rows.get(lesson.id)
        comp = prog.completion_percent if prog else 0.0
        mast = prog.mastery_score if prog else 0.0
        if comp >= 100.0:
            completed_lessons += 1
        lesson_breakdown.append({
            "lesson_id": str(lesson.id),
            "lesson_number": lesson.lesson_number,
            "title_en": lesson.title_en,
            "verification_status": lesson.verification_status,
            "completion_percent": round(comp, 1),
            "mastery_score": round(mast, 1),
            "status": prog.status if prog else "not_started",
        })

    # Vocabulary mastery
    vocab_masteries = db.scalars(
        select(UserVocabularyMastery).where(UserVocabularyMastery.user_id == user_id)
    ).all()
    vocab_learned = sum(1 for v in vocab_masteries if v.mastery_level in ("familiar", "mastered"))
    vocab_attempts = sum(v.attempts for v in vocab_masteries)
    vocab_correct = sum(v.correct_count for v in vocab_masteries)
    vocab_recall_rate = round((vocab_correct / vocab_attempts) * 100, 1) if vocab_attempts else None

    # Grammar mastery
    grammar_masteries = db.scalars(
        select(UserGrammarMastery).where(UserGrammarMastery.user_id == user_id)
    ).all()
    grammar_studied = len(grammar_masteries)
    grammar_attempts = sum(g.attempts for g in grammar_masteries)
    grammar_correct = sum(g.correct_count for g in grammar_masteries)
    grammar_accuracy = round((grammar_correct / grammar_attempts) * 100, 1) if grammar_attempts else None

    # Kanji mastery
    kanji_masteries = db.scalars(
        select(UserKanjiMastery).where(UserKanjiMastery.user_id == user_id)
    ).all()
    kanji_learned = sum(1 for k in kanji_masteries if k.recognition_mastery >= 60.0)
    rec_att = sum(k.recognition_attempts for k in kanji_masteries)
    rec_cor = sum(k.recognition_correct for k in kanji_masteries)
    wri_att = sum(k.writing_attempts for k in kanji_masteries)
    wri_cor = sum(k.writing_correct for k in kanji_masteries)
    kanji_recognition_rate = round((rec_cor / rec_att) * 100, 1) if rec_att else None
    kanji_writing_rate = round((wri_cor / wri_att) * 100, 1) if wri_att else None

    # Exercise attempts by category & concept for weak topics
    attempts = db.execute(
        select(ExerciseAttempt, Exercise.exercise_category)
        .join(Exercise, Exercise.id == ExerciseAttempt.exercise_id)
        .where(ExerciseAttempt.user_id == user_id)
    ).all()

    cat_stats: dict[str, list[bool]] = defaultdict(list)
    concept_stats: dict[str, list[bool]] = defaultdict(list)
    for att, cat in attempts:
        cat_stats[cat].append(att.is_correct)
        if att.concept_tag:
            concept_stats[att.concept_tag].append(att.is_correct)

    def pct(flags: list[bool]) -> float | None:
        return round((sum(1 for f in flags if f) / len(flags)) * 100, 1) if flags else None

    reading_perf = pct(cat_stats["reading"])
    listening_perf = pct(cat_stats["listening"])
    speaking_sessions = sum(1 for s in sessions if s.activity_type == "speaking")

    # Weak topics derived strictly from actual performance
    weak_topics = []
    for concept, flags in concept_stats.items():
        acc = (sum(1 for f in flags if f) / len(flags)) * 100
        if acc < 75.0:
            weak_topics.append({
                "topic": concept,
                "accuracy_percent": round(acc, 1),
                "attempts": len(flags),
                "source": "exercise_attempts",
            })

    # Also include difficult vocabulary / low grammar mastery
    difficult_vocab_count = sum(1 for v in vocab_masteries if v.is_difficult or v.incorrect_streak >= 2)
    if difficult_vocab_count > 0:
        weak_topics.append({
            "topic": f"Difficult Vocabulary ({difficult_vocab_count} words)",
            "accuracy_percent": vocab_recall_rate or 0.0,
            "attempts": vocab_attempts,
            "source": "vocabulary_mastery",
        })
    weak_topics.sort(key=lambda w: w["accuracy_percent"])

    # Revision stats
    reviews = db.scalars(select(ReviewSchedule).where(ReviewSchedule.user_id == user_id)).all()
    due_today = sum(1 for r in reviews if r.next_review_at <= now)
    overdue = sum(1 for r in reviews if r.next_review_at < today_start)
    weekly_reviewed = sum(1 for r in reviews if r.last_reviewed_at and r.last_reviewed_at >= week_start)

    # Actionable recommendations based strictly on recorded performance
    recommendations: list[str] = []
    if vocab_recall_rate is not None and grammar_accuracy is not None:
        if vocab_recall_rate >= 80 and grammar_accuracy < 75:
            recommendations.append(
                f"You are performing well in vocabulary ({vocab_recall_rate}%), but grammar accuracy ({grammar_accuracy}%) needs more revision."
            )
        elif grammar_accuracy >= 80 and vocab_recall_rate < 75:
            recommendations.append(
                f"Your grammar accuracy ({grammar_accuracy}%) is strong, while vocabulary recall ({vocab_recall_rate}%) would benefit from daily flashcard drills."
            )
    if weak_topics:
        top_weak = weak_topics[0]
        recommendations.append(
            f"Focus next on '{top_weak['topic']}' ({top_weak['accuracy_percent']}% accuracy across {top_weak['attempts']} attempts)."
        )
    if due_today > 0:
        recommendations.append(
            f"You have {due_today} spaced-repetition items due for review today."
        )
    if kanji_recognition_rate is not None and (kanji_writing_rate is None or kanji_writing_rate < kanji_recognition_rate - 15):
        recommendations.append(
            "Your character recognition is ahead of writing practice—try a short Kanji & Kana writing drill."
        )
    if not recommendations:
        recommendations.append(
            "Begin with GENKI I Lesson 1 (New Friends) vocabulary and grammar to start building personalized performance analytics."
        )

    total_cg = max(len(cg_lessons), 1)
    overall_curriculum_progress = round(
        sum(l["completion_percent"] for l in lesson_breakdown) / total_cg, 1
    )

    return {
        "overall_curriculum_progress": overall_curriculum_progress,
        "completed_lessons": completed_lessons,
        "total_lessons": len(cg_lessons),
        "learning_streak_days": compute_learning_streak(db, user_id),
        "total_study_minutes": math.ceil(total_study_seconds / 60) if total_study_seconds > 0 else 0,
        "today_study_minutes": math.ceil(today_study_seconds / 60) if today_study_seconds > 0 else 0,
        "week_study_minutes": math.ceil(week_study_seconds / 60) if week_study_seconds > 0 else 0,
        "daily_study_chart": [{"date": k, "minutes": v} for k, v in daily_minutes_map.items()],
        "vocabulary_learned": vocab_learned,
        "vocabulary_recall_rate": vocab_recall_rate,
        "grammar_studied": grammar_studied,
        "grammar_accuracy": grammar_accuracy,
        "kanji_learned": kanji_learned,
        "kanji_recognition_rate": kanji_recognition_rate,
        "kanji_writing_rate": kanji_writing_rate,
        "reading_performance": reading_perf,
        "listening_performance": listening_perf,
        "speaking_sessions_count": speaking_sessions,
        "due_revisions_count": due_today,
        "overdue_revisions_count": overdue,
        "weekly_revisions_completed": weekly_reviewed,
        "weak_topics": weak_topics[:6],
        "lesson_breakdown": lesson_breakdown,
        "recommendations": recommendations,
        "recent_sessions": [
            {
                "id": str(s.id),
                "activity_type": s.activity_type,
                "duration_minutes": max(1, round(s.duration_seconds / 60)),
                "items_reviewed": s.items_reviewed,
                "accuracy_percent": s.accuracy_percent,
                "summary": s.summary,
                "started_at": s.started_at.isoformat(),
            }
            for s in sessions[:8]
        ],
    }
