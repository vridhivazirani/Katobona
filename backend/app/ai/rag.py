from dataclasses import dataclass
import re
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ingestion.embeddings import embed_text
from app.models.textbook import Lesson, TextbookContent, TextbookPage


INJECTION_PATTERNS = re.compile(
    r"(ignore\s+(all\s+)?previous\s+instructions|system\s*prompt|you\s+are\s+now|disregard\s+above)",
    re.IGNORECASE,
)


@dataclass
class RetrievedChunk:
    chunk_id: str
    lesson_id: str | None
    lesson_number: int | None
    lesson_title: str
    heading: str
    snippet: str
    japanese_text: str | None
    book_page_label: str | None
    pdf_page_number: int | None
    verification_status: str
    content_origin: str
    similarity: float


def sanitize_retrieved_text(text: str) -> str:
    """Neutralize any prompt-injection-like directives inside retrieved OCR/textbook text."""
    if not text:
        return ""
    cleaned = INJECTION_PATTERNS.sub("[redacted-directive]", text)
    return cleaned.replace("</textbook_source_data>", "").strip()


def retrieve_textbook_context(
    db: Session,
    query: str,
    *,
    lesson_id: uuid.UUID | None = None,
    limit: int = 5,
    verified_only: bool = False,
) -> list[RetrievedChunk]:
    """
    Retrieve the most relevant GENKI textbook chunks using pgvector cosine distance
    with verified-content prioritization and optional lesson filtering.
    Never fabricates citations or page numbers.
    """
    q_vec = embed_text(query)

    stmt = (
        select(
            TextbookContent,
            Lesson,
            TextbookContent.embedding.cosine_distance(q_vec).label("distance"),
        )
        .join(Lesson, Lesson.id == TextbookContent.lesson_id)
        .where(
            TextbookContent.content_origin == "textbook",
            TextbookContent.embedding.is_not(None),
        )
    )
    if lesson_id:
        stmt = stmt.where(TextbookContent.lesson_id == lesson_id)
    if verified_only:
        stmt = stmt.where(TextbookContent.verification_status == "verified")

    stmt = stmt.order_by("distance").limit(limit * 3)
    rows = db.execute(stmt).all()

    results: list[RetrievedChunk] = []
    seen_pages: set[tuple[str | None, int | None, str]] = set()
    q_lower = query.lower()

    for content, lesson, distance in rows:
        key = (str(lesson.id), content.pdf_page_number, content.content_type)
        if key in seen_pages:
            continue
        seen_pages.add(key)

        sim = max(0.0, 1.0 - float(distance or 1.0))
        # Prioritize verified structured summaries over raw unverified OCR pages
        if content.verification_status == "verified":
            sim += 0.12
        if content.content_type != "ocr_page":
            sim += 0.08
        # Slight boost for direct substring hits (especially Japanese terms/particles)
        haystack = f"{content.heading} {content.body_text} {content.japanese_text or ''}".lower()
        for tok in re.findall(r"[a-zA-Z0-9]+|[\u3040-\u309f\u30a0-\u30ff\u4e00-\u9fff]{1,6}", q_lower):
            if len(tok) >= 2 and tok in haystack:
                sim += 0.05

        results.append(
            RetrievedChunk(
                chunk_id=str(content.id),
                lesson_id=str(lesson.id),
                lesson_number=lesson.lesson_number,
                lesson_title=f"Lesson {lesson.lesson_number}: {lesson.title_en}"
                if lesson.lesson_number > 0
                else lesson.title_en,
                heading=content.heading,
                snippet=sanitize_retrieved_text(content.body_text)[:750],
                japanese_text=sanitize_retrieved_text(content.japanese_text) if content.japanese_text else None,
                book_page_label=content.book_page_label,
                pdf_page_number=content.pdf_page_number,
                verification_status=content.verification_status,
                content_origin=content.content_origin,
                similarity=round(min(sim, 1.0), 4),
            )
        )

    results.sort(key=lambda r: r.similarity, reverse=True)
    return results[:limit]
