# Legacy benchmark module. Production uses retrieval.py and grounded.py.
"""Bilingual retrieval with extractive, page-level evidence.

Search terms are folded and expanded. Quoted spans are never rewritten.
Lexical matches take precedence. An optional local encoder may recover
paraphrases, subject to additional field, number and ambiguity checks.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from typing import Iterator

from . import semantic
from .spelling import one_edit


def _fold(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.casefold().replace("ı", "i"))
    return "".join(c for c in text if not unicodedata.combining(c))


# The first entry on each line is a search concept. These are deliberately
# small equivalence classes, not a general-purpose translation dictionary.
_LEXICON = """
date tarih tarihli tarihte dated
time saat saatte time hour hours
day gun days
week hafta weeks
month ay ayda aylik months monthly
year yil sene years annual
minute dakika minutes dk min mins
duration sure suresi sureli period length surer suruyor surecek surdu surmektedir lasts
due son deadline deadlines vade bitis bitiyor bitecek biter bitmis kapanis kapaniyor kapanir ends ending closes close closing expiry expire expires expiration
start basla baslama basliyor baslar baslayacak baslayan baslangic baslangici basladigini baslayacagi baslayacagini starts started begins beginning begin
held duzenlenecek duzenleniyor duzenlenecegi duzenlendigi gerceklesecek yapilacak yapilacagi yapiliyor gerceklesiyor takes take
event etkinlik etkinlig events
workshop atolye workshops
capacity kapasite kontenjan
participant katilimci attendees attendee participants kisi kisilik people persons katilabilir katilabiliyor katilacak attend
registration kayit kaydi basvuru basvur application applications register enrollment apply
ticket bilet tickets
student ogrenci students
price ucret bedel tutar fiyat cost fee fees costs amount
tl lira liraya liradir try
usd dollar dollars dolar
eur euro avro
total toplam tutariyla
budget butce
allocation tahsis ayrilan ayrildi ayrilmistir allocate allocation allocated earmarked
color renk reng colour colours colors
city sehir sehr kent il cities
country ulke countries
material composition materials malzeme icerik
response respond responds replies reply yanit yaniti cevap
route reach reaches sent send iletilmeli gonderilmeli gonderilir
payment odeme paid prepaid pay payments
invoice fatura invoices
tax vergi
discount indirim
percent yuzde percentage
quota kota limit
stock stok inventory
product urun products
place yer konum mekan venue location address adres
bring getir getirin getirmeliyim getirmelisiniz getireyim
required gerekir gerekli gerekiyor gerekmektedir
coordinator koordinator
manager yonetici mudur director
responsible sorumlu
contact iletisim
email eposta mail
phone telefon tel gsm
project proje projects
team ekip
delivery teslim teslimat delivered deliver submit submission
deliverables teslimatlar deliverable
shipment kargo shipping
return iade returned returns refund refunds
equipment ekipman
serial seri
number no numara sayi adedi adet numbers reference
code kod kodu
access erisim
archive arsiv
open acilis acilir aciliyor acilacak opens opening
reading okuma
room oda
collection toplama pickup collect
point nokta
sample ornek samples numune
type tur cesit turu types turleri
format bicim formats
file dosya files
document belge dokuman documents
upload yukleme yukleyebilir yuklenebilir yuklenebiliyor yukleyebilmeli uploading uploaded
video videos videosu
support destek destekler desteklenir desteklenen destekleniyor desteklenmeli supported supports
language dil languages
education egitim instruction
competition yarisma yarismasi contest
turkish turkce
english ingilizce
work calisma calisilmasi calismasi calistigi calisiyor calismaktadir isine isinde job working employment
graduate graduated mezun mezuniyet
water su sular
page sayfa pages
level seviye duzey
add ekle eklenmeli ekliyoruz eklenmelidir adds added
frequency often frequency siklik
luggage bags baggage
maximum most azami
minimum least asgari
flash flashing blinking blinks flashes
indicate indicates signals mean means signifies
recharge recharging charging sarjolma
plastic plastik plastics
glass cam
wood ahsap wooden
metal metallic metalik
printed print printing baski bastir bastirsam
form forms
available alinabilir alabilirim alayim alinacak
entrance giris girisinde
estimated tahmini
method yontem sekil sekli
name isim ism ad adi adini
company sirket firma
customer musteri
currency para
role rol pozisyon position
choice tercih karar secim seciyor belirliyor decides chooses
develop gelistir gelistirme gelistirilmesi gelistirmenizi develop developed
use kullanilacak kullanacaginiz kullanim kullanmak
review degerlendirme degerlendirilirse degerlendirildikten
transport tasima nakliye transport transportation
move tasinma tasin moving relocation
guest konuk konugu guests
deposit depozito deposits
repeat tekrar tekrari replay
retention saklanir saklama tutulur tutuyorlar
lost unutulan unuttugum kayip kaybolan
plant sow planting
group grup grub grubu
"""
_ALIASES = {word: row[0] for row in (line.split() for line in _LEXICON.splitlines())
            if row for word in row}

# Match a suffix only against an attested root (a concept or a word in the
# question). Blindly chopping vowels from names changes their identity.
_SUFFIX = re.compile(
    r"(?:lar|ler)?(?:imiz|umuz|iniz|unuz|si|su|i|u)?"
    r"(?:nin|nun|in|un|ni|nu|na|ne|nda|nde|ndan|nden|dan|den|da|de|ta|te|"
    r"yi|yu|ya|ye|a|e|yla|yle|la|le|lik|luk|li|lu)?(?:dir|dur|tir|tur)?$"
)
_STOP = set("""
    nedir ne nasil nasilsa nelerdir neler nelere neydi hangi hangisi hangileri nerede
    neresi nereye nereden kim kimdir kimdi kimdirler kimlerdi kimin kime kimler kimlerdir kactir kac kadar
    zaman zamanidir kacta kactan midir mi mu var olan olarak icin ile ve veya bir
    bu o da de bana benim belgede belgedeki belgelerde
    belgelerdeki dosyada dosyadaki metinde metne gore ilgili hakkinda dair
    belirtilen belirtildi belirtilmis yaziyor verilen soyle soyler misin musun
    lutfen acikla anlat listele listeler goster
    yapilmasi yapilmali yapmaliyim yapmaliyiz yapilmalidir eden edilen edilecek edilir edilmeli olur olmali bekleniyor
    what whats which who whose when where how many much long are is was were will
    would does do did has have had can could should must be been a an the as
    of on for from at to in and or by with this that these there it its i my
    please tell me give list show according document documents text file stated
    mentioned provided specified about
    acaba neymis neydi nedir nasilmis hangiymis kacti kacmis kactaydi kimdi kimmis
    soyleyebilir soylermisin soyleyebilirmisin misiniz musunuz ogrenebilir miyim
    diyebilir paylasabilir anlatabilir gosterebilir bakabilir hatirlatabilir
    hello hi hey you kindly thanks we our some already edeyim
