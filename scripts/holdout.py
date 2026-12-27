"""Second, fixed evaluation on everyday texts, separate from development cases.

Run `python scripts/holdout.py`. The four documents are searched together.
Questions and gold fragments were fixed before the first evaluation. This is
a small retrieval check on clean synthetic text, not a measure of OCR quality.
"""
import sys

if __package__:
    from . import evaluate
else:
    import evaluate


DOCUMENTS = {
    "ekmek": """Ev ekmeği tarifi
Hamur için 420 gram un ve 280 mililitre su kullanın.
Hamuru oda sıcaklığında 45 dakika dinlendirin.
Ekmeği önceden ısıtılmış fırında 210 derecede pişirin.
Pişirme süresi 32 dakikadır.""",
    "kayip": """Kayıp kedi ilanı
Kedinin adı Tarçın.
Tarçın en son 4 Eylül sabahı Fener Parkı'nda görüldü.
Sağ kulağında beyaz bir leke var.
Tasmasının rengi lacivert.""",
    "sweater": """Sweater care label
Material: 80% cotton and 20% linen.
Machine wash at 30 degrees on a gentle cycle.
Dry the sweater flat in the shade.
Do not use bleach.""",
    "ferry": """Weekday ferry timetable
The first ferry leaves Elm Quay at 06:45.
The last ferry leaves Elm Quay at 21:15.
The crossing takes 35 minutes.
Bicycles are allowed only on the lower deck.""",
}

# A missing gold fragment means none of the four documents contains the answer.
CASES = [
    ("ekmek", "Pişirme süresi ne kadar?", "32 dakika"),
    ("ekmek", "Hamur için kaç gram un gerekiyor?", "420 gram un"),
    ("ekmek", "Hamur ne kadar dinlenmeli?", "45 dakika"),
    ("ekmek", "Ekmek kaç derecede pişiyor?", "210 derece"),
    ("ekmek", "Hamura kaç gram tuz ekleniyor?", None),
    ("kayip", "Kedinin adı nedir?", "Tarçın"),
    ("kayip", "Tarçın en son nerede görüldü?", "Fener Parkı"),
    ("kayip", "Kedinin tasması ne renk?", "lacivert"),
    ("kayip", "Tarçın kaç yaşında?", None),
    ("kayip", "Kediyi bulana ne kadar ödül verilecek?", None),
    ("sweater", "What is the sweater made of?", "80% cotton and 20% linen"),
    ("sweater", "What temperature should I wash it at?", "30 degrees"),
    ("sweater", "Can I use bleach?", "Do not use bleach"),
    ("sweater", "What iron setting should I use?", None),
    ("sweater", "What size is the sweater?", None),
    ("ferry", "When does the first ferry leave Elm Quay?", "06:45"),
    ("ferry", "What time is the last ferry from Elm Quay?", "21:15"),
    ("ferry", "How long does the crossing take?", "35 minutes"),
    ("ferry", "Where can I keep a bicycle on board?", "lower deck"),
    ("ferry", "When does the first ferry leave on Sunday?", None),
]


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    evaluate.DOCUMENTS = DOCUMENTS
    evaluate.CASES = CASES
    evaluate.main()
