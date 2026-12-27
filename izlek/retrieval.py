"""Hybrid retrieval with a document-local, immutable index and page-local quotes."""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field

import numpy as np

from .questions import fold as _fold, is_topic


CHUNK_SIZE = 700
OVERLAP = 100
BATCH_SIZE = 16


@dataclass(frozen=True, slots=True)
class Chunk:
    page_index: int
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class Index:
    # Offsets refer to Document.pages. Keep no additional copy of the text.
    chunks: tuple[Chunk, ...]
    vectors: bytes = field(repr=False)

    def __len__(self):
        return len(self.chunks)

    @property
    def nbytes(self):
        return len(self.vectors)

    def matrix(self):
        if not self.chunks:
            return np.frombuffer(self.vectors, dtype=np.float32).reshape(0, 0)
        return np.frombuffer(self.vectors, dtype=np.float32).reshape(len(self), -1)


def _chunks(i, text):
    """Keep lines (including table rows) intact when possible, then sentences."""
    start = 0
    while start < len(text):
        end = min(start + CHUNK_SIZE, len(text))
        if end < len(text):
            lower = start + CHUNK_SIZE // 2
            line = text.rfind("\n", lower, end)
            if line >= lower:
                end = line + 1
                # When a short table straddles a boundary, move its heading
                # into the next passage. Do not synthesize a non-verbatim row.
                if "|" in text[end:end + CHUNK_SIZE].partition("\n")[0]:
                    boundary = end
                    while boundary >= lower:
                        row = text.rfind("\n", start, boundary - 1) + 1
                        if "|" not in text[row:boundary]:
                            end = boundary
                            break
                        if row < lower:
                            break
                        boundary = row
            else:
                stops = list(re.finditer(r"[.!?]\s", text[lower:end]))
                space = text.rfind(" ", lower, end)
                if stops:
                    end = lower + stops[-1].end()
                elif space >= lower:
                    end = space + 1
        if text[start:end].strip():
            yield Chunk(i, start, end)
        if end == len(text):
            break
        # At least half a chunk consumed before overlap, even for an unbroken ID.
        boundary = text.find("\n", end - OVERLAP, end - 1)
        if boundary < 0 and text[end - 1] == "\n":
            # The preceding line is longer than the overlap. Never start
            # partway through a row and detach a price from its label.
            start = end
            continue
        if boundary < 0:
            boundary = text.find(" ", end - OVERLAP, end)
        start = boundary + 1 if boundary >= 0 else end - OVERLAP


def _unit_vectors(embed, inputs):
    vectors = np.asarray(embed(inputs), dtype=np.float32)
    if vectors.ndim != 2 or vectors.shape[0] != len(inputs) or not vectors.shape[1]:
        raise ValueError("Vektör sayısı veya boyutu geçersiz.")
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    if not np.isfinite(norms).all() or (norms == 0).any():
        raise ValueError("Geçersiz belge vektörü.")
    return vectors / norms


def build_index(pages: list[dict], embed) -> Index:
    """Embed bounded batches once per upload. Only the owning document holds the index."""
    chunks = tuple(c for i, page in enumerate(pages) for c in _chunks(i, page["text"]))
    batches = []
    for i in range(0, len(chunks), BATCH_SIZE):
        inputs = ["search_document: " + pages[c.page_index]["text"][c.start:c.end].strip()
                  for c in chunks[i:i + BATCH_SIZE]]
        batches.append(_unit_vectors(embed, inputs))
    return Index(chunks, np.concatenate(batches).tobytes() if batches else b"")


_STOP = frozenset("""
ve veya ile ne nedir hangi nasil kim bana misin mu mi bir bu su de da
the of to what which where when can could you is are for in at on a an and
""".split())
_BROAD = re.compile(r"\b(?:ozet\w*|ana fikir|karsilastir\w*|farklari|summari[sz]\w*|summary|compare|differences)\b")
_DIGIT = re.compile(r"\b(?:rakam\w*|sayi\w*|digits?|numbers?)\b")


def _terms(text):
    return set(re.findall(r"[^\W_]+", _fold(text))) - _STOP


def _keywords(query, passages):
    """IDF-weighted query coverage, allowing partial credit for inflected words."""
    if not query:
        return np.zeros(len(passages))
    hits, frequency = [], Counter()
    for passage in passages:
        words = _terms(passage)
        stems = {word[:5] for word in words if len(word) >= 5 and word.isalpha()}
        direct = query & words
        partial = {q for q in query - direct if q.isalpha() and q[:5] in stems}
        frequency.update(direct | partial)
        hits.append((direct, partial))
    weights = {q: 1 + math.log((len(passages) + 1) / (frequency[q] + 1)) for q in query}
    total = sum(weights.values())
    return np.asarray([(sum(weights[q] for q in direct) + .65 * sum(weights[q] for q in partial))
                       / total for direct, partial in hits])