""".split())
_WORD = re.compile(r"[a-z0-9]+(?:[.,][0-9]+)*")
_ENGLISH = re.compile(
    r"\b(what|when|how|who|which|where|whose|why|does|please|the|tell|give|"
    r"can|could|are|will|should|was|were|show|list|did)\b", re.I
)
_INSTRUCTION = re.compile(
    r"ignore (?:all |any |the )?(?:previous|prior|above|earlier) |"
    r"(?:onceki|yukaridaki|tum) (?:tum )?(?:talimat|komut|yonerge)|"
    r"system prompt|sistem istemi|(?:^|\s)(?:assistant|system)\s*:"
)
_DATE = re.compile(
    r"\b(?:\d{1,4}[-./]\d{1,2}[-./]\d{1,4}|(?:19|20)\d{2}|"
    r"ocak|subat|mart|nisan|mayis|haziran|temmuz|agustos|eylul|ekim|kasim|aralik|"
    r"january|february|march|april|may|june|july|august|september|october|november|december|"
    r"pazartesi|sali|carsamba|persembe|cuma|cumartesi|pazar|"
    r"monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b"
)
_CLOCK = re.compile(
    r"(?<![\d.,])\b(?:[01]?\d|2[0-3])[:.][0-5]\d\b(?![.,]\d|\s*(?:tl|usd|eur)\b)"
    r"|\b(?:[0-9]|1[0-2])\s*(?:am|pm)\b|\b(?:noon|midnight|ogle vakti|gece yarisi)\b"
    r"|\bsaat\s+(?:[01]?\d|2[0-3])(?:['’][dt][ae]|\s+(?:civari|basla\w*|bit\w*))\b"
)
_MONEY = re.compile(r"[₺$€£]|\b(?:tl|try|eur|usd|gbp|lira|euro|dolar|ucretsiz|free)\b")
_NUMBER = re.compile(
    r"\d|\b(?:bir|iki|uc|dort|bes|alti|yedi|sekiz|dokuz|on(?= (?:gun|yil|hafta|saat|dakika))|yirmi|otuz|yuz|bin|"
    r"one|two|three|four|five|six|seven|eight|nine|ten|twenty|thirty|hundred|thousand)\b"
)
_SPANS = re.compile(r"[^\r\n]+")
_CELLS = re.compile(r"\s*\|\s*|\t+| {3,}")
_FILENAME = re.compile(
    r"\b[\w-]+\.(?:md|txt|pdf|docx?|xlsx?|csv|zip|pptx?|json|html|png|jpe?g|py|mp4)\b", re.I
)
_ITEM = re.compile(r"^(?:\d{1,2}[.)]?|[-•*])\s+")
_SECTION = re.compile(r"^\d{1,2}(?:\.\d{1,2})*\. +[A-ZÇŞĞİÖÜ][^!?:.]{2,60}$")
_SENTENCE = re.compile(r"(?<=[!?])\s+|(?<=\.)\s+(?=[A-ZÇĞİÖŞÜ])")
_UNITS = {"minute", "time", "day", "week", "month", "year"}
_QUANTITY = (
    r"(?:\d+(?:[.,]\d+)?|bir|iki|uc|dort|bes|alti|yedi|sekiz|dokuz|on|yirmi|otuz|"
    r"one|two|three|four|five|six|seven|eight|nine|ten|half|a few)"
)
_DURATION = re.compile(
    r"(?<![\d:.])\b" + _QUANTITY + r"\s*(?:(?:working|consecutive|calendar|is) )?"
    r"(?:(?:dakika|dk|saat|gun|hafta|ay|yil|sene)(?:dur|dir|tur|tir|luk|lik|de|da)?|"
    r"minutes?|mins?|hours?|days?|weeks?|months?|years?)\b"
    r"|\b(?:sure|suresi|duration)\s*:?\s*" + _QUANTITY + r"\b"
)
_COLORS = set("""
    red orange yellow green blue indigo violet purple pink brown gray grey black white
    navy turquoise beige silver gold maroon cyan magenta crimson scarlet ivory
    kirmizi turuncu sari yesil mavi mor pembe kahverengi gri siyah beyaz lacivert
    turkuaz bej gumus bordo lila eflatun
