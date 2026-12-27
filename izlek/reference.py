"""Explicit, single-topic Wikipedia search. Never accepts files, history or a URL."""
from __future__ import annotations

from http.client import HTTPSConnection, HTTPException
import json
import re
from time import monotonic
import unicodedata
from urllib.parse import quote, urlencode

from .questions import fold


class ReferenceError(RuntimeError):
    """Safe to display without exposing the query or an upstream error body."""


_HOSTS = {"tr": "tr.wikipedia.org", "en": "en.wikipedia.org"}
_LIMIT = 128 * 1024
_INVALID = "Web araması için 2–160 karakterlik kısa bir konu yazın. Bağlantı ve kişisel bilgi eklemeyin."
_UNAVAILABLE = "Vikipedi’ye ulaşılamadı. Bağlantınızı kontrol edip yeniden deneyin."
_NO_RESULT = "Vikipedi’de uygun bir madde bulunamadı. Konuyu daha kısa veya farklı bir adla arayın."


def clean_topic(value: str) -> str:
    # Keep the user-supplied subject. Never expand it with document terms.
    if not isinstance(value, str) or not 2 <= len(value) <= 160:
        raise ReferenceError(_INVALID)
    text = unicodedata.normalize("NFC", value).strip(" .?!\t")
    if re.search(r"[@:/\\\x00-\x1f]|www\.|\d{8,}", text, re.I):
        raise ReferenceError(_INVALID)
    text = re.sub(r"^(?:what (?:is|are)|who (?:is|was)|tell me about|explain)\s+", "", text, flags=re.I)
    text = re.sub(r"\s+(?:nedir|ne demek|kimdir|nasıl çalışır|hakkında bilgi ver|"
                  r"ne işe yarar|açıklar mısın)$", "", text, flags=re.I)
    text = " ".join(text.split())
    if len(text) < 2 or not any(c.isalpha() for c in text):
        raise ReferenceError(_INVALID)
    return text


def _request(host, deadline, **options):
    params = urlencode(dict(action="query", format="json", formatversion=2, **options))
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise ReferenceError(_UNAVAILABLE)
    conn = HTTPSConnection(host, timeout=min(8, remaining))
    try:
        conn.request("GET", "/w/api.php?" + params, headers={
            "User-Agent": "Izlek/1.0 (interactive local document assistant)",
            "Accept": "application/json",
        })
        response = conn.getresponse()
        if response.status == 429:
            raise ReferenceError("Vikipedi arama sınırına ulaşıldı. Biraz sonra tekrar deneyin.")
        if response.status != 200:  # In particular, never follow redirects.
            raise ReferenceError(_UNAVAILABLE)
        raw = response.read(_LIMIT + 1)
        if len(raw) > _LIMIT:
            raise ReferenceError(_UNAVAILABLE)
        payload = json.loads(raw)
    except TimeoutError as exc:
        raise ReferenceError("Vikipedi araması zaman aşımına uğradı. Tekrar deneyin.") from exc
    except (HTTPException, OSError, ValueError, RecursionError) as exc:
        raise ReferenceError(_UNAVAILABLE) from exc
    finally:
        conn.close()

    if not isinstance(payload, dict) or "error" in payload:
        raise ReferenceError(_UNAVAILABLE)
    query = payload.get("query", {})
    pages = query.get("pages", []) if isinstance(query, dict) else None
    if not isinstance(pages, list):
        raise ReferenceError(_UNAVAILABLE)
    ranked = [p for p in pages if isinstance(p, dict) and type(p.get("index", 0)) is int]
    for page in sorted(ranked, key=lambda p: p.get("index", 999)):
        props = page.get("pageprops", {})
        if (page.get("ns", 0) != 0 or "missing" in page or not isinstance(props, dict)
                or "disambiguation" in props):
            continue
        title, text = page.get("title"), page.get("extract")
        if not isinstance(title, str) or not isinstance(text, str) or not text.strip():
            continue
        title = title.strip()
        if not title or len(title) > 255 or title in (".", ".."):
            continue
        slug = quote(title.replace(" ", "_"), safe="")
        yield title, f"https://{host}/wiki/{slug}", text


def _words(text):
    return re.findall(r"[^\W_]+", fold(text))


def _swaps(word):
    if word.isalpha() and 5 <= len(word) <= 12:
        for i in range(len(word) - 1):
            if word[i] != word[i+1]:
                yield word[:i] + word[i+1] + word[i] + word[i+2:]


def matches_subject(topic, text):
    required = set(_words(topic)) - {"the", "of", "ve", "ile"}
    words = set(_words(text))
    missing = required - words
    return bool(required) and (not missing or (len(missing) == 1 and
                               not words.isdisjoint(_swaps(next(iter(missing))))))


def _passage(topic, title, text):
    # A search hit can be an unrelated article mentioning only one term.
    # Require the complete topic in its title or one short local passage.
    if matches_subject(topic, title):
        return " ".join(text.split())[:1800], None
    # Prefer a named section to a link or passing mention in the introduction.
    sections = re.split(r"(?m)^=+\s*([^=\n]+?)\s*=+\s*$", text)
    for heading, body in zip(sections[1::2], sections[2::2]):
        if matches_subject(topic, heading) and body.strip():
            return " ".join((heading + "\n" + body).split())[:1800], heading
    for paragraph in text.splitlines():
        if len(paragraph) >= 30 and matches_subject(topic, paragraph[:1800]):
            return " ".join(paragraph.split())[:1800], None
    return None


def _search(topic, language, deadline, *, retry=False, detail=True):
    host = _HOSTS[language]
    query = topic
    if retry:
        # One bounded alternate query. Accept only adjacent transpositions.
        first, *rest = _words(topic)
        variants = list(_swaps(first))
        if not variants or not rest:
            return None
        query = "(" + " OR ".join(variants) + ") " + " ".join(rest)
    pages = list(_request(host, deadline, generator="search", gsrsearch=query, gsrnamespace=0,
                          gsrlimit=3, prop="extracts|pageprops", ppprop="disambiguation",
                          exlimit=3, exintro=1, explaintext=1, exchars=1200))
    for title, url, intro in pages:
        passage = _passage(topic, title, intro)
        if passage:
            return dict(title=title, url=url, text=passage[0], language=language)
    if pages and detail:
        # A subtopic may have its own section much later in the first result.
        for title, url, text in _request(host, deadline, titles=pages[0][0],
                                         prop="extracts", explaintext=1, exsectionformat="wiki"):
            passage = _passage(topic, title, text)
            if passage:
                body, heading = passage
                result = dict(title=title, url=url, text=body, language=language)
                if heading:
                    result["section"] = heading
                    result["url"] += "#" + quote(heading.replace(" ", "_"), safe="'")
                return result
    return None


def lookup(topic: str, language: str = "tr") -> dict[str, str]:
    """Search a named edition, or explicitly opt into Turkish then English."""
    if not isinstance(language, str) or language not in ("tr", "en", "auto"):
        raise ReferenceError("Vikipedi arama dili Türkçe veya İngilizce olmalı.")
    topic = clean_topic(topic)
    deadline = monotonic() + 15
    if language == "auto":
        result = _search(topic, "tr", deadline, detail=False)
        if result:
            return result
        topic = re.sub(r"\s+algoritma(?:s[ıi])?$", " algorithm", topic, flags=re.I)
        language = "en"
    result = _search(topic, language, deadline) or _search(topic, language, deadline, retry=True)
    if not result:
        raise ReferenceError(_NO_RESULT)
    return result
