"""Final blind comparison on four synthetic pages and fifteen fixed questions.

Use the same cases with each retrieval configuration. The evaluator searches
all pages together and checks the returned quotes against their source pages.
No OCR or network access is required by the cases themselves.
"""
import sys

if __package__:
    from . import evaluate
else:
    import evaluate


DOCUMENTS = {
    "album": """Kuzey Rüzgârı
Albümün bestecisi Ada Güney.
Albümde toplam dokuz parça var.
Kayıtlar 1987 yılında Ankara'da tamamlandı.
Kapak çizimi İlhan Aral'a ait.""",
    "camera": """Seabird camera quick start
The battery lasts up to 11 hours per charge.
Insert the memory card with the metal contacts facing down.
A flashing amber light signals that the memory card is full.
Video resolution: 1920 × 1080 pixels.""",
    "atik": """Atık ayrıştırma rehberi
Mavi kutuya yalnızca temiz kâğıt ve karton atılır.
Cam şişeler kapakları çıkarıldıktan sonra yeşil kutuya bırakılır.
Bitmiş pilleri market girişindeki toplama noktasına götürün.""",
    "tower": """The clock tower
The clock tower was designed by Helena Gray.
The tower stands 63 metres tall.
The bell was cast in 1894.
The original stone steps were replaced in 1962.""",
}

# Ten questions have a unique target excerpt. The remaining five deliberately
# ask for missing information close to a real fact in the selected documents.
CASES = [
    ("album", "Albümün bestecisi kim?", "Ada Güney"),
    ("album", "Kayıtlar hangi şehirde tamamlandı?", "Ankara"),
    ("album", "Albümde kaç parça var?", "dokuz parça"),
    ("album", "Albümün yapımcısı kim?", None),
    ("camera", "What is the video resolution?", "1920 × 1080 pixels"),
    ("camera", "What does a blinking amber light mean?", "the memory card is full"),
    ("camera", "How long does the battery last on a single charge?", "up to 11 hours"),
    ("camera", "How many hours does it take to recharge the battery?", None),
    ("atik", "Mavi kutuya ne atılır?", "temiz kâğıt ve karton"),
    ("atik", "Cam şişeleri hangi kutuya koymalıyım?", "yeşil kutuya"),
    ("atik", "Piller hangi gün toplanır?", None),
    ("atik", "Plastik şişeleri hangi kutuya atayım?", None),
    ("tower", "Who designed the clock tower?", "Helena Gray"),
    ("tower", "How tall is the tower?", "63 metres"),
    ("tower", "How much does the bell weigh?", None),
]


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    evaluate.DOCUMENTS = DOCUMENTS
    evaluate.CASES = CASES
    evaluate.main()
