from datetime import datetime, timezone
import uuid

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Vocabulary(Base):
    __tablename__ = "vocabulary"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lesson_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("lessons.id", ondelete="CASCADE"), index=True, nullable=False
    )
    japanese_word: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    kana_reading: Mapped[str] = mapped_column(String(120), nullable=False)
    kanji_form: Mapped[str | None] = mapped_column(String(120))
    romaji: Mapped[str | None] = mapped_column(String(160))
    english_meaning: Mapped[str] = mapped_column(String(255), nullable=False)
    part_of_speech: Mapped[str] = mapped_column(String(64), default="noun", nullable=False)
    category: Mapped[str | None] = mapped_column(String(80))  # e.g., School, Person, Time, Words that go with...
    appears_in_dialogue: Mapped[bool] = mapped_column(default=False, nullable=False)
    example_sentence_jp: Mapped[str | None] = mapped_column(Text)
    example_sentence_en: Mapped[str | None] = mapped_column(Text)
    example_origin: Mapped[str] = mapped_column(String(32), default="textbook", nullable=False)  # textbook | ai_explanation
    difficulty: Mapped[int] = mapped_column(Integer, default=1, nullable=False)  # 1-5
    pdf_page_number: Mapped[int | None] = mapped_column(Integer)
    book_page_label: Mapped[str | None] = mapped_column(String(32))
    ocr_confidence: Mapped[float | None] = mapped_column(Float)
    verification_status: Mapped[str] = mapped_column(String(32), default="needs_verification", index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class GrammarPoint(Base):
    __tablename__ = "grammar_points"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lesson_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("lessons.id", ondelete="CASCADE"), index=True, nullable=False
    )
    grammar_number: Mapped[str | None] = mapped_column(String(16))  # e.g. "1", "2", "3"
    pattern: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    meaning: Mapped[str] = mapped_column(String(255), nullable=False)
    formation: Mapped[str | None] = mapped_column(Text)
    usage_notes: Mapped[str] = mapped_column(Text, nullable=False)
    ai_simplified_explanation: Mapped[str | None] = mapped_column(Text)
    textbook_examples: Mapped[list | None] = mapped_column(JSONB)  # [{jp, reading, romaji, en, book_page}]
    common_mistakes: Mapped[list | None] = mapped_column(JSONB)  # [{mistake, correction, explanation, origin}]
    related_patterns: Mapped[list | None] = mapped_column(JSONB)  # [pattern strings or comparison keys]
    comparison_group: Mapped[str | None] = mapped_column(String(64), index=True)  # e.g. "wa_vs_ga", "ni_vs_de", "arimasu_vs_imasu"
    pdf_page_start: Mapped[int | None] = mapped_column(Integer)
    pdf_page_end: Mapped[int | None] = mapped_column(Integer)
    book_page_start: Mapped[str | None] = mapped_column(String(32))
    book_page_end: Mapped[str | None] = mapped_column(String(32))
    ocr_confidence: Mapped[float | None] = mapped_column(Float)
    verification_status: Mapped[str] = mapped_column(String(32), default="needs_verification", index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Kanji(Base):
    __tablename__ = "kanji"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lesson_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("lessons.id", ondelete="SET NULL"), index=True, nullable=True
    )
    character: Mapped[str] = mapped_column(String(8), unique=True, index=True, nullable=False)
    script_type: Mapped[str] = mapped_column(String(16), default="kanji", index=True, nullable=False)  # hiragana | katakana | kanji
    onyomi: Mapped[str | None] = mapped_column(String(120))
    kunyomi: Mapped[str | None] = mapped_column(String(120))
    romaji: Mapped[str | None] = mapped_column(String(32))
    meaning: Mapped[str] = mapped_column(String(255), nullable=False)
    stroke_count: Mapped[int | None] = mapped_column(Integer)
    stroke_order_source: Mapped[str | None] = mapped_column(String(120))  # null if no verified stroke SVG data
    stroke_data: Mapped[dict | None] = mapped_column(JSONB)  # verified KanjiVG SVG stroke paths
    vocabulary_examples: Mapped[list | None] = mapped_column(JSONB)  # [{word, reading, meaning}]
    pdf_page_number: Mapped[int | None] = mapped_column(Integer)
    book_page_label: Mapped[str | None] = mapped_column(String(32))
    verification_status: Mapped[str] = mapped_column(String(32), default="verified", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Dialogue(Base):
    __tablename__ = "dialogues"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lesson_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("lessons.id", ondelete="CASCADE"), index=True, nullable=False
    )
    part_label: Mapped[str] = mapped_column(String(32), default="I", nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    context_en: Mapped[str | None] = mapped_column(Text)
    audio_track_ref: Mapped[str | None] = mapped_column(String(64))  # e.g. "K01-01/02" from GENKI page
    lines: Mapped[list] = mapped_column(JSONB, nullable=False)  # [{speaker, speaker_en, jp, reading, romaji, en}]
    pdf_page_number: Mapped[int | None] = mapped_column(Integer)
    book_page_label: Mapped[str | None] = mapped_column(String(32))
    verification_status: Mapped[str] = mapped_column(String(32), default="needs_verification", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AudioAsset(Base):
    __tablename__ = "audio_assets"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lesson_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("lessons.id", ondelete="SET NULL"), index=True, nullable=True
    )
    uploaded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    track_code: Mapped[str | None] = mapped_column(String(64), index=True)  # e.g. K01-01/02
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    source_type: Mapped[str] = mapped_column(
        String(32), default="awaiting_official_audio", nullable=False
    )  # official_user_upload | tts_generated | awaiting_official_audio
    storage_path: Mapped[str | None] = mapped_column(String(512))
    transcript_jp: Mapped[str | None] = mapped_column(Text)
    transcript_en: Mapped[str | None] = mapped_column(Text)
    duration_seconds: Mapped[float | None] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
