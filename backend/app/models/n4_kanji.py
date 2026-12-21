from datetime import datetime, timezone
import uuid

from pgvector.sqlalchemy import Vector
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.textbook import EMBEDDING_DIM


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class KanjiCourse(Base):
    __tablename__ = "kanji_courses"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    jlpt_level: Mapped[str] = mapped_column(String(16), default="N4", nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    textbooks: Mapped[list["KanjiTextbook"]] = relationship(back_populates="course", cascade="all, delete-orphan")


class KanjiTextbook(Base):
    __tablename__ = "kanji_textbooks"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    course_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("kanji_courses.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    edition: Mapped[str] = mapped_column(String(64), default="Third Edition", nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, nullable=False)
    has_text_layer: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    pdf_metadata: Mapped[dict | None] = mapped_column(JSONB)
    extraction_status: Mapped[str] = mapped_column(String(32), default="inspected", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    course: Mapped["KanjiCourse"] = relationship(back_populates="textbooks")
    lessons: Mapped[list["KanjiLesson"]] = relationship(
        back_populates="textbook", cascade="all, delete-orphan", order_by="KanjiLesson.lesson_number"
    )
    pages: Mapped[list["KanjiTextbookPage"]] = relationship(back_populates="textbook", cascade="all, delete-orphan")


class KanjiLesson(Base):
    __tablename__ = "kanji_lessons"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    textbook_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("kanji_textbooks.id", ondelete="CASCADE"), index=True, nullable=False
    )
    lesson_number: Mapped[int] = mapped_column(Integer, nullable=False)  # GENKI II Lessons 13..23
    chapter_label: Mapped[str] = mapped_column(String(64), nullable=False)  # e.g. "Lesson 13 (R&W)"
    title_en: Mapped[str] = mapped_column(String(255), nullable=False)
    title_jp: Mapped[str | None] = mapped_column(String(255))
    kanji_number_start: Mapped[int | None] = mapped_column(Integer)
    kanji_number_end: Mapped[int | None] = mapped_column(Integer)
    pdf_page_start: Mapped[int] = mapped_column(Integer, nullable=False)
    pdf_page_end: Mapped[int] = mapped_column(Integer, nullable=False)
    book_page_start: Mapped[int | None] = mapped_column(Integer)
    book_page_end: Mapped[int | None] = mapped_column(Integer)
    reading_passage_title: Mapped[str | None] = mapped_column(String(255))
    reading_passage_jp: Mapped[str | None] = mapped_column(Text)
    reading_passage_en: Mapped[str | None] = mapped_column(Text)
    verification_status: Mapped[str] = mapped_column(String(32), default="needs_verification", index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    textbook: Mapped["KanjiTextbook"] = relationship(back_populates="lessons")
    characters: Mapped[list["KanjiCharacter"]] = relationship(
        back_populates="lesson", cascade="all, delete-orphan", order_by="KanjiCharacter.kanji_number"
    )
    exercises: Mapped[list["KanjiExercise"]] = relationship(back_populates="lesson", cascade="all, delete-orphan")


class KanjiTextbookPage(Base):
    __tablename__ = "kanji_textbook_pages"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    textbook_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("kanji_textbooks.id", ondelete="CASCADE"), index=True, nullable=False
    )
    lesson_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("kanji_lessons.id", ondelete="SET NULL"), index=True, nullable=True
    )
    pdf_page_number: Mapped[int] = mapped_column(Integer, nullable=False)
    book_page_label: Mapped[str | None] = mapped_column(String(32))
    page_role: Mapped[str] = mapped_column(String(32), default="kanji_chart", nullable=False)  # kanji_chart | reading | practice | index
    image_path: Mapped[str | None] = mapped_column(String(512))
    ocr_engine: Mapped[str | None] = mapped_column(String(40))
    ocr_text: Mapped[str | None] = mapped_column(Text)
    ocr_confidence: Mapped[float | None] = mapped_column(Float)
    verification_status: Mapped[str] = mapped_column(String(32), default="unprocessed", index=True, nullable=False)
    flagged_notes: Mapped[str | None] = mapped_column(Text)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    textbook: Mapped["KanjiTextbook"] = relationship(back_populates="pages")

    __table_args__ = (
        Index("ix_kanji_tb_pages_unique", "textbook_id", "pdf_page_number", unique=True),
    )


class KanjiCharacter(Base):
    __tablename__ = "kanji_characters"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lesson_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("kanji_lessons.id", ondelete="CASCADE"), index=True, nullable=False
    )
    source_textbook_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("kanji_textbooks.id", ondelete="CASCADE"), index=True, nullable=False
    )
    kanji_number: Mapped[int] = mapped_column(Integer, index=True, nullable=False)  # GENKI II 146..317
    character: Mapped[str] = mapped_column(String(8), unique=True, index=True, nullable=False)
    meaning_en: Mapped[str] = mapped_column(String(255), nullable=False)
    onyomi: Mapped[str | None] = mapped_column(String(160))
    kunyomi: Mapped[str | None] = mapped_column(String(160))
    hiragana_reading: Mapped[str | None] = mapped_column(String(160))
    stroke_count: Mapped[int | None] = mapped_column(Integer)
    difficulty: Mapped[int] = mapped_column(Integer, default=2, nullable=False)  # 1-5
    pdf_page_number: Mapped[int] = mapped_column(Integer, nullable=False)
    book_page_label: Mapped[str] = mapped_column(String(32), nullable=False)
    ocr_confidence: Mapped[float | None] = mapped_column(Float)
    verification_status: Mapped[str] = mapped_column(String(32), default="verified", index=True, nullable=False)
    ocr_notes: Mapped[str | None] = mapped_column(Text)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    lesson: Mapped["KanjiLesson"] = relationship(back_populates="characters")
    readings: Mapped[list["KanjiReading"]] = relationship(back_populates="kanji", cascade="all, delete-orphan")
    vocabulary: Mapped[list["KanjiVocabulary"]] = relationship(back_populates="kanji", cascade="all, delete-orphan")
    examples: Mapped[list["KanjiExample"]] = relationship(back_populates="kanji", cascade="all, delete-orphan")
    stroke_data: Mapped["KanjiStrokeData | None"] = relationship(
        back_populates="kanji", uselist=False, cascade="all, delete-orphan"
    )


