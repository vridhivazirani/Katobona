from datetime import datetime, timezone
from pathlib import Path
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import limiter
from app.ingestion.embeddings import embed_text
from app.ingestion.pdf_pipeline import (
    ocr_textbook_pages,
    register_genki_textbook_from_pdf,
    render_pdf_page,
)
from app.models.curriculum import AudioAsset, Dialogue, GrammarPoint, Kanji, Vocabulary
from app.models.practice import Exercise
from app.models.progress import UserLessonProgress
from app.models.textbook import (
    Lesson,
    LessonSection,
    Textbook,
    TextbookContent,
    TextbookFile,
    TextbookPage,
    TextbookVolume,
)
from app.models.user import User
from app.schemas.common import OCRPagesRequest, PageVerifyRequest


def _require_admin(current_user: User) -> None:
    """Protect admin OCR/upload mutations in production behind ADMIN_EMAILS allowlist."""
    settings = get_settings()
    if settings.APP_ENV == "production":
        allowed = settings.admin_emails_set
        if not allowed or current_user.email.lower() not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Administrator permissions are required for this action in production.",
            )


router = APIRouter(prefix="/library", tags=["GENKI Library & Verification"])
_settings = get_settings()


@router.get("/textbooks")
def list_textbooks(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    textbooks = db.scalars(select(Textbook).order_by(Textbook.created_at)).all()
    out = []
    for tb in textbooks:
        vols = db.scalars(
            select(TextbookVolume).where(TextbookVolume.textbook_id == tb.id).order_by(TextbookVolume.volume_number, TextbookVolume.volume_type)
        ).all()
        vol_list = []
        for v in vols:
            files = db.scalars(select(TextbookFile).where(TextbookFile.volume_id == v.id)).all()
            lesson_count = db.scalar(select(func.count()).select_from(Lesson).where(Lesson.volume_id == v.id)) or 0
            verified_lessons = db.scalar(
                select(func.count()).select_from(Lesson).where(
                    Lesson.volume_id == v.id, Lesson.verification_status == "verified"
                )
            ) or 0
            vol_list.append({
                "id": str(v.id),
                "volume_number": v.volume_number,
                "volume_type": v.volume_type,
                "title": v.title,
                "is_supplied": v.is_supplied,
                "status_note": v.status_note,
                "lesson_count": lesson_count,
                "verified_lesson_count": verified_lessons,
                "files": [
                    {
                        "id": str(f.id),
                        "filename": f.filename,
                        "page_count": f.page_count,
                        "has_text_layer": f.has_text_layer,
                        "ingestion_status": f.ingestion_status,
                        "is_private": f.is_private,
                    }
                    for f in files
                ],
            })
        out.append({
            "id": str(tb.id),
            "slug": tb.slug,
            "title": tb.title,
            "japanese_title": tb.japanese_title,
            "edition": tb.edition,
            "authors": tb.authors,
            "publisher": tb.publisher,
            "description": tb.description,
            "volumes": vol_list,
        })
    return {"textbooks": out}


@router.get("/lessons")
def list_lessons(
    track: str | None = Query(default=None),
    verification_status: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Lesson).order_by(Lesson.order_index)
    if track:
        stmt = stmt.where(Lesson.track == track)
    if verification_status:
        stmt = stmt.where(Lesson.verification_status == verification_status)
    lessons = db.scalars(stmt).all()

    progress_map = {
        p.lesson_id: p
        for p in db.scalars(select(UserLessonProgress).where(UserLessonProgress.user_id == current_user.id)).all()
    }

    items = []
    for l in lessons:
        vocab_count = db.scalar(select(func.count()).select_from(Vocabulary).where(Vocabulary.lesson_id == l.id)) or 0
        grammar_count = db.scalar(select(func.count()).select_from(GrammarPoint).where(GrammarPoint.lesson_id == l.id)) or 0
        dialogue_count = db.scalar(select(func.count()).select_from(Dialogue).where(Dialogue.lesson_id == l.id)) or 0
        ocr_pages = db.scalar(
            select(func.count()).select_from(TextbookPage).where(
                TextbookPage.lesson_id == l.id, TextbookPage.ocr_text.is_not(None)
            )
        ) or 0
        verified_pages = db.scalar(
            select(func.count()).select_from(TextbookPage).where(
                TextbookPage.lesson_id == l.id, TextbookPage.verification_status == "verified"
            )
        ) or 0
        prog = progress_map.get(l.id)
        items.append({
            "id": str(l.id),
            "lesson_number": l.lesson_number,
            "track": l.track,
            "title_en": l.title_en,
            "title_jp": l.title_jp,
            "overview": l.overview,
            "learning_objectives": l.learning_objectives or [],
            "pdf_page_start": l.pdf_page_start,
            "pdf_page_end": l.pdf_page_end,
            "book_page_start": l.book_page_start,
            "book_page_end": l.book_page_end,
            "verification_status": l.verification_status,
            "counts": {
                "vocabulary": vocab_count,
                "grammar": grammar_count,
                "dialogues": dialogue_count,
                "ocr_pages": ocr_pages,
                "verified_pages": verified_pages,
                "total_pages": max(1, l.pdf_page_end - l.pdf_page_start + 1),
            },
            "progress": {
                "completion_percent": prog.completion_percent if prog else 0.0,
                "mastery_score": prog.mastery_score if prog else 0.0,
                "status": prog.status if prog else "not_started",
                "completed_sections": prog.completed_sections if prog else [],
                "last_section_key": prog.last_section_key if prog else None,
            },
        })
    return {"lessons": items}


@router.get("/lessons/{lesson_id}")
def get_lesson_detail(
    lesson_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lesson = db.get(Lesson, lesson_id)
    if not lesson:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found.")

    sections = db.scalars(
        select(LessonSection).where(LessonSection.lesson_id == lesson.id).order_by(LessonSection.order_index)
    ).all()
    dialogues = db.scalars(select(Dialogue).where(Dialogue.lesson_id == lesson.id)).all()
    vocab = db.scalars(
        select(Vocabulary).where(Vocabulary.lesson_id == lesson.id).order_by(Vocabulary.book_page_label, Vocabulary.created_at)
    ).all()
    grammar = db.scalars(
        select(GrammarPoint).where(GrammarPoint.lesson_id == lesson.id).order_by(GrammarPoint.grammar_number)
    ).all()
    kanji = db.scalars(select(Kanji).where(Kanji.lesson_id == lesson.id)).all()
    exercises = db.scalars(select(Exercise).where(Exercise.lesson_id == lesson.id)).all()
    audio_assets = db.scalars(select(AudioAsset).where(AudioAsset.lesson_id == lesson.id)).all()
    pages = db.scalars(
        select(TextbookPage).where(TextbookPage.lesson_id == lesson.id).order_by(TextbookPage.pdf_page_number)
    ).all()
    notes = db.scalars(
        select(TextbookContent).where(
            TextbookContent.lesson_id == lesson.id,
            TextbookContent.content_type != "ocr_page",
        )
    ).all()

    prog = db.scalar(
        select(UserLessonProgress).where(
            UserLessonProgress.user_id == current_user.id,
            UserLessonProgress.lesson_id == lesson.id,
        )
    )

    return {
        "lesson": {
            "id": str(lesson.id),
            "lesson_number": lesson.lesson_number,
            "track": lesson.track,
            "title_en": lesson.title_en,
            "title_jp": lesson.title_jp,
            "overview": lesson.overview,
            "learning_objectives": lesson.learning_objectives or [],
            "pdf_page_start": lesson.pdf_page_start,
            "pdf_page_end": lesson.pdf_page_end,
            "book_page_start": lesson.book_page_start,
            "book_page_end": lesson.book_page_end,
            "verification_status": lesson.verification_status,
        },
        "progress": {
            "completion_percent": prog.completion_percent if prog else 0.0,
            "mastery_score": prog.mastery_score if prog else 0.0,
            "status": prog.status if prog else "not_started",
            "completed_sections": prog.completed_sections if prog else [],
            "last_section_key": prog.last_section_key if prog else None,
        },
        "sections": [
            {
                "id": str(s.id),
                "section_type": s.section_type,
                "title": s.title,
                "japanese_title": s.japanese_title,
                "order_index": s.order_index,
                "book_page_start": s.book_page_start,
                "book_page_end": s.book_page_end,
                "pdf_page_start": s.pdf_page_start,
                "pdf_page_end": s.pdf_page_end,
                "summary": s.summary,
                "verification_status": s.verification_status,
            }
            for s in sections
        ],
        "dialogues": [
            {
                "id": str(d.id),
                "part_label": d.part_label,
                "title": d.title,
                "context_en": d.context_en,
                "audio_track_ref": d.audio_track_ref,
                "lines": d.lines,
                "book_page_label": d.book_page_label,
                "pdf_page_number": d.pdf_page_number,
                "verification_status": d.verification_status,
            }
            for d in dialogues
        ],
        "vocabulary": [
            {
                "id": str(v.id),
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
                "book_page_label": v.book_page_label,
                "pdf_page_number": v.pdf_page_number,
                "verification_status": v.verification_status,
            }
            for v in vocab
        ],
        "grammar_points": [
            {
                "id": str(g.id),
                "grammar_number": g.grammar_number,
                "pattern": g.pattern,
                "meaning": g.meaning,
                "formation": g.formation,
                "usage_notes": g.usage_notes,
                "ai_simplified_explanation": g.ai_simplified_explanation,
                "textbook_examples": g.textbook_examples or [],
                "common_mistakes": g.common_mistakes or [],
                "related_patterns": g.related_patterns or [],
                "book_page_start": g.book_page_start,
                "book_page_end": g.book_page_end,
                "pdf_page_start": g.pdf_page_start,
                "verification_status": g.verification_status,
            }
            for g in grammar
        ],
        "kanji": [
            {
                "id": str(k.id),
                "character": k.character,
                "script_type": k.script_type,
                "onyomi": k.onyomi,
                "kunyomi": k.kunyomi,
                "romaji": k.romaji,
                "meaning": k.meaning,
                "stroke_count": k.stroke_count,
                "vocabulary_examples": k.vocabulary_examples or [],
                "book_page_label": k.book_page_label,
            }
            for k in kanji
        ],
        "notes": [
            {
                "id": str(n.id),
                "heading": n.heading,
                "body_text": n.body_text,
                "japanese_text": n.japanese_text,
                "content_origin": n.content_origin,
                "book_page_label": n.book_page_label,
                "pdf_page_number": n.pdf_page_number,
                "verification_status": n.verification_status,
            }
            for n in notes
        ],
        "exercises": [
            {
                "id": str(e.id),
                "title": e.title,
                "description": e.description,
                "exercise_category": e.exercise_category,
                "source_origin": e.source_origin,
                "book_page_label": e.book_page_label,
                "is_assessment": e.is_assessment,
                "question_count": len(e.questions),
            }
            for e in exercises
        ],
        "audio_assets": [
            {
                "id": str(a.id),
                "track_code": a.track_code,
                "title": a.title,
                "source_type": a.source_type,
                "transcript_jp": a.transcript_jp,
                "transcript_en": a.transcript_en,
            }
            for a in audio_assets
        ],
        "pages": [
            {
                "id": str(p.id),
                "pdf_page_number": p.pdf_page_number,
                "book_page_label": p.book_page_label,
                "ocr_confidence": p.ocr_confidence,
                "verification_status": p.verification_status,
                "has_ocr": bool(p.ocr_text),
            }
            for p in pages
        ],
    }


@router.get("/pages")
def list_pages_for_verification(
    lesson_id: uuid.UUID | None = Query(default=None),
    verification_status: str | None = Query(default=None),
    limit: int = Query(default=40, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(TextbookPage).order_by(TextbookPage.pdf_page_number)
    if lesson_id:
        stmt = stmt.where(TextbookPage.lesson_id == lesson_id)
    if verification_status:
        stmt = stmt.where(TextbookPage.verification_status == verification_status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    pages = db.scalars(stmt.offset(offset).limit(limit)).all()
    return {
        "total": total,
        "pages": [
            {
                "id": str(p.id),
                "lesson_id": str(p.lesson_id) if p.lesson_id else None,
                "pdf_page_number": p.pdf_page_number,
                "book_page_label": p.book_page_label,
                "section_hint": p.section_hint,
                "ocr_engine": p.ocr_engine,
                "ocr_text": p.ocr_text,
                "ocr_confidence": p.ocr_confidence,
                "verification_status": p.verification_status,
                "verification_notes": p.verification_notes,
            }
            for p in pages
        ],
    }


@router.get("/pages/{page_id}/image")
def get_private_page_image(
    page_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Serve rendered textbook page privately to authenticated learners only (never public)."""
    page = db.get(TextbookPage, page_id)
    if not page:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Page not found.")

    img_path = Path(page.image_path) if page.image_path else None
    if not img_path or not img_path.exists():
        tb_file = db.get(TextbookFile, page.textbook_file_id)
        if not tb_file or not Path(tb_file.storage_path).exists():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source PDF file unavailable.")
        settings = get_settings()
        out = Path(settings.UPLOAD_DIR) / "renders" / str(tb_file.id) / f"pdf_p{page.pdf_page_number:03d}.png"
        render_pdf_page(Path(tb_file.storage_path), page.pdf_page_number, out, dpi=160)
        page.image_path = str(out)
        db.commit()
        img_path = out

    return FileResponse(str(img_path), media_type="image/png", headers={"Cache-Control": "private, max-age=3600"})


@router.patch("/admin/pages/{page_id}/verify")
def verify_textbook_page(
    page_id: uuid.UUID,
    payload: PageVerifyRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_admin(current_user)
    page = db.get(TextbookPage, page_id)
    if not page:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Page not found.")

    if payload.ocr_text is not None:
        page.ocr_text = payload.ocr_text
        page.embedding = embed_text(payload.ocr_text)
    if payload.book_page_label is not None:
        page.book_page_label = payload.book_page_label
    if payload.verification_notes is not None:
        page.verification_notes = payload.verification_notes
    page.verification_status = payload.verification_status
    if payload.verification_status == "verified":
        page.verified_by_user_id = current_user.id
        page.verified_at = datetime.now(timezone.utc)

    # Sync associated OCR TextbookContent chunk
    chunk = db.scalar(
        select(TextbookContent).where(
            TextbookContent.lesson_id == page.lesson_id,
            TextbookContent.pdf_page_number == page.pdf_page_number,
            TextbookContent.content_type == "ocr_page",
        )
    )
    if chunk:
        if payload.ocr_text is not None:
            chunk.body_text = payload.ocr_text
            chunk.embedding = page.embedding
        if payload.book_page_label is not None:
            chunk.book_page_label = payload.book_page_label
        chunk.verification_status = payload.verification_status

    db.commit()
    return {
        "id": str(page.id),
        "pdf_page_number": page.pdf_page_number,
        "book_page_label": page.book_page_label,
        "verification_status": page.verification_status,
        "ocr_confidence": page.ocr_confidence,
    }


@router.post("/admin/ocr-pages")
@limiter.limit(f"{_settings.INGESTION_RATE_LIMIT_PER_MINUTE}/minute")
def trigger_ocr_pages(
    request: Request,
    payload: OCRPagesRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_admin(current_user)
    tb_file = db.scalar(select(TextbookFile).order_by(TextbookFile.created_at.desc()))
    if not tb_file:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No uploaded textbook PDF found.")

    updated = ocr_textbook_pages(
        db,
        tb_file,
        payload.page_numbers,
        dpi=payload.dpi,
        max_workers=4,
        force_reprocess=payload.force_reprocess,
    )
    return {
        "processed_count": len(updated),
        "pages": [
            {
                "id": str(p.id),
                "pdf_page_number": p.pdf_page_number,
                "book_page_label": p.book_page_label,
                "ocr_confidence": p.ocr_confidence,
                "verification_status": p.verification_status,
            }
            for p in updated
        ],
    }


@router.post("/admin/upload-pdf")
@limiter.limit(f"{_settings.INGESTION_RATE_LIMIT_PER_MINUTE}/minute")
async def upload_private_textbook_or_workbook(
    request: Request,
    volume_type: str = Query(default="workbook", pattern="^(textbook|workbook)$"),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Private upload endpoint supporting GENKI I Workbook PDF import when supplied by the user,
    or additional textbook editions. Strictly validates PDF type and size.
    """
    _require_admin(current_user)
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only PDF files are accepted.")

    settings = get_settings()
    content = await file.read()
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=f"File exceeds {settings.MAX_UPLOAD_MB} MB limit.")
    if not content.startswith(b"%PDF"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is not a valid PDF document.")

    safe_name = f"{volume_type}-{uuid.uuid4().hex[:8]}.pdf"
    dest = Path(settings.UPLOAD_DIR) / "textbooks" / safe_name
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(content)

    if volume_type == "workbook":
        # Update GENKI I Workbook volume status and inspect its metadata/pages without fabricating exercises
        from app.ingestion.pdf_pipeline import inspect_pdf_metadata, sha256_file

        info = inspect_pdf_metadata(dest)
        wb_vol = db.scalar(select(TextbookVolume).where(TextbookVolume.volume_type == "workbook"))
        if not wb_vol:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workbook volume architecture record missing.")
        wb_vol.is_supplied = True
        wb_vol.status_note = f"Workbook PDF uploaded ({info['page_count']} pages). Ready for OCR & verification."
        tb_file = TextbookFile(
            volume_id=wb_vol.id,
            uploaded_by_user_id=current_user.id,
            filename=file.filename,
            storage_path=str(dest.resolve()),
            file_size_bytes=len(content),
            sha256_hash=sha256_file(dest),
            page_count=info["page_count"],
            has_text_layer=info["has_text_layer"],
            pdf_metadata=info["metadata"],
            toc_entries=info["toc"],
            ingestion_status="inspected",
            is_private=True,
        )
        db.add(tb_file)
        db.commit()
        return {
            "status": "workbook_uploaded",
            "file_id": str(tb_file.id),
            "page_count": info["page_count"],
            "has_text_layer": info["has_text_layer"],
        }

    tb_file, lessons = register_genki_textbook_from_pdf(db, dest, uploaded_by_user_id=current_user.id)
    return {
        "status": "textbook_indexed",
        "file_id": str(tb_file.id),
        "page_count": tb_file.page_count,
        "lessons_indexed": len(lessons),
    }
