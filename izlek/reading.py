# Legacy benchmark module. Production uses retrieval.py and grounded.py.
"""Explicit requests to read a page, separate from factual retrieval."""
from __future__ import annotations

import re

from .spelling import one_edit

# Closed vocabulary keeps a specific question such as "resimdeki seri numarası
# ne?" on the ordinary evidence path. Do not infer scenes, people or objects.
_CONTEXT = set("""
bu bunu burada burda orada orda su sunu ben bana lutfen acaba peki simdi olarak
yukledigim yukledigimde yuklenen attigim gonderdigim paylastigim cektigim
bir hangi ne nedir neydi nedirler hangisi hangileri kac var goruyorsun gorunuyor
gosteriyor yazan yazilmis yazili yaziyor yaziyo yaziyorlar yaziyordu yazmakta
yazdim yazmis yazilmis yazmisim yazar yazdigini yazdigim yaziyi yazi yazilari
metni metin icerigi icinde ustunde uzerinde icindeki uzerindeki sadece tek
oku okuyabilir okur okurmusun okuyabiliyor soyle soyler soyleyebilir
misin musun misiniz musunuz bana verir goster aktar cikar yaz anlat acikla
rakam rakami rakamlar rakamlari sayi sayisi sayiyi sayilar sayilari numara
numarayi rakamdir sayidir midir mi mu el yazisi elyazisi
the this a in on is are here can you see read tell me what which it s of shown
written says say does show there number numbers digit digits text handwriting
handwritten please transcribe extract visible displayed identify image photo
picture photograph scan document page file screenshot describe uploaded attached
""".split())
_VISUAL = re.compile(
    r"(?:res(?:im|m)|gorsel|fotograf|foto|fotograft|kagit|defter|sayfa|belge|dosya|"
    r"sekil|ekran|goruntu|not)(?:i|u|yi|yu|in|un|nin|nun|da|de|ta|te|daki|deki|taki|teki|"
    r"inde|inda|unde|undeki|indeki|indaki|si|sini|ni|nu|ini|unu|den|dan|ten|tan)?"
)
_NUMBERS = set("rakam rakami rakamlar rakamlari sayi sayiyi sayilar sayilari numara numarayi rakamdir sayidir number numbers digit digits".split())
_READ = set("""
oku okur okuyabilir okuyabiliyor okurmusun yazi yaziyi yazilari metin metni
yaziyor yaziyo yazmakta yaziyordu yazilmis yazili yazan yazmisim yazdim yazdigini
yazdigim yazmis read transcribe written says say handwriting text extract
""".split())
_SCENE = set("gorsel resim foto fotograf resmi resmin belgenin this image photo picture photograph screenshot scan burada burda bu bunu".split())


# Repair at most one clearly recognizable reading word. Never correct a name,
# a number, arbitrary document text, or an extra qualifier by dropping it.
_READING_WORDS = _NUMBERS | _READ | set("""
nedir hangi hangisi rakamlar sayisi gorsel fotograf fotografta fotograftaki
resim resimde resimdeki gorselde gorseldeki defterde resmin uzerinde
goruyorsun gorunuyor which picture image photo photograph please
""".split())
_READING_WORDS = {word for word in _READING_WORDS if len(word) >= 5}


def _reading_words(folded):
    words = re.findall(r"[a-z0-9]+", folded)
    # A stray key in the middle of a word can otherwise split it in two.
    # A normal comma between two valid words stays a separator.
    def known(word):
        return word in _CONTEXT or _VISUAL.fullmatch(word)

    if all(map(known, words)):
        return words
    words = re.findall(r"[a-z0-9]+(?:[.,;:][a-z]+)?", folded)
    unknown = [i for i, w in enumerate(words) if not known(w)]
    if len(unknown) != 1:
        return []
    i = unknown[0]
    token = words[i]
    if not 4 <= len(token) <= 20 or any(c.isdigit() for c in token):
        return []
    # Do not interpret a negative command as the corresponding imperative.
    if token.endswith(("me", "ma")) and token[:-2] in _CONTEXT:
        return []
    matches = {word for word in _READING_WORDS
               if abs(len(token) - len(word)) <= 1 and one_edit(token, word)}
    if len(matches) != 1:
        return []
    words[i] = matches.pop()
    return words


def _intent(folded):
    words = _reading_words(folded)
    terms = set(words)
    if not terms:
        return None
    if terms & _NUMBERS:
        return "number"
    if terms & _READ:
        return "read"
    if (terms & _SCENE or any(map(_VISUAL.fullmatch, words))) and terms & {
        "ne", "nedir", "var", "goruyorsun", "gorunuyor", "anlat", "acikla",
        "what", "describe", "see", "show",
    }:
        return "scene"
    return None


def _excerpt(text, numbers):
    if numbers:
        # Preserve the lines carrying each number, including units and labels.
        return [line.strip()[:500] for line in text.splitlines()
                if re.search(r"\d", line) and re.search(r"\d", line[:500])][:3]
    if len(text) <= 1200:
        return [text]
    boundary = max(text.rfind("\n", 800, 1200), text.rfind(" ", 800, 1200))
    return [text[:boundary if boundary > 0 else 1200].rstrip()]


def read_request(folded, pages):
    """Return None for regular search, a bounded list for direct reading."""
    intent = _intent(folded)
    if not intent:
        return None
    sources = []
    for p in pages:
        digit = p.get("kind") == "digit"
        if intent == "scene" and not digit:
            continue
        if not p["text"].strip():
            continue
        quotes = _excerpt(p["text"], intent == "number")
        for quote in quotes:
            fields = {key: p[key] for key in ("document_id", "name", "page", "method")}
            if digit:
                fields["kind"] = "digit"
            sources.append({**fields, "quote": quote})
            if len(sources) == 3:
                return sources
    return sources
