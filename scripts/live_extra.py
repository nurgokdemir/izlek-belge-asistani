"""A separate set of questions on fictional documents outside the demo."""
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from live_ollama import run
from make_examples import font_files

CASES = [
    ("Servis.pdf", [
        "Nehir Bisiklet | Servis kaydı",
        "Teslim eden kişi Elif Toprak.",
        "Teslim alan teknisyen Selim Arı.",
        "Servis ücreti 825 TL.",
        "İşlem süresi 4 gün.",
        "Garanti süresi 6 ay.",
        "Teslim noktası Bursa, Nilüfer şubesi.",
    ], [
        ("Teslim alan teknisyen kim?", r"Selim Arı"),
        ("Servis için kaç lira ödeyeceğim?", r"\b825\b"),
        ("İşlem kaç gün sürecek?", r"\b4\b"),
        ("Garanti süresi ne kadar?", r"\b6\s*ay"),
        ("Teknisyenin telefon numarası nedir?", None),
    ]),
    ("Studio.pdf", [
        "Spring workshop | Notes for visitors",
        "The morning session starts at 09:15.",
        "The afternoon session starts at 14:30.",
        "Room reservations are managed by Robin Clark.",
        "Only 24 visitors can attend the afternoon session.",
    ], [
        ("What time does the afternoon session start?", r"14:30"),
        ("Who manages room reservations?", r"Robin Clark"),
        ("How many visitors can attend in the afternoon?", r"\b24\b"),
        ("What is the price of admission?", None),
        ("What is the email address for room reservations?", None),
    ]),
]


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    pdfmetrics.registerFont(TTFont("Body", font_files()["Body"]))
    with TemporaryDirectory() as d:
        suite = []
        for name, rows, questions in CASES:
            path = Path(d).resolve() / name
            c = Canvas(str(path))
            c.setFont("Body", 12)
            for i, row in enumerate(rows):
                c.drawString(50, 760-25*i, row)
            c.save()
            suite.append((path, questions))
        return 0 if run(args.port, suite) else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
