"""Optional Google organic results via SerpApi. Only the approved subject is searched."""
from __future__ import annotations

from http.client import HTTPSConnection, HTTPException
import json
import os
from urllib.parse import urlencode

from .page_reader import safe_url
from .reference import ReferenceError


_MAX_BYTES = 512 * 1024
_UNAVAILABLE = "Google araması için SerpApi’ye ulaşılamadı. Daha sonra tekrar deneyin."


def configured() -> bool:
    return bool(os.environ.get("SERPAPI_API_KEY", "").strip())


def search(topic: str, language: str, timeout=8, *, api_key=None) -> list[dict]:
    """Return ranked HTTPS results. Call only after validating the confirmed topic."""
    key = (api_key or os.environ.get("SERPAPI_API_KEY", "")).strip()
    if not key:
        raise ReferenceError("Google araması için sunucuda SERPAPI_API_KEY ayarlayın.")
    if len(key) > 256 or not key.isascii() or not key.isalnum():
        raise ReferenceError("SerpApi anahtarını kontrol edin.")
    if language not in ("tr", "en"):
        raise ReferenceError("Google arama dili Türkçe veya İngilizce olmalı.")
    if not isinstance(topic, str) or not 2 <= len(topic.strip()) <= 160:
        raise ReferenceError("Google araması için 2–160 karakterlik bir konu girin.")
    if timeout <= 0:
        raise ReferenceError(_UNAVAILABLE)

    # Keep the authenticated request entirely server-side. Never log the URL or
    # propagate provider errors, as either may contain credentials or the topic.
    params = urlencode(dict(engine="google", q=topic, hl=language,
                            gl="tr" if language == "tr" else "us", api_key=key))
    conn = HTTPSConnection("serpapi.com", timeout=timeout)
    try:
        conn.request("GET", "/search.json?" + params, headers={"Accept": "application/json"})
        response = conn.getresponse()
        if response.status in (401, 403):
            raise ReferenceError("SerpApi erişimi reddetti. Google arama anahtarını kontrol edin.")
        if response.status == 429:
            raise ReferenceError("SerpApi arama sınırına ulaşıldı. Kotanızı kontrol edin.")
        if response.status != 200:
            raise ReferenceError(_UNAVAILABLE)
        raw = response.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            raise ReferenceError(_UNAVAILABLE)
        data = json.loads(raw)
    except TimeoutError:
        raise ReferenceError("Google araması zaman aşımına uğradı. Tekrar deneyin.") from None
    except (HTTPException, OSError, ValueError, RecursionError):
        raise ReferenceError(_UNAVAILABLE) from None
    finally:
        conn.close()

    if not isinstance(data, dict) or "error" in data:
        raise ReferenceError(_UNAVAILABLE)
    entries = data.get("organic_results", [])
    if not isinstance(entries, list):
        raise ReferenceError(_UNAVAILABLE)
    results, seen = [], set()
    for row in entries:
        if not isinstance(row, dict):
            continue
        title, url, text = row.get("title"), row.get("link"), row.get("snippet")
        if any(not isinstance(v, str) or not v.strip() or key in v for v in (title, url, text)):
            continue
        if not url.startswith("https://") or url in seen or not safe_url(url):
            continue
        seen.add(url)
        results.append(dict(title=" ".join(title.split())[:220], url=url, text=" ".join(text.split())[:900]))
        if len(results) == 8:
            break
    return results
