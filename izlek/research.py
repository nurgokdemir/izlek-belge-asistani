"""Collect bounded web evidence. Outbound text comes only from the confirmed field."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from http.client import HTTPSConnection, HTTPException
import re
from urllib.parse import parse_qs, urlencode, urlsplit
import xml.etree.ElementTree as ET

from . import google_search, page_reader, reference
from .questions import fold
from .reference import ReferenceError


PROVIDERS = ("wide", "google", "news", "wikipedia")
_LIMIT = 640 * 1024
_NO_RESULTS = "İlgili web kaynağı bulunamadı. Arama ifadesini kısaltın veya başka bir kaynak seçin."
_FAILED = "Arama servisine ulaşılamadı. Biraz sonra yeniden deneyin veya başka bir kaynak seçin."


def _get(host, path, params):
    conn = HTTPSConnection(host, timeout=6)
    try:
        conn.request("GET", path + "?" + urlencode(params), headers={
            "User-Agent": "Izlek/1.0 (interactive local document assistant)",
            "Accept": "text/html, application/rss+xml, application/json",
        })
        r = conn.getresponse()
        if r.status != 200:
            raise ReferenceError(_FAILED)
        body = r.read(_LIMIT + 1)
        if len(body) > _LIMIT:
            raise ReferenceError(_FAILED)
        return body
    except (OSError, HTTPException, ValueError):
        raise ReferenceError(_FAILED) from None
    finally:
        conn.close()


class _SearchResults(HTMLParser):
    """Pair organic result links and previews in the lightweight results page."""

    def __init__(self):
        super().__init__()
        self.rows = []
        self.pending = None
        self.capture = ""
        self.buffer = []

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        classes = (fields.get("class") or "").split()
        if tag == "a" and "result-link" in classes:
            self.pending = {"url": fields.get("href") or ""}
        elif tag != "td" or "result-snippet" not in classes or not self.pending:
            return
        self.capture = tag
        self.buffer = []

    def handle_data(self, data):
        if self.capture:
            self.buffer.append(data)

    def handle_endtag(self, tag):
        if tag != self.capture or not self.pending:
            return
        self.capture = ""
        text = " ".join("".join(self.buffer).split())
        if tag == "a":
            self.pending["title"] = text[:220]
        else:
            row, self.pending = self.pending, None
            if not text or not row.get("title"):
                return
            try:
                parts = urlsplit(row["url"])
                if parts.hostname in ("duckduckgo.com", "lite.duckduckgo.com") and parts.path == "/l/":
                    row["url"] = parse_qs(parts.query, max_num_fields=12).get("uddg", [""])[0]
            except ValueError:
                return
            if page_reader.safe_url(row["url"]) and row["url"].startswith("https://"):
                self.rows.append(dict(row, text=text[:800]))


def _duck(topic):
    body = _get("lite.duckduckgo.com", "/lite/", {"q": topic})
    parser = _SearchResults()
    try:
        parser.feed(body.decode("utf-8", "replace"))
        parser.close()
    except (AssertionError, ValueError, RecursionError):
        raise ReferenceError(_FAILED) from None
    return parser.rows[:12]


def _news(topic, language):
    locale = ("US", "en") if language == "en" else ("TR", "tr")
    country, lang = locale
    raw = _get("news.google.com", "/rss/search",
               {"q": topic, "hl": lang, "gl": country, "ceid": country + ":" + lang})
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise ReferenceError(_FAILED)
    try:
        items = ET.fromstring(raw).findall("./channel/item")
    except (ET.ParseError, ValueError, LookupError):
        raise ReferenceError(_FAILED) from None
    found, outlets = [], set()
    for item in items:
        title = " ".join(item.findtext("title", "").split())[:235]
        url = item.findtext("link", "")
        outlet = item.findtext("source", "").strip()[:90]
        if (not title or not outlet or outlet in outlets or not page_reader.safe_url(url)
                or urlsplit(url).hostname != "news.google.com" or not url.startswith("https://")):
            continue
        try:
            date = parsedate_to_datetime(item.findtext("pubDate", "")).date().isoformat()
        except (ValueError, OverflowError, TypeError):
            date = ""
        outlets.add(outlet)
        found.append(dict(title=title, url=url, text=(date + " " + title).strip(),
                          publisher=outlet, date=date))
    return sorted(found, key=lambda r: r["date"], reverse=True)


def _terms(value):
    words = re.findall(r"[^\W_]+", fold(value))
    # Match common Turkish suffixes and allow an English translation in search results.
    skip = {"the", "and", "are", "what", "how", "bir", "icin", "ile", "ve", "bu", "ne",
            "son", "sonuc", "haberler", "hakkinda", "guncel", "latest", "news", "bugun"}
    return {re.sub(r"^(algoritma(si)?|algorithm)$", "algorithm", w)
            for w in words if len(w) >= 2 and w not in skip}


def _relevant(rows, topic, headlines=False):
    required = _terms(topic)
    results, seen = [], set()
    for row in rows:
        host = row.get("publisher") or urlsplit(row["url"]).hostname.removeprefix("www.")
        if host in seen:
            continue
        terms = _terms(row["title"] + " " + row["text"])
        hits = sum(any(t == w or (len(w) >= 5 and t.startswith(w[:5]))
                       or (len(w) >= 5 and reference.matches_subject(w, t)) for t in terms)
                   for w in required)
        if required and (hits == 0 or hits * 2 < len(required) or
                         (headlines and len(required) <= 2 and hits < len(required))):
            continue
        results.append((hits, row))
        seen.add(host)
    results.sort(key=lambda pair: -pair[0])
    return [row for _, row in results[:3]]


def _enrich(row, topic, engine):
    text = page_reader.read_passage(row["url"], topic)
    if len(text) < 80 or text.startswith(row["title"] + " - "):
        text = ""
    if text and row["text"] not in text:
        text = row["text"][:245] + " " + text
    return dict(row, engine=engine, kind="page" if text else "snippet",
                text=text or row["text"])


def search(topic, language, provider, *, api_key=None):
    """Send a short approved query to the selected service, never model prompts."""
    if provider not in PROVIDERS or language not in ("tr", "en"):
        raise ReferenceError("Geçersiz arama kaynağı veya dili.")
    topic = reference.clean_topic(topic)
    if provider == "wikipedia":
        article = reference.lookup(topic, "en" if language == "en" else "auto")
        return [dict(article, engine="Vikipedi", kind="page")]
    if provider == "news":
        rows = _relevant(_news(topic, language), topic, headlines=True)
        if not rows:
            raise ReferenceError(_NO_RESULTS)
        return [dict(row, engine="Google Haberler", kind="headline") for row in rows]
    if provider == "google":
        engine = "Google · SerpApi"
        rows = _relevant(google_search.search(topic, language, api_key=api_key), topic)
    else:
        engine = "DuckDuckGo"
        try:
            rows = _relevant(_duck(topic), topic)
        except ReferenceError:
            rows = []
        if not rows:
            # These alternatives are disclosed in the wide-search confirmation.
            for alternate in ("news", "wikipedia"):
                try:
                    return search(topic, language, alternate)
                except ReferenceError:
                    continue
            raise ReferenceError("Web aramasında uygun sonuç alınamadı. Başka bir arama ifadesi veya Google seçin.")
    if not rows:
        raise ReferenceError(_NO_RESULTS)
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(lambda row: _enrich(row, topic, engine), rows))
