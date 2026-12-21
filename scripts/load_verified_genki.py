#!/usr/bin/env python3
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.core.database import SessionLocal  # noqa: E402
from app.ingestion.verified_genki_l3_l5 import load_verified_lessons_3_to_5 as load_verified_genki_lessons_3_to_5  # noqa: E402
from app.ingestion.verified_genki_loader import load_verified_genki_curriculum  # noqa: E402


def main() -> None:
    db = SessionLocal()
    try:
        r1 = load_verified_genki_curriculum(db)
        r2 = load_verified_genki_lessons_3_to_5(db)
        print("Loaded visually verified GENKI I Third Edition curriculum:")
        print(json.dumps({"lessons_0_to_2_and_kana": r1, "lessons_3_to_5_and_kanji": r2}, indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    main()
