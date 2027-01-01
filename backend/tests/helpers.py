"""Shared check that shown text is our own wording, not quoted from Arbio's unlicensed data pack."""

import json
from functools import lru_cache

from app.arbio_data import resolve_data_dir

WINDOW = 6


def words(text: str) -> list[str]:
    return "".join(c.lower() if c.isalnum() else " " for c in text).split()


@lru_cache(maxsize=1)
def _pack_shingles() -> frozenset:
    path = resolve_data_dir()
    situations = json.loads((path / "situations.json").read_text(encoding="utf-8"))
    texts = [m["body"] for c in json.loads((path / "conversations.json").read_text(encoding="utf-8")) for m in c["messages"]]
    texts += [e["text"] for s in situations for e in s["whatCanStillHappen"]]
    texts += [s["whatIsGoingOn"] for s in situations]
    shingles = set()
    for text in texts:
        w = words(text)
        shingles.update(tuple(w[i:i + WINDOW]) for i in range(len(w) - WINDOW + 1))
    return frozenset(shingles)


def copied_phrases(text: str) -> list[str]:
    w = words(text)
    shingles = _pack_shingles()
    return [" ".join(w[i:i + WINDOW]) for i in range(len(w) - WINDOW + 1) if tuple(w[i:i + WINDOW]) in shingles]
