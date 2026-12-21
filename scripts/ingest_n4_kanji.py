#!/usr/bin/env python3
"""CLI script to ingest the supplied GENKI II Third Edition PDF into JLPT N4 Kanji Studio."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.core.database import SessionLocal, ensure_pgvector_extension  # noqa: E402
from app.ingestion.n4_kanji_pipeline import ingest_genki2_n4_kanji  # noqa: E402


def main() -> None:
    ensure_pgvector_extension()
    pdf_path = ROOT / "uploads/textbooks/genki-2-n4-textbook.pdf"
    cache_json = Path(
        "/Users/vridhivazirani/.gemini/antigravity/brain/6f32c404-f98b-4aa4-9172-169a4f7339b9/scratch/genki2_rw/genki2_rw_ocr.json"
    )
    report_path = ROOT / "N4_KANJI_EXTRACTION_REPORT.md"

    db = SessionLocal()
    try:
        stats = ingest_genki2_n4_kanji(
            db,
            pdf_path=pdf_path,
            ocr_cache_json=cache_json if cache_json.exists() else None,
            report_path=report_path,
        )
        print("JLPT N4 Kanji Studio ingestion complete:")
        print(json.dumps({k: v for k, v in stats.items() if k != "lesson_rows"}, ensure_ascii=False, indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    main()
