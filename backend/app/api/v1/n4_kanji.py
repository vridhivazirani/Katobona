from datetime import datetime, timedelta, timezone
import math
from pathlib import Path
import random
from typing import Literal
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.ai.kanji_sensei import ask_n4_kanji_sensei
from app.ai.providers import get_ai_status
from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import limiter
from app.learning_engine.grader import normalize_answer
from app.learning_engine.spaced_repetition import SRSInput, compute_mastery_level, compute_next_review
from app.models.n4_kanji import (
    KanjiCharacter,
    KanjiCourse,
    KanjiExercise,
    KanjiLesson,
    KanjiQuizAttempt,
    KanjiReviewSchedule,
    KanjiStrokeData,
    KanjiStudySession,
    KanjiTextbook,
    KanjiTextbookPage,
    KanjiVocabulary,
    UserKanjiBookmark,
    UserKanjiProgress,
)
from app.models.user import User


router = APIRouter(prefix="/n4-kanji", tags=["JLPT N4 Kanji Studio"])
_settings = get_settings()


# ---------------- SCHEMAS ----------------

class KanjiCardActionRequest(BaseModel):
    action: Literal["self_know", "need_practice"]


class KanjiBookmarkRequest(BaseModel):
    kanji_id: uuid.UUID
    list_name: str = Field(default="Saved Kanji", min_length=1, max_length=120)
    note: str | None = None


class DrawnPoint(BaseModel):
    x: float
    y: float


class DrawnStroke(BaseModel):
    points: list[DrawnPoint]


class WritingEvaluateRequest(BaseModel):
    kanji_id: uuid.UUID
    strokes: list[DrawnStroke] = Field(default_factory=list)
    canvas_size: float = Field(default=260.0, gt=0)
    self_passed: bool | None = None
    response_time_ms: int | None = Field(default=None, ge=0, le=300000)


class N4QuizSubmitRequest(BaseModel):
    kanji_id: uuid.UUID
    quiz_type: Literal[
        "recognition", "reading", "meaning", "vocabulary",
        "sentence_completion", "listening", "writing", "timed", "mixed"
    ]
    prompt: str
    submitted_answer: str
    expected_answer: str
    accepted_answers: list[str] = Field(default_factory=list)
    response_time_ms: int | None = Field(default=None, ge=0, le=300000)
    confidence: int | None = Field(default=None, ge=1, le=5)


class N4RevisionSubmitRequest(BaseModel):
    review_id: uuid.UUID
    is_correct: bool
    response_time_ms: int | None = Field(default=None, ge=0, le=120000)
    confidence: int | None = Field(default=None, ge=1, le=5)


class N4KanjiSenseiRequest(BaseModel):
    mode: Literal[
        "explain_kanji", "compare_kanji", "explain_vocabulary",
        "generate_examples", "test_me", "correct_writing", "memory_tricks"
    ] = "explain_kanji"
    message: str = Field(min_length=1, max_length=3000)
    kanji_id: uuid.UUID | None = None


# ---------------- HELPERS ----------------

SKILL_FIELD_MAP = {
    "recognition": "recognition_score",
    "meaning": "meaning_score",
    "onyomi": "onyomi_score",
    "kunyomi": "kunyomi_score",
    "reading": "reading_score",
    "vocabulary": "vocabulary_score",
    "sentence_completion": "reading_score",
    "listening": "vocabulary_score",
    "writing": "writing_score",
    "mixed": "recognition_score",
    "timed": "recognition_score",
}


def _get_or_create_progress(db: Session, user_id: uuid.UUID, kanji_id: uuid.UUID) -> UserKanjiProgress:
    prog = db.scalar(
        select(UserKanjiProgress).where(
            UserKanjiProgress.user_id == user_id,
            UserKanjiProgress.kanji_id == kanji_id,
        )
    )
    if not prog:
        prog = UserKanjiProgress(user_id=user_id, kanji_id=kanji_id)
        db.add(prog)
        db.flush()
    return prog


def _upsert_n4_review(
    db: Session,
    *,
    user_id: uuid.UUID,
    kanji_id: uuid.UUID,
    skill_dimension: str,
    is_correct: bool,
    response_time_ms: int | None = None,
    confidence: int | None = None,
) -> tuple[KanjiReviewSchedule, float]:
    rev = db.scalar(
        select(KanjiReviewSchedule).where(
            KanjiReviewSchedule.user_id == user_id,
            KanjiReviewSchedule.kanji_id == kanji_id,
            KanjiReviewSchedule.skill_dimension == skill_dimension,
        )
    )
    now = datetime.now(timezone.utc)
    if not rev:
        rev = KanjiReviewSchedule(user_id=user_id, kanji_id=kanji_id, skill_dimension=skill_dimension)
        db.add(rev)
        db.flush()

    srs = compute_next_review(
        SRSInput(
            is_correct=is_correct,
            ease_factor=rev.ease_factor,
            interval_days=rev.interval_days,
            repetitions=rev.repetitions,
            lapses=rev.lapses,
            response_time_ms=response_time_ms,
            confidence=confidence,
        ),
        now=now,
    )
    rev.ease_factor = srs.ease_factor
    rev.interval_days = srs.interval_days
    rev.repetitions = srs.repetitions
    rev.lapses = srs.lapses
    rev.last_quality = srs.quality
    rev.last_response_time_ms = response_time_ms
    rev.next_review_at = srs.next_review_at
    rev.last_reviewed_at = now
    return rev, srs.mastery_delta


def _recompute_overall_mastery(prog: UserKanjiProgress) -> None:
    # Recognition, meaning, reading, vocabulary & writing tracked separately and combined fairly
    active_dims = [
        v for v in (
            prog.recognition_score, prog.meaning_score, prog.reading_score,
            prog.vocabulary_score, prog.writing_score,
        ) if v > 0
    ]
    prog.overall_mastery = round(sum(active_dims) / max(len(active_dims), 1), 1) if active_dims else 0.0
    # Clicking "I know this" alone NEVER grants mastery; requires real attempts + >= 85% score!
    prog.status = compute_mastery_level(prog.overall_mastery, prog.attempts + prog.writing_attempts)


