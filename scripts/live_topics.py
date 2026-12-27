"""Check general topic requests and specific questions with the same evidence."""
from argparse import ArgumentParser
import sys

from live_ollama import run

SUITE = [
    ("Kiyi-Atolyesi.pdf", [
        ("Bu belge neyle alakalı", r"Kıyı Atölyesi"),
        ("Bu belgenin ana konusu nedir?", r"Kıyı Atölyesi"),
        ("Bu belge proje bütçesiyle mi alakalı?", None),
    ]),
    ("Field-Notes.png", [("What is this document about?", "Coastal Survey|Field notes")]),
    ("Teslim-Fisi.jpg", [("Yüklediğim bu resim neyi anlatıyor?", "Ekipman teslim")]),
    ("Tarama.pdf", [("Belgenin konusu nedir?", "Archive access")]),
]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    sys.exit(0 if run(parser.parse_args().port, SUITE) else 1)