class KanjiReading(Base):
    __tablename__ = "kanji_readings"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    kanji_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("kanji_characters.id", ondelete="CASCADE"), index=True, nullable=False
    )
    reading_type: Mapped[str] = mapped_column(String(16), nullable=False)  # onyomi | kunyomi
    reading_kana: Mapped[str] = mapped_column(String(64), nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    book_page_label: Mapped[str | None] = mapped_column(String(32))

    kanji: Mapped["KanjiCharacter"] = relationship(back_populates="readings")


class KanjiVocabulary(Base):
    __tablename__ = "kanji_vocabulary"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    kanji_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("kanji_characters.id", ondelete="CASCADE"), index=True, nullable=False
    )
    lesson_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("kanji_lessons.id", ondelete="CASCADE"), index=True, nullable=False
    )
    japanese_word: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    kanji_form: Mapped[str] = mapped_column(String(120), nullable=False)
    hiragana_reading: Mapped[str] = mapped_column(String(120), nullable=False)
    english_meaning: Mapped[str] = mapped_column(String(255), nullable=False)
    part_of_speech: Mapped[str] = mapped_column(String(64), default="noun", nullable=False)
    is_highlighted_core: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    example_sentence_jp: Mapped[str | None] = mapped_column(Text)
    example_sentence_en: Mapped[str | None] = mapped_column(Text)
    content_origin: Mapped[str] = mapped_column(String(32), default="textbook", nullable=False)  # textbook | ai_supplementary
    pdf_page_number: Mapped[int | None] = mapped_column(Integer)
    book_page_label: Mapped[str | None] = mapped_column(String(32))
    verification_status: Mapped[str] = mapped_column(String(32), default="verified", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    kanji: Mapped["KanjiCharacter"] = relationship(back_populates="vocabulary")


class KanjiExample(Base):
    __tablename__ = "kanji_examples"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    kanji_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("kanji_characters.id", ondelete="CASCADE"), index=True, nullable=False
    )
    sentence_jp: Mapped[str] = mapped_column(Text, nullable=False)
    sentence_reading: Mapped[str | None] = mapped_column(Text)
    sentence_en: Mapped[str] = mapped_column(Text, nullable=False)
    content_origin: Mapped[str] = mapped_column(String(32), default="textbook", nullable=False)  # textbook | ai_supplementary
    book_page_label: Mapped[str | None] = mapped_column(String(32))
    pdf_page_number: Mapped[int | None] = mapped_column(Integer)
    verification_status: Mapped[str] = mapped_column(String(32), default="verified", nullable=False)

    kanji: Mapped["KanjiCharacter"] = relationship(back_populates="examples")


