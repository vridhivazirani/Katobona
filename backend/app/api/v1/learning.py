from datetime import datetime, timedelta, timezone
import math
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.learning_engine.analytics import build_analytics_summary
from app.learning_engine.grader import grade_question_answer
from app.learning_engine.planner import generate_daily_plan_blocks
from app.learning_engine.spaced_repetition import SRSInput, compute_mastery_level, compute_next_review
from app.models.curriculum import AudioAsset, GrammarPoint, Kanji, Vocabulary
from app.models.practice import Exercise, ExerciseAttempt, ExerciseQuestion
from app.models.progress import (
    Bookmark,
    ReviewSchedule,
    StudyPlan,
    StudySession,
    UserGrammarMastery,
    UserKanjiMastery,
    UserLessonProgress,
    UserVocabList,
    UserVocabListItem,
    UserVocabularyMastery,
)
from app.models.textbook import Lesson, TextbookVolume
from app.models.user import User, UserPreference
from app.schemas.common import (
    BookmarkCreateRequest,
    ExerciseAnswerSubmitRequest,
    GrammarReviewSubmitRequest,
    KanjiPracticeSubmitRequest,
    ReviewSubmitRequest,
    SectionProgressRequest,
    SpeakingAttemptRequest,
    StudyPlanUpdateRequest,
    StudySessionCreateRequest,
    VocabFlagRequest,
    VocabListCreateRequest,
    VocabReviewSubmitRequest,
)


router = APIRouter(tags=["Learning Engine"])


# Interactive grammar comparisons with strict GENKI vs AI attribution
GRAMMAR_COMPARISONS = [
    {
        "id": "wa_vs_ga",
        "title": "は (wa) vs が (ga)",
        "left_pattern": "は (Topic Marker)",
        "right_pattern": "が (Subject / Identifier Marker)",
        "attribution": "Partially grounded in GENKI I Lesson 1 (p. 41) & Lesson 2 (p. 61); broader nuance labeled as [AI Explanation].",
        "summary": "は sets the topic ('As for X...') while が identifies a specific subject or follows question words like どれ and どの + Noun.",
        "rows": [
            {
                "aspect": "Basic Role",
                "left": "Introduces what the sentence is about (GENKI I p. 41).",
                "right": "Identifies the grammatical subject or new focal information (GENKI I p. 61 + [AI Explanation]).",
            },
            {
                "aspect": "With Question Words",
                "left": "Cannot directly mark a question word like どれ or どの + Noun.",
                "right": "Required after question words: どのがくせいがにほんじんですか。(GENKI I p. 61).",
            },
            {
                "aspect": "Example",
                "left": "せんこうはにほんごです。(My major is Japanese. — GENKI I p. 41)",
                "right": "どのがくせいがにほんじんですか。(Which student is Japanese? — GENKI I p. 61)",
            },
        ],
    },
    {
        "id": "kore_vs_kono",
        "title": "これ / それ / あれ vs この / その / あの",
        "left_pattern": "これ / それ / あれ / どれ",
        "right_pattern": "この / その / あの / どの + Noun",
        "attribution": "Grounded directly in GENKI I Lesson 2 (pp. 60–61).",
        "summary": "The re-series stands alone as a pronoun; the no-series must always be followed directly by a noun.",
        "rows": [
            {
                "aspect": "Grammar Slot",
                "left": "Stands alone before は / が (GENKI I p. 60).",
                "right": "Must precede a noun: このとけいはいくらですか。(GENKI I p. 61).",
            },
            {
                "aspect": "Referring to People",
                "left": "Avoid using これ/それ/あれ for people (considered impolite, p. 60).",
                "right": "Acceptable with a noun: あのがくせいはりゅうがくせいです。(p. 61).",
            },
        ],
    },
    {
        "id": "ni_vs_de",
        "title": "に (ni) vs で (de)",
        "left_pattern": "に (Goal of Movement / Static Existence / Specific Time)",
        "right_pattern": "で (Place of Action / Event Location)",
        "attribution": "Grounded directly in GENKI I Lesson 3 (pp. 89–90) & Lesson 4 (p. 107).",
        "summary": "Use に for destination of movement (行く/来る/帰る), static existence (あります/います), and specific days/times; use で for the place where an action or scheduled event happens.",
        "rows": [
            {
                "aspect": "Location Role",
                "left": "Goal of movement (学校に行きます, p. 89) or static existence (あそこにマクドナルドがあります, p. 107).",
                "right": "Place where an action occurs (図書館で本を読みます, p. 89) or where an event takes place (京都でお祭りがあります, p. 107).",
            },
            {
                "aspect": "Textbook Example",
                "left": "日曜日に京都に行きます。(I will go to Kyoto on Sunday. — GENKI I p. 89)",
                "right": "京都で映画を見ます。(I will see a movie in Kyoto. — GENKI I p. 82)",
            },
        ],
    },
    {
        "id": "arimasu_vs_imasu",
        "title": "あります vs います",
        "left_pattern": "あります (Non-living Things / Possession / Events)",
        "right_pattern": "います (People & Living, Moving Things)",
        "attribution": "Grounded directly in GENKI I Lesson 4 (pp. 107–108).",
        "summary": "Both mean 'there is / exists' with [Place に Item が], chosen based on whether the subject is inanimate or animate.",
        "rows": [
            {
                "aspect": "Used For",
                "left": "Non-living things, possession (テレビがありません), and events (火曜日にテストがあります) — GENKI I p. 107.",
                "right": "People, animals, and having friends/siblings (日本人の友だちがいます) — GENKI I p. 108.",
            },
            {
                "aspect": "Textbook Example",
                "left": "あそこにマクドナルドがあります。(There's a McDonald's over there. — GENKI I p. 107)",
                "right": "あそこに留学生がいます。(There's an international student over there. — GENKI I p. 108)",
            },
        ],
    },
]


def _upsert_review_item(
    db: Session,
    *,
    user_id: uuid.UUID,
    item_type: str,
    item_id: uuid.UUID,
    item_label: str,
    item_sublabel: str | None,
    is_correct: bool,
    response_time_ms: int | None = None,
    confidence: int | None = None,
) -> tuple[ReviewSchedule, float]:
    rev = db.scalar(
        select(ReviewSchedule).where(
            ReviewSchedule.user_id == user_id,
            ReviewSchedule.item_type == item_type,
            ReviewSchedule.item_id == item_id,
        )
    )
    now = datetime.now(timezone.utc)
    if not rev:
        rev = ReviewSchedule(
            user_id=user_id,
            item_type=item_type,
            item_id=item_id,
            item_label=item_label,
            item_sublabel=item_sublabel,
        )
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
    rev.last_confidence = confidence
    rev.next_review_at = srs.next_review_at
    rev.last_reviewed_at = now
    return rev, srs.mastery_delta


