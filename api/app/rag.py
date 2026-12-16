"""Knowledge base: split markdown into chunks, embed them, find the closest ones.

Two embedders:
  hash      - built in, no download, good enough for a small FAQ (default)
  fastembed - BAAI/bge-small-en-v1.5 (384 dims), better quality, runs locally
"""

from __future__ import annotations

import hashlib
import math
import re
from pathlib import Path
from typing import Protocol

from .models import Chunk

DIMS = 384
KB_DIR = Path(__file__).resolve().parent.parent / "kb"
STOPWORDS = {
    "a", "an", "the", "is", "are", "i", "my", "me", "you", "your", "to", "of", "and", "or", "for",
    "in", "on", "it", "do", "does", "can", "how", "what", "much", "will", "be", "with", "we", "our",
    "this", "that", "there", "any", "have", "has", "if", "at", "by", "from", "as", "so", "hi", "hello",
}


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...


def _tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9₹]+", text.lower())
    words = [w.rstrip("s") if len(w) > 3 else w for w in words if w not in STOPWORDS]
    return words + [f"{a}_{b}" for a, b in zip(words, words[1:])]


class HashEmbedder:
    """Feature hashing of words and word pairs into a fixed-size, normalised vector."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._one(t) for t in texts]

    def _one(self, text: str) -> list[float]:
        vec = [0.0] * DIMS
        for tok in _tokens(text):
            h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
            vec[h % DIMS] += 1.0 if (h >> 9) & 1 else -1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]


class FastEmbedder:
    def __init__(self) -> None:
        from fastembed import TextEmbedding  # optional dependency

        self.model = TextEmbedding("BAAI/bge-small-en-v1.5")

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [list(map(float, v)) for v in self.model.embed(texts)]


def make_embedder(kind: str) -> Embedder:
    return FastEmbedder() if kind == "fastembed" else HashEmbedder()


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


def chunk_markdown(source: str, text: str) -> list[tuple[str, str]]:
    """Split a markdown file into one chunk per '## ' section (heading kept with its text)."""
    parts = re.split(r"\n(?=## )", text.strip())
    chunks = []
    for part in parts:
        body = part.strip()
        if body.startswith("# ") and "\n## " not in body and len(body.splitlines()) <= 2:
            continue  # title-only block
        if body:
            chunks.append((source, body))
    return chunks


def load_kb_chunks(embedder: Embedder, kb_dir: Path = KB_DIR) -> list[Chunk]:
    raw: list[tuple[str, str]] = []
    for path in sorted(kb_dir.glob("*.md")):
        raw.extend(chunk_markdown(path.name, path.read_text(encoding="utf-8")))
    vectors = embedder.embed([t for _, t in raw])
    return [Chunk(source=s, text=t, embedding=v) for (s, t), v in zip(raw, vectors)]


def chunk_question(chunk_text: str) -> str:
    first = chunk_text.splitlines()[0]
    return first.lstrip("#").strip()


def chunk_answer(chunk_text: str) -> str:
    lines = chunk_text.splitlines()[1:]
    return " ".join(line.strip() for line in lines if line.strip())
