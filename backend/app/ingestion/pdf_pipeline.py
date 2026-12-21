from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import re
import uuid

import pymupdf
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import logger
from app.ingestion.embeddings import embed_text
from app.ingestion.ocr_engine import OCRPageOutput, ensure_vision_binary, run_ocr_on_image
from app.models.textbook import (
    Lesson,
    LessonSection,
    Textbook,
    TextbookContent,
    TextbookFile,
    TextbookPage,
    TextbookVolume,
)


BOOK_PAGE_HEADER_RE = re.compile(r"^(\d{1,3})\s*[▶►▸\-–—·]\s*(.+)$")
BOOK_PAGE_TAIL_RE = re.compile(r"^(.+?)\s*[◀◄◂▶►]\s*(\d{1,3})$")
LESSON_TITLE_RE = re.compile(r"^Lesson\s+(\d+)\s*:\s*(.+)$", re.IGNORECASE)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_book_page_label(ocr_text: str) -> tuple[str | None, str | None]:
    """Extract printed GENKI page number and running header from the top lines of OCR output."""
    if not ocr_text:
        return None, None
    for line in ocr_text.splitlines()[:5]:
        m = BOOK_PAGE_HEADER_RE.match(line.strip())
        if m:
            return m.group(1), m.group(2).strip()
        m2 = BOOK_PAGE_TAIL_RE.match(line.strip())
        if m2:
            return m2.group(2), m2.group(1).strip()
    return None, None


def inspect_pdf_metadata(pdf_path: Path) -> dict:
    doc = pymupdf.open(str(pdf_path))
    page_count = len(doc)
    toc = doc.get_toc()
    metadata = dict(doc.metadata or {})

    # Check sample pages for extractable text layer
    sample_indices = [i for i in (0, 10, 43, 63, 100, 200, 303) if i < page_count]
    text_chars = sum(len(doc[i].get_text("text").strip()) for i in sample_indices)
    has_text_layer = text_chars > 100
    doc.close()

    return {
        "page_count": page_count,
        "metadata": metadata,
        "toc": [{"level": t[0], "title": t[1], "pdf_page": t[2]} for t in toc],
        "has_text_layer": has_text_layer,
    }


