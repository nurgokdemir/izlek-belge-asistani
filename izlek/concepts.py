"""Bilingual topic matching. No answer text or numeric value is ever translated here."""
import re
from functools import lru_cache

from .questions import fold
from .vocabulary import LEXICON

# Keep subject matching separate from literal checks on amounts, codes and names.
_EXTRA = """
account hesap
address adres
airport havalimani
approval onay
author yazar yazari writer wrote
batch parti
book kitap kitabi kitabin books
borrower borrow borrowed
branch sube office
capacity seats seat kisilik
certificate sertifika
city location ili ilde province
class sinif course ders
collection koleksiyon
contract sozlesme agreement
coordinator coordinates coordinate coordination
curator kurator curated
deadline son vade
delivery gonderiliyor gonderildi shipments sent
department departman birim bolum
departure kalkis ayrilis cikis leaves leave depart departs origin kalkiyor hareket
destination varis arrival arrive arrives
device cihaz
driver surucu
duration donem
entry giris checkin
exam sinav examination
exit checkout
flight ucus
form formu
guest misafir
hall salon auditorium
hotel otel
insurance sigorta
inventor mucit icat
labor iscilik labour
meeting toplanti
notice bildirim duyuru
notebook notebooks defter
observer gozlem gozlemci observations survey surveyed
opening acilis
organizer organizator
part parca parcalar parts spare
pencil pencils kalem
permit izin
personnel personel staff employee calisan
photograph fotograf photographs photos
price bedeli
product item
publisher yayinevi
purchase satin
quantity adet miktar units
receipt makbuz fis
recipient alici receiver
record kayit kaydi reference
research arastirma researcher study
reservation rezervasyon booking
room rooms
sale satis sold
schedule program timetable
score puan grade notu
service servis bakim
shipment package paket gonderi
station durak terminal istasyon
stationery kirtasiye
supervisor gozetmen invigilator
technician teknisyen serviced mechanic tamirci
temperature sicaklik
transport ulasim
train tren
bus otobus buses
vehicle arac vehicles
value deger
warranty garanti
weight agirlik agirligi weighs weigh gram grams kilograms kg
"""
_WORDS = {w: group[0] for group in (r.split() for r in (LEXICON + _EXTRA).splitlines())
          if group for w in group}
_SUFFIX = re.compile(r"(?:ler|lar)?(?:si|su|i|u)?(?:nin|nun|in|un|ni|nu|na|ne|da|de|ta|te|dan|den|nda|nde|ndan|nden|ye|ya|yla|yle|lik|luk)?(?:dir|dur)?")
_WEAK = {"type", "name", "number", "time", "date", "tl", "usd", "eur", "document", "use", "file",
         "available", "choice", "required", "role", "add", "held", "form", "code", "price"}
_REQUIRED = {"author", "curator", "supervisor", "borrower", "recipient", "warranty",
             "temperature", "technician", "exit", "budget", "discount",
             "serial", "email", "phone", "score"}

# A fare class must be on the price row itself. Keep adult and full fares
# distinct: neither implies the other without a statement in the document.
_FARE_CLASSES = {
    "student": r"ogrenci\w*|students?",
    "adult": r"yetiskin\w*|adults?",
    "child": r"cocuk\w*|cocug\w*|child(?:ren)?|kids?",
    "youth": r"genc\w*|youths?",
    "full": r"tam (?:bilet\w*|tarife\w*|ucret\w*)|full[- ](?:fare|ticket|price)\w*",
}


def fare_classes(text):
    normalized = fold(text)
    return {key for key, pattern in _FARE_CLASSES.items()
            if re.search(r"\b(?:" + pattern + r")\b", normalized)}


@lru_cache(maxsize=2048)
def _concept(word):
    if word in _WORDS:
        return _WORDS[word]
    for cut in range(len(word)-1, max(2, len(word)-11), -1):
        if word[:cut] in _WORDS and _SUFFIX.fullmatch(word[cut:]):
            return _WORDS[word[:cut]]
    return None


def concepts(text):
    text = re.sub(r"check[- ](in|out)\b", r"check\1", fold(text))
    if re.search(r"\bcikis\s+tarih", text):
        text += " checkout"
    if "kitabi alan" in text or "odunc al" in text:
        text += " borrower"
    return {term for w in re.findall("[a-z]+",text) if (term:=_concept(w))}


def shared(question, evidence):
    q, e = concepts(question), concepts(evidence)
    common = q & e
    if q - _WEAK:
        return common - _WEAK
    return common - {"name", "number", "document", "file", "form"}


def conflict(question, evidence):
    q, e = concepts(question), concepts(evidence)
    # Do not equate fields just because their values have the same data type.
    if (q & _REQUIRED) - e:
        return True
    if "guest" in q and not ({"room","guest"} & e):
        return True
    for pair in ({"departure", "destination"}, {"labor", "part"}, {"entry", "exit"}):
        if q & pair and e & pair and not q & e & pair:
            return True
    return False
