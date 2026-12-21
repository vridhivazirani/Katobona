from dataclasses import dataclass
import json
from pathlib import Path
import platform
import shutil
import subprocess
import unicodedata

from app.core.config import get_settings
from app.core.logging import logger


INGESTION_DIR = Path(__file__).resolve().parent
SWIFT_SRC = INGESTION_DIR / "vision_ocr.swift"
SWIFT_BIN = INGESTION_DIR / "bin" / "vision_ocr"


@dataclass
class OCRPageOutput:
    engine: str
    full_text: str
    observations: list[dict]
    avg_confidence: float
    low_confidence_count: int


def normalize_japanese_text(text: str) -> str:
    """Normalize full-width ASCII/punctuation while preserving Japanese kana/kanji accurately."""
    if not text:
        return ""
    lines = []
    for line in text.splitlines():
        cleaned = unicodedata.normalize("NFKC", line).strip()
        if cleaned:
            lines.append(cleaned)
    return "\n".join(lines)


def ensure_vision_binary() -> Path | None:
    if platform.system() != "Darwin":
        return None
    if SWIFT_BIN.exists():
        return SWIFT_BIN
    if not shutil.which("swiftc") or not SWIFT_SRC.exists():
        return None
    SWIFT_BIN.parent.mkdir(parents=True, exist_ok=True)
    logger.info("Compiling Apple Vision OCR helper binary...")
    proc = subprocess.run(
        ["swiftc", "-O", str(SWIFT_SRC), "-o", str(SWIFT_BIN)],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        logger.error("Failed to compile vision_ocr.swift: %s", proc.stderr)
        return None
    return SWIFT_BIN


def run_ocr_on_image(image_path: Path, engine_override: str | None = None) -> OCRPageOutput:
    settings = get_settings()
    engine = engine_override or settings.OCR_ENGINE

    if engine in ("auto", "apple_vision"):
        bin_path = ensure_vision_binary()
        if bin_path is not None:
            proc = subprocess.run(
                [str(bin_path), str(image_path)],
                capture_output=True,
                text=True,
                timeout=60,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                data = json.loads(proc.stdout)
                return OCRPageOutput(
                    engine=data.get("engine", "apple_vision"),
                    full_text=normalize_japanese_text(data.get("full_text", "")),
                    observations=data.get("observations", []),
                    avg_confidence=float(data.get("avg_confidence", 0.0)),
                    low_confidence_count=int(data.get("low_confidence_count", 0)),
                )
            logger.warning("Apple Vision OCR error on %s: %s", image_path, proc.stderr)

    # Fallback: Tesseract if available
    if shutil.which("tesseract"):
        proc = subprocess.run(
            ["tesseract", str(image_path), "stdout", "-l", "jpn+eng"],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if proc.returncode == 0:
            text = normalize_japanese_text(proc.stdout)
            return OCRPageOutput(
                engine="tesseract",
                full_text=text,
                observations=[{"text": line, "confidence": 0.75} for line in text.splitlines()],
                avg_confidence=0.75 if text else 0.0,
                low_confidence_count=0,
            )

    raise RuntimeError(
        "No supported Japanese OCR engine available. On macOS, ensure Swift/Vision is available; "
        "on Linux, install tesseract-ocr with jpn and eng language packs."
    )