def _recalculate_lesson_mastery(db: Session, user_id: uuid.UUID, lesson_id: uuid.UUID) -> UserLessonProgress:
    prog = db.scalar(
        select(UserLessonProgress).where(
            UserLessonProgress.user_id == user_id,
            UserLessonProgress.lesson_id == lesson_id,
        )
    )
    if not prog:
        prog = UserLessonProgress(user_id=user_id, lesson_id=lesson_id, completed_sections=[])
        db.add(prog)
        db.flush()

    # Combine vocabulary mastery, grammar mastery, and exercise accuracy for this lesson (separate from completion!)
    vocab_ids = db.scalars(select(Vocabulary.id).where(Vocabulary.lesson_id == lesson_id)).all()
    grammar_ids = db.scalars(select(GrammarPoint.id).where(GrammarPoint.lesson_id == lesson_id)).all()
    ex_ids = db.scalars(select(Exercise.id).where(Exercise.lesson_id == lesson_id)).all()

    scores: list[float] = []
    if vocab_ids:
        vm = db.scalars(
            select(UserVocabularyMastery.mastery_score).where(
                UserVocabularyMastery.user_id == user_id,
                UserVocabularyMastery.vocabulary_id.in_(vocab_ids),
            )
        ).all()
        if vm:
            scores.append(sum(vm) / len(vm))
    if grammar_ids:
        gm = db.scalars(
            select(UserGrammarMastery.mastery_score).where(
                UserGrammarMastery.user_id == user_id,
                UserGrammarMastery.grammar_point_id.in_(grammar_ids),
            )
        ).all()
        if gm:
            scores.append(sum(gm) / len(gm))
    if ex_ids:
        att = db.scalars(
            select(ExerciseAttempt.score_percent).where(
                ExerciseAttempt.user_id == user_id,
                ExerciseAttempt.exercise_id.in_(ex_ids),
            )
        ).all()
        if att:
            scores.append(sum(att) / len(att))

    prog.mastery_score = round(sum(scores) / len(scores), 1) if scores else 0.0
    if prog.mastery_score >= 85.0 and prog.completion_percent >= 80.0:
        prog.status = "mastered"
    elif prog.completion_percent >= 100.0:
        prog.status = "completed"
    elif prog.completion_percent > 0 or prog.mastery_score > 0:
        prog.status = "in_progress"
    else:
        prog.status = "not_started"
    prog.last_studied_at = datetime.now(timezone.utc)
    return prog


# ---------------- DASHBOARD & ANALYTICS ----------------

