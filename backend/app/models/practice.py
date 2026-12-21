from datetime import datetime, timezone
import uuid

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Exercise(Base):
    __tablename__ = "exercises"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lesson_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("lessons.id", ondelete="SET NULL"), index=True, nullable=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    exercise_category: Mapped[str] = mapped_column(
        String(48), index=True, nullable=False
    )  # vocabulary | grammar | reading | listening | writing | kanji | mixed | assessment
    source_origin: Mapped[str] = mapped_column(
        String(32), default="textbook_linked", index=True, nullable=False
    )  # textbook_linked | ai_generated | workbook_imported
    book_page_label: Mapped[str | None] = mapped_column(String(32))
    pdf_page_number: Mapped[int | None] = mapped_column(Integer)
    difficulty: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_assessment: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), default="verified", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    questions: Mapped[list["ExerciseQuestion"]] = relationship(
        back_populates="exercise", cascade="all, delete-orphan", order_by="ExerciseQuestion.order_index"
    )


class ExerciseQuestion(Base):
    __tablename__ = "exercise_questions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    exercise_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("exercises.id", ondelete="CASCADE"), index=True, nullable=False
    )
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    question_type: Mapped[str] = mapped_column(
        String(48), nullable=False
    )  # multiple_choice | fill_blank | matching | rearrange | translation | listening | reading | vocab_recall | grammar_apply | kanji_recognition | writing
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    prompt_jp: Mapped[str | None] = mapped_column(Text)
    options: Mapped[list | None] = mapped_column(JSONB)  # choices or tokens to rearrange or pairs
    correct_answer: Mapped[str] = mapped_column(Text, nullable=False)
    accepted_answers: Mapped[list | None] = mapped_column(JSONB)  # alternative valid strings
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    concept_tag: Mapped[str | None] = mapped_column(String(120), index=True)
    vocabulary_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("vocabulary.id", ondelete="SET NULL"))
    grammar_point_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("grammar_points.id", ondelete="SET NULL"))
    kanji_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("kanji.id", ondelete="SET NULL"))
    book_page_label: Mapped[str | None] = mapped_column(String(32))

    exercise: Mapped["Exercise"] = relationship(back_populates="questions")


class ExerciseAttempt(Base):
    __tablename__ = "exercise_attempts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    exercise_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("exercises.id", ondelete="CASCADE"), index=True, nullable=False
    )
    question_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("exercise_questions.id", ondelete="SET NULL"), nullable=True
    )
    submitted_answer: Mapped[str] = mapped_column(Text, nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    score_percent: Mapped[float] = mapped_column(Float, nullable=False)
    response_time_ms: Mapped[int | None] = mapped_column(Integer)
    concept_tag: Mapped[str | None] = mapped_column(String(120), index=True)
    feedback: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True, nullable=False)
