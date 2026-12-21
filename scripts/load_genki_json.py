#!/usr/bin/env python3
"""
Load GENKI I lesson extractions (JSON) into PostgreSQL.

The JSON files are produced locally from the user's own private PDF scans and live in
uploads/genki1_extracted/ (gitignored). This script contains no textbook content itself.

Every record keeps its source page. Items marked "uncertain": true are stored as
needs_verification so they can be reviewed in /admin/verification before being treated
as authoritative.

Usage:
    backend/.venv/bin/python scripts/load_genki_json.py            # all files
    backend/.venv/bin/python scripts/load_genki_json.py cg_06.json # one file
"""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from sqlalchemy import select  # noqa: E402

from app.core.database import SessionLocal  # noqa: E402
from app.ingestion.embeddings import embed_text  # noqa: E402
from app.ingestion.verified_genki_loader import (  # noqa: E402
    _clear_lesson_structured,
    _mark_pages_verified,
    _upsert_kanji,
)
from app.models.curriculum import AudioAsset, Dialogue, GrammarPoint, Vocabulary  # noqa: E402
from app.models.textbook import Lesson, LessonSection, TextbookContent, TextbookFile  # noqa: E402

DATA_DIR = ROOT / "uploads" / "genki1_extracted"
OFFSET = 8  # GENKI I: pdf_page = book_page + 8


def _status(item: dict) -> str:
    return "needs_verification" if item.get("uncertain") else "verified"


def _pdf(book_page) -> int | None:
    try:
        return int(str(book_page).split("-")[0]) + OFFSET
    except (TypeError, ValueError):
        return None