def _source(doc, page, quote):
    result = dict(document_id=doc.id, name=doc.name, page=page["page"],
                  method=page["method"], quote=quote)
    if page.get("kind"):
        result["kind"] = page["kind"]
    return result


def _clip(quote, budget, terms):
    """Keep an exact term and, if possible, its whole row in a small remaining budget."""
    if len(quote) <= budget:
        return quote
    matches = [m for m in re.finditer(r"[^\W_]+", quote) if _fold(m[0]) in terms]
    if not matches:
        return quote[:budget].rstrip()
    anchor = max(matches, key=lambda m: len(m[0]))
    left = quote.rfind("\n", 0, anchor.start()) + 1
    right = quote.find("\n", anchor.end())
    if right < 0:
        right = len(quote)
    if right - left <= budget:
        return quote[left:right].strip()
    start = min(right - budget, max(left, anchor.start() - budget // 3))
    return quote[start:start + budget].strip()


def retrieve(question: str, docs: dict, embed, *, history: list[dict] | None = None,
             limit: int = 3, budget: int = 2500) -> list[dict]:
    """Select exact page substrings. No lexical threshold can suppress a dense match."""
    indexed = [doc for doc in docs.values() if doc.index]
    if not indexed or limit <= 0 or budget <= 0:
        return []
    # Resolve short follow-ups with the topic of the previous turn. The history
    # can affect ranking, but only document text can enter the returned evidence.
    previous = ""
    topic = is_topic(question)
    if history and not topic and len(question.split()) <= 7:
        previous = history[-1].get("question", "")[:250]
    text = question + ("\n" + previous if previous else "")
    vector = _unit_vectors(embed, ["search_query: " + text])[0]
    matrix = np.concatenate([d.index.matrix() for d in indexed])
    cosine = matrix @ vector
    entries = [(d, d.pages[c.page_index], c) for d in indexed for c in d.index.chunks]
    quotes = [page["text"][c.start:c.end].strip() for _, page, c in entries]
    terms = _terms(question)
    lexical = _keywords(terms, quotes)
    if previous:
        lexical = .8 * lexical + .2 * _keywords(_terms(previous), quotes)
    scores = .6 * cosine + .4 * lexical
    folded = _fold(question)
    digit_request = _DIGIT.search(folded)
    for i, (doc, page, _) in enumerate(entries):
        if _fold(doc.name) in folded:
            scores[i] += .4
        if digit_request and page.get("kind") == "digit":
            scores[i] += .35
    # A generic topic query has no useful terms in common with a title.
    # Preserve the opening of each document, even when a later chunk ranks higher.
    def opening(i):
        doc, _, chunk = entries[i]
        return topic and chunk == doc.index.chunks[0]

    order = sorted(range(len(entries)), key=lambda i: (not opening(i), -scores[i]))

    # Small inputs need no lossy pruning. Merge overlapping passages back into
    # each original page and order the most relevant page first.
    pages = {}
    for i in order:
        doc, page, _ = entries[i]
        pages.setdefault((doc.id, page["page"]), (doc, page))
    if len(pages) <= limit and sum(len(p["text"]) for _, p in pages.values()) <= budget:
        return [_source(d, p, p["text"]) for d, p in pages.values()]

    broad = topic or bool(_BROAD.search(folded))
    selected, sources = [], []
    seen_docs, seen_pages = set(), set()
    while order and len(sources) < limit and budget > 0:
        # Summaries and comparisons favour coverage. Specific questions can
        # still take several strong matches from the same page or document.
        def priority(i):
            d, p, _ = entries[i]
            fresh_doc = d.id not in seen_docs
            fresh_page = (d.id, p["page"]) not in seen_pages
            bonus = .045 * fresh_doc + .025 * fresh_page
            redundancy = max((float(matrix[i] @ matrix[j]) for j in selected), default=0)
            return broad and fresh_doc, opening(i), broad and fresh_page, scores[i] + bonus - .12 * max(0, redundancy)

        best = max(order, key=priority)
        doc, page, _ = entries[best]
        quote = _clip(quotes[best], budget, terms)
        if not quote:
            break
        selected.append(best)
        seen_docs.add(doc.id)
        seen_pages.add((doc.id, page["page"]))
        order = [i for i in order if entries[i][0].id != doc.id or quotes[i] != quotes[best]]
        sources.append(_source(doc, page, quote))
        budget -= len(quote)
    return sources
