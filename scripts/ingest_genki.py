#!/usr/bin/env python3
"""
CLI utility to inspect, index, and OCR the supplied GENKI I Third Edition PDF into PostgreSQL.
"""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.core.database import SessionLocal, ensure_pgvector_extension  # noqa: E402
from app.ingestion.pdf_pipeline import (  # noqa: E402
    ocr_textbook_pages,
    register_genki_textbook_from_pdf,
)


def parse_page_ranges(spec: str) -> list[int]:
    pages: list[int] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start, end = part.split("-", 1)
            pages.extend(range(int(start), int(end) + 1))
        else:
            pages.append(int(part))
    return sorted(set(pages))


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest GENKI I Third Edition PDF")
    parser.add_argument(
        "--pdf",
        default=str(ROOT / "uploads/textbooks/genki-1-3rd-edition.pdf"),
        help="Path to the supplied GENKI I PDF",
    )
    parser.add_argument(
        "--ocr-pages",
        default="37-89,304-315",
        help="Comma-separated PDF page numbers or ranges to OCR (e.g. 37-89,304-315)",
    )
    parser.add_argument("--dpi", type=int, default=220)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    ensure_pgvector_extension()
    db = SessionLocal()
    try:
        tb_file, lessons = register_genki_textbook_from_pdf(db, Path(args.pdf))
        print(f"Registered PDF: {tb_file.filename} ({tb_file.page_count} pages, text_layer={tb_file.has_text_layer})")
        print(f"Indexed {len(lessons)} lessons from TOC.")

        if args.ocr_pages:
            target_pages = parse_page_ranges(args.ocr_pages)
            print(f"Running OCR on {len(target_pages)} pages...")
            updated = ocr_textbook_pages(
                db,
                tb_file,
                target_pages,
                dpi=args.dpi,
                max_workers=args.workers,
                force_reprocess=args.force,
            )
            avg = sum(p.ocr_confidence or 0 for p in updated) / max(len(updated), 1)
            flagged = sum(1 for p in updated if p.verification_status == "flagged")
            print(f"OCR complete for {len(updated)} pages. Avg confidence={avg:.3f}, flagged={flagged}.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