def register_genki_textbook_from_pdf(
    db: Session,
    pdf_path: Path,
    uploaded_by_user_id: uuid.UUID | None = None,
) -> tuple[TextbookFile, list[Lesson]]:
    """
    Inspect the actual supplied GENKI I Third Edition PDF, create/update Textbook,
    TextbookVolume (including placeholder for unsupplied Workbook), TextbookFile,
    Lesson TOC structure, and TextbookPage index records for all PDF pages.
    """
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    info = inspect_pdf_metadata(pdf_path)
    file_hash = sha256_file(pdf_path)
    file_size = pdf_path.stat().st_size

    # 1. Textbook
    textbook = db.scalar(select(Textbook).where(Textbook.slug == "genki-3rd-edition"))
    if not textbook:
        textbook = Textbook(
            slug="genki-3rd-edition",
            title="GENKI: An Integrated Course in Elementary Japanese",
            japanese_title="初級日本語 げんき [第3版]",
            edition="Third Edition",
            authors=info["metadata"].get("author") or "Eri Banno, Yoko Ikeda, Yutaka Ohno, Chikako Shinagawa, Kyoko Tokashiki",
            publisher="The Japan Times Publishing",
            description="Official GENKI Third Edition series curriculum indexed directly from user-supplied source material.",
        )
        db.add(textbook)
        db.flush()

    # 2. Volume I Textbook (supplied) + Volume I Workbook (placeholder awaiting PDF)
    vol_textbook = db.scalar(
        select(TextbookVolume).where(
            TextbookVolume.textbook_id == textbook.id,
            TextbookVolume.volume_number == 1,
            TextbookVolume.volume_type == "textbook",
        )
    )
    if not vol_textbook:
        vol_textbook = TextbookVolume(
            textbook_id=textbook.id,
            volume_number=1,
            volume_type="textbook",
            title="GENKI I — Textbook (Third Edition)",
            is_supplied=True,
            status_note="Supplied PDF inspected and indexed.",
        )
        db.add(vol_textbook)
        db.flush()

    vol_workbook = db.scalar(
        select(TextbookVolume).where(
            TextbookVolume.textbook_id == textbook.id,
            TextbookVolume.volume_number == 1,
            TextbookVolume.volume_type == "workbook",
        )
    )
    if not vol_workbook:
        vol_workbook = TextbookVolume(
            textbook_id=textbook.id,
            volume_number=1,
            volume_type="workbook",
            title="GENKI I — Workbook (Third Edition)",
            is_supplied=False,
            status_note="Awaiting user-supplied GENKI I Workbook PDF. Import architecture ready.",
        )
        db.add(vol_workbook)
        db.flush()

    # 3. TextbookFile
    tb_file = db.scalar(select(TextbookFile).where(TextbookFile.sha256_hash == file_hash))
    if not tb_file:
        tb_file = TextbookFile(
            volume_id=vol_textbook.id,
            uploaded_by_user_id=uploaded_by_user_id,
            filename=pdf_path.name,
            storage_path=str(pdf_path.resolve()),
            file_size_bytes=file_size,
            sha256_hash=file_hash,
            page_count=info["page_count"],
            has_text_layer=info["has_text_layer"],
            pdf_metadata=info["metadata"],
            toc_entries=info["toc"],
            ingestion_status="inspected",
            is_private=True,
        )
        db.add(tb_file)
        db.flush()

    # 4. Build lessons directly from PDF TOC entries (no invented titles or page ranges)
    toc = info["toc"]
    lessons_created: list[Lesson] = []
    current_track = "front_matter"

    for idx, entry in enumerate(toc):
        title = entry["title"].strip()
        start_page = int(entry["pdf_page"])
        end_page = int(toc[idx + 1]["pdf_page"]) - 1 if idx + 1 < len(toc) else info["page_count"]
        if end_page < start_page:
            end_page = start_page

        if title.lower() == "conversation and grammar":
            current_track = "conversation_grammar"
            # Greetings & useful expressions sit between p.37 and Lesson 1 (p.43)
            lesson = _upsert_lesson(
                db,
                volume_id=vol_textbook.id,
                lesson_number=0,
                track="conversation_grammar",
                title_en="Greetings & Useful Expressions",
                title_jp="あいさつ",
                pdf_page_start=start_page,
                pdf_page_end=end_page,
                book_page_start=start_page - 8 if start_page > 8 else None,
                book_page_end=end_page - 8 if end_page > 8 else None,
                order_index=0,
            )
            lessons_created.append(lesson)
            continue
        if title.lower() == "reading and writing":
            current_track = "reading_writing"
            continue
        if title.lower() == "appendix":
            current_track = "appendix"
            continue

        m = LESSON_TITLE_RE.match(title)
        if m and current_track in ("conversation_grammar", "reading_writing"):
            num = int(m.group(1))
            clean_title = m.group(2).strip()
            order_idx = num if current_track == "conversation_grammar" else 100 + num
            # Conversation & Grammar offset verified visually from PDF p.44 == Book p.36 (-8)
            book_offset = 8
            lesson = _upsert_lesson(
                db,
                volume_id=vol_textbook.id,
                lesson_number=num,
                track=current_track,
                title_en=clean_title,
                title_jp=None,
                pdf_page_start=start_page,
                pdf_page_end=end_page,
                book_page_start=start_page - book_offset,
                book_page_end=end_page - book_offset,
                order_index=order_idx,
            )
            lessons_created.append(lesson)

    db.flush()

    # 5. Ensure TextbookPage rows exist for every page 1..page_count and map to lesson
    existing_pages = {
        p.pdf_page_number: p
        for p in db.scalars(select(TextbookPage).where(TextbookPage.textbook_file_id == tb_file.id)).all()
    }
    all_lessons = db.scalars(select(Lesson).where(Lesson.volume_id == vol_textbook.id)).all()

    for page_num in range(1, info["page_count"] + 1):
        matched_lesson = next(
            (l for l in all_lessons if l.pdf_page_start <= page_num <= l.pdf_page_end),
            None,
        )
        if page_num not in existing_pages:
            db.add(
                TextbookPage(
                    textbook_file_id=tb_file.id,
                    lesson_id=matched_lesson.id if matched_lesson else None,
                    pdf_page_number=page_num,
                    book_page_label=str(page_num - 8) if page_num >= 37 and page_num <= 364 else None,
                    verification_status="unprocessed",
                )
            )
        else:
            existing_pages[page_num].lesson_id = matched_lesson.id if matched_lesson else existing_pages[page_num].lesson_id

    db.commit()
    return tb_file, all_lessons


def _upsert_lesson(
    db: Session,
    *,
    volume_id: uuid.UUID,
    lesson_number: int,
    track: str,
    title_en: str,
    title_jp: str | None,
    pdf_page_start: int,
    pdf_page_end: int,
    book_page_start: int | None,
    book_page_end: int | None,
    order_index: int,
) -> Lesson:
    lesson = db.scalar(
        select(Lesson).where(
            Lesson.volume_id == volume_id,
            Lesson.lesson_number == lesson_number,
            Lesson.track == track,
        )
    )
    if not lesson:
        lesson = Lesson(
            volume_id=volume_id,
            lesson_number=lesson_number,
            track=track,
            title_en=title_en,
            title_jp=title_jp,
            pdf_page_start=pdf_page_start,
            pdf_page_end=pdf_page_end,
            book_page_start=book_page_start,
            book_page_end=book_page_end,
            verification_status="indexed_only",
            order_index=order_index,
        )
        db.add(lesson)
        db.flush()
    else:
        lesson.pdf_page_start = pdf_page_start
        lesson.pdf_page_end = pdf_page_end
        lesson.book_page_start = book_page_start
        lesson.book_page_end = book_page_end
        if not lesson.title_en:
            lesson.title_en = title_en
    return lesson


def render_pdf_page(pdf_path: Path, pdf_page_number: int, output_path: Path, dpi: int = 220) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open(str(pdf_path))
    try:
        page = doc[pdf_page_number - 1]
        pix = page.get_pixmap(dpi=dpi)
        pix.save(str(output_path))
    finally:
        doc.close()
    return output_path


