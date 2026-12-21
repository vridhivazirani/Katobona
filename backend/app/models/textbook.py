from datetime import datetime, timezone
import uuid

from pgvector.sqlalchemy import Vector
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


EMBEDDING_DIM = 384


class Textbook(Base):
    __tablename__ = "textbooks"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    japanese_title: Mapped[str | None] = mapped_column(String(255))
    edition: Mapped[str] = mapped_column(String(64), nullable=False)
    authors: Mapped[str | None] = mapped_column(String(500))
    publisher: Mapped[str | None] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    volumes: Mapped[list["TextbookVolume"]] = relationship(
        back_populates="textbook", cascade="all, delete-orphan"
    )


class TextbookVolume(Base):
    __tablename__ = "textbook_volumes"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    textbook_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("textbooks.id", ondelete="CASCADE"), index=True, nullable=False
    )
    volume_number: Mapped[int] = mapped_column(Integer, nullable=False)
    volume_type: Mapped[str] = mapped_column(String(32), default="textbook", nullable=False)  # textbook | workbook
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    is_supplied: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status_note: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    textbook: Mapped["Textbook"] = relationship(back_populates="volumes")
    files: Mapped[list["TextbookFile"]] = relationship(back_populates="volume", cascade="all, delete-orphan")
    lessons: Mapped[list["Lesson"]] = relationship(back_populates="volume", cascade="all, delete-orphan")


class TextbookFile(Base):
    __tablename__ = "textbook_files"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    volume_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("textbook_volumes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    uploaded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, nullable=False)
    has_text_layer: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    pdf_metadata: Mapped[dict | None] = mapped_column(JSONB)
    toc_entries: Mapped[list | None] = mapped_column(JSONB)
    ingestion_status: Mapped[str] = mapped_column(String(32), default="inspected", nullable=False)
    is_private: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    volume: Mapped["TextbookVolume"] = relationship(back_populates="files")
    pages: Mapped[list["TextbookPage"]] = relationship(back_populates="textbook_file", cascade="all, delete-orphan")


class TextbookPage(Base):
    __tablename__ = "textbook_pages"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    textbook_file_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("textbook_files.id", ondelete="CASCADE"), index=True, nullable=False
    )
    lesson_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("lessons.id", ondelete="SET NULL"), index=True, nullable=True
    )
    pdf_page_number: Mapped[int] = mapped_column(Integer, nullable=False)  # 1-indexed PDF page
    book_page_label: Mapped[str | None] = mapped_column(String(32))  # Printed page number e.g. "36", "296"
    section_hint: Mapped[str | None] = mapped_column(String(120))
    image_path: Mapped[str | None] = mapped_column(String(512))
    ocr_engine: Mapped[str | None] = mapped_column(String(40))
    ocr_text: Mapped[str | None] = mapped_column(Text)
    ocr_blocks: Mapped[list | None] = mapped_column(JSONB)
    ocr_confidence: Mapped[float | None] = mapped_column(Float)
    verification_status: Mapped[str] = mapped_column(
        String(32), default="unprocessed", index=True, nullable=False
    )  # unprocessed | needs_verification | verified | flagged
    verification_notes: Mapped[str | None] = mapped_column(Text)
    verified_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    textbook_file: Mapped["TextbookFile"] = relationship(back_populates="pages")
    lesson: Mapped["Lesson | None"] = relationship(back_populates="pages")

    __table_args__ = (
        Index("ix_textbook_pages_file_pdf_page", "textbook_file_id", "pdf_page_number", unique=True),
    )


class Lesson(Base):
    __tablename__ = "lessons"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    volume_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("textbook_volumes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    lesson_number: Mapped[int] = mapped_column(Integer, nullable=False)  # 0 for intro/greetings, 1..12
    track: Mapped[str] = mapped_column(
        String(40), default="conversation_grammar", nullable=False
    )  # front_matter | conversation_grammar | reading_writing | appendix
    title_en: Mapped[str] = mapped_column(String(255), nullable=False)
    title_jp: Mapped[str | None] = mapped_column(String(255))
    overview: Mapped[str | None] = mapped_column(Text)
    learning_objectives: Mapped[list | None] = mapped_column(JSONB)
    pdf_page_start: Mapped[int] = mapped_column(Integer, nullable=False)
    pdf_page_end: Mapped[int] = mapped_column(Integer, nullable=False)
    book_page_start: Mapped[int | None] = mapped_column(Integer)
    book_page_end: Mapped[int | None] = mapped_column(Integer)
    verification_status: Mapped[str] = mapped_column(
        String(32), default="indexed_only", index=True, nullable=False
    )  # indexed_only | ocr_extracted | needs_verification | verified
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    volume: Mapped["TextbookVolume"] = relationship(back_populates="lessons")
    sections: Mapped[list["LessonSection"]] = relationship(
        back_populates="lesson", cascade="all, delete-orphan", order_by="LessonSection.order_index"
    )
    pages: Mapped[list["TextbookPage"]] = relationship(back_populates="lesson")
    contents: Mapped[list["TextbookContent"]] = relationship(
        back_populates="lesson", cascade="all, delete-orphan"
    )


class LessonSection(Base):
    __tablename__ = "lesson_sections"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lesson_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("lessons.id", ondelete="CASCADE"), index=True, nullable=False
    )
    section_type: Mapped[str] = mapped_column(
        String(48), nullable=False
    )  # overview | dialogue | vocabulary | grammar | practice | culture_note | reading | writing | kana_kanji | listening | assessment
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    japanese_title: Mapped[str | None] = mapped_column(String(255))
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    pdf_page_start: Mapped[int | None] = mapped_column(Integer)
    pdf_page_end: Mapped[int | None] = mapped_column(Integer)
    book_page_start: Mapped[int | None] = mapped_column(Integer)
    book_page_end: Mapped[int | None] = mapped_column(Integer)
    summary: Mapped[str | None] = mapped_column(Text)
    verification_status: Mapped[str] = mapped_column(String(32), default="needs_verification", nullable=False)

    lesson: Mapped["Lesson"] = relationship(back_populates="sections")


class TextbookContent(Base):
    __tablename__ = "textbook_content"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lesson_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("lessons.id", ondelete="CASCADE"), index=True, nullable=False
    )
    section_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("lesson_sections.id", ondelete="SET NULL"), index=True, nullable=True
    )
    source_file_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("textbook_files.id", ondelete="SET NULL"), nullable=True
    )
    content_origin: Mapped[str] = mapped_column(
        String(32), default="textbook", index=True, nullable=False
    )  # textbook | ai_explanation | ai_practice
    content_type: Mapped[str] = mapped_column(String(48), nullable=False)
    heading: Mapped[str] = mapped_column(String(255), nullable=False)
    body_text: Mapped[str] = mapped_column(Text, nullable=False)
    japanese_text: Mapped[str | None] = mapped_column(Text)
    pdf_page_number: Mapped[int | None] = mapped_column(Integer)
    book_page_label: Mapped[str | None] = mapped_column(String(32))
    ocr_confidence: Mapped[float | None] = mapped_column(Float)
    verification_status: Mapped[str] = mapped_column(
        String(32), default="needs_verification", index=True, nullable=False
    )  # needs_verification | verified | flagged
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    lesson: Mapped["Lesson"] = relationship(back_populates="contents")