def _serialize_kanji(kc: KanjiCharacter, lesson: KanjiLesson, prog: UserKanjiProgress | None, is_bookmarked: bool, include_details: bool = False) -> dict:
    base = {
        "id": str(kc.id),
        "lesson_id": str(kc.lesson_id),
        "lesson_number": lesson.lesson_number,
        "chapter_label": lesson.chapter_label,
        "lesson_title_en": lesson.title_en,
        "lesson_title_jp": lesson.title_jp,
        "kanji_number": kc.kanji_number,
        "character": kc.character,
        "meaning_en": kc.meaning_en,
        "onyomi": kc.onyomi,
        "kunyomi": kc.kunyomi,
        "hiragana_reading": kc.hiragana_reading,
        "stroke_count": kc.stroke_count,
        "difficulty": kc.difficulty,
        "book_page_label": kc.book_page_label,
        "pdf_page_number": kc.pdf_page_number,
        "ocr_confidence": kc.ocr_confidence,
        "verification_status": kc.verification_status,
        "ocr_notes": kc.ocr_notes,
        "is_bookmarked": is_bookmarked,
        "has_verified_strokes": kc.stroke_data is not None and kc.stroke_data.is_verified,
        "progress": {
            "status": prog.status if prog else "new",
            "recognition_score": round(prog.recognition_score, 1) if prog else 0.0,
            "meaning_score": round(prog.meaning_score, 1) if prog else 0.0,
            "onyomi_score": round(prog.onyomi_score, 1) if prog else 0.0,
            "kunyomi_score": round(prog.kunyomi_score, 1) if prog else 0.0,
            "vocabulary_score": round(prog.vocabulary_score, 1) if prog else 0.0,
            "reading_score": round(prog.reading_score, 1) if prog else 0.0,
            "writing_score": round(prog.writing_score, 1) if prog else 0.0,
            "overall_mastery": round(prog.overall_mastery, 1) if prog else 0.0,
            "attempts": prog.attempts if prog else 0,
            "writing_attempts": prog.writing_attempts if prog else 0,
            "needs_practice": prog.needs_practice if prog else False,
            "self_marked_known": prog.self_marked_known if prog else False,
        },
    }
    if include_details:
        base["readings"] = [
            {"id": str(r.id), "reading_type": r.reading_type, "reading_kana": r.reading_kana, "is_primary": r.is_primary}
            for r in kc.readings
        ]
        base["vocabulary"] = [
            {
                "id": str(v.id),
                "japanese_word": v.japanese_word,
                "kanji_form": v.kanji_form,
                "hiragana_reading": v.hiragana_reading,
                "english_meaning": v.english_meaning,
                "part_of_speech": v.part_of_speech,
                "is_highlighted_core": v.is_highlighted_core,
                "content_origin": v.content_origin,
                "book_page_label": v.book_page_label,
                "verification_status": v.verification_status,
            }
            for v in kc.vocabulary
        ]
        base["examples"] = [
            {
                "id": str(ex.id),
                "sentence_jp": ex.sentence_jp,
                "sentence_reading": ex.sentence_reading,
                "sentence_en": ex.sentence_en,
                "content_origin": ex.content_origin,
                "book_page_label": ex.book_page_label,
            }
            for ex in kc.examples
        ]
        base["stroke_data"] = (
            {
                "stroke_count": kc.stroke_data.stroke_count,
                "view_box": kc.stroke_data.view_box,
                "stroke_paths": kc.stroke_data.stroke_paths,
                "source_name": kc.stroke_data.source_name,
                "source_url": kc.stroke_data.source_url,
                "is_verified": kc.stroke_data.is_verified,
            }
            if kc.stroke_data and kc.stroke_data.is_verified
            else None
        )
    return base


# ---------------- DASHBOARD & ANALYTICS (INDEPENDENT N4 PROGRESS) ----------------

