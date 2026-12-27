"""Measure printed OCR on 28 synthetic scans and 3 blank controls, all in memory.

Use the test dependencies and a working tur+eng Tesseract installation, then run
`python scripts/scan_suite.py`. The score is exact recovery of five target
fields per scan, not whole-page accuracy, handwriting or question answering.
The four source pages are reused across conditions and are not independent.
"""
from __future__ import annotations

from collections import defaultdict
from io import BytesIO
from pathlib import Path
import re
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from izlek.extract import ExtractionError, extract, ocr_ready
from scripts.make_examples import font_files


# Two keywords/phrases, one numeric code, one mixed identifier, one date.
FIELDS = ("terim-1", "terim-2", "sayı", "kod", "tarih")
DOCUMENTS = {
    "TR1": (
        ("Şehir Bahçesi", "Ölçüm noktası: Güney terası", "Parsel numarası: 083617",
         "Örnek kodu: BT-4926", "Kontrol tarihi: 18.09.2028"),
        ("Ölçüm", "Güney terası", "083617", "BT-4926", "18.09.2028"),
    ),
    "TR2": (
        ("Güneş Kütüphanesi", "İçerik: Çağdaş Türk öyküleri", "Üye numarası: 571204",
         "Raf işareti: KY-7508", "İade günü: 3 Şubat 2029"),
        ("Kütüphanesi", "Çağdaş", "571204", "KY-7508", "3 Şubat 2029"),
    ),
    "EN1": (
        ("Material inspection", "Surface finish: brushed copper", "Batch number: 629315",
         "Reference: HX-8624", "Inspection date: 2028-06-17"),
        ("inspection", "brushed copper", "629315", "HX-8624", "2028-06-17"),
    ),
    "EN2": (
        ("Hilltop Observatory", "Assignment: Lunar photography", "Observer number: 416092",
         "Telescope ID: RN-3075", "Next session: 24 November 2028"),
        ("Observatory", "photography", "416092", "RN-3075", "24 November 2028"),
    ),
}

# Every condition is applied to every document. Last one is a stress case.
# Label, suffix, scale, rotation in degrees, text grey, blur radius, JPEG quality
CONDITIONS = (
    ("clean-png", "png", 1.00, 0, 20, 0, 0),
    ("clean-jpg", "jpg", 1.00, 0, 20, 0, 90),
    ("clean-pdf", "pdf", 1.00, 0, 20, 0, 0),
    ("skew-jpg", "jpg", 1.00, 2.5, 20, 0, 64),
    ("faded-png", "png", 1.00, 0, 218, 1.0, 0),
    ("small-pdf", "pdf", 0.42, -1.0, 20, 0, 0),
    ("tiny-jpg", "jpg", 0.21, 0, 20, 0.65, 24),
)
SIZE = (1500, 880)


def make_scan(lines, fonts, scale, angle, ink, blur):
    image = Image.new("L", SIZE, 255)
    draw = ImageDraw.Draw(image)
    for i, line in enumerate(lines):
        font = fonts["body" if i else "title"]
        if draw.textlength(line, font=font) > image.width - 180:
            raise ValueError(f"Sample does not fit: {line}")
        draw.text((90, 75 + i * 151), line, fill=ink, font=font)
    if angle:
        image = image.rotate(angle, Image.Resampling.BICUBIC, expand=True, fillcolor=255)
    if scale != 1:
        image = image.resize(tuple(round(n * scale) for n in image.size), Image.Resampling.LANCZOS)
    if blur:
        image = image.filter(ImageFilter.GaussianBlur(blur))
    return image


def encode(image, suffix, quality=90):
    stream = BytesIO()
    if suffix == "pdf":
        # Hold the printed page width constant for the lower resolution scan.
        size = (500, 500 * image.height / image.width)
        page = Canvas(stream, pagesize=size, invariant=1)
        page.drawImage(ImageReader(image), 0, 0, *size)
        page.showPage()
        page.save()
    elif suffix == "jpg":
        image.save(stream, format="JPEG", quality=quality)
    else:
        image.save(stream, format="PNG")
    return stream.getvalue()


def exact(text, target):
    # Preserve case, diacritics, punctuation, internal spaces and leading zeros.
    # Avoid scoring the correct code if it is embedded in a longer token.
    return re.search(r"(?<!\w)" + re.escape(target) + r"(?!\w)", text) is not None


def report(name, values):
    print(f"{name:17} {sum(values):3}/{len(values):3}  ({sum(values) / len(values):6.1%})")


def main():
    if not ocr_ready():
        raise SystemExit("Türkçe ve İngilizce Tesseract OCR bulunamadı. Test çalıştırılmadı.")
    files = font_files()
    fonts = {"body": ImageFont.truetype(files["Body"], 52),
             "title": ImageFont.truetype(files["Bold"], 64)}
    print("Yazı tipleri", Path(files["Body"]).name, Path(files["Bold"]).name)
    groups = defaultdict(list)
    for label, suffix, scale, angle, ink, blur, quality in CONDITIONS:
        for doc_id, (lines, targets) in DOCUMENTS.items():
            assert len(targets) == len(FIELDS) and all(exact("\n".join(lines), t) for t in targets)
            image = make_scan(lines, fonts, scale, angle, ink, blur)
            data = encode(image, suffix, quality)
            try:
                page, = extract(data, f"{doc_id}-{label}.{suffix}")
                if page["method"] != "ocr":
                    raise RuntimeError("Synthetic scan unexpectedly bypassed OCR")
                text = page["text"]
            except ExtractionError as exc:
                print(doc_id, label, "Belge reddedildi", exc)
                text = ""
            scores = [exact(text, target) for target in targets]
            for group in ("Tüm alanlar", doc_id[:2], suffix, label):
                groups[group].extend(scores)
            for field, hit in zip(FIELDS, scores):
                groups[field].append(hit)
            groups["Eksiksiz sayfa"].append(all(scores))
            if not all(scores):
                missed = [t for t, hit in zip(targets, scores) if not hit]
                print(f"{doc_id} {label} | Eksik {missed} | Okunan {text!r}")
    for group in ("Tüm alanlar", "Eksiksiz sayfa", "TR", "EN", "png", "jpg", "pdf", *FIELDS):
        report(group, groups[group])
    for label, *_ in CONDITIONS:
        report(label, groups[label])

    blank_results = []
    for suffix in ("png", "jpg", "pdf"):
        data = encode(Image.new("L", SIZE, 255), suffix)
        try:
            extract(data, f"blank.{suffix}")
        except ExtractionError as exc:
            if "Okunabilir metin bulunamadı" not in str(exc):
                raise
            blank_results.append(True)
        else:
            print("Boş sayfa kabul edildi", suffix)
            blank_results.append(False)
    report("Boş sayfa reddi", blank_results)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