def load_file(db, path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    track = data["track"]
    num = int(data["lesson_number"])
    lesson = db.scalar(select(Lesson).where(Lesson.lesson_number == num, Lesson.track == track))
    if not lesson:
        raise SystemExit(f"Lesson {track} {num} not found in DB")

    tb_file = db.scalar(select(TextbookFile).order_by(TextbookFile.created_at.desc()))
    source_file_id = tb_file.id if tb_file else None
    stats = {"file": path.name, "vocabulary": 0, "grammar": 0, "dialogues": 0, "kanji": 0,
             "readings": 0, "needs_verification": 0}

    _clear_lesson_structured(db, lesson.id)

    if data.get("title_jp"):
        lesson.title_jp = data["title_jp"]
    lesson.overview = data.get("overview") or lesson.overview
    lesson.learning_objectives = data.get("learning_objectives") or lesson.learning_objectives

    for idx, s in enumerate(data.get("sections", []), start=1):
        db.add(LessonSection(
            lesson_id=lesson.id, section_type=s["section_type"], title=s["title"],
            japanese_title=s.get("japanese_title"), order_index=idx,
            pdf_page_start=_pdf(s.get("book_page_start")), pdf_page_end=_pdf(s.get("book_page_end")),
            book_page_start=s.get("book_page_start"), book_page_end=s.get("book_page_end"),
            summary=s.get("summary"), verification_status="verified",
        ))

    for d in data.get("dialogues", []):
        st = _status(d)
        stats["needs_verification"] += st != "verified"
        db.add(Dialogue(
            lesson_id=lesson.id, part_label=d.get("part_label", "I"), title=d["title"],
            context_en=d.get("context_en"), audio_track_ref=d.get("audio_track_ref"),
            lines=d["lines"], pdf_page_number=_pdf(d.get("book_page")),
            book_page_label=str(d.get("book_page")), verification_status=st,
        ))
        if d.get("audio_track_ref"):
            db.add(AudioAsset(
                lesson_id=lesson.id, track_code=d["audio_track_ref"],
                title=f"Lesson {num} Dialogue {d.get('part_label', '')} — {d['title']}",
                source_type="awaiting_official_audio",
                transcript_jp="".join(line.get("jp", "") for line in d["lines"]),
                transcript_en=" ".join(line.get("en", "") for line in d["lines"]),
            ))
        stats["dialogues"] += 1

    for v in data.get("vocabulary", []):
        st = _status(v)
        stats["needs_verification"] += st != "verified"
        db.add(Vocabulary(
            lesson_id=lesson.id, japanese_word=v["japanese_word"], kana_reading=v["kana_reading"],
            kanji_form=v.get("kanji_form"), romaji=v.get("romaji"),
            english_meaning=v["english_meaning"], part_of_speech=v.get("part_of_speech", "noun"),
            category=v.get("category"), appears_in_dialogue=bool(v.get("appears_in_dialogue")),
            example_sentence_jp=v.get("example_sentence_jp"), example_sentence_en=v.get("example_sentence_en"),
            example_origin=v.get("example_origin", "textbook"), difficulty=int(v.get("difficulty", 2)),
            pdf_page_number=_pdf(v.get("book_page")), book_page_label=str(v.get("book_page")),
            ocr_confidence=0.95 if st == "verified" else 0.6, verification_status=st,
        ))
        stats["vocabulary"] += 1

    for g in data.get("grammar", []):
        st = _status(g)
        stats["needs_verification"] += st != "verified"
        db.add(GrammarPoint(
            lesson_id=lesson.id, grammar_number=str(g.get("grammar_number", "")), pattern=g["pattern"],
            meaning=g["meaning"], formation=g.get("formation"), usage_notes=g["usage_notes"],
            ai_simplified_explanation=g.get("ai_simplified_explanation"),
            textbook_examples=g.get("textbook_examples"), common_mistakes=g.get("common_mistakes"),
            related_patterns=g.get("related_patterns"), comparison_group=g.get("comparison_group"),
            pdf_page_start=_pdf(g.get("book_page_start")), pdf_page_end=_pdf(g.get("book_page_end")),
            book_page_start=str(g.get("book_page_start")), book_page_end=str(g.get("book_page_end")),
            ocr_confidence=0.9 if st == "verified" else 0.6, verification_status=st,
        ))
        heading = f"Lesson {num} Grammar {g.get('grammar_number', '')}: {g['pattern']}"
        body = f"{g['meaning']}\nFormation: {g.get('formation') or ''}\n{g['usage_notes']}"
        db.add(TextbookContent(
            lesson_id=lesson.id, source_file_id=source_file_id, content_origin="textbook",
            content_type="grammar", heading=heading, body_text=body,
            japanese_text=" ".join(e.get("jp", "") for e in (g.get("textbook_examples") or [])) or None,
            pdf_page_number=_pdf(g.get("book_page_start")), book_page_label=str(g.get("book_page_start")),
            ocr_confidence=1.0, verification_status=st, embedding=embed_text(f"{heading}\n{body}"),
        ))
        stats["grammar"] += 1

    for k in data.get("kanji", []):
        _upsert_kanji(
            db, character=k["character"], script_type="kanji", meaning=k["meaning"],
            onyomi=k.get("onyomi"), kunyomi=k.get("kunyomi"), stroke_count=k.get("stroke_count"),
            stroke_order_source=None, vocabulary_examples=k.get("vocabulary_examples"),
            lesson_id=lesson.id, pdf_page_number=_pdf(k.get("book_page")), book_page_label=str(k.get("book_page")),
        )
        stats["kanji"] += 1

    for r in data.get("readings", []):
        st = _status(r)
        stats["needs_verification"] += st != "verified"
        heading = f"Reading & Writing {num}: {r['title']}"
        db.add(TextbookContent(
            lesson_id=lesson.id, source_file_id=source_file_id, content_origin="textbook",
            content_type="reading", heading=heading, body_text=r.get("summary_en", ""),
            japanese_text=r.get("japanese_text"), pdf_page_number=_pdf(r.get("book_page")),
            book_page_label=str(r.get("book_page")), ocr_confidence=1.0, verification_status=st,
            embedding=embed_text(f"{heading}\n{r.get('summary_en', '')}\n{r.get('japanese_text', '')}"),
        ))
        stats["readings"] += 1

    if not data.get("lesson_uncertain"):
        lesson.verification_status = "verified"
        _mark_pages_verified(db, lesson.id, range(lesson.pdf_page_start, lesson.pdf_page_end + 1))
    else:
        lesson.verification_status = "needs_verification"

    db.commit()
    return stats


def main() -> None:
    files = [DATA_DIR / a for a in sys.argv[1:]] or sorted(DATA_DIR.glob("*.json"))
    db = SessionLocal()
    try:
        for f in files:
            print(json.dumps(load_file(db, f), ensure_ascii=False))
    finally:
        db.close()


if __name__ == "__main__":
    main()
