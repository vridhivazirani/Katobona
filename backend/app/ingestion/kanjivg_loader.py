"""
Fetches and parses verified Japanese stroke-order SVG paths from KanjiVG (CC BY-SA 3.0)
for any Unicode Kanji character. Never fabricates stroke sequences; returns None if
no verified KanjiVG SVG exists for a character.
"""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import httpx

from app.core.logging import logger


KANJIVG_RAW_BASE = "https://raw.githubusercontent.com/KanjiVG/kanjivg/master/kanji"
CACHE_PATH = Path(__file__).resolve().parents[3] / "uploads" / "kanjivg_cache.json"

MOVE_RE = re.compile(r"[Mm]\s*([+-]?\d*\.?\d+)[,\s]+([+-]?\d*\.?\d+)")
NUM_PAIR_RE = re.compile(r"([+-]?\d*\.?\d+)[,\s]+([+-]?\d*\.?\d+)")


def _parse_svg_strokes(svg_text: str, char: str) -> dict | None:
    try:
        root = ET.fromstring(svg_text)
    except ET.ParseError:
        return None

    view_box = root.attrib.get("viewBox", "0 0 109 109")
    strokes: list[dict] = []
    idx = 0
    for elem in root.iter():
        tag = elem.tag.split("}")[-1]
        if tag == "path":
            d = elem.attrib.get("d", "").strip()
            if not d:
                continue
            idx += 1
            m_start = MOVE_RE.search(d)
            sx = float(m_start.group(1)) if m_start else 54.0
            sy = float(m_start.group(2)) if m_start else 54.0
            pairs = NUM_PAIR_RE.findall(d)
            ex = float(pairs[-1][0]) if pairs else sx
            ey = float(pairs[-1][1]) if pairs else sy
            strokes.append({
                "index": idx,
                "d": d,
                "start_x": round(sx, 2),
                "start_y": round(sy, 2),
                "end_x": round(ex, 2),
                "end_y": round(ey, 2),
            })

    if not strokes:
        return None
    codepoint = f"{ord(char):05x}"
    return {
        "character": char,
        "stroke_count": len(strokes),
        "view_box": view_box,
        "stroke_paths": strokes,
        "source_name": "KanjiVG (CC BY-SA 3.0)",
        "source_url": f"https://github.com/KanjiVG/kanjivg/blob/master/kanji/{codepoint}.svg",
        "is_verified": True,
    }


def fetch_kanjivg_for_chars(chars: list[str], max_workers: int = 10) -> dict[str, dict]:
    cache: dict[str, dict] = {}
    if CACHE_PATH.exists():
        try:
            cache = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            cache = {}

    missing = [ch for ch in dict.fromkeys(chars) if ch not in cache]
    if missing:
        logger.info("Fetching verified KanjiVG stroke data for %d kanji...", len(missing))

        def fetch_one(ch: str) -> tuple[str, dict | None]:
            cp = f"{ord(ch):05x}"
            url = f"{KANJIVG_RAW_BASE}/{cp}.svg"
            try:
                resp = httpx.get(url, timeout=15.0)
                if resp.status_code == 200 and "<svg" in resp.text:
                    return ch, _parse_svg_strokes(resp.text, ch)
            except Exception as exc:
                logger.warning("KanjiVG fetch failed for %s: %s", ch, exc)
            return ch, None

        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            for ch, parsed in pool.map(fetch_one, missing):
                if parsed:
                    cache[ch] = parsed

        CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")

    return {ch: cache[ch] for ch in chars if ch in cache}
