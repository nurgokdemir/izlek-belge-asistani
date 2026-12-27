"""Read one relevant paragraph from an HTTPS search result, without a browser."""
from __future__ import annotations

from html.parser import HTMLParser
from http.client import HTTPSConnection, HTTPException
import ipaddress
import re
import socket
import ssl
from threading import BoundedSemaphore, Thread
from time import monotonic
from urllib.parse import quote, urlsplit

from .questions import fold


_LIMIT = 512 * 1024
_SLOTS = BoundedSemaphore(8)
_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_PRIVATE = frozenset("localhost local localdomain lan home arpa intranet corp private internal "
                     "invalid onion alt example test".split())


def safe_url(url: str) -> bool:
    """Check syntax for display. Network access additionally requires public DNS answers."""
    if (not isinstance(url, str) or not 1 <= len(url) <= 2048 or "\\" in url
            or not url.isprintable() or any(c.isspace() for c in url)):
        return False
    try:
        parts = urlsplit(url)
        host = parts.hostname
    except ValueError:
        return False
    if parts.scheme not in ("http", "https") or not host or len(host) > 253:
        return False
    port = "443" if parts.scheme == "https" else "80"
    if not parts.netloc.isascii() or parts.netloc.lower() not in (host, host + ":" + port):
        return False
    labels = host.split(".")
    return (len(labels) >= 2 and labels[-1] not in _PRIVATE
            and bool(re.fullmatch(r"[a-z]{2,63}|xn--[a-z0-9-]{2,59}", labels[-1]))
            and all(_LABEL.fullmatch(label) for label in labels))


def _resolve(host):
    # An absolute name avoids local DNS search suffixes. Check every answer,
    # then use a numeric socket address without another hostname lookup.
    entries = socket.getaddrinfo(host + ".", 443, type=socket.SOCK_STREAM)
    if not entries:
        raise ValueError("No address")
    for family, _, _, _, addr in entries:
        ip = ipaddress.ip_address(addr[0])
        if (not ip.is_global or ip.is_multicast or ip.is_reserved
                or family not in (socket.AF_INET, socket.AF_INET6)
                or str(ip) == "168.63.129.16"
                or (ip.version == 6 and (ip.sixtofour or ip.teredo or ip.ipv4_mapped
                                          or ip.is_site_local or ip.scope_id))):
            raise ValueError("Non-public address")
    family, _, _, _, addr = min(entries, key=lambda e: e[0] != socket.AF_INET)
    return family, addr


class _Paragraphs(HTMLParser):
    """Collect visible text blocks only. Never run scripts or load subresources."""
    SKIP = {"script", "style", "head", "template", "nav", "noscript", "header",
            "footer", "iframe", "form", "svg", "aside", "button"}
    BREAK = {"p", "div", "section", "article", "li", "h1", "h2", "h3", "h4", "br", "tr"}

    def __init__(self):
        super().__init__()
        self.skip = None
        self.buffer = []
        self.blocks = []

    def flush(self):
        text = " ".join("".join(self.buffer).split())
        self.buffer.clear()
        if len(text) >= 35:
            self.blocks.append(text[:950])

    def handle_starttag(self, tag, attrs):
        if self.skip:
            return
        if tag in self.SKIP:
            self.skip = tag
        elif tag in self.BREAK:
            self.flush()

    def handle_endtag(self, tag):
        if self.skip:
            if tag == self.skip:
                self.skip = None
        elif tag in self.BREAK:
            self.flush()

    def handle_data(self, data):
        if not self.skip:
            self.buffer.append(data)


def _extract(html, topic):
    parser = _Paragraphs()
    parser.feed(html)
    parser.close()
    parser.flush()
    words = set(re.findall(r"[^\W_]+", fold(topic)))
    words -= {"the", "an", "a", "of", "is", "what", "how", "ve", "ile", "nedir", "ne", "bir", "nasil"}
    # Search engines can correct transposed letters in a name. Prefer exact
    # matches but still recognize those corrections in a different language.
    variants = {word[:i] + word[i+1] + word[i] + word[i+2:]
                for word in words if word.isalpha() and 5 <= len(word) <= 12
                for i in range(len(word)-1)} - words
    best, score = "", 0
    for block in parser.blocks:
        if "https://" in block or "http://" in block:
            continue
        terms = set(re.findall(r"[^\W_]+", fold(block)))
        hits = 2 * len(words & terms) + int(not variants.isdisjoint(terms))
        if not hits:
            continue
        # A short menu entry or citation often contains the same keywords as
        # a useful paragraph. Prefer prose and avoid page navigation.
        quality = hits + int(len(block) > 95) + int(bool(re.search(r"[.!?](?: |$)", block)))
        if len(set(block.split())) * 2 < len(block.split()):
            quality -= 2
        if quality > score:
            best, score = block, quality
    return best


def _remaining(deadline):
    seconds = deadline - monotonic()
    if seconds <= 0:
        raise TimeoutError
    return seconds


def _read(parts, topic, deadline):
    host = parts.hostname
    family, addr = _resolve(host)
    context = ssl.create_default_context()
    target = quote(parts.path or "/", safe="/%:@!$&'()*+,;=-._~")
    if parts.query:
        target += "?" + quote(parts.query, safe="/?%:@!$&'()*+,;=-._~")
    conn = HTTPSConnection(host, context=context, timeout=_remaining(deadline))
    try:
        with socket.socket(family, socket.SOCK_STREAM) as raw:
            raw.settimeout(_remaining(deadline))
            raw.connect(addr)
            raw.settimeout(_remaining(deadline))
            conn.sock = context.wrap_socket(raw, server_hostname=host)
        conn.sock.settimeout(_remaining(deadline))
        conn.request("GET", target, headers={"Accept": "text/html", "Accept-Encoding": "identity",
                                             "User-Agent": "Izlek/1.0 (local document assistant)"})
        with conn.getresponse() as response:
            if (response.status != 200 or response.headers.get_content_type() != "text/html"
                    or response.headers.get("Content-Encoding", "identity").lower() != "identity"):
                return ""
            charset = response.headers.get_content_charset("utf-8")
            if charset not in ("utf-8", "windows-1254", "iso-8859-9", "windows-1252", "iso-8859-1"):
                charset = "utf-8"
            html = response.read(_LIMIT).decode(charset, "replace")
            _remaining(deadline)
            return _extract(html, topic)
    finally:
        conn.close()


def read_passage(url: str, topic: str, timeout=5) -> str:
    """Best effort. Return an empty string on failure so search snippets still work."""
    if (not safe_url(url) or urlsplit(url).scheme != "https" or not isinstance(topic, str)
            or not topic.strip() or len(topic) > 160 or not isinstance(timeout, (int, float))
            or not timeout > 0):
        return ""
    timeout = min(timeout, 10)
    deadline = monotonic() + timeout
    result = ""

    def run():
        nonlocal result
        try:
            result = _read(urlsplit(url), topic, deadline)
        except (OSError, ValueError, HTTPException, AssertionError, RecursionError):
            pass
        finally:
            _SLOTS.release()

    # The OS resolver has no portable per-call timeout. Bound both the caller's
    # wait and the number of outstanding DNS or slow HTTP reads across requests.
    if not _SLOTS.acquire(blocking=False):
        return ""
    job = Thread(target=run, daemon=True)
    try:
        job.start()
    except RuntimeError:
        _SLOTS.release()
        return ""
    job.join(timeout)
    return result
