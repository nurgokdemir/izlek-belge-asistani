"""A bounded, single-process in-memory workspace per signed session."""
from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256
from secrets import token_hex
from threading import RLock
from time import monotonic
from .retrieval import Index

MAX_DOCUMENTS = 10
MAX_SESSION_BYTES = 50 * 1024**2
MAX_SESSION_CHARS = 800_000
MAX_TOTAL_BYTES = 192 * 1024**2


class CapacityError(ValueError):
    pass


@dataclass(frozen=True)
class Document:
    id: str
    name: str
    digest: str
    data: bytes = field(repr=False)
    pages: list[dict] = field(repr=False)
    example: bool = False
    index: Index | None = field(default=None, repr=False)

    def info(self):
        digit = len(self.pages) == 1 and self.pages[0].get("kind") == "digit"
        return dict(id=self.id, name=self.name, size=len(self.data), pages=len(self.pages),
                    ocr_pages=sum(p["method"] == "ocr" for p in self.pages),
                    digit=digit, digit_value=self.pages[0]["text"] if digit else None,
                    warnings=[dict(page=p["page"], message=p["warning"])
                              for p in self.pages if p.get("warning")], example=self.example)


@dataclass
class Space:
    touched: float
    documents: dict[str, Document] = field(default_factory=dict)


class Store:
    def __init__(self, ttl=3600, clock=monotonic):
        self._spaces: dict[str, Space] = {}
        self._lock = RLock()
        self.clock, self.ttl = clock, ttl

    def purge(self):
        with self._lock:
            now = self.clock()
            for key in list(self._spaces):
                if now - self._spaces[key].touched >= self.ttl:
                    del self._spaces[key]

    def snapshot(self, sid):
        with self._lock:
            self.purge()
            space = self._spaces.get(sid)
            if not space:
                return {}
            space.touched = self.clock()
            return dict(space.documents)

    def put(self, sid, name, data, pages, example=False, *, index=None):
        digest = sha256(data).digest()
        with self._lock:
            docs = self.snapshot(sid)
            for doc in docs.values():
                if doc.digest == digest:
                    return doc, False
            if len(docs) >= MAX_DOCUMENTS or sum(len(d.data) for d in docs.values()) + len(data) > MAX_SESSION_BYTES:
                raise CapacityError("Bir oturuma en fazla 10 belge ve toplam 50 MB ekleyebilirsiniz.")
            if sum(len(p["text"]) for d in docs.values() for p in d.pages) + sum(
                    len(p["text"]) for p in pages) > MAX_SESSION_CHARS:
                raise CapacityError("Oturumdaki toplam metin 800.000 karakteri aşamaz.")
            memory = sum(len(d.data) + (d.index.nbytes if d.index else 0) + 4 * sum(len(p["text"]) for p in d.pages)
                         for s in self._spaces.values() for d in s.documents.values())
            if memory + len(data) + (index.nbytes if index else 0) + 4 * sum(len(p["text"]) for p in pages) > MAX_TOTAL_BYTES:
                raise CapacityError("Bellek sınırına ulaşıldı. Bazı belgeleri silip yeniden deneyin.")
            doc = Document(token_hex(12), name, digest, data, pages, example, index)
            self._spaces.setdefault(sid, Space(self.clock())).documents[doc.id] = doc
            return doc, True

    def delete(self, sid, key=None):
        with self._lock:
            if key is None:
                self._spaces.pop(sid, None)
                return True
            if key not in self.snapshot(sid):
                return False
            del self._spaces[sid].documents[key]
            if not self._spaces[sid].documents:
                del self._spaces[sid]
            return True