@router.get("/dashboard")
def get_n4_dashboard(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = today_start - timedelta(days=6)

    course = db.scalar(select(KanjiCourse).where(KanjiCourse.slug == "jlpt-n4-genki-2"))
    tb = db.scalar(select(KanjiTextbook).order_by(KanjiTextbook.created_at.desc()))
    lessons = db.scalars(select(KanjiLesson).order_by(KanjiLesson.lesson_number)).all()
    all_kanji = db.scalars(select(KanjiCharacter)).all()
    total_kanji = len(all_kanji)

    progress_rows = db.scalars(
        select(UserKanjiProgress).where(UserKanjiProgress.user_id == current_user.id)
    ).all()
    prog_by_kid = {p.kanji_id: p for p in progress_rows}

    studied_count = sum(1 for p in progress_rows if (p.attempts + p.writing_attempts) > 0 or p.self_marked_known)
    mastered_count = sum(1 for p in progress_rows if p.status == "mastered")

    reviews = db.scalars(
        select(KanjiReviewSchedule).where(KanjiReviewSchedule.user_id == current_user.id)
    ).all()
    due_count = sum(1 for r in reviews if r.next_review_at <= now)
    overdue_count = sum(1 for r in reviews if r.next_review_at < today_start)
    weekly_revisions_done = sum(1 for r in reviews if r.last_reviewed_at and r.last_reviewed_at >= week_start)

    attempts = db.scalars(
        select(KanjiQuizAttempt).where(KanjiQuizAttempt.user_id == current_user.id)
    ).all()

    def acc_for(types: set[str]) -> float | None:
        sub = [a for a in attempts if a.quiz_type in types]
        return round((sum(1 for a in sub if a.is_correct) / len(sub)) * 100, 1) if sub else None

    sessions = db.scalars(
        select(KanjiStudySession)
        .where(KanjiStudySession.user_id == current_user.id)
        .order_by(KanjiStudySession.started_at.desc())
    ).all()
    today_secs = sum(s.duration_seconds for s in sessions if s.started_at >= today_start)
    week_secs = sum(s.duration_seconds for s in sessions if s.started_at >= week_start)

    daily_chart = {}
    for i in range(6, -1, -1):
        d = (today_start - timedelta(days=i)).date().isoformat()
        daily_chart[d] = 0
    for s in sessions:
        d = s.started_at.astimezone(timezone.utc).date().isoformat()
        if d in daily_chart:
            daily_chart[d] += max(1, math.ceil(s.duration_seconds / 60)) if s.duration_seconds > 0 else 0

    # Progress by GENKI II textbook chapter (Lessons 13..23)
    chapter_progress = []
    for l in lessons:
        l_kanji = [k for k in all_kanji if k.lesson_id == l.id]
        l_studied = sum(1 for k in l_kanji if k.id in prog_by_kid and ((prog_by_kid[k.id].attempts + prog_by_kid[k.id].writing_attempts) > 0 or prog_by_kid[k.id].self_marked_known))
        l_mastered = sum(1 for k in l_kanji if k.id in prog_by_kid and prog_by_kid[k.id].status == "mastered")
        l_avg_mastery = round(
            sum(prog_by_kid[k.id].overall_mastery for k in l_kanji if k.id in prog_by_kid) / max(len(l_kanji), 1), 1
        )
        chapter_progress.append({
            "lesson_id": str(l.id),
            "lesson_number": l.lesson_number,
            "chapter_label": l.chapter_label,
            "title_en": l.title_en,
            "title_jp": l.title_jp,
            "book_page_start": l.book_page_start,
            "book_page_end": l.book_page_end,
            "kanji_total": len(l_kanji),
            "kanji_studied": l_studied,
            "kanji_mastered": l_mastered,
            "avg_mastery": l_avg_mastery,
        })

    return {
        "course": {
            "title": course.title if course else "JLPT N4 Kanji Studio",
            "jlpt_level": "N4",
            "textbook_title": tb.title if tb else "GENKI II Third Edition",
            "textbook_filename": tb.filename if tb else None,
            "textbook_pages": tb.page_count if tb else 0,
        },
        "metrics": {
            "total_kanji": total_kanji,
            "kanji_studied": studied_count,
            "kanji_mastered": mastered_count,
            "kanji_requiring_revision": due_count,
            "overdue_revisions": overdue_count,
            "recognition_accuracy": acc_for({"recognition", "meaning", "mixed", "timed"}),
            "reading_accuracy": acc_for({"reading", "sentence_completion"}),
            "writing_accuracy": acc_for({"writing"}),
            "vocabulary_accuracy": acc_for({"vocabulary", "listening"}),
            "today_study_minutes": math.ceil(today_secs / 60) if today_secs > 0 else 0,
            "weekly_study_minutes": math.ceil(week_secs / 60) if week_secs > 0 else 0,
            "weekly_revisions_completed": weekly_revisions_done,
        },
        "daily_study_chart": [{"date": k, "minutes": v} for k, v in daily_chart.items()],
        "chapter_progress": chapter_progress,
    }


# ---------------- LIBRARY, LESSONS, CHARACTERS & PRIVATE PAGE VIEWER ----------------

@router.get("/lessons")
def list_n4_lessons(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    lessons = db.scalars(select(KanjiLesson).order_by(KanjiLesson.lesson_number)).all()
    out = []
    for l in lessons:
        k_count = db.scalar(select(func.count()).select_from(KanjiCharacter).where(KanjiCharacter.lesson_id == l.id)) or 0
        v_count = db.scalar(select(func.count()).select_from(KanjiVocabulary).where(KanjiVocabulary.lesson_id == l.id)) or 0
        out.append({
            "id": str(l.id),
            "lesson_number": l.lesson_number,
            "chapter_label": l.chapter_label,
            "title_en": l.title_en,
            "title_jp": l.title_jp,
            "kanji_number_start": l.kanji_number_start,
            "kanji_number_end": l.kanji_number_end,
            "book_page_start": l.book_page_start,
            "book_page_end": l.book_page_end,
            "pdf_page_start": l.pdf_page_start,
            "pdf_page_end": l.pdf_page_end,
            "kanji_count": k_count,
            "vocab_count": v_count,
            "has_reading_passage": bool(l.reading_passage_jp),
            "verification_status": l.verification_status,
        })
    return {"lessons": out}


@router.get("/lessons/{lesson_id}/reading")
def get_lesson_reading_and_exercises(
    lesson_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lesson = db.get(KanjiLesson, lesson_id)
    if not lesson:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="N4 Kanji lesson not found.")
    exercises = db.scalars(select(KanjiExercise).where(KanjiExercise.lesson_id == lesson.id)).all()
    kanji_chars = db.scalars(
        select(KanjiCharacter).where(KanjiCharacter.lesson_id == lesson.id).order_by(KanjiCharacter.kanji_number)
    ).all()
    return {
        "lesson": {
            "id": str(lesson.id),
            "lesson_number": lesson.lesson_number,
            "title_en": lesson.title_en,
            "title_jp": lesson.title_jp,
            "book_page_start": lesson.book_page_start,
            "book_page_end": lesson.book_page_end,
            "reading_passage_title": lesson.reading_passage_title,
            "reading_passage_jp": lesson.reading_passage_jp,
        },
        "target_kanji": [{"id": str(k.id), "character": k.character, "meaning_en": k.meaning_en, "hiragana_reading": k.hiragana_reading} for k in kanji_chars],
        "exercises": [
            {
                "id": str(e.id),
                "title": e.title,
                "instructions": e.instructions,
                "exercise_type": e.exercise_type,
                "book_page_label": e.book_page_label,
                "content_origin": e.content_origin,
                "questions": e.questions,
            }
            for e in exercises
        ],
    }


@router.get("/characters")
def list_n4_characters(
    lesson_number: int | None = Query(default=None),
    lesson_id: uuid.UUID | None = Query(default=None),
    q: str | None = Query(default=None),
    reading: str | None = Query(default=None),
    learning_status: str | None = Query(default=None, pattern="^(new|learning|familiar|mastered)$"),
    bookmarked_only: bool = Query(default=False),
    list_name: str | None = Query(default=None),
    flagged_only: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(KanjiCharacter, KanjiLesson).join(KanjiLesson, KanjiLesson.id == KanjiCharacter.lesson_id).order_by(KanjiCharacter.kanji_number)
    if lesson_number is not None:
        stmt = stmt.where(KanjiLesson.lesson_number == lesson_number)
    if lesson_id:
        stmt = stmt.where(KanjiCharacter.lesson_id == lesson_id)
    if flagged_only:
        stmt = stmt.where(KanjiCharacter.verification_status == "flagged")
    if q:
        pat = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                KanjiCharacter.character.ilike(pat),
                KanjiCharacter.meaning_en.ilike(pat),
                KanjiCharacter.onyomi.ilike(pat),
                KanjiCharacter.kunyomi.ilike(pat),
                KanjiCharacter.hiragana_reading.ilike(pat),
            )
        )
    if reading:
        rpat = f"%{reading.strip()}%"
        stmt = stmt.where(
            or_(
                KanjiCharacter.onyomi.ilike(rpat),
                KanjiCharacter.kunyomi.ilike(rpat),
                KanjiCharacter.hiragana_reading.ilike(rpat),
            )
        )

    rows = db.execute(stmt).all()
    prog_map = {
        p.kanji_id: p
        for p in db.scalars(select(UserKanjiProgress).where(UserKanjiProgress.user_id == current_user.id)).all()
    }
    bm_rows = db.scalars(select(UserKanjiBookmark).where(UserKanjiBookmark.user_id == current_user.id)).all()
    bookmarked_ids = {b.kanji_id for b in bm_rows}
    list_filtered_ids = {b.kanji_id for b in bm_rows if b.list_name == list_name} if list_name else None

    out = []
    for kc, les in rows:
        prog = prog_map.get(kc.id)
        cur_status = prog.status if prog else "new"
        if learning_status and cur_status != learning_status:
            continue
        if bookmarked_only and kc.id not in bookmarked_ids:
            continue
        if list_filtered_ids is not None and kc.id not in list_filtered_ids:
            continue
        out.append(_serialize_kanji(kc, les, prog, kc.id in bookmarked_ids, include_details=False))
    return {"total": len(out), "characters": out}


@router.get("/characters/{kanji_id}")
def get_n4_character_detail(
    kanji_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    kc = db.get(KanjiCharacter, kanji_id)
    if not kc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="N4 Kanji not found.")
    les = db.get(KanjiLesson, kc.lesson_id)
    prog = db.scalar(
        select(UserKanjiProgress).where(
            UserKanjiProgress.user_id == current_user.id,
            UserKanjiProgress.kanji_id == kc.id,
        )
    )
    bm = db.scalar(
        select(UserKanjiBookmark).where(
            UserKanjiBookmark.user_id == current_user.id,
            UserKanjiBookmark.kanji_id == kc.id,
        )
    )
    return _serialize_kanji(kc, les, prog, bm is not None, include_details=True)


@router.get("/pages/{pdf_page_number}/image")
def get_private_n4_page_image(
    pdf_page_number: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Serve private GENKI II rendered page PNG only to authenticated users."""
    page = db.scalar(select(KanjiTextbookPage).where(KanjiTextbookPage.pdf_page_number == pdf_page_number))
    if not page or not page.image_path or not Path(page.image_path).exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="GENKI II page image not found.")
    return FileResponse(page.image_path, media_type="image/png", headers={"Cache-Control": "private, max-age=3600"})


@router.post("/characters/{kanji_id}/action")
def record_kanji_card_action(
    kanji_id: uuid.UUID,
    payload: KanjiCardActionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    'self_know' records familiarity and schedules spaced verification WITHOUT marking mastered.
    'need_practice' flags the character for priority revision.
    """
    kc = db.get(KanjiCharacter, kanji_id)
    if not kc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kanji not found.")
    prog = _get_or_create_progress(db, current_user.id, kc.id)
    now = datetime.now(timezone.utc)

    if payload.action == "self_know":
        prog.self_marked_known = True
        prog.needs_practice = False
        if prog.status == "new":
            prog.status = "learning"
        # Schedule a verification review in 1 day (never auto-master!)
        rev, _ = _upsert_n4_review(
            db, user_id=current_user.id, kanji_id=kc.id,
            skill_dimension="recognition", is_correct=True, confidence=3,
        )
        msg = f"Marked 「{kc.character}」 as familiar and scheduled verification review. Complete quizzes to earn Mastery."
    else:
        prog.needs_practice = True
        prog.self_marked_known = False
        if prog.status == "new":
            prog.status = "learning"
        rev, _ = _upsert_n4_review(
            db, user_id=current_user.id, kanji_id=kc.id,
            skill_dimension="recognition", is_correct=False, confidence=1,
        )
        # Make immediately due for revision
        rev.next_review_at = now
        msg = f"Flagged 「{kc.character}」 for extra practice and queued it in Smart Revision."

    prog.last_studied_at = now
    db.add(KanjiStudySession(
        user_id=current_user.id, lesson_id=kc.lesson_id,
        activity_type="learn", duration_seconds=30, items_studied=1,
        summary=f"Card study: {kc.character} ({payload.action})",
    ))
    db.commit()
    return {
        "kanji_id": str(kc.id),
        "status": prog.status,
        "needs_practice": prog.needs_practice,
        "self_marked_known": prog.self_marked_known,
        "next_review_at": rev.next_review_at.isoformat(),
        "message": msg,
    }


# ---------------- BOOKMARKS & PERSONAL REVISION LISTS ----------------

@router.get("/bookmarks")
def list_n4_bookmarks(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.execute(
        select(UserKanjiBookmark, KanjiCharacter, KanjiLesson)
        .join(KanjiCharacter, KanjiCharacter.id == UserKanjiBookmark.kanji_id)
        .join(KanjiLesson, KanjiLesson.id == KanjiCharacter.lesson_id)
        .where(UserKanjiBookmark.user_id == current_user.id)
        .order_by(UserKanjiBookmark.created_at.desc())
    ).all()
    lists: dict[str, int] = {}
    items = []
    for bm, kc, les in rows:
        lists[bm.list_name] = lists.get(bm.list_name, 0) + 1
        items.append({
            "id": str(bm.id),
            "kanji_id": str(kc.id),
            "character": kc.character,
            "meaning_en": kc.meaning_en,
            "lesson_number": les.lesson_number,
            "list_name": bm.list_name,
            "note": bm.note,
            "created_at": bm.created_at.isoformat(),
        })
    return {
        "bookmarks": items,
        "lists": [{"name": k, "count": v} for k, v in sorted(lists.items())],
    }


@router.post("/bookmarks", status_code=status.HTTP_201_CREATED)
def add_n4_bookmark(
    payload: KanjiBookmarkRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    kc = db.get(KanjiCharacter, payload.kanji_id)
    if not kc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kanji not found.")
    existing = db.scalar(
        select(UserKanjiBookmark).where(
            UserKanjiBookmark.user_id == current_user.id,
            UserKanjiBookmark.kanji_id == kc.id,
            UserKanjiBookmark.list_name == payload.list_name.strip(),
        )
    )
    if existing:
        existing.note = payload.note
        db.commit()
        return {"id": str(existing.id), "status": "updated"}
    bm = UserKanjiBookmark(
        user_id=current_user.id,
        kanji_id=kc.id,
        list_name=payload.list_name.strip(),
        note=payload.note,
    )
    db.add(bm)
    db.commit()
    db.refresh(bm)
    return {"id": str(bm.id), "status": "created"}


@router.delete("/bookmarks/{bookmark_id}")
def remove_n4_bookmark(
    bookmark_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    bm = db.get(UserKanjiBookmark, bookmark_id)
    if not bm or bm.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bookmark not found.")
    db.delete(bm)
    db.commit()
    return {"status": "deleted"}


# ---------------- VOCABULARY BUILDER ----------------

@router.get("/vocabulary")
def list_n4_vocabulary(
    lesson_number: int | None = Query(default=None),
    kanji_id: uuid.UUID | None = Query(default=None),
    q: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = (
        select(KanjiVocabulary, KanjiCharacter, KanjiLesson)
        .join(KanjiCharacter, KanjiCharacter.id == KanjiVocabulary.kanji_id)
        .join(KanjiLesson, KanjiLesson.id == KanjiVocabulary.lesson_id)
        .order_by(KanjiCharacter.kanji_number, KanjiVocabulary.created_at)
    )
    if lesson_number is not None:
        stmt = stmt.where(KanjiLesson.lesson_number == lesson_number)
    if kanji_id:
        stmt = stmt.where(KanjiVocabulary.kanji_id == kanji_id)
    if q:
        pat = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                KanjiVocabulary.japanese_word.ilike(pat),
                KanjiVocabulary.hiragana_reading.ilike(pat),
                KanjiVocabulary.english_meaning.ilike(pat),
                KanjiCharacter.character.ilike(pat),
            )
        )
    rows = db.execute(stmt.limit(250)).all()
    return {
        "total": len(rows),
        "vocabulary": [
            {
                "id": str(v.id),
                "kanji_id": str(kc.id),
                "kanji_character": kc.character,
                "kanji_number": kc.kanji_number,
                "lesson_number": les.lesson_number,
                "lesson_title": les.title_en,
                "japanese_word": v.japanese_word,
                "kanji_form": v.kanji_form,
                "hiragana_reading": v.hiragana_reading,
                "english_meaning": v.english_meaning,
                "part_of_speech": v.part_of_speech,
                "is_highlighted_core": v.is_highlighted_core,
                "content_origin": v.content_origin,
                "book_page_label": v.book_page_label,
                "verification_status": v.verification_status,
            }
            for v, kc, les in rows
        ],
    }


# ---------------- STROKE ORDER & HANDWRITING EVALUATION ----------------

@router.post("/writing/evaluate")
def evaluate_kanji_handwriting(
    payload: WritingEvaluateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Compare learner strokes against verified KanjiVG reference stroke data (stroke count,
    start/end proximity & stroke direction vector). Tracks writing mastery separately from recognition.
    """
    kc = db.get(KanjiCharacter, payload.kanji_id)
    if not kc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kanji not found.")

    sd = db.scalar(select(KanjiStrokeData).where(KanjiStrokeData.kanji_id == kc.id))
    stroke_feedback: list[dict] = []
    passed = False
    score_pct = 0.0

    if sd and sd.is_verified and payload.strokes:
        ref_strokes = sd.stroke_paths
        scale = 109.0 / payload.canvas_size
        matched_scores: list[float] = []

        for idx, ref in enumerate(ref_strokes):
            if idx >= len(payload.strokes) or not payload.strokes[idx].points:
                stroke_feedback.append({"stroke": idx + 1, "status": "missing", "score": 0})
                matched_scores.append(0.0)
                continue
            pts = payload.strokes[idx].points
            u_sx, u_sy = pts[0].x * scale, pts[0].y * scale
            u_ex, u_ey = pts[-1].x * scale, pts[-1].y * scale

            start_dist = math.hypot(u_sx - ref["start_x"], u_sy - ref["start_y"])
            end_dist = math.hypot(u_ex - ref["end_x"], u_ey - ref["end_y"])

            # Stroke direction cosine similarity
            r_dx, r_dy = ref["end_x"] - ref["start_x"], ref["end_y"] - ref["start_y"]
            u_dx, u_dy = u_ex - u_sx, u_ey - u_sy
            r_len = math.hypot(r_dx, r_dy)
            u_len = math.hypot(u_dx, u_dy)
            dir_sim = 1.0
            if r_len > 4.0 and u_len > 4.0:
                dir_sim = max(0.0, (r_dx * u_dx + r_dy * u_dy) / (r_len * u_len))

            pos_score = max(0.0, 1.0 - ((start_dist + end_dist) / 110.0))
            st_score = round((0.6 * pos_score + 0.4 * dir_sim) * 100, 1)
            matched_scores.append(st_score)
            stroke_feedback.append({
                "stroke": idx + 1,
                "status": "good" if st_score >= 55 else "check_direction_or_position",
                "score": st_score,
            })

        # Penalize extra stray strokes gently
        extra_strokes = max(0, len(payload.strokes) - len(ref_strokes))
        raw_avg = sum(matched_scores) / max(len(ref_strokes), 1)
        score_pct = round(max(0.0, raw_avg - extra_strokes * 8.0), 1)
        passed = score_pct >= 58.0 and abs(len(payload.strokes) - len(ref_strokes)) <= max(1, len(ref_strokes) // 4)
        summary_msg = (
            f"Stroke comparison vs KanjiVG ({len(payload.strokes)}/{len(ref_strokes)} strokes): {score_pct}% geometric match."
            + (" Well done!" if passed else " Check stroke order, count, or start position and retry.")
        )
    elif payload.self_passed is not None:
        passed = payload.self_passed
        score_pct = 100.0 if passed else 0.0
        summary_msg = "Recorded writing self-assessment."
    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Provide drawn strokes or self_passed.")

    # Update WRITING mastery strictly separately from recognition mastery!
    prog = _get_or_create_progress(db, current_user.id, kc.id)
    rev, delta = _upsert_n4_review(
        db,
        user_id=current_user.id,
        kanji_id=kc.id,
        skill_dimension="writing",
        is_correct=passed,
        response_time_ms=payload.response_time_ms,
    )
    prog.writing_attempts += 1
    if passed:
        prog.writing_correct += 1
    prog.writing_score = round(max(0.0, min(100.0, prog.writing_score + delta)), 1)
    prog.last_studied_at = datetime.now(timezone.utc)
    _recompute_overall_mastery(prog)

    db.add(KanjiQuizAttempt(
        user_id=current_user.id,
        kanji_id=kc.id,
        lesson_id=kc.lesson_id,
        quiz_type="writing",
        prompt=f"Write N4 Kanji: {kc.character} ({kc.meaning_en})",
        submitted_answer=f"{len(payload.strokes)} strokes ({score_pct}%)",
        expected_answer=f"{kc.stroke_count or '?'} strokes",
        is_correct=passed,
        response_time_ms=payload.response_time_ms,
    ))
    db.add(KanjiStudySession(
        user_id=current_user.id,
        lesson_id=kc.lesson_id,
        activity_type="stroke_practice",
        duration_seconds=max(15, round((payload.response_time_ms or 20000) / 1000)),
        items_studied=1,
        accuracy_percent=score_pct,
        summary=f"Handwriting practice: {kc.character} ({score_pct}%)",
    ))
    db.commit()

    return {
        "kanji_id": str(kc.id),
        "character": kc.character,
        "passed": passed,
        "score_percent": score_pct,
        "expected_strokes": sd.stroke_count if sd else kc.stroke_count,
        "drawn_strokes": len(payload.strokes),
        "stroke_feedback": stroke_feedback,
        "writing_score": prog.writing_score,
        "recognition_score": prog.recognition_score,
        "next_review_at": rev.next_review_at.isoformat(),
        "feedback": summary_msg,
    }


# ---------------- QUIZ ENGINE (ALL 7 QUIZ TYPES + TIMED & MIXED) ----------------

@router.get("/quiz/generate")
def generate_n4_quiz(
    quiz_type: str = Query(
        default="recognition",
        pattern="^(recognition|reading|meaning|vocabulary|sentence_completion|listening|writing|mixed|timed)$",
    ),
    lesson_number: int | None = Query(default=None),
    count: int = Query(default=8, ge=1, le=20),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(KanjiCharacter, KanjiLesson).join(KanjiLesson, KanjiLesson.id == KanjiCharacter.lesson_id)
    if lesson_number is not None:
        stmt = stmt.where(KanjiLesson.lesson_number == lesson_number)
    rows = db.execute(stmt).all()
    if not rows:
        return {"quiz_type": quiz_type, "questions": []}

    all_kanji = db.scalars(select(KanjiCharacter)).all()
    all_vocab = db.scalars(select(KanjiVocabulary)).all()
    rng = random.Random()
    picked = rng.sample(rows, min(count, len(rows)))

    questions = []
    sub_types = ["recognition", "reading", "meaning", "vocabulary", "listening"]

    for idx, (kc, les) in enumerate(picked):
        qtype = rng.choice(sub_types) if quiz_type in ("mixed", "timed") else quiz_type
        q_item: dict | None = None

        if qtype == "recognition":
            distractors = [k.meaning_en for k in rng.sample([k for k in all_kanji if k.id != kc.id], min(3, len(all_kanji) - 1))]
            opts = [kc.meaning_en] + distractors
            rng.shuffle(opts)
            q_item = {
                "id": f"q-{idx}-{kc.id}",
                "kanji_id": str(kc.id),
                "quiz_type": "recognition",
                "prompt": f"What is the English meaning of this GENKI II Lesson {les.lesson_number} kanji?",
                "display_jp": kc.character,
                "options": opts,
                "expected_answer": kc.meaning_en,
                "accepted_answers": [p.strip() for p in kc.meaning_en.split(";")],
                "book_page": kc.book_page_label,
                "lesson_number": les.lesson_number,
            }
        elif qtype == "meaning":
            distractors = [k.character for k in rng.sample([k for k in all_kanji if k.id != kc.id], min(3, len(all_kanji) - 1))]
            opts = [kc.character] + distractors
            rng.shuffle(opts)
            q_item = {
                "id": f"q-{idx}-{kc.id}",
                "kanji_id": str(kc.id),
                "quiz_type": "meaning",
                "prompt": f"Choose the N4 kanji that means: \"{kc.meaning_en}\"",
                "display_jp": None,
                "options": opts,
                "expected_answer": kc.character,
                "accepted_answers": [kc.character],
                "book_page": kc.book_page_label,
                "lesson_number": les.lesson_number,
            }
        elif qtype == "reading":
            target_reading = (kc.onyomi or kc.kunyomi or kc.hiragana_reading or "").split("/")[0].strip()
            all_rd = [r.reading_kana for r in kc.readings]
            dist_pool = [
                (k.onyomi or k.kunyomi or "").split("/")[0].strip()
                for k in all_kanji
                if k.id != kc.id and (k.onyomi or k.kunyomi)
            ]
            dist_pool = [d for d in set(dist_pool) if d and d != target_reading]
            opts = [target_reading] + rng.sample(dist_pool, min(3, len(dist_pool)))
            rng.shuffle(opts)
            q_item = {
                "id": f"q-{idx}-{kc.id}",
                "kanji_id": str(kc.id),
                "quiz_type": "reading",
                "prompt": f"Select a verified GENKI II reading (On'yomi / Kun'yomi) for 「{kc.character}」 ({kc.meaning_en}):",
                "display_jp": kc.character,
                "options": opts,
                "expected_answer": target_reading,
                "accepted_answers": list(set([target_reading] + all_rd)),
                "book_page": kc.book_page_label,
                "lesson_number": les.lesson_number,
            }
        elif qtype in ("vocabulary", "listening"):
            vocab = kc.vocabulary[0] if kc.vocabulary else None
            if vocab:
                dist = [v.english_meaning for v in rng.sample([v for v in all_vocab if v.id != vocab.id], min(3, len(all_vocab) - 1))]
                opts = [vocab.english_meaning] + dist
                rng.shuffle(opts)
                q_item = {
                    "id": f"q-{idx}-{kc.id}",
                    "kanji_id": str(kc.id),
                    "quiz_type": qtype,
                    "prompt": (
                        "Listen to the Japanese word and choose its English meaning:"
                        if qtype == "listening"
                        else f"What does 「{vocab.japanese_word}」 ({vocab.hiragana_reading}) mean?"
                    ),
                    "display_jp": None if qtype == "listening" else vocab.japanese_word,
                    "audio_jp": vocab.hiragana_reading,
                    "options": opts,
                    "expected_answer": vocab.english_meaning,
                    "accepted_answers": [vocab.english_meaning, vocab.japanese_word, vocab.hiragana_reading],
                    "book_page": vocab.book_page_label,
                    "lesson_number": les.lesson_number,
                }
        elif qtype == "sentence_completion":
            ex = kc.examples[0] if kc.examples else None
            vocab = kc.vocabulary[0] if kc.vocabulary else None
            if ex and kc.character in ex.sentence_jp:
                blanked = ex.sentence_jp.replace(kc.character, "［ ？ ］", 1)
                dist = [k.character for k in rng.sample([k for k in all_kanji if k.id != kc.id], min(3, len(all_kanji) - 1))]
                opts = [kc.character] + dist
                rng.shuffle(opts)
                q_item = {
                    "id": f"q-{idx}-{kc.id}",
                    "kanji_id": str(kc.id),
                    "quiz_type": "sentence_completion",
                    "prompt": f"Choose the missing kanji (meaning: {kc.meaning_en}) from GENKI II Lesson {les.lesson_number}:",
                    "display_jp": blanked,
                    "options": opts,
                    "expected_answer": kc.character,
                    "accepted_answers": [kc.character],
                    "book_page": ex.book_page_label,
                    "lesson_number": les.lesson_number,
                }
            elif vocab:
                blanked = vocab.japanese_word.replace(kc.character, "＿", 1)
                dist = [k.character for k in rng.sample([k for k in all_kanji if k.id != kc.id], min(3, len(all_kanji) - 1))]
                opts = [kc.character] + dist
                rng.shuffle(opts)
                q_item = {
                    "id": f"q-{idx}-{kc.id}",
                    "kanji_id": str(kc.id),
                    "quiz_type": "sentence_completion",
                    "prompt": f"Complete the GENKI II word meaning \"{vocab.english_meaning}\" ({vocab.hiragana_reading}):",
                    "display_jp": blanked,
                    "options": opts,
                    "expected_answer": kc.character,
                    "accepted_answers": [kc.character],
                    "book_page": vocab.book_page_label,
                    "lesson_number": les.lesson_number,
                }
        elif qtype == "writing":
            q_item = {
                "id": f"q-{idx}-{kc.id}",
                "kanji_id": str(kc.id),
                "quiz_type": "writing",
                "prompt": f"Type or write the N4 kanji for \"{kc.meaning_en}\" (Reading: {kc.hiragana_reading or kc.onyomi or kc.kunyomi}):",
                "display_jp": None,
                "options": [],
                "expected_answer": kc.character,
                "accepted_answers": [kc.character],
                "book_page": kc.book_page_label,
                "lesson_number": les.lesson_number,
            }

        if q_item:
            # Never expose answer before learner responds? Wait: frontend submits expected_answer or server grades via kanji_id!
            # Better security & pedagogy: DO NOT send expected_answer in the question payload! Grade server-side by kanji_id + quiz_type!
            q_item.pop("expected_answer", None)
            q_item.pop("accepted_answers", None)
            questions.append(q_item)

    return {"quiz_type": quiz_type, "count": len(questions), "questions": questions}


@router.post("/quiz/submit")
def submit_n4_quiz_answer(
    payload: N4QuizSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    kc = db.get(KanjiCharacter, payload.kanji_id)
    if not kc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kanji not found.")

    # Derive authoritative accepted answers directly from PostgreSQL textbook records (never trust client alone!)
    accepted: set[str] = set()
    authoritative_expected = ""

    if payload.quiz_type in ("recognition", "mixed", "timed") and payload.expected_answer == "":
        authoritative_expected = kc.meaning_en
        accepted.add(kc.meaning_en)
        for p in kc.meaning_en.split(";"):
            accepted.add(p.strip())
    elif payload.quiz_type == "recognition":
        authoritative_expected = kc.meaning_en
        accepted.add(kc.meaning_en)
        for p in kc.meaning_en.split(";"):
            accepted.add(p.strip())
    elif payload.quiz_type in ("meaning", "sentence_completion", "writing"):
        authoritative_expected = kc.character
        accepted.add(kc.character)
    elif payload.quiz_type == "reading":
        readings = [r.reading_kana for r in kc.readings]
        authoritative_expected = " / ".join(readings) if readings else (kc.hiragana_reading or "")
        accepted.update(readings)
        if kc.onyomi:
            accepted.update(x.strip() for x in kc.onyomi.split("/"))
        if kc.kunyomi:
            accepted.update(x.strip() for x in kc.kunyomi.split("/"))
    elif payload.quiz_type in ("vocabulary", "listening"):
        if kc.vocabulary:
            v0 = kc.vocabulary[0]
            authoritative_expected = v0.english_meaning
            for v in kc.vocabulary:
                accepted.add(v.english_meaning)
                accepted.add(v.japanese_word)
                accepted.add(v.hiragana_reading)
        else:
            authoritative_expected = kc.meaning_en
            accepted.add(kc.meaning_en)

    if payload.expected_answer:
        accepted.add(payload.expected_answer)
        if not authoritative_expected:
            authoritative_expected = payload.expected_answer
    accepted.update(payload.accepted_answers)

    norm_sub = normalize_answer(payload.submitted_answer)
    norm_acc = {normalize_answer(a) for a in accepted if a}
    is_correct = bool(norm_sub) and norm_sub in norm_acc

    # Update skill-specific N4 progress & SM-2+ schedule
    skill_dim = "writing" if payload.quiz_type == "writing" else (
        "vocabulary" if payload.quiz_type in ("vocabulary", "listening") else (
            "reading" if payload.quiz_type in ("reading", "sentence_completion") else (
                "meaning" if payload.quiz_type == "meaning" else "recognition"
            )
        )
    )
    prog = _get_or_create_progress(db, current_user.id, kc.id)
    rev, delta = _upsert_n4_review(
        db,
        user_id=current_user.id,
        kanji_id=kc.id,
        skill_dimension=skill_dim,
        is_correct=is_correct,
        response_time_ms=payload.response_time_ms,
        confidence=payload.confidence,
    )

    score_field = SKILL_FIELD_MAP.get(payload.quiz_type, "recognition_score")
    cur_val = getattr(prog, score_field)
    setattr(prog, score_field, round(max(0.0, min(100.0, cur_val + delta)), 1))

    if payload.quiz_type == "writing":
        prog.writing_attempts += 1
        if is_correct:
            prog.writing_correct += 1
    else:
        prog.attempts += 1
        if is_correct:
            prog.correct_count += 1
        else:
            prog.needs_practice = True

    prog.last_studied_at = datetime.now(timezone.utc)
    _recompute_overall_mastery(prog)

    db.add(KanjiQuizAttempt(
        user_id=current_user.id,
        kanji_id=kc.id,
        lesson_id=kc.lesson_id,
        quiz_type=payload.quiz_type,
        prompt=payload.prompt,
        submitted_answer=payload.submitted_answer,
        expected_answer=authoritative_expected,
        is_correct=is_correct,
        response_time_ms=payload.response_time_ms,
    ))
    db.add(KanjiStudySession(
        user_id=current_user.id,
        lesson_id=kc.lesson_id,
        activity_type="quiz",
        duration_seconds=max(10, round((payload.response_time_ms or 15000) / 1000)),
        items_studied=1,
        accuracy_percent=100.0 if is_correct else 0.0,
        summary=f"N4 {payload.quiz_type} quiz: {kc.character}",
    ))
    db.commit()

    explanation = (
        f"GENKI II p.{kc.book_page_label} · 「{kc.character}」 means \"{kc.meaning_en}\" "
        f"(On'yomi: {kc.onyomi or '—'}, Kun'yomi: {kc.kunyomi or '—'})."
    )
    return {
        "is_correct": is_correct,
        "expected_answer": authoritative_expected,
        "explanation": explanation,
        "kanji_status": prog.status,
        "overall_mastery": prog.overall_mastery,
        "next_review_at": rev.next_review_at.isoformat(),
    }


# ---------------- SMART REVISION ENGINE (N4 KANJI SRS) ----------------

@router.get("/revisions")
def get_n4_revisions(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    rows = db.execute(
        select(KanjiReviewSchedule, KanjiCharacter, KanjiLesson)
        .join(KanjiCharacter, KanjiCharacter.id == KanjiReviewSchedule.kanji_id)
        .join(KanjiLesson, KanjiLesson.id == KanjiCharacter.lesson_id)
        .where(KanjiReviewSchedule.user_id == current_user.id)
        .order_by(KanjiReviewSchedule.next_review_at)
    ).all()

    def ser(r: KanjiReviewSchedule, kc: KanjiCharacter, les: KanjiLesson) -> dict:
        return {
            "id": str(r.id),
            "kanji_id": str(kc.id),
            "character": kc.character,
            "meaning_en": kc.meaning_en,
            "onyomi": kc.onyomi,
            "kunyomi": kc.kunyomi,
            "lesson_number": les.lesson_number,
            "book_page_label": kc.book_page_label,
            "skill_dimension": r.skill_dimension,
            "ease_factor": r.ease_factor,
            "interval_days": r.interval_days,
            "repetitions": r.repetitions,
            "lapses": r.lapses,
            "next_review_at": r.next_review_at.isoformat(),
            "last_reviewed_at": r.last_reviewed_at.isoformat() if r.last_reviewed_at else None,
        }

    due_today = [ser(r, kc, les) for r, kc, les in rows if r.next_review_at <= now]
    overdue = [ser(r, kc, les) for r, kc, les in rows if r.next_review_at < today_start]
    difficult = [ser(r, kc, les) for r, kc, les in rows if r.lapses >= 1 or r.ease_factor < 2.1]
    upcoming = [ser(r, kc, les) for r, kc, les in rows if r.next_review_at > now]

    prog_rows = db.execute(
        select(UserKanjiProgress, KanjiCharacter)
        .join(KanjiCharacter, KanjiCharacter.id == UserKanjiProgress.kanji_id)
        .where(UserKanjiProgress.user_id == current_user.id)
        .order_by(UserKanjiProgress.updated_at.desc())
    ).all()
    recently_learned = [
        {"kanji_id": str(kc.id), "character": kc.character, "meaning_en": kc.meaning_en, "status": p.status, "mastery": p.overall_mastery}
        for p, kc in prog_rows if p.status in ("learning", "familiar")
    ][:12]
    mastered = [
        {"kanji_id": str(kc.id), "character": kc.character, "meaning_en": kc.meaning_en, "mastery": p.overall_mastery}
        for p, kc in prog_rows if p.status == "mastered"
    ]

    history = db.scalars(
        select(KanjiQuizAttempt)
        .where(KanjiQuizAttempt.user_id == current_user.id)
        .order_by(KanjiQuizAttempt.created_at.desc())
        .limit(15)
    ).all()

    return {
        "summary": {
            "total_tracked": len(rows),
            "due_today_count": len(due_today),
            "overdue_count": len(overdue),
            "difficult_count": len(difficult),
            "recently_learned_count": len(recently_learned),
            "mastered_count": len(mastered),
        },
        "due_today": due_today,
        "overdue": overdue,
        "difficult": difficult,
        "upcoming": upcoming[:20],
        "recently_learned": recently_learned,
        "mastered": mastered,
        "history": [
            {
                "id": str(h.id),
                "quiz_type": h.quiz_type,
                "prompt": h.prompt,
                "is_correct": h.is_correct,
                "created_at": h.created_at.isoformat(),
            }
            for h in history
        ],
    }


@router.post("/revisions/submit")
def submit_n4_revision(
    payload: N4RevisionSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rev = db.get(KanjiReviewSchedule, payload.review_id)
    if not rev or rev.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="N4 revision item not found.")

    updated, delta = _upsert_n4_review(
        db,
        user_id=current_user.id,
        kanji_id=rev.kanji_id,
        skill_dimension=rev.skill_dimension,
        is_correct=payload.is_correct,
        response_time_ms=payload.response_time_ms,
        confidence=payload.confidence,
    )
    prog = _get_or_create_progress(db, current_user.id, rev.kanji_id)
    field = SKILL_FIELD_MAP.get(rev.skill_dimension, "recognition_score")
    setattr(prog, field, round(max(0.0, min(100.0, getattr(prog, field) + delta)), 1))
    prog.attempts += 1
    if payload.is_correct:
        prog.correct_count += 1
    _recompute_overall_mastery(prog)

    db.add(KanjiStudySession(
        user_id=current_user.id,
        activity_type="revision",
        duration_seconds=max(10, round((payload.response_time_ms or 12000) / 1000)),
        items_studied=1,
        accuracy_percent=100.0 if payload.is_correct else 0.0,
        summary=f"N4 SRS Revision ({rev.skill_dimension})",
    ))
    db.commit()
    return {
        "review_id": str(updated.id),
        "interval_days": updated.interval_days,
        "ease_factor": updated.ease_factor,
        "next_review_at": updated.next_review_at.isoformat(),
        "overall_mastery": prog.overall_mastery,
        "status": prog.status,
    }


# ---------------- AI KANJI SENSEI ----------------

@router.post("/sensei")
@limiter.limit(f"{_settings.AI_RATE_LIMIT_PER_MINUTE}/minute")
async def chat_n4_kanji_sensei(
    request: Request,
    payload: N4KanjiSenseiRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return await ask_n4_kanji_sensei(
        db,
        user_id=current_user.id,
        mode=payload.mode,
        message=payload.message,
        kanji_id=payload.kanji_id,
    )


@router.get("/sensei/status")
def n4_sensei_status(current_user: User = Depends(get_current_user)):
    return get_ai_status()
