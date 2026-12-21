import hashlib
import math
import re
import unicodedata

import httpx

from app.core.config import get_settings
from app.core.logging import logger
from app.models.textbook import EMBEDDING_DIM


TOKEN_RE = re.compile(r"[a-zA-Z0-9]+|[\u3040-\u309f\u30a0-\u30ff\u4e00-\u9fff]+")


def compute_local_multilingual_embedding(text: str, dim: int = EMBEDDING_DIM) -> list[float]:
    """
    Deterministic multilingual dense vector using word tokens + Japanese character 2/3-grams
    hashed into a unit-normalized 384-dim space. Works offline for Japanese & English
    and stores natively in pgvector for cosine similarity retrieval.
    """
    vec = [0.0] * dim
    normalized = unicodedata.normalize("NFKC", text or "").lower()
    if not normalized.strip():
        return vec

    features: list[tuple[str, float]] = []
    tokens = TOKEN_RE.findall(normalized)
    for tok in tokens:
        features.append((f"w:{tok}", 2.0))
        # Character n-grams are crucial for Japanese kanji/kana substring matching
        if len(tok) >= 2:
            for n in (2, 3):
                for i in range(len(tok) - n + 1):
                    features.append((f"g{n}:{tok[i:i+n]}", 1.0))
        elif len(tok) == 1 and ord(tok) >= 0x3040:
            features.append((f"c:{tok}", 1.5))

    for feat, weight in features:
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(digest[:4], "little") % dim
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign * weight

    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [v / norm for v in vec]
    return vec


def embed_text(text: str) -> list[float]:
    """
    Generate an embedding vector for pgvector storage.
    Uses OpenAI embeddings (384 dims via dimensions param) if configured, otherwise
    uses the deterministic multilingual local embedding so RAG works reliably offline too.
    """
    settings = get_settings()
    if settings.OPENAI_API_KEY and settings.AI_PROVIDER == "openai":
        try:
            resp = httpx.post(
                "https://api.openai.com/v1/embeddings",
                headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                json={
                    "model": settings.OPENAI_EMBEDDING_MODEL,
                    "input": text[:6000],
                    "dimensions": EMBEDDING_DIM,
                },
                timeout=15.0,
            )
            if resp.status_code == 200:
                data = resp.json()["data"][0]["embedding"]
                if len(data) == EMBEDDING_DIM:
                    return data
        except Exception as exc:
            logger.warning("OpenAI embedding failed, falling back to local multilingual embedding: %s", exc)
    return compute_local_multilingual_embedding(text, EMBEDDING_DIM)
