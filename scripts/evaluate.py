"""Independent, non-asserting retrieval evaluation over four unseen documents.

Run with Python 3.9+ from any directory. All four synthetic pages are searched
together. The fixed questions and gold excerpts were written before the first
run. The exercise measures retrieval on clean text, not OCR or general accuracy.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from izlek.qa import answer


DOCUMENTS = {
    "fatura": """Ekim aboneliği
Fatura numarası: MR-2026-184.
Alıcı: Mavi Kule Ltd.
Ara toplam: 8.000,00 TL.
KDV (%20): 1.600,00 TL.
Ödenecek toplam tutar: 9.600,00 TL.
Son ödeme tarihi: 14 Kasım 2026.""",
    "leave": """Staff handbook
Annual leave lasts 22 working days per calendar year.
Vacation requests must reach Human Resources at least 10 working days in advance.
Unused leave expires on 31 March of the following year.
A medical certificate is required for absences exceeding three consecutive days.""",
    "service": """Service level agreement
The help desk is open Monday to Friday, 08:00 to 18:00 UTC.
Critical incidents receive an initial response within 30 minutes.
Monthly uptime target: 99.95%.
Scheduled maintenance takes place on Sundays from 02:00 to 04:00 UTC.""",
    "toplanti": """Toplantı notları
Görüşme 11 Mart 2028 tarihinde Ankara'da yapıldı.
Toplantı başkanı Su Eren.
Yeni kütüphane için ayrılan bütçe 485.000 TL.
Tanıtım afişlerini Bora Toprak hazırlayacak.
Bir sonraki toplantı 6 Nisan 2028 tarihinde yapılacak.""",
}

# Document, natural question, unique answer fragment. None denotes a question
# whose answer is absent from *all* documents, even when a related field exists.
CASES = [
    ("fatura", "Fatura numarası nedir?", "MR-2026-184"),
    ("fatura", "Ödenecek toplam tutar ne kadar?", "9.600,00 TL"),
    ("fatura", "Ödemeyi en geç hangi tarihte yapmalıyım?", "14 Kasım 2026"),
    ("fatura", "Hangi bankaya ödeme yapılmalı?", None),
    ("fatura", "Alıcının vergi numarası nedir?", None),
    ("leave", "How many days of annual leave are there?", "22 working days"),
    ("leave", "When does unused leave expire?", "31 March"),
    ("leave", "Where should vacation requests be sent?", "Human Resources"),
    ("leave", "When is a medical certificate required?", "exceeding three consecutive days"),
    ("leave", "Can unused leave be exchanged for cash?", None),
    ("service", "What is the monthly uptime target?", "99.95%"),
    ("service", "How quickly must the team respond to critical incidents?", "30 minutes"),
    ("service", "When is scheduled maintenance?", "Sundays from 02:00 to 04:00 UTC"),
    ("service", "What is the help desk phone number?", None),
    ("service", "How much compensation is paid for downtime?", None),
    ("toplanti", "Toplantı başkanı kimdi?", "Su Eren"),
    ("toplanti", "Yeni kütüphaneye ne kadar bütçe ayrıldı?", "485.000 TL"),
    ("toplanti", "Tanıtım afişlerini kim hazırlayacak?", "Bora Toprak"),
    ("toplanti", "Bir sonraki toplantı ne zaman?", "6 Nisan 2028"),
    ("toplanti", "Toplantıya kaç öğrenci katıldı?", None),
]


def metric(title, numerator, denominator):
    percentage = f"{numerator / denominator:.1%}" if denominator else "ölçülemedi"
    print(f"{title}  {numerator}/{denominator}  ({percentage})")


def main():
    pages = [
        {"document_id": key, "name": key + ".pdf", "page": 1, "text": text, "method": "text"}
        for key, text in DOCUMENTS.items()
    ]
    expected_count = sum(gold is not None for _, _, gold in CASES)
    hits = abstentions = missed = valid_quotes = quote_count = grounded = supported = 0
    for index, (doc_id, question, gold) in enumerate(CASES, 1):
        result = answer(question, pages)
        sources = result["sources"]
        citations = [
            bool(source["quote"]) and source["page"] == 1
            and source["quote"] in DOCUMENTS.get(source["document_id"], "")
            for source in sources
        ]
        quote_count += len(citations)
        valid_quotes += sum(citations)
        supported += int(result["supported"])
        contained = (
            result["supported"] and bool(sources) and all(citations)
            and result["answer"] == "\n".join(source["quote"] for source in sources)
        )
        grounded += int(contained)
        if gold is None:
            refused = not result["supported"] and not sources
            abstentions += int(refused)
            status = "DOĞRU RET" if refused else "YERSİZ YANIT"
        else:
            found = contained and any(
                source["document_id"] == doc_id and gold in source["quote"] for source in sources
            )
            hits += int(found)
            missed += int(not result["supported"])
            status = "BULDU" if found else "YANLIŞ YANIT" if result["supported"] else "KAÇIRDI"
        print(f"\n{index:02d}  {doc_id}  [{status}]  {question}")
        print("    Beklenen  ", gold or "Ret")
        print("    Yanıt     ", result["answer"])
        if sources:
            print("    Kaynak    ", ", ".join(f"{s['name']} s.{s['page']}" for s in sources))

    print(f"\nSonuçlar • Aynı anda seçilen {len(DOCUMENTS)} belge, {len(CASES)} soru, OCR hariç")
    metric("Doğru belgeden istenen bilgiyi bulma", hits, expected_count)
    metric("Yanıtı bulunan sorularda ret", missed, expected_count)
    metric("Yanıtı bulunmayan sorularda doğru ret", abstentions, len(CASES) - expected_count)
    metric("Doğru sayfada birebir bulunan alıntılar", valid_quotes, quote_count)
    metric("Tamamı alıntılardan oluşan yanıtlar", grounded, supported)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