def _ocr_single_page_worker(pdf_path: Path, page_num: int, out_path: Path, dpi: int) -> tuple[int, Path, OCRPageOutput]:
    render_pdf_page(pdf_path, page_num, out_path, dpi=dpi)
    result = run_ocr_on_image(out_path)
    return page_num, out_path, result


def ocr_textbook_pages(
    db: Session,
    textbook_file: TextbookFile,
    page_numbers: list[int],
    dpi: int | None = None,
    max_workers: int = 4,
    force_reprocess: bool = False,
) -> list[TextbookPage]:
    """
    Render and OCR a set of pages in parallel, storing extracted text, OCR confidence,
    bounding boxes, and pgvector embeddings. Marks pages as 'needs_verification'
    until manually inspected & verified.
    """
    settings = get_settings()
    target_dpi = dpi or settings.OCR_DPI
    pdf_path = Path(textbook_file.storage_path)
    renders_dir = Path(settings.UPLOAD_DIR) / "renders" / str(textbook_file.id)
    renders_dir.mkdir(parents=True, exist_ok=True)

    # Pre-compile Apple Vision helper before spawning threads
    ensure_vision_binary()

    pages_by_num = {
        p.pdf_page_number: p
        for p in db.scalars(
            select(TextbookPage).where(
                TextbookPage.textbook_file_id == textbook_file.id,
                TextbookPage.pdf_page_number.in_(page_numbers),
            )
        ).all()
    }

    to_process = []
    for pn in sorted(set(page_numbers)):
        page = pages_by_num.get(pn)
        if not page:
            continue
        if not force_reprocess and page.ocr_text and page.verification_status in ("needs_verification", "verified"):
            continue
        to_process.append(pn)

    if not to_process:
        return list(pages_by_num.values())

    logger.info("Running OCR on %d pages (DPI=%d, workers=%d)...", len(to_process), target_dpi, max_workers)
    results: dict[int, tuple[Path, OCRPageOutput]] = {}

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {
            pool.submit(
                _ocr_single_page_worker,
                pdf_path,
                pn,
                renders_dir / f"pdf_p{pn:03d}.png",
                target_dpi,
            ): pn
            for pn in to_process
        }
        for fut in as_completed(futures):
            pn, img_path, ocr_out = fut.result()
            results[pn] = (img_path, ocr_out)

    updated_pages: list[TextbookPage] = []
    for pn, (img_path, ocr_out) in sorted(results.items()):
        page = pages_by_num[pn]
        book_label, section_hint = extract_book_page_label(ocr_out.full_text)
        page.image_path = str(img_path)
        page.ocr_engine = ocr_out.engine
        page.ocr_text = ocr_out.full_text
        page.ocr_blocks = ocr_out.observations
        page.ocr_confidence = round(ocr_out.avg_confidence, 4)
        if book_label:
            page.book_page_label = book_label
        if section_hint:
            page.section_hint = section_hint
        # Never auto-verify! Flag low-confidence pages explicitly.
        page.verification_status = "flagged" if ocr_out.avg_confidence < 0.52 else "needs_verification"
        page.embedding = embed_text(ocr_out.full_text)
        page.updated_at = datetime.now(timezone.utc)
        updated_pages.append(page)

        # Also create/update a TextbookContent RAG chunk for this page if attached to a lesson
        if page.lesson_id and ocr_out.full_text:
            existing_chunk = db.scalar(
                select(TextbookContent).where(
                    TextbookContent.lesson_id == page.lesson_id,
                    TextbookContent.pdf_page_number == pn,
                    TextbookContent.content_origin == "textbook",
                    TextbookContent.content_type == "ocr_page",
                )
            )
            heading = f"GENKI I p.{page.book_page_label or '?'} (PDF p.{pn})"
            if not existing_chunk:
                db.add(
                    TextbookContent(
                        lesson_id=page.lesson_id,
                        source_file_id=textbook_file.id,
                        content_origin="textbook",
                        content_type="ocr_page",
                        heading=heading,
                        body_text=ocr_out.full_text,
                        pdf_page_number=pn,
                        book_page_label=page.book_page_label,
                        ocr_confidence=page.ocr_confidence,
                        verification_status=page.verification_status,
                        embedding=page.embedding,
                    )
                )
            else:
                existing_chunk.heading = heading
                existing_chunk.body_text = ocr_out.full_text
                existing_chunk.book_page_label = page.book_page_label
                existing_chunk.ocr_confidence = page.ocr_confidence
                existing_chunk.verification_status = page.verification_status
                existing_chunk.embedding = page.embedding

    # Update lesson status if pages were OCR'd
    touched_lesson_ids = {p.lesson_id for p in updated_pages if p.lesson_id}
    for lid in touched_lesson_ids:
        lesson = db.get(Lesson, lid)
        if lesson and lesson.verification_status == "indexed_only":
            lesson.verification_status = "needs_verification"

    textbook_file.ingestion_status = "partially_processed"
    db.commit()
    return updated_pages