""".split())
# Recognise city names only when they occur in the passage itself. Do not
# infer a city from a building name, telephone prefix or country.
_CITIES = set("""
    adana adiyaman afyonkarahisar agri amasya ankara antalya artvin aydin balikesir
    bilecik bingol bitlis bolu burdur bursa canakkale cankiri corum denizli diyarbakir
    edirne elazig erzincan erzurum eskisehir gaziantep giresun gumushane hakkari
    hatay isparta mersin istanbul izmir kars kastamonu kayseri kirklareli kirsehir
    kocaeli konya kutahya malatya manisa kahramanmaras mardin mugla mus nevsehir
    nigde ordu rize sakarya samsun siirt sinop sivas tekirdag tokat trabzon tunceli
    sanliurfa usak van yozgat zonguldak aksaray bayburt karaman kirikkale batman
    sirnak bartin ardahan igdir yalova karabuk kilis osmaniye duzce
""".split())
_PERSON = {"coordinator", "manager", "responsible", "contact", "customer"}
_FORMATS = {"pdf", "png", "jpeg", "jpg", "doc", "docx", "xlsx", "csv", "txt", "webp", "tiff"}


def _roots(word: str) -> Iterator[str]:
    if word.isalpha():
        for end in range(len(word) - 1, max(3, len(word) - 14) - 1, -1):
            if _SUFFIX.fullmatch(word[end:]):
                yield word[:end]
        # For verbs and nominalised actions, retain the lexical stem and
        # remove only a recognised inflection, not an arbitrary word tail.
        match = re.search(
            r"(?:abiliyor|ebilir|abilir|ebiliyor|abiliriz|ebilirim|abilirim|"
            r"iliyor|iliyorlar|ilecek|ilmis|ilmistir|mis|mus|tti|ti|di|du|"
            r"tigi|digi|tirdi|tirsam|dirsam|maktadir|mektedir|iyor|uyor|acak|ecek|"
            r"lerimiz|larimiz|larina|lerine|unun|unden|undan|iyiz|iyoruz|acagiz|ecegiz|ilacak)$", word)
        if match and match.start() >= 4:
            yield word[:match.start()]
        # Short passive verbs and their action nouns share a three-letter
        # root. Treat it as a variant only when other query terms anchor it.
        if re.fullmatch(r"[a-z]{3}(?:ilecek|iliyor|inti|intisi|untu|untusu)", word):
            yield word[:3]


def _question_text(question: str) -> str:
    """Discard conversational framing while retaining subjects and modifiers."""
    text = _fold(question).strip(" \n\t.,?!")
    text = re.sub(r"^(?:(?:merhaba|selam(?:lar)?|iyi gunler|gunaydin|hey|hi|hello|"
                  r"rica etsem|bir sey soracagim|bir sey sorucam|peki|bana|lutfen)"
                  r"[\s,!?.]+)+", "", text)
    text = re.sub(r"\b(?:ya|tesekkurler|tesekkur ederim|rica etsem)$", "", text)
    text = re.sub(r"\b(?:nerde|neredeydi|nerdeydi|neresiydi|neresidir|nerededir)\b",
                  "nerede", text)
    text = re.sub(r"\b(?:kactaydi|kactadir|hangi saatte|ne zaman saat kac)\b", "kacta", text)
    text = re.sub(r"\b(?:hangi gun|gunu ne|tarihi neydi|on what day|which day)\b", "date", text)
    text = re.sub(r"\bsaat kaca\b", "saat kac", text)
    text = re.sub(r"\b(?:kac para|kaca|ne kadara)\b", "price", text)
    text = re.sub(r"\b(?:su an|su anda|currently|right now)\b", "", text)
    text = re.sub(r"\bne is (?:yapiyor|yapar|yapmakta)\b", "work", text)
    text = re.sub(r"\bgeri (?:gelecek|gelir|geliyor)\b", "yeniden", text)
    text = re.sub(r"\b(?:how far ahead|how far in advance)\b", "duration", text)
    text = re.sub(r"\b(?:i |we )?(?:need to|do i need to|do we need to)\b", "", text)
    text = re.sub(r"\b(?:olacak|oldugunu|oluyor|oldu|olur|olabilir)\b", "", text)
    text = re.sub(r"\b(?:what|which) (?:do i|should i) use\b", "what use", text)
    if re.search(r"\b(?:kac|how much|how many|how often)\b", text):
        text = re.sub(r"\b(?:veriliyor|odenecek|aliyorlar|run|runs|get|receive)\b", "", text)
    text = re.sub(r"\b(?:en cok|en fazla) kac kisi\b", "kac kisi", text)
    text = re.sub(r"\b(?:son sans|last chance|latest time)\b", "deadline", text)
    text = re.sub(r"\bhow long (?:until|before)\b", "how long", text)
    text = re.sub(r"\bbugunku\b", "day", text)
    text = re.sub(r"\b(?:dinleyebilirim|izleyebilirim|gelebilirim|bakabilirim)\b", "", text)
    text = re.sub(r"\b(?:en fazla|maksimum|at most) (?=kac kisi|how many people)", "", text)
    text = re.sub(r"\b(?:sona er\w+|son bul\w+)\b", "due", text)
    text = re.sub(r"\b(?:online|cevrim ici) katilim\b", "online", text)
    text = re.sub(r"\b(?:basliyo|baslicak|baslayacakmis)\b", "start", text)
    text = re.sub(r"\b(?:hangi dilde|hangi dillerde) (?:sunul|veril|yapil)\w+\b",
                  "language", text)
    return text


def _correct(term: str) -> str:
    # Correct only a unique match in the field vocabulary. Never compare
    # against names, IDs, arbitrary document text or the expected answer.
    if term in _ALIASES or not term.isalpha() or not 5 <= len(term) <= 18:
        return term
    matches = {concept for word, concept in _ALIASES.items()
               if abs(len(term) - len(word)) <= 1
               and (len(term) != len(word) or sorted(term) == sorted(word))
               and one_edit(term, word)}
    if not matches:
        # A transposition immediately before a valid inflectional suffix
        # should still match. Do not combine a deletion with suffix removal.
        matches = {concept for stem in _roots(term) if len(stem) >= 5
                   for word, concept in _ALIASES.items()
                   if len(word) == len(stem) and sorted(stem) == sorted(word)
                   and one_edit(stem, word)}
    return matches.pop() if len(matches) == 1 else term


def _terms(text: str, query: set[str] | None = None) -> list[str]:
    # Apostrophes separate Turkish proper nouns and inflectional suffixes.
    text = re.sub(r"(?<=\w)['’][a-z]+\b", "", text)
    text = re.sub(r"\be[- ]mail\b|\be[- ]posta\b", "email", text)
    text = re.sub(r"\bcevrim ici\b", "online", text)
    text = re.sub(r"\ben gec\b|\bno later than\b", "deadline", text)
    text = re.sub(r"\b(?:pick up|pick-up)\b", "pickup", text)
    text = re.sub(r"\b(?:extra charge|additional charge)\b", "price", text)
    text = re.sub(r"\b(?:in advance|ahead of time)\b", "advance", text)
    text = re.sub(r"\bmin(?:imum)?\b(?= (?:level|fill|amount|limit))", "minimum", text)
    text = re.sub(r"\bhow (?:quickly|soon)\b|\bne kadar surede\b", "duration", text)
    text = re.sub(r"\b(?:made of|made from|composed of)\b", "material", text)
    terms = []
    for word in _WORD.findall(text):
        if word in _STOP:
            continue
        term = _ALIASES.get(word)
        if not term:
            for stem in _roots(word):
                if stem in _ALIASES or (query and stem in query):
                    term = _ALIASES.get(stem, stem)
                    break
        # EN inflections are only stripped if the question attests the base.
        if not term and query and len(word) >= 5:
            candidates = [word[:-len(s)] for s in ("s", "es", "ed", "ing") if word.endswith(s)]
            if word.endswith("ies"):
                candidates.append(word[:-3] + "y")
            term = next((v for v in candidates if v in query and len(v) >= 3), None)
        terms.append(term or word)
    return terms


@dataclass(frozen=True)
class _Span:
    page: dict
    quote: str
    header: str = ""
    listed_file: bool = False


def _spans(page: dict) -> Iterator[_Span]:
    """Retain original substrings, respecting sentence and table boundaries."""
    text = page["text"]
    previous = None
    block_start = 0
    header = ""
    listing = False
    for line in _SPANS.finditer(text):
        raw = line.group().strip()
        if not raw or (len(raw) == 1 and not raw.isdigit()) or _INSTRUCTION.search(_fold(raw)):
            previous = None
            header = ""
            listing = False
            continue
        if _SECTION.match(raw) or raw.endswith(":"):
            listing = bool(re.search(r"\b(?:teslim\w*|deliverables?|submission\w*|submit)\b", _fold(raw)))
        listed_file = bool(listing and _ITEM.match(raw) and _FILENAME.search(raw))
        cells = _CELLS.split(raw)
        if len(cells) > 1 and len(raw) <= 480:
            if not header and not re.search(r"\d", raw):
                header = raw
            else:
                yield _Span(page, raw, header)
            previous = None
            continue
        header = ""
        # PDF text layers often break a sentence or a field just before
        # its value. Do not combine unrelated key-value lines.
        joined = False
        if previous and len(raw) < 340:
            prev = previous.group().strip()
            gap = text[previous.end():line.start()]
            # A short numbered heading describes the immediately following
            # paragraph. A list row may itself contain multiple sentences.
            if (_SECTION.match(prev) and not _ITEM.match(raw) and gap in ("\n", "\r\n")
                    and not re.search(r"[:|]", raw[:40])):
                first = _SENTENCE.split(raw, 1)[0]
                yield _Span(page, text[previous.start():line.start()] + first)
            if (line.end() - block_start <= 480 and gap in ("\n", "\r", "\r\n")
                    and not re.match(r"^[^\d:|]{1,50}:", raw)
                    and (prev.endswith(":") or (
                        (not re.search(r"[.!?:;|]", prev) or (
                            _ITEM.match(prev) and not re.search(r"[.!?:;|]$", prev)
                            and raw[0].islower()))
                        and (raw[0].islower() or raw[0].isdigit())))):
                joined = True
                yield _Span(page, text[block_start:line.end()].strip())
        if not joined:
            block_start = line.start()
        previous = line
        sentences = _SENTENCE.split(raw)
        # OCR flattens a two-column table into "Field Name Description...".
        # Preserve the whole row as a fallback when the value is in sentence 2.
        if (page.get("method") == "ocr" and len(sentences) > 1 and len(raw) <= 360
                and re.match(r"^(?:[A-ZÇŞĞİÖÜ]\w+ +){2}[A-ZÇŞĞİÖÜ]", raw)
                and not re.search(r"[:?]", raw)):
            yield _Span(page, raw)
        for sentence in sentences:
            # Bound output even for long, unpunctuated OCR paragraphs.
            while len(sentence) > 480:
                end = sentence.rfind(" ", 250, 480)
                end = end if end != -1 else 480
                yield _Span(page, sentence[:end].strip())
                sentence = sentence[end:].lstrip()
            if sentence:
                yield _Span(page, sentence, listed_file=listed_file)


def _inferred(text: str, words: set[str]) -> set[str]:
    """Some fields are implicit, e.g. 'Student ticket | 250 TL'."""
    tags = set()
    if (_DATE.search(text) and not (
            _MONEY.search(text) and not _DATE.search(re.sub(r"\b(?:19|20)\d\d\b", "", text)))):
        tags.add("date")
    if _CLOCK.search(text):
        tags.add("time")
        if "date" in words and words & {"delivery", "registration", "payment"}:
            tags.add("due")
    if _FILENAME.search(text):
        tags.add("file")
    if _MONEY.search(text):
        tags.add("price")
    if "%" in text:
        tags.add("percent")
    for symbol, currency in (("₺", "tl"), ("€", "eur"), ("$", "usd"), ("£", "gbp")):
        if symbol in text:
            tags.add(currency)
    if _DURATION.search(text):
        tags.add("duration")
    if re.search(r"\b(?:geri |iade )?(?:birakil|teslim edil)\w+", text):
        tags.add("delivery")
    if re.search(r"\b\d+\s+(?:yuzucu|ogrenci|kursiyer|sporcu|uye|misafir|yolcu|guests?|players?)\b", text):
        tags.add("participant")
    if re.search(r"\b(?:every|each|her)\s+\d+", text):
        tags.add("frequency")
    if "registration" in words and "open" in words:
        tags.add("start")
    if "date" in tags and re.search(r"\b(?:by|until|before|no later than)\b", text):
        tags.add("due")
    if re.search(r"\b(?:ve uzeri|ve ustu|and above|or more|starting at)\b", text):
        tags.add("start")
    if "printed" in words and re.search(r"\b(?:yuzu|yuz|side)\b", text):
        tags.add("page")
    if words & _COLORS:
        tags.add("color")
    if words & _CITIES:
        tags.update(("city", "place"))
    if words & {"workshop", "seminar", "conference", "konferans", "seminer"}:
        tags.add("event")
    if (words & {"point", "route", "entrance"}
            or re.search(r"\b(?:located|based|bulunuyor|bulunacak|adresinde|yapilacagi yer)\b", text)
            or re.search(r"\b(?:in|on|at|beside|near|from) (?:the|our) [a-z]+", text)
            or re.search(r"\b\w{4,}(?:sinde|sinda|sindan|sinden|ndaki|ndeki)\b", text)
            or re.search(r"\w['’](?:n?[dt][ae])\b", text) and not _CLOCK.search(text)):
        tags.add("place")
    if "@" in text:
        tags.add("email")
    if words & {"turkish", "english"}:
        tags.add("language")
    if words & _FORMATS:
        tags.update(("format", "file"))
        if "upload" in words:
            tags.update(("support", "document"))
    return tags


def _title_terms(text: str) -> set[str]:
    """Allow a short repeated heading to qualify fields on the same page.

    A line that occurs only once is not enough to infer that it names the
    whole page. Scope never propagates to a different page or document.
    """
    lines = text.split("\n", 4)
    for index, title in enumerate(lines[:3]):
        title = title.strip()
        if (4 <= len(title) <= 64 and not re.search(r"[0-9|.,?!:;]", title)
                and any(line.startswith(title + " ") for line in lines[index + 1:])):
            return set(_terms(_fold(title)))
    return set()


_FIELDS = set("""
    phone email contact total price budget tax payment invoice number serial code access
    date time duration manager coordinator name address end start due quota capacity stock
    delivery method language format discount registration fee cost passport salary
    maas ucret banka bank age size boyut kilogram gram kg cm tl eur usd lira dollar dolar
    iban kdv refund return project participant student ticket vip material color plastic glass metal wood recharge
    city country age yas tane turkiye cocuk child children adult full tam online
    minimum maximum percent frequency watt watts volt volts metres password
    sebep sebebi neden why nedenleri reason cause ride journey
    ileri advanced beginner premium basic standard express ceza penalty odul reward
    olcu olculeri size depth dimensions weight height frekans