@router.get("/dashboard")
def get_dashboard(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    analytics = build_analytics_summary(db, current_user.id)
    prefs = db.scalar(select(UserPreference).where(UserPreference.user_id == current_user.id))
    plan = db.scalar(select(StudyPlan).where(StudyPlan.user_id == current_user.id))
    if not plan:
        plan = StudyPlan(user_id=current_user.id)
        db.add(plan)
        db.commit()
        db.refresh(plan)

    current_num = prefs.current_lesson_number if prefs else 1
    current_lesson = db.scalar(
        select(Lesson).where(
            Lesson.track == "conversation_grammar",
            Lesson.lesson_number == current_num,
        )
    )
    if not current_lesson:
        current_lesson = db.scalar(
            select(Lesson).where(Lesson.track == "conversation_grammar", Lesson.verification_status == "verified").order_by(Lesson.order_index)
        )

    # Recommended next verified lesson that isn't mastered yet
    recommended_lesson = None
    verified_lessons = db.scalars(
        select(Lesson).where(Lesson.track == "conversation_grammar", Lesson.verification_status == "verified").order_by(Lesson.order_index)
    ).all()
    prog_map = {
        p.lesson_id: p
        for p in db.scalars(select(UserLessonProgress).where(UserLessonProgress.user_id == current_user.id)).all()
    }
    for l in verified_lessons:
        p = prog_map.get(l.id)
        if not p or p.status != "mastered":
            recommended_lesson = l
            break
    if not recommended_lesson and verified_lessons:
        recommended_lesson = verified_lessons[-1]

    daily_goal = plan.daily_target_minutes
    daily_progress_pct = min(100.0, round((analytics["today_study_minutes"] / max(daily_goal, 1)) * 100, 1))

    return {
        "welcome_name": current_user.full_name,
        "current_level": current_user.current_level,
        "current_lesson": {
            "id": str(current_lesson.id),
            "lesson_number": current_lesson.lesson_number,
            "title_en": current_lesson.title_en,
            "title_jp": current_lesson.title_jp,
            "book_page_start": current_lesson.book_page_start,
            "book_page_end": current_lesson.book_page_end,
            "completion_percent": prog_map[current_lesson.id].completion_percent if current_lesson and current_lesson.id in prog_map else 0.0,
            "mastery_score": prog_map[current_lesson.id].mastery_score if current_lesson and current_lesson.id in prog_map else 0.0,
        } if current_lesson else None,
        "recommended_next_lesson": {
            "id": str(recommended_lesson.id),
            "lesson_number": recommended_lesson.lesson_number,
            "title_en": recommended_lesson.title_en,
            "title_jp": recommended_lesson.title_jp,
        } if recommended_lesson else None,
        "daily_goal_minutes": daily_goal,
        "today_study_minutes": analytics["today_study_minutes"],
        "daily_progress_percent": daily_progress_pct,
        "learning_streak_days": analytics["learning_streak_days"],
        "total_study_minutes": analytics["total_study_minutes"],
        "vocabulary_learned": analytics["vocabulary_learned"],
        "grammar_studied": analytics["grammar_studied"],
        "kanji_learned": analytics["kanji_learned"],
        "due_revisions_count": analytics["due_revisions_count"],
        "overdue_revisions_count": analytics["overdue_revisions_count"],
        "weak_topics": analytics["weak_topics"],
        "recent_sessions": analytics["recent_sessions"],
        "recommendations": analytics["recommendations"],
        "daily_plan_blocks": generate_daily_plan_blocks(plan, analytics["due_revisions_count"]),
    }


@router.get("/analytics")
def get_analytics(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return build_analytics_summary(db, current_user.id)


# ---------------- LESSON PROGRESS & BOOKMARKS ----------------

@router.post("/lessons/{lesson_id}/progress")
def update_lesson_section_progress(
    lesson_id: uuid.UUID,
    payload: SectionProgressRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lesson = db.get(Lesson, lesson_id)
    if not lesson:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found.")

    prog = db.scalar(
        select(UserLessonProgress).where(
            UserLessonProgress.user_id == current_user.id,
            UserLessonProgress.lesson_id == lesson.id,
        )
    )
    if not prog:
        prog = UserLessonProgress(user_id=current_user.id, lesson_id=lesson.id, completed_sections=[])
        db.add(prog)
        db.flush()

    sections = set(prog.completed_sections or [])
    if payload.completed:
        sections.add(payload.section_key)
    else:
        sections.discard(payload.section_key)

    total_expected = max(len(lesson.sections), 6)
    prog.completed_sections = sorted(sections)
    prog.last_section_key = payload.section_key
    prog.completion_percent = min(100.0, round((len(sections) / total_expected) * 100.0, 1))
    _recalculate_lesson_mastery(db, current_user.id, lesson.id)

    # Log study activity for streak/time
    db.add(StudySession(
        user_id=current_user.id,
        lesson_id=lesson.id,
        activity_type="lesson",
        duration_seconds=180,
        items_reviewed=1,
        summary=f"Completed section '{payload.section_key}' in Lesson {lesson.lesson_number}",
    ))
    db.commit()
    return {
        "lesson_id": str(lesson.id),
        "completed_sections": prog.completed_sections,
        "completion_percent": prog.completion_percent,
        "mastery_score": prog.mastery_score,
        "status": prog.status,
    }


@router.get("/bookmarks")
def list_bookmarks(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    items = db.scalars(
        select(Bookmark).where(Bookmark.user_id == current_user.id).order_by(Bookmark.created_at.desc())
    ).all()
    return {
        "bookmarks": [
            {
                "id": str(b.id),
                "item_type": b.item_type,
                "item_id": str(b.item_id),
                "label": b.label,
                "note": b.note,
                "created_at": b.created_at.isoformat(),
            }
            for b in items
        ]
    }


@router.post("/bookmarks", status_code=status.HTTP_201_CREATED)
def create_bookmark(
    payload: BookmarkCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing = db.scalar(
        select(Bookmark).where(
            Bookmark.user_id == current_user.id,
            Bookmark.item_type == payload.item_type,
            Bookmark.item_id == payload.item_id,
        )
    )
    if existing:
        existing.label = payload.label
        existing.note = payload.note
        db.commit()
        return {"id": str(existing.id), "status": "updated"}

    b = Bookmark(
        user_id=current_user.id,
        item_type=payload.item_type,
        item_id=payload.item_id,
        label=payload.label,
        note=payload.note,
    )
    db.add(b)
    db.commit()
    db.refresh(b)
    return {"id": str(b.id), "status": "created"}


@router.delete("/bookmarks/{bookmark_id}")
def delete_bookmark(
    bookmark_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    b = db.get(Bookmark, bookmark_id)
    if not b or b.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bookmark not found.")
    db.delete(b)
    db.commit()
    return {"status": "deleted"}


# ---------------- VOCABULARY LEARNING SYSTEM ----------------

@router.get("/vocabulary")
def list_vocabulary(
    lesson_id: uuid.UUID | None = Query(default=None),
    q: str | None = Query(default=None),
    only_difficult: bool = Query(default=False),
    only_bookmarked: bool = Query(default=False),
    only_weak: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Vocabulary, Lesson).join(Lesson, Lesson.id == Vocabulary.lesson_id).order_by(Lesson.order_index, Vocabulary.book_page_label)
    if lesson_id:
        stmt = stmt.where(Vocabulary.lesson_id == lesson_id)
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Vocabulary.japanese_word.ilike(pattern),
                Vocabulary.kana_reading.ilike(pattern),
                Vocabulary.english_meaning.ilike(pattern),
                Vocabulary.romaji.ilike(pattern),
            )
        )
    rows = db.execute(stmt).all()

    mastery_map = {
        m.vocabulary_id: m
        for m in db.scalars(select(UserVocabularyMastery).where(UserVocabularyMastery.user_id == current_user.id)).all()
    }

    items = []
    for v, lesson in rows:
        m = mastery_map.get(v.id)
        is_diff = m.is_difficult if m else False
        is_bm = m.is_bookmarked if m else False
        score = m.mastery_score if m else 0.0
        if only_difficult and not is_diff:
            continue
        if only_bookmarked and not is_bm:
            continue
        if only_weak and not (m and (m.mastery_score < 60.0 or m.incorrect_streak > 0)):
            continue
        items.append({
            "id": str(v.id),
            "lesson_id": str(v.lesson_id),
            "lesson_number": lesson.lesson_number,
            "lesson_title": lesson.title_en,
            "japanese_word": v.japanese_word,
            "kana_reading": v.kana_reading,
            "kanji_form": v.kanji_form,
            "romaji": v.romaji,
            "english_meaning": v.english_meaning,
            "part_of_speech": v.part_of_speech,
            "category": v.category,
            "appears_in_dialogue": v.appears_in_dialogue,
            "example_sentence_jp": v.example_sentence_jp,
            "example_sentence_en": v.example_sentence_en,
            "example_origin": v.example_origin,
            "difficulty": v.difficulty,
            "book_page_label": v.book_page_label,
            "pdf_page_number": v.pdf_page_number,
            "verification_status": v.verification_status,
            "mastery": {
                "score": round(score, 1),
                "level": m.mastery_level if m else "new",
                "attempts": m.attempts if m else 0,
                "correct_count": m.correct_count if m else 0,
                "is_difficult": is_diff,
                "is_bookmarked": is_bm,
            },
        })
    return {"vocabulary": items, "total": len(items)}


@router.patch("/vocabulary/{vocab_id}/flags")
def update_vocabulary_flags(
    vocab_id: uuid.UUID,
    payload: VocabFlagRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    vocab = db.get(Vocabulary, vocab_id)
    if not vocab:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vocabulary item not found.")

    m = db.scalar(
        select(UserVocabularyMastery).where(
            UserVocabularyMastery.user_id == current_user.id,
            UserVocabularyMastery.vocabulary_id == vocab.id,
        )
    )
    if not m:
        m = UserVocabularyMastery(user_id=current_user.id, vocabulary_id=vocab.id)
        db.add(m)

    if payload.is_difficult is not None:
        m.is_difficult = payload.is_difficult
    if payload.is_bookmarked is not None:
        m.is_bookmarked = payload.is_bookmarked
    db.commit()
    return {"vocabulary_id": str(vocab.id), "is_difficult": m.is_difficult, "is_bookmarked": m.is_bookmarked}


@router.post("/vocabulary/review")
def submit_vocabulary_review(
    payload: VocabReviewSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    vocab = db.get(Vocabulary, payload.vocabulary_id)
    if not vocab:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vocabulary item not found.")

    m = db.scalar(
        select(UserVocabularyMastery).where(
            UserVocabularyMastery.user_id == current_user.id,
            UserVocabularyMastery.vocabulary_id == vocab.id,
        )
    )
    if not m:
        m = UserVocabularyMastery(user_id=current_user.id, vocabulary_id=vocab.id)
        db.add(m)
        db.flush()

    rev, delta = _upsert_review_item(
        db,
        user_id=current_user.id,
        item_type="vocabulary",
        item_id=vocab.id,
        item_label=vocab.japanese_word,
        item_sublabel=vocab.english_meaning,
        is_correct=payload.is_correct,
        response_time_ms=payload.response_time_ms,
        confidence=payload.confidence,
    )

    m.attempts += 1
    if payload.is_correct:
        m.correct_count += 1
        m.incorrect_streak = 0
    else:
        m.incorrect_streak += 1
        if m.incorrect_streak >= 2:
            m.is_difficult = True

    m.mastery_score = round(max(0.0, min(100.0, m.mastery_score + delta)), 1)
    m.mastery_level = compute_mastery_level(m.mastery_score, m.attempts)
    m.last_reviewed_at = datetime.now(timezone.utc)
    if payload.response_time_ms:
        m.avg_response_time_ms = (
            payload.response_time_ms
            if not m.avg_response_time_ms
            else round((m.avg_response_time_ms + payload.response_time_ms) / 2)
        )

    _recalculate_lesson_mastery(db, current_user.id, vocab.lesson_id)
    db.add(StudySession(
        user_id=current_user.id,
        lesson_id=vocab.lesson_id,
        activity_type="vocabulary",
        duration_seconds=max(10, round((payload.response_time_ms or 15000) / 1000)),
        items_reviewed=1,
        accuracy_percent=100.0 if payload.is_correct else 0.0,
        summary=f"Vocabulary {payload.mode}: {vocab.japanese_word}",
    ))
    db.commit()
    return {
        "vocabulary_id": str(vocab.id),
        "mastery_score": m.mastery_score,
        "mastery_level": m.mastery_level,
        "next_review_at": rev.next_review_at.isoformat(),
        "interval_days": rev.interval_days,
    }


@router.get("/vocabulary/lists")
def list_personal_vocab_lists(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    lists = db.scalars(
        select(UserVocabList).where(UserVocabList.user_id == current_user.id).order_by(UserVocabList.created_at.desc())
    ).all()
    out = []
    for lst in lists:
        item_ids = db.scalars(
            select(UserVocabListItem.vocabulary_id).where(UserVocabListItem.list_id == lst.id)
        ).all()
        out.append({
            "id": str(lst.id),
            "name": lst.name,
            "description": lst.description,
            "vocabulary_ids": [str(vid) for vid in item_ids],
            "count": len(item_ids),
        })
    return {"lists": out}


@router.post("/vocabulary/lists", status_code=status.HTTP_201_CREATED)
def create_personal_vocab_list(
    payload: VocabListCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lst = UserVocabList(user_id=current_user.id, name=payload.name.strip(), description=payload.description)
    db.add(lst)
    db.commit()
    db.refresh(lst)
    return {"id": str(lst.id), "name": lst.name, "description": lst.description, "count": 0}


@router.post("/vocabulary/lists/{list_id}/items/{vocab_id}")
def add_word_to_personal_list(
    list_id: uuid.UUID,
    vocab_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lst = db.get(UserVocabList, list_id)
    if not lst or lst.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vocabulary list not found.")
    if not db.get(Vocabulary, vocab_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vocabulary word not found.")
    exists = db.scalar(
        select(UserVocabListItem).where(UserVocabListItem.list_id == list_id, UserVocabListItem.vocabulary_id == vocab_id)
    )
    if not exists:
        db.add(UserVocabListItem(list_id=list_id, vocabulary_id=vocab_id))
        db.commit()
    return {"status": "added"}


@router.delete("/vocabulary/lists/{list_id}")
def delete_personal_vocab_list(
    list_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lst = db.get(UserVocabList, list_id)
    if not lst or lst.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vocabulary list not found.")
    db.delete(lst)
    db.commit()
    return {"status": "deleted"}


@router.delete("/vocabulary/lists/{list_id}/items/{vocab_id}")
def remove_word_from_personal_list(
    list_id: uuid.UUID,
    vocab_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lst = db.get(UserVocabList, list_id)
    if not lst or lst.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vocabulary list not found.")
    item = db.scalar(
        select(UserVocabListItem).where(UserVocabListItem.list_id == list_id, UserVocabListItem.vocabulary_id == vocab_id)
    )
    if item:
        db.delete(item)
        db.commit()
    return {"status": "removed"}


# ---------------- GRAMMAR LEARNING SYSTEM ----------------

@router.get("/grammar")
def list_grammar(
    lesson_id: uuid.UUID | None = Query(default=None),
    q: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(GrammarPoint, Lesson).join(Lesson, Lesson.id == GrammarPoint.lesson_id).order_by(Lesson.order_index, GrammarPoint.grammar_number)
    if lesson_id:
        stmt = stmt.where(GrammarPoint.lesson_id == lesson_id)
    if q:
        pat = f"%{q.strip()}%"
        stmt = stmt.where(or_(GrammarPoint.pattern.ilike(pat), GrammarPoint.meaning.ilike(pat), GrammarPoint.usage_notes.ilike(pat)))
    rows = db.execute(stmt).all()

    mastery_map = {
        m.grammar_point_id: m
        for m in db.scalars(select(UserGrammarMastery).where(UserGrammarMastery.user_id == current_user.id)).all()
    }

    items = []
    for g, lesson in rows:
        m = mastery_map.get(g.id)
        items.append({
            "id": str(g.id),
            "lesson_id": str(g.lesson_id),
            "lesson_number": lesson.lesson_number,
            "lesson_title": lesson.title_en,
            "grammar_number": g.grammar_number,
            "pattern": g.pattern,
            "meaning": g.meaning,
            "formation": g.formation,
            "usage_notes": g.usage_notes,
            "ai_simplified_explanation": g.ai_simplified_explanation,
            "textbook_examples": g.textbook_examples or [],
            "common_mistakes": g.common_mistakes or [],
            "related_patterns": g.related_patterns or [],
            "comparison_group": g.comparison_group,
            "book_page_start": g.book_page_start,
            "book_page_end": g.book_page_end,
            "pdf_page_start": g.pdf_page_start,
            "verification_status": g.verification_status,
            "mastery": {
                "score": round(m.mastery_score, 1) if m else 0.0,
                "level": m.mastery_level if m else "new",
                "attempts": m.attempts if m else 0,
            },
        })
    return {"grammar_points": items, "comparisons": GRAMMAR_COMPARISONS}


@router.post("/grammar/review")
def submit_grammar_review(
    payload: GrammarReviewSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    gp = db.get(GrammarPoint, payload.grammar_point_id)
    if not gp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grammar point not found.")

    m = db.scalar(
        select(UserGrammarMastery).where(
            UserGrammarMastery.user_id == current_user.id,
            UserGrammarMastery.grammar_point_id == gp.id,
        )
    )
    if not m:
        m = UserGrammarMastery(user_id=current_user.id, grammar_point_id=gp.id)
        db.add(m)
        db.flush()

    rev, delta = _upsert_review_item(
        db,
        user_id=current_user.id,
        item_type="grammar",
        item_id=gp.id,
        item_label=gp.pattern,
        item_sublabel=gp.meaning,
        is_correct=payload.is_correct,
        response_time_ms=payload.response_time_ms,
        confidence=payload.confidence,
    )
    m.attempts += 1
    if payload.is_correct:
        m.correct_count += 1
        m.incorrect_streak = 0
    else:
        m.incorrect_streak += 1
    m.mastery_score = round(max(0.0, min(100.0, m.mastery_score + delta)), 1)
    m.mastery_level = compute_mastery_level(m.mastery_score, m.attempts)
    m.last_reviewed_at = datetime.now(timezone.utc)
    _recalculate_lesson_mastery(db, current_user.id, gp.lesson_id)
    db.add(StudySession(
        user_id=current_user.id,
        lesson_id=gp.lesson_id,
        activity_type="grammar",
        duration_seconds=90,
        items_reviewed=1,
        accuracy_percent=100.0 if payload.is_correct else 0.0,
        summary=f"Grammar practice: {gp.pattern}",
    ))
    db.commit()
    return {
        "grammar_point_id": str(gp.id),
        "mastery_score": m.mastery_score,
        "mastery_level": m.mastery_level,
        "next_review_at": rev.next_review_at.isoformat(),
    }


# ---------------- KANJI & KANA STUDIO ----------------

@router.get("/kanji-kana")
def list_kanji_kana(
    script_type: str | None = Query(default=None, pattern="^(hiragana|katakana|kanji)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Kanji).order_by(Kanji.pdf_page_number, Kanji.created_at)
    if script_type:
        stmt = stmt.where(Kanji.script_type == script_type)
    items = db.scalars(stmt).all()

    mastery_map = {
        m.kanji_id: m
        for m in db.scalars(select(UserKanjiMastery).where(UserKanjiMastery.user_id == current_user.id)).all()
    }
    lesson_map = {
        l.id: {"lesson_number": l.lesson_number, "title_en": l.title_en}
        for l in db.scalars(select(Lesson)).all()
    }
    return {
        "characters": [
            {
                "id": str(k.id),
                "character": k.character,
                "script_type": k.script_type,
                "onyomi": k.onyomi,
                "kunyomi": k.kunyomi,
                "romaji": k.romaji,
                "meaning": k.meaning,
                "stroke_count": k.stroke_count,
                "stroke_order_source": k.stroke_order_source,
                "stroke_data": k.stroke_data,
                "vocabulary_examples": k.vocabulary_examples or [],
                "book_page_label": k.book_page_label,
                "pdf_page_number": k.pdf_page_number,
                "lesson_number": lesson_map[k.lesson_id]["lesson_number"] if k.lesson_id in lesson_map else None,
                "lesson_title": lesson_map[k.lesson_id]["title_en"] if k.lesson_id in lesson_map else None,
                "mastery": {
                    "recognition_mastery": round(mastery_map[k.id].recognition_mastery, 1) if k.id in mastery_map else 0.0,
                    "writing_mastery": round(mastery_map[k.id].writing_mastery, 1) if k.id in mastery_map else 0.0,
                    "recognition_attempts": mastery_map[k.id].recognition_attempts if k.id in mastery_map else 0,
                    "writing_attempts": mastery_map[k.id].writing_attempts if k.id in mastery_map else 0,
                },
            }
            for k in items
        ]
    }


class _N5StrokePoint(BaseModel):
    x: float
    y: float


class _N5DrawnStroke(BaseModel):
    points: list[_N5StrokePoint] = Field(default_factory=list)


class N5WritingEvaluateRequest(BaseModel):
    kanji_id: uuid.UUID
    strokes: list[_N5DrawnStroke] = Field(default_factory=list)
    canvas_size: float = Field(default=260.0, gt=0)
    self_passed: bool | None = None
    response_time_ms: int | None = None


@router.post("/kanji-kana/writing/evaluate")
def evaluate_n5_handwriting(
    payload: N5WritingEvaluateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Compare N5 learner strokes against verified KanjiVG stroke data and update writing mastery separately."""
    k = db.get(Kanji, payload.kanji_id)
    if not k:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Character not found.")

    sd = k.stroke_data if isinstance(k.stroke_data, dict) else None
    stroke_feedback: list[dict] = []
    passed = False
    score_pct = 0.0

    if sd and sd.get("is_verified") and sd.get("stroke_paths") and payload.strokes:
        ref_strokes = sd["stroke_paths"]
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

    m = db.scalar(
        select(UserKanjiMastery).where(
            UserKanjiMastery.user_id == current_user.id,
            UserKanjiMastery.kanji_id == k.id,
        )
    )
    if not m:
        m = UserKanjiMastery(user_id=current_user.id, kanji_id=k.id)
        db.add(m)
        db.flush()

    rev, delta = _upsert_review_item(
        db,
        user_id=current_user.id,
        item_type="kanji",
        item_id=k.id,
        item_label=k.character,
        item_sublabel=f"{k.meaning} ({k.romaji or k.onyomi or k.kunyomi or ''})",
        is_correct=passed,
        response_time_ms=payload.response_time_ms,
        confidence=4 if passed else 2,
    )
    m.writing_attempts += 1
    if passed:
        m.writing_correct += 1
    m.writing_mastery = round(max(0.0, min(100.0, m.writing_mastery + delta)), 1)
    m.last_reviewed_at = datetime.now(timezone.utc)

    db.add(StudySession(
        user_id=current_user.id,
        lesson_id=k.lesson_id,
        activity_type="kanji",
        duration_seconds=max(15, round((payload.response_time_ms or 20000) / 1000)),
        items_reviewed=1,
        accuracy_percent=score_pct,
        summary=f"GENKI I {k.script_type} writing: {k.character} ({score_pct}%)",
    ))
    db.commit()

    return {
        "kanji_id": str(k.id),
        "character": k.character,
        "passed": passed,
        "score_percent": score_pct,
        "expected_strokes": sd["stroke_count"] if sd else k.stroke_count,
        "drawn_strokes": len(payload.strokes),
        "stroke_feedback": stroke_feedback,
        "writing_mastery": m.writing_mastery,
        "recognition_mastery": m.recognition_mastery,
        "writing_score": m.writing_mastery,
        "recognition_score": m.recognition_mastery,
        "next_review_at": rev.next_review_at.isoformat(),
        "feedback": summary_msg,
    }


@router.post("/kanji-kana/practice")
def submit_kanji_practice(
    payload: KanjiPracticeSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    k = db.get(Kanji, payload.kanji_id)
    if not k:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Character not found.")

    m = db.scalar(
        select(UserKanjiMastery).where(
            UserKanjiMastery.user_id == current_user.id,
            UserKanjiMastery.kanji_id == k.id,
        )
    )
    if not m:
        m = UserKanjiMastery(user_id=current_user.id, kanji_id=k.id)
        db.add(m)
        db.flush()

    rev, delta = _upsert_review_item(
        db,
        user_id=current_user.id,
        item_type="kanji",
        item_id=k.id,
        item_label=k.character,
        item_sublabel=f"{k.meaning} ({k.romaji or k.onyomi or k.kunyomi or ''})",
        is_correct=payload.is_correct,
        response_time_ms=payload.response_time_ms,
        confidence=payload.confidence,
    )

    if payload.practice_type == "recognition":
        m.recognition_attempts += 1
        if payload.is_correct:
            m.recognition_correct += 1
        m.recognition_mastery = round(max(0.0, min(100.0, m.recognition_mastery + delta)), 1)
    else:
        m.writing_attempts += 1
        if payload.is_correct:
            m.writing_correct += 1
        m.writing_mastery = round(max(0.0, min(100.0, m.writing_mastery + delta)), 1)
    m.last_reviewed_at = datetime.now(timezone.utc)

    db.add(StudySession(
        user_id=current_user.id,
        lesson_id=k.lesson_id,
        activity_type="kanji",
        duration_seconds=30,
        items_reviewed=1,
        accuracy_percent=100.0 if payload.is_correct else 0.0,
        summary=f"{k.script_type.title()} {payload.practice_type}: {k.character}",
    ))
    db.commit()
    return {
        "kanji_id": str(k.id),
        "recognition_mastery": m.recognition_mastery,
        "writing_mastery": m.writing_mastery,
        "next_review_at": rev.next_review_at.isoformat(),
    }


# ---------------- PRACTICE CENTRE ----------------

@router.get("/exercises")
def list_exercises(
    lesson_id: uuid.UUID | None = Query(default=None),
    category: str | None = Query(default=None),
    source_origin: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Exercise).order_by(Exercise.created_at)
    if lesson_id:
        stmt = stmt.where(Exercise.lesson_id == lesson_id)
    if category:
        stmt = stmt.where(Exercise.exercise_category == category)
    if source_origin:
        stmt = stmt.where(Exercise.source_origin == source_origin)
    exercises = db.scalars(stmt).all()

    wb_vol = db.scalar(select(TextbookVolume).where(TextbookVolume.volume_type == "workbook"))
    return {
        "workbook_status": {
            "is_supplied": wb_vol.is_supplied if wb_vol else False,
            "status_note": wb_vol.status_note if wb_vol else "GENKI I Workbook PDF has not yet been supplied.",
        },
        "exercises": [
            {
                "id": str(ex.id),
                "lesson_id": str(ex.lesson_id) if ex.lesson_id else None,
                "title": ex.title,
                "description": ex.description,
                "exercise_category": ex.exercise_category,
                "source_origin": ex.source_origin,
                "book_page_label": ex.book_page_label,
                "difficulty": ex.difficulty,
                "is_assessment": ex.is_assessment,
                "questions": [
                    {
                        "id": str(q.id),
                        "order_index": q.order_index,
                        "question_type": q.question_type,
                        "prompt": q.prompt,
                        "prompt_jp": q.prompt_jp,
                        "options": q.options or [],
                        "concept_tag": q.concept_tag,
                        "book_page_label": q.book_page_label,
                    }
                    for q in ex.questions
                ],
            }
            for ex in exercises
        ],
    }


@router.post("/exercises/{exercise_id}/submit")
def submit_exercise_answer(
    exercise_id: uuid.UUID,
    payload: ExerciseAnswerSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ex = db.get(Exercise, exercise_id)
    if not ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Exercise not found.")
    q = db.get(ExerciseQuestion, payload.question_id)
    if not q or q.exercise_id != ex.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found in exercise.")

    result = grade_question_answer(q, payload.submitted_answer)
    attempt = ExerciseAttempt(
        user_id=current_user.id,
        exercise_id=ex.id,
        question_id=q.id,
        submitted_answer=payload.submitted_answer,
        is_correct=result.is_correct,
        score_percent=result.score_percent,
        response_time_ms=payload.response_time_ms,
        concept_tag=result.concept_tag,
        feedback=result.feedback,
    )
    db.add(attempt)

    # Update associated mastery + SRS schedule
    if q.vocabulary_id:
        vocab = db.get(Vocabulary, q.vocabulary_id)
        if vocab:
            _upsert_review_item(
                db, user_id=current_user.id, item_type="vocabulary", item_id=vocab.id,
                item_label=vocab.japanese_word, item_sublabel=vocab.english_meaning,
                is_correct=result.is_correct, response_time_ms=payload.response_time_ms,
            )
    elif q.grammar_point_id:
        gp = db.get(GrammarPoint, q.grammar_point_id)
        if gp:
            gm = db.scalar(
                select(UserGrammarMastery).where(
                    UserGrammarMastery.user_id == current_user.id,
                    UserGrammarMastery.grammar_point_id == gp.id,
                )
            )
            if not gm:
                gm = UserGrammarMastery(user_id=current_user.id, grammar_point_id=gp.id)
                db.add(gm)
                db.flush()
            _, delta = _upsert_review_item(
                db, user_id=current_user.id, item_type="grammar", item_id=gp.id,
                item_label=gp.pattern, item_sublabel=gp.meaning,
                is_correct=result.is_correct, response_time_ms=payload.response_time_ms,
            )
            gm.attempts += 1
            if result.is_correct:
                gm.correct_count += 1
            gm.mastery_score = round(max(0.0, min(100.0, gm.mastery_score + delta)), 1)
            gm.mastery_level = compute_mastery_level(gm.mastery_score, gm.attempts)

    if ex.lesson_id:
        _recalculate_lesson_mastery(db, current_user.id, ex.lesson_id)

    db.add(StudySession(
        user_id=current_user.id,
        lesson_id=ex.lesson_id,
        activity_type="practice",
        duration_seconds=max(15, round((payload.response_time_ms or 20000) / 1000)),
        items_reviewed=1,
        accuracy_percent=result.score_percent,
        summary=f"Practice: {ex.title}",
    ))
    db.commit()

    # Offer another similar question on the same concept when incorrect
    similar_question = None
    if not result.is_correct:
        sim = db.scalar(
            select(ExerciseQuestion).where(
                ExerciseQuestion.id != q.id,
                ExerciseQuestion.grammar_point_id == q.grammar_point_id if q.grammar_point_id else ExerciseQuestion.exercise_id == ex.id,
            )
        )
        if sim:
            similar_question = {
                "id": str(sim.id),
                "exercise_id": str(sim.exercise_id),
                "prompt": sim.prompt,
                "prompt_jp": sim.prompt_jp,
                "options": sim.options or [],
                "question_type": sim.question_type,
            }

    return {
        "attempt_id": str(attempt.id),
        "is_correct": result.is_correct,
        "score_percent": result.score_percent,
        "correct_answer": result.correct_answer,
        "explanation": result.explanation,
        "concept_tag": result.concept_tag,
        "feedback": result.feedback,
        "similar_question": similar_question,
    }


# ---------------- SMART REVISION ENGINE ----------------

@router.get("/revisions")
def get_revisions(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = today_start - timedelta(days=6)

    all_reviews = db.scalars(
        select(ReviewSchedule).where(ReviewSchedule.user_id == current_user.id).order_by(ReviewSchedule.next_review_at)
    ).all()

    def ser(r: ReviewSchedule) -> dict:
        return {
            "id": str(r.id),
            "item_type": r.item_type,
            "item_id": str(r.item_id),
            "item_label": r.item_label,
            "item_sublabel": r.item_sublabel,
            "ease_factor": r.ease_factor,
            "interval_days": r.interval_days,
            "repetitions": r.repetitions,
            "lapses": r.lapses,
            "next_review_at": r.next_review_at.isoformat(),
            "last_reviewed_at": r.last_reviewed_at.isoformat() if r.last_reviewed_at else None,
        }

    due_today = [ser(r) for r in all_reviews if r.next_review_at <= now]
    overdue = [ser(r) for r in all_reviews if r.next_review_at < today_start]
    difficult = [ser(r) for r in all_reviews if r.lapses >= 1 or r.ease_factor < 2.1]
    recently_mastered = [ser(r) for r in all_reviews if r.repetitions >= 3 and r.interval_days >= 6.0]
    weekly_completed = sum(1 for r in all_reviews if r.last_reviewed_at and r.last_reviewed_at >= week_start)

    return {
        "summary": {
            "total_tracked": len(all_reviews),
            "due_today_count": len(due_today),
            "overdue_count": len(overdue),
            "difficult_count": len(difficult),
            "recently_mastered_count": len(recently_mastered),
            "weekly_completed_count": weekly_completed,
        },
        "due_today": due_today,
        "overdue": overdue,
        "difficult": difficult,
        "recently_mastered": recently_mastered,
        "upcoming": [ser(r) for r in all_reviews if r.next_review_at > now][:15],
    }


@router.post("/revisions/submit")
def submit_revision(
    payload: ReviewSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rev = db.get(ReviewSchedule, payload.review_id)
    if not rev or rev.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Revision item not found.")

    updated, delta = _upsert_review_item(
        db,
        user_id=current_user.id,
        item_type=rev.item_type,
        item_id=rev.item_id,
        item_label=rev.item_label,
        item_sublabel=rev.item_sublabel,
        is_correct=payload.is_correct,
        response_time_ms=payload.response_time_ms,
        confidence=payload.confidence,
    )
    db.add(StudySession(
        user_id=current_user.id,
        activity_type="revision",
        duration_seconds=max(10, round((payload.response_time_ms or 12000) / 1000)),
        items_reviewed=1,
        accuracy_percent=100.0 if payload.is_correct else 0.0,
        summary=f"SRS Revision ({rev.item_type}): {rev.item_label}",
    ))
    db.commit()
    return {
        "review_id": str(updated.id),
        "ease_factor": updated.ease_factor,
        "interval_days": updated.interval_days,
        "repetitions": updated.repetitions,
        "lapses": updated.lapses,
        "next_review_at": updated.next_review_at.isoformat(),
    }


# ---------------- SPEAKING & LISTENING LAB ----------------

@router.get("/speaking-listening/assets")
def list_audio_and_prompts(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    assets = db.scalars(select(AudioAsset).order_by(AudioAsset.track_code)).all()
    prompts = [
        {
            "id": "sp-l1-intro",
            "lesson_number": 1,
            "level": "beginner",
            "prompt_en": "Introduce yourself politely (name, university/status, major).",
            "target_jp": "はじめまして。わたしはがくせいです。せんこうはにほんごです。よろしくおねがいします。",
            "book_ref": "GENKI I Lesson 1 (pp. 36–37)",
        },
        {
            "id": "sp-l1-time",
            "lesson_number": 1,
            "level": "beginner",
            "prompt_en": "Ask what time it is right now.",
            "target_jp": "いま なんじですか。",
            "book_ref": "GENKI I Lesson 1 (p. 42)",
        },
        {
            "id": "sp-l2-price",
            "lesson_number": 2,
            "level": "beginner",
            "prompt_en": "Ask a shop vendor how much this watch costs.",
            "target_jp": "すみません。このとけいはいくらですか。",
            "book_ref": "GENKI I Lesson 2 (pp. 56, 61)",
        },
        {
            "id": "sp-l2-restroom",
            "lesson_number": 2,
            "level": "beginner",
            "prompt_en": "Politely ask where the restroom is.",
            "target_jp": "すみません。トイレはどこですか。",
            "book_ref": "GENKI I Lesson 2 (p. 57)",
        },
    ]
    return {
        "official_audio_notice": "Official GENKI audio files have not been uploaded yet. Browser Japanese TTS is available for listening practice, and official audio assets can be attached by an authorised owner.",
        "pronunciation_notice": "Speech-to-text transcription checks lexical phrasing only and does NOT measure pitch accent or phonetic perfection.",
        "audio_assets": [
            {
                "id": str(a.id),
                "lesson_id": str(a.lesson_id) if a.lesson_id else None,
                "track_code": a.track_code,
                "title": a.title,
                "source_type": a.source_type,
                "transcript_jp": a.transcript_jp,
                "transcript_en": a.transcript_en,
            }
            for a in assets
        ],
        "speaking_prompts": prompts,
    }


@router.post("/speaking-listening/attempt")
def record_speaking_attempt(
    payload: SpeakingAttemptRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.learning_engine.grader import normalize_answer

    target_norm = normalize_answer(payload.prompt_jp)
    spoken_norm = normalize_answer(payload.transcript_jp)
    overlap = sum(1 for ch in set(target_norm) if ch in spoken_norm) / max(len(set(target_norm)), 1)
    lexical_match_pct = round(overlap * 100, 1)

    db.add(StudySession(
        user_id=current_user.id,
        lesson_id=payload.lesson_id,
        activity_type="speaking",
        duration_seconds=payload.duration_seconds,
        items_reviewed=1,
        accuracy_percent=lexical_match_pct,
        summary=f"Speaking practice ({lexical_match_pct}% transcript match)",
    ))
    db.commit()

    return {
        "transcript_jp": payload.transcript_jp,
        "target_jp": payload.prompt_jp,
        "lexical_match_percent": lexical_match_pct,
        "feedback": (
            f"Transcription lexical similarity: {lexical_match_pct}%. "
            "Note: Speech recognition confirms recognized words only—it cannot verify Japanese pitch accent or native-level pronunciation perfection. "
            "Compare your pacing aloud against slow TTS playback or ask AI Sensei (Correct Me) to review your sentence."
        ),
    }


# ---------------- STUDY PLANNER & SESSIONS ----------------

@router.get("/study-plan")
def get_study_plan(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    plan = db.scalar(select(StudyPlan).where(StudyPlan.user_id == current_user.id))
    if not plan:
        plan = StudyPlan(user_id=current_user.id)
        db.add(plan)
        db.commit()
        db.refresh(plan)
    due = db.scalar(
        select(func.count()).select_from(ReviewSchedule).where(
            ReviewSchedule.user_id == current_user.id,
            ReviewSchedule.next_review_at <= datetime.now(timezone.utc),
        )
    ) or 0
    return {
        "plan": {
            "daily_target_minutes": plan.daily_target_minutes,
            "study_days": plan.study_days,
            "target_jlpt_level": plan.target_jlpt_level,
            "current_lesson_number": plan.current_lesson_number,
            "priorities": plan.priorities,
            "vocab_minutes": plan.vocab_minutes,
            "lesson_minutes": plan.lesson_minutes,
            "grammar_minutes": plan.grammar_minutes,
            "exercise_minutes": plan.exercise_minutes,
            "listening_speaking_minutes": plan.listening_speaking_minutes,
        },
        "blocks": generate_daily_plan_blocks(plan, due),
    }


@router.put("/study-plan")
def update_study_plan(
    payload: StudyPlanUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    plan = db.scalar(select(StudyPlan).where(StudyPlan.user_id == current_user.id))
    if not plan:
        plan = StudyPlan(user_id=current_user.id)
        db.add(plan)
    for k, v in payload.model_dump(exclude_none=True).items():
        setattr(plan, k, v)
    # Sync total daily target with breakdown if breakdown fields were edited
    total_blocks = (
        plan.vocab_minutes
        + plan.lesson_minutes
        + plan.grammar_minutes
        + plan.exercise_minutes
        + plan.listening_speaking_minutes
    )
    if payload.daily_target_minutes is None and total_blocks > 0:
        plan.daily_target_minutes = total_blocks

    # Also keep UserPreference current lesson / JLPT in sync
    prefs = db.scalar(select(UserPreference).where(UserPreference.user_id == current_user.id))
    if prefs:
        if payload.current_lesson_number is not None:
            prefs.current_lesson_number = payload.current_lesson_number
        if payload.target_jlpt_level is not None:
            prefs.target_jlpt_level = payload.target_jlpt_level
        prefs.daily_goal_minutes = plan.daily_target_minutes

    db.commit()
    db.refresh(plan)
    return {"status": "updated", "daily_target_minutes": plan.daily_target_minutes, "blocks": generate_daily_plan_blocks(plan)}


@router.post("/study-sessions", status_code=status.HTTP_201_CREATED)
def log_study_session(
    payload: StudySessionCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = StudySession(
        user_id=current_user.id,
        lesson_id=payload.lesson_id,
        activity_type=payload.activity_type,
        duration_seconds=payload.duration_seconds,
        items_reviewed=payload.items_reviewed,
        accuracy_percent=payload.accuracy_percent,
        summary=payload.summary,
        ended_at=datetime.now(timezone.utc),
    )
    db.add(s)
    db.commit()
    db.refresh(s)
    return {"id": str(s.id), "status": "logged"}