class KanjiStrokeData(Base):
    __tablename__ = "kanji_stroke_data"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    kanji_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("kanji_characters.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    stroke_count: Mapped[int] = mapped_column(Integer, nullable=False)
    view_box: Mapped[str] = mapped_column(String(32), default="0 0 109 109", nullable=False)
    stroke_paths: Mapped[list] = mapped_column(JSONB, nullable=False)  # [{index, d, start_x, start_y, end_x, end_y}]
    source_name: Mapped[str] = mapped_column(String(120), default="KanjiVG (CC BY-SA 3.0)", nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(255))
    is_verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    kanji: Mapped["KanjiCharacter"] = relationship(back_populates="stroke_data")


class KanjiExercise(Base):
    __tablename__ = "kanji_exercises"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lesson_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("kanji_lessons.id", ondelete="CASCADE"), index=True, nullable=False
    )
    exercise_type: Mapped[str] = mapped_column(
        String(48), nullable=False
    )  # reading | writing | sentence_completion | textbook_reading | mixed
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    instructions: Mapped[str | None] = mapped_column(Text)
    questions: Mapped[list] = mapped_column(JSONB, nullable=False)  # [{prompt, prompt_jp, options, answer, explanation, kanji_char, book_page}]
    content_origin: Mapped[str] = mapped_column(String(32), default="textbook", nullable=False)
    book_page_label: Mapped[str | None] = mapped_column(String(32))
    pdf_page_number: Mapped[int | None] = mapped_column(Integer)
    verification_status: Mapped[str] = mapped_column(String(32), default="verified", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    lesson: Mapped["KanjiLesson"] = relationship(back_populates="exercises")


class KanjiQuizAttempt(Base):
    __tablename__ = "kanji_quiz_attempts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    kanji_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("kanji_characters.id", ondelete="SET NULL"), index=True, nullable=True
    )
    lesson_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("kanji_lessons.id", ondelete="SET NULL"), index=True, nullable=True
    )
    quiz_type: Mapped[str] = mapped_column(
        String(40), index=True, nullable=False
    )  # recognition | reading | meaning | vocabulary | sentence_completion | listening | writing | timed | mixed
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    submitted_answer: Mapped[str] = mapped_column(Text, nullable=False)
    expected_answer: Mapped[str] = mapped_column(Text, nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    response_time_ms: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True, nullable=False)


class UserKanjiProgress(Base):
    """Independent JLPT N4 Kanji progress per user — strictly separate from GENKI I N5 progress."""
    __tablename__ = "user_kanji_progress"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    kanji_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("kanji_characters.id", ondelete="CASCADE"), index=True, nullable=False
    )
    status: Mapped[str] = mapped_column(String(24), default="new", index=True, nullable=False)  # new | learning | familiar | mastered
    recognition_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    meaning_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    onyomi_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    kunyomi_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    vocabulary_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    reading_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    writing_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    overall_mastery: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    correct_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    writing_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    writing_correct: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    needs_practice: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    self_marked_known: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)  # Never auto-grants mastery!
    last_studied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    __table_args__ = (
        Index("ix_user_n4_kanji_progress_unique", "user_id", "kanji_id", unique=True),
    )


class UserKanjiBookmark(Base):
    __tablename__ = "user_kanji_bookmarks"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    kanji_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("kanji_characters.id", ondelete="CASCADE"), index=True, nullable=False
    )
    list_name: Mapped[str] = mapped_column(String(120), default="Saved Kanji", nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (
        Index("ix_user_n4_kanji_bookmark_unique", "user_id", "kanji_id", "list_name", unique=True),
    )


class KanjiReviewSchedule(Base):
    __tablename__ = "kanji_review_schedule"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    kanji_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("kanji_characters.id", ondelete="CASCADE"), index=True, nullable=False
    )
    skill_dimension: Mapped[str] = mapped_column(
        String(32), default="recognition", index=True, nullable=False
    )  # recognition | meaning | onyomi | kunyomi | vocabulary | reading | writing
    ease_factor: Mapped[float] = mapped_column(Float, default=2.5, nullable=False)
    interval_days: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    repetitions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    lapses: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_quality: Mapped[int | None] = mapped_column(Integer)
    last_response_time_ms: Mapped[int | None] = mapped_column(Integer)
    next_review_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True, nullable=False)
    last_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    __table_args__ = (
        Index("ix_n4_kanji_review_unique", "user_id", "kanji_id", "skill_dimension", unique=True),
    )


class KanjiStudySession(Base):
    __tablename__ = "kanji_study_sessions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    lesson_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("kanji_lessons.id", ondelete="SET NULL"), nullable=True
    )
    activity_type: Mapped[str] = mapped_column(
        String(40), index=True, nullable=False
    )  # learn | vocabulary | stroke_practice | reading | writing | quiz | revision | ai_sensei
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    items_studied: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    accuracy_percent: Mapped[float | None] = mapped_column(Float)
    summary: Mapped[str | None] = mapped_column(String(255))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True, nullable=False)