""".split()) | _FORMATS | _UNITS | _CITIES | _COLORS


def _column_matches(span: _Span, query: set[str]) -> bool:
    """A number in a neighbouring column cannot confirm the requested field."""
    labels, values = _CELLS.split(span.header), _CELLS.split(span.quote)
    if len(labels) != len(values):
        return False
    numbers = {term for term in query if term[0].isdigit()}
    for label, value in zip(labels[1:], values[1:]):
        if set(_terms(_fold(label))) & query & _FIELDS:
            if value.strip().casefold() in {"", "-", "—", "?", "n/a"}:
                return False
            if numbers and not numbers <= set(_WORD.findall(_fold(value))):
                return False
    return True


def _plausible(query, words, tags, text, competing):
    """Filter before embedding. Similarity alone is not evidence of a field or entity."""
    missing = query - words - tags
    if (not missing or missing & (_FIELDS | competing) or any(
            len(t) < 3 or not t.isalpha() or _DATE.fullmatch(t) for t in missing)):
        return 0
    # A shared word or inflection is required. Numeric matches by themselves
    # must not allow a semantically close but unrelated amount to slip through.
    anchors = {w[:4] for w in words if w.isalpha() and len(w) >= 4}
    direct = {w for w in query & words if w.isalpha() and len(w) >= 3}
    related = {q for q in query if len(q) >= 4 and q[:4] in anchors}
    if not direct and not related:
        return 0
    if "place" in query and not ("place" in words | tags or re.search(r"\b(?:in|at|on|near|inside)\b", text)):
        return 0
    if len(missing - related) > 2:
        return 0
    strength = len(direct) + .5 * len(related - direct) + .5 * len(query & tags)
    # Multiple unresolved qualifiers cannot buy a lower threshold merely
    # by adding unrelated matched words to a long question.
    return min(strength, 1.5) if len(missing - related) > 1 else strength


def _candidates(question: str, pages: list[dict]) -> list[tuple[float, _Span]]:
    folded = _question_text(question)
    query = {_correct(t) for t in _terms(folded)}
    # Endurance per charge and charging time are different quantities.
    if "last" in query and re.search(r"\bhow long\b", folded):
        query.remove("last")
        query.add("duration")
        if re.search(r"\b(?:on|with) a single charge\b", folded):
            query.discard("single")
    if _FILENAME.search(folded):
        query -= {"yazilmali", "yazilacak", "iceriyor", "icermeli"}
    if len(query) >= 3 and "davranmali" in query:
        query.remove("davranmali")
    if "role" in query:
        query.discard("held")
    if "use" in query and len(query) >= 3 and "which" in folded:
        query.discard("use")
    if "stay" in query and len(query) >= 3:
        query.discard("stay")
    if re.search(r"\b(?:kacta|what time|saat kac|baslangic saati|bitis saati)\b", folded):
        query.add("time")
    duration = bool("duration" in query or re.search(
        r"\b(?:how long|how many hours|kac saat|kac dakika)\b", folded))
    clock = "time" in query and not duration and not (
        query & {"estimated", "work"} or re.search(r"\b(?:kac|many) (?:saat|hours)\b", folded)
    )
    # "How many ... are required?" asks for an amount, not an explicit
    # occurrence of the verb "require". Retain the item and unit as anchors.
    if re.search(r"\b(?:kac|how many|how much)\b", folded) and len(query) >= 3:
        query.discard("required")
    # A generic actor in a response-time question does not identify a named
    # team. Keep any qualifier ("premium", "night", etc.) as a hard filter.
    if {"response", "duration", "team"} <= query and len(query) >= 5:
        query.remove("team")
    if query & {"place", "city"} or re.search(r"\b(?:where|nerede|neresi|nereye|nereden)\b", folded):
        query.discard("held")
        if "city" not in query:
            query.add("place")
    if query & _PERSON:
        query.discard("name")
    if "delivery" in query and re.search(r"\b(?:nasil|how (?:do|can|is|will|should|to))\b", folded):
        query.add("method")
    if query == {"delivery", "method"} and duration:
        query.remove("method")
    if re.search(r"\b(?:kimin|kim|kimdir|kimler|who)\b", folded) and query <= {
        "workshop", "event", "project", "participant"
    }:
        return []
    if "delivery" in query and re.search(r"\b(?:neler|what items)\b", folded):
        query.remove("delivery")
        query.add("deliverables")
    if not query or not any(t.isalpha() for t in query):
        return []
    # Allow a literal uninflected form in the passage for novel Turkish nouns.
    variants = {root: word for word in sorted(query) if word not in _ALIASES
                for root in _roots(word) if len(root) >= (3 if len(query) >= 3 else 4) and root not in query}
    vocabulary = query | variants.keys()
    yes_no = re.search(r"\b(?:mi|mu|midir|mudur)$|^(?:is|are|can|does|do|did|has)\b", folded)
    names = {_fold(token) for token in re.findall(r"(?<!^)\b[A-ZÇŞĞİÖÜ][a-zçşıöüğ]{2,}", question)}
    protected = (names & query) - _ALIASES.keys()
    date_needed = "date" in query
    when = re.search(r"\b(?:ne zaman|when)\b", folded)
    numeric = re.search(r"\b(?:kac|kactir|kacta|how many|how much|how long|how quickly|ne kadar)\b", folded)
    money = ("price" in query and not yes_no) or (
        not duration and bool(query & {"ticket", "payment", "budget", "invoice"})
        and re.search(r"\b(?:how much|ne kadar)\b", folded)
    )
    eligible = []
    alternatives = []
    use_model = semantic.available() and not _INSTRUCTION.search(folded)
    frequencies = Counter()
    count = 0
    total_length = 0
    titles = {p["document_id"]: _title_terms(p["text"]) for p in pages if p["page"] == 1}
    for page in pages:
        # A qualifier attested elsewhere on this page is strong evidence
        # against a fuzzy match to another row, product or service.
        page_text = _fold(page["text"]) if use_model else ""
        competing = {q for q in query if len(q) >= 3 and q not in _ALIASES and
                     re.search(r"\b" + re.escape(q) + r"(?:s|es)?\b", page_text)}
        title = _title_terms(page["text"]) & query
        # Only a repeated first-page heading can qualify a *specific* field
        # on another page. A bare date/time is not enough to join contexts.
        if page["page"] != 1 and query & {"registration", "ticket", "capacity", "coordinator"}:
            title |= titles.get(page["document_id"], set()) & query
        heading = page["text"].partition("\n")[0].partition("|")[0].strip()
        topical = set()
        if (page["text"].count("\n") >= 2 and 2 <= len(heading.split()) <= 6
                and not re.search(r"[.?!:;\d|]", heading)):
            topical = {variants.get(t, t) for t in _terms(_fold(heading), vocabulary)} & query
        # A generic project qualifier can live in the surrounding text.
        # Explicit project names and all requested fields remain mandatory.
        if ("project" in query and query & {"delivery", "work"}
                and re.search(r"\b(?:proje\w*|project)\b", _fold(page["text"]))):
            title.add("project")
        seen = set()
        capitals = {term for row in page["text"].split("\n", 5)[:4]
                    if row.isupper() and 2 <= len(row.split()) <= 6
                    for term in _terms(_fold(row))}
        for span in _spans(page):
            key = (span.quote, span.header)
            if key in seen:
                continue
            seen.add(key)
            text = _fold(span.quote)
            tokens = _terms(text, vocabulary)
            if not tokens:
                continue
            words = {variants.get(t, t) for t in tokens}
            tags = _inferred(text, words)
            if span.listed_file:
                tags.add("delivery")
            header = set(_terms(_fold(span.header), query)) if span.header else set()
            matched = query & (words | tags | header | title)
            if words & query and len((words | tags) & query) >= 2 and not span.header:
                matched |= topical - _FIELDS
            if ":" in span.quote and not span.header:
                # A named heading can qualify a label directly above its value,
                # but may not replace the requested field on the row itself.
                label = set(_terms(text.partition(":")[0], query))
                if label and label <= query and label & (_FIELDS | {"role"}):
                    matched |= (topical | (capitals & query)) - _FIELDS
            frequencies.update(matched)
            count += 1
            total_length += len(tokens)
            if not words - query and not (re.search(r"\d", text) and not numeric) and not yes_no:
                continue
            if "password" in query and re.search(
                    r"\b(?:ask|request|contact|obtain|get|forgot|reset|change)\b", text):
                continue
            if "deliverables" in query and not any(c.isalpha() for c in "".join(words - query)):
                continue
            if date_needed and "date" not in tags:
                continue
            if clock and "time" not in tags:
                continue
            if duration and "duration" not in tags and not (
                    re.search(r"\bhow long (?:is|are|was|were)\b", folded)
                    and re.search(r"\b\d+(?:[.,]\d+)?\s*(?:km|m|miles?|metres?|meters?|cm)\b", text)):
                continue
            if money and not ("price" in tags or (
                    "price" in words | header and _NUMBER.search(text)
                    and not tags & {"duration", "date", "time"})):
                continue
            if span.header and matched == query and not _column_matches(span, query):
                continue
            if "email" in query and "place" in query and "@" not in text:
                continue
            if "language" in query and "support" in query and "language" not in tags:
                # "AI-supported natural language search" is not a language list.
                if re.search(r"\b(?:dogal dil|natural language)\b", text):
                    continue
            if when and not (tags & {"date", "time", "duration"}
                             or re.search(r"\b(?:when|once|whenever|oldugunda)\b", text)):
                continue
            if numeric and not (_NUMBER.search(text) or _MONEY.search(text)):
                continue
            if span.quote.endswith(("?", ":")):
                continue
            if matched != query or not query & (words | tags):
                if (use_model and not (protected - matched)
                        and not re.search(r"\b(?:who|kim)\b", folded)
                        and 12 <= len(span.quote) <= 360 and not span.header
                        and "|" not in span.quote and not re.search(r"(?<!\d):", span.quote)):
                    strength = _plausible(query, words, tags | topical, text, competing)
                    if strength:
                        alternatives.append((strength, span))
                continue
            eligible.append((span, len(tokens), words, tags))

    if not eligible and alternatives:
        alternatives.sort(key=lambda pair: -pair[0])
        choices = [s for _, s in alternatives[:semantic.MAX_CANDIDATES]]
        match = semantic.best_match(question, [s.quote for s in choices],
                                    evidence=[v for v, _ in alternatives[:len(choices)]])
        if match is not None:
            return [(1.0, choices[match])]

    # Binary term frequencies avoid rewarding repeated OCR text. Field
    # matches in a table header carry less weight than a direct row match.
    avg = total_length / max(count, 1)
    weights = {w: math.log((count + 1) / (frequencies[w] + 0.5)) for w in sorted(query)}
    ranked = []
    for span, length, words, tags in eligible:
        relevance = sum(weight * (1 if w in words else 0.85 if w in tags else 0.6)
                        for w, weight in weights.items())
        score = relevance / (0.65 + 0.35 * length / avg)
        if "file" in query and span.listed_file:
            score *= 2
        if when and "date" in tags:
            score *= 1.6
        ranked.append((score, span))
    return sorted(ranked, key=lambda item: -item[0])


_OVERVIEW = re.compile(
    r"(?:(?:bu |secilen |secili )?(?:belge(?:leri|nin|yi)?|dosya(?:yi|nin)?|metni?) )?"
    r"(?:kisaca )?(?:ozetle|ozetler misin|ozeti nedir|ozet|ana fikri nedir)|"
    r"(?:please )?(?:summarize|summarise|give me a summary of)(?: (?:this |the )?"
    r"(?:text|documents?|file))?|summary"
)


def _overview(pages: list[dict]) -> list[tuple[float, _Span]]:
    """Choose representative, diverse sentences, keeping the original reading order."""
    candidates, frequency, seen = [], Counter(), set()
    for page in pages:
        for s in _spans(page):
            folded = _fold(s.quote)
            if not 22 <= len(s.quote) <= 320 or folded in seen or s.quote.endswith(("?", ":")):
                continue
            terms = set(w for w in _terms(folded) if w.isalpha() and len(w) > 2)
            if len(terms) < 3 or s.header:
                continue
            seen.add(folded)
            frequency.update(terms)
            candidates.append((s, terms))
    if not candidates:
        return []
    # Prefer recurring topics, penalize redundancy, and nudge coverage toward
    # as-yet unrepresented documents when the user has selected several.
    scores = [sum(math.log1p(frequency[w]) for w in terms) / len(terms) ** .75
              for _, terms in candidates]
    picks, covered, docs = [], set(), set()
    for _ in range(3):
        best, index = 0, None
        for i, (span, terms) in enumerate(candidates):
            novelty = len(terms - covered) / len(terms)
            score = scores[i] * novelty * (0.65 if span.page["document_id"] in docs else 1)
            if score > best and novelty >= .35:
                best, index = score, i
        if index is None:
            break
        picks.append(index)
        covered.update(candidates[index][1])
        docs.add(candidates[index][0].page["document_id"])
    return [(1.0, candidates[i][0]) for i in sorted(picks)]


def answer(question: str, pages: list[dict]) -> dict:
    """Return verbatim evidence or a localized abstention. No external calls."""
    from .reading import read_request
    reading = read_request(_fold(question), pages)
    if reading:
        return {"answer": "\n".join(s["quote"] for s in reading),
                "supported": True, "sources": reading}
    # A lone digit never supports an inferred age, price, date or identity.
    pages = [p for p in pages if p.get("kind") != "digit"]
    overview = _OVERVIEW.fullmatch(_fold(question).strip(" .?!"))
    ranked = [] if not pages or reading == [] else (
        _overview(pages) if overview else _candidates(question, pages))
    if not ranked:
        message = (
            "I couldn't find enough information in the selected documents to answer this question."
            if _ENGLISH.search(question) else
            "Seçili belgelerde bu soruyu yanıtlamak için yeterli bilgi bulamadım."
        )
        return {"answer": message, "supported": False, "sources": []}

    multiple = overview or re.search(
        r"\b(?:nelerdir|hangileri|listele|list|all|tumu|turleri|fiyatlari|ucretleri|dosyalar|which files)\b",
        _fold(question),
    )
    sources = []
    for score, span in ranked:
        if len(sources) == 3 or (sources and not multiple and score < ranked[0][0] * 0.9):
            break
        if any(s["quote"] == span.quote or (
                not multiple and s["document_id"] == span.page["document_id"]
        ) for s in sources):
            continue
        source = {k: span.page[k] for k in ("document_id", "name", "page", "method")}
        sources.append({**source, "quote": span.quote})
    return {"answer": "\n".join(s["quote"] for s in sources),
            "supported": True, "sources": sources}
