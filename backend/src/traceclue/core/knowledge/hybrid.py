"""Chunk-level BM25 and reciprocal rank fusion for a ready collection."""
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import replace
from math import log1p
from unicodedata import normalize

from .contracts import Passage

TERMS = re.compile(r'[a-z0-9]+(?:[-_.][a-z0-9]+)*|[\u3400-\u9fff]+')


def tokens(text: str) -> Iterable[str]:
    for word in TERMS.findall(normalize('NFKC', text).casefold()):
        if word.isascii() or len(word) == 1:
            yield word
        else:
            for i in range(len(word) - 1):
                yield word[i:i + 2]


class BM25:
    def __init__(self, passages: Iterable[Passage], k1: float = 1.5, b: float = .75):
        self.items = {p.id: p for p in passages}
        counts = {key: Counter(tokens(p.text)) for key, p in self.items.items()}
        total = len(counts)
        lengths = {key: row.total() for key, row in counts.items()}
        if not sum(lengths.values()):
            raise ValueError('Empty lexical index')
        avg = sum(lengths.values()) / total
        df = Counter(term for row in counts.values() for term in row)
        self.postings: dict[str, list[tuple[str, float]]] = defaultdict(list)
        for key, row in counts.items():
            norm = k1 * (1 - b + b * lengths[key] / avg)
            for term, freq in row.items():
                idf = log1p((total - df[term] + .5) / (df[term] + .5))
                self.postings[term].append((key, idf * freq * (k1 + 1) / (freq + norm)))

    def search(self, query: str, limit: int) -> list[Passage]:
        scores: Counter[str] = Counter()
        for token in dict.fromkeys(tokens(query)):
            for key, weight in self.postings.get(token, ()):
                scores[key] += weight
        return [replace(self.items[key], score=scores[key])
                for key in sorted(scores, key=lambda x: (-scores[x], x))[:limit]]


def fuse(*channels: Sequence[Passage], k: int = 60) -> list[Passage]:
    scores: Counter[str] = Counter()
    items = {}
    for channel in channels:
        seen = set()
        for rank, hit in enumerate(channel, 1):
            if hit.id not in seen:
                scores[hit.id] += 1 / (k + rank)
                items.setdefault(hit.id, hit)
                seen.add(hit.id)
    # Stable ties prefer the first channel, then its earlier ranks.
    return [replace(items[key], score=value) for key, value in scores.most_common()]


def select_hits(ranked: Sequence[Passage], limit: int, cap: int | None) -> list[Passage]:
    if limit < 1 or (cap is not None and cap < 1):
        raise ValueError('Expected positive limits')
    counts: Counter[str] = Counter()
    result = []
    for hit in ranked:
        doc = hit.source.doc_id
        if cap is None or counts[doc] < cap:
            counts[doc] += 1
            result.append(hit)
            if len(result) == limit:
                break
    return result
