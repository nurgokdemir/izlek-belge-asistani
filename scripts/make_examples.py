"""Rebuild the four fictional fixtures in examples/.

Run `python -m pip install reportlab Pillow` and `python scripts/make_examples.py`.
Uses Arial and Georgia on Windows or macOS, or DejaVu on Linux
(`apt install fonts-dejavu-core`). Only the generated files are needed at runtime.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

OUT = Path(__file__).resolve().parents[1] / "examples"
PAGE_W, PAGE_H = A4
INK, TEAL, PAPER = "#133E41", "#15675D", "#FCFBF6"


def font_files():
    families = (
        ("C:/Windows/Fonts", "arial.ttf", "arialbd.ttf", "georgia.ttf"),
        ("/System/Library/Fonts/Supplemental", "Arial.ttf", "Arial Bold.ttf", "Georgia.ttf"),
        ("/usr/share/fonts/truetype/dejavu", "DejaVuSans.ttf", "DejaVuSans-Bold.ttf", "DejaVuSerif.ttf"),
    )
    for directory, *names in families:
        files = [Path(directory) / name for name in names]
        if all(p.is_file() for p in files):
            return dict(zip(("Body", "Bold", "Display"), map(str, files)))
    raise RuntimeError("Install fonts-dejavu-core or provide a font family in font_files().")


def workshop(fonts):
    for name, path in fonts.items():
        pdfmetrics.registerFont(TTFont(name, path))
    c = Canvas(str(OUT / "Kiyi-Atolyesi.pdf"), pagesize=A4, invariant=1)
    c.setTitle("Kıyı Atölyesi - Katılımcı rehberi")
    c.setAuthor("Kıyı Kültür")
    left, right = 49, PAGE_W - 49

    def text(y, value, size=15, face="Body", color=INK, x=left, align="left"):
        width = pdfmetrics.stringWidth(value, face, size)
        if align == "left" and x + width > right + 1:
            raise ValueError(f"Line exceeds the printable area: {value}")
        c.setFont(face, size)
        c.setFillColor(HexColor(color))
        draw = c.drawRightString if align == "right" else c.drawString
        draw(x, PAGE_H - y, value)

    def bar(y, height, color, x=left, width=right - left):
        c.setFillColor(HexColor(color))
        c.rect(x, PAGE_H - y - height, width, height, fill=True, stroke=False)

    def header():
        bar(0, PAGE_H, PAPER, 0, PAGE_W)
        text(51, "KIYI KÜLTÜR", 11, "Bold", TEAL)
        text(51, "İLKBAHAR   /   2027", 10, "Bold", TEAL, right, "right")
        bar(66, 1, TEAL)

    def footer(number):
        bar(773, 0.8, "#96B4A9")
        text(795, "Kurgusal etkinlik programı", 10, "Body", TEAL)
        text(795, f"{number}   /   2", 10, "Bold", TEAL, right, "right")

    def landscape(top, height):
        """A flat editorial illustration, built from clipped vector paths."""
        c.saveState()
        c.translate(left, PAGE_H - top - height)
        c.scale((right - left) / 500, height / 174)
        box = c.beginPath()
        box.rect(0, 0, 500, 174)
        c.clipPath(box, stroke=0, fill=0)
        c.setFillColor(HexColor("#DBEDE4"))
        c.rect(0, 0, 500, 174, fill=1, stroke=0)
        c.setFillColor(HexColor("#EF784F"))
        c.circle(366, 106, 42, fill=1, stroke=0)
        for color, start, curve in (
            ("#87C9B5", 134, (160, 150, 264, 9, 502, 99)),
            ("#34978A", 27, (131, 40, 297, 115, 502, 60)),
            ("#115863", 71, (180, 112, 338, -56, 502, 42)),
        ):
            path = c.beginPath()
            path.moveTo(0, start)
            path.curveTo(*curve)
            path.lineTo(502, 0)
            path.lineTo(0, 0)
            path.close()
            c.setFillColor(HexColor(color))
            c.drawPath(path, fill=1, stroke=0)
        c.setStrokeColor(HexColor(PAPER))
        c.setLineWidth(1.2)
        for i in range(4):
            c.bezier(-1, 53 - i*7, 149, 93 - i*7, 302, -30 - i*7, 509, 40 - i*7)
        c.restoreState()

    header()
    text(139, "Kıyı Atölyesi", 45, "Display")
    text(175, "Kıyı Atölyesi 18 Mayıs 2027 tarihinde düzenlenecek.", 15)
    landscape(208, 174)
    text(438, "Buluşma bilgileri", 23, "Display")
    for i, value in enumerate((
        "Etkinlik yeri İzmir Tarihi Havagazı Fabrikası.",
        "Atölye saat 10.00'da başlayacak.",
        "Atölye koordinatörü Ece Akın.",
        "Katılımcı kapasitesi 48 kişi.",
    )):
        y = 482 + 43 * i
        text(y, value)
        bar(y + 15, 0.65, "#B6D0C6")
    text(689, "Yanınızda ne getirmelisiniz?", 16, "Bold", TEAL)
    text(719, "Kıyı çizimleri için bir defter ve kurşun kalem getirin.", 14)
    footer(1)
    c.showPage()

    header()
    text(139, "Bilet ve kayıt", 44, "Display")
    text(175, "Son başvuru tarihi 12 Mayıs 2027.", 15)
    bar(214, 45, TEAL)
    text(242, "Bilet türü", 14, "Bold", PAPER, left + 16)
    text(242, "Ücret", 14, "Bold", PAPER, right - 16, "right")
    for i, (kind, price) in enumerate((
        ("Tam bilet", "450 TL"),
        ("Öğrenci bileti", "250 TL"),
        ("Çevrim içi bilet", "150 TL"),
    )):
        top = 259 + i * 54
        if i % 2 == 0:
            bar(top, 54, "#E6F1E9")
        text(top + 34, kind, x=left + 16)
        text(top + 34, price, 15, "Bold", INK, right - 16, "right")
        bar(top + 54, 0.7, "#A4C4B7")
    text(489, "Kayıt koşulları", 23, "Display")
    text(530, "Öğrenci indirimi için geçerli bir öğrenci kartı gerekiyor.", 14)
    text(561, "Çevrim içi katılımcılara bağlantı e-postayla gönderilecek.", 14)
    landscape(604, 134)
    footer(2)
    c.showPage()
    c.save()


def notice(fonts, label, title, lines, footer, accent, mono=False):
    """Compose a high-contrast printed notice at 3 pixels per typographic point."""
    width, height = 1800, 1300
    sheet = Image.new("RGB", (width, height), "#FFFFFF")
    d = ImageDraw.Draw(sheet)
    ink = "#152D3C" if not mono else "#242424"
    line = "#C6D4D5" if not mono else "#C9C9C9"
    x = 120

    def put(y, value, pt, face="Body", fill=ink):
        f = ImageFont.truetype(fonts[face], pt)
        if d.textlength(value, font=f) > width - 2*x:
            raise ValueError(f"Notice overflow: {value}")
        d.text((x, y), value, font=f, fill=fill, anchor="ls")

    d.rectangle((x, 96, width - x, 116), fill=accent)
    put(216, label, 41, "Bold", accent)
    put(377, title, 91, "Display")
    d.line((x, 461, width - x, 461), fill=accent, width=4)
    step = 580 // len(lines)
    for i, item in enumerate(lines):
        y = 461 + i * step
        put(y + step // 2 + 19, item, 55)
        d.line((x, y + step, width - x, y + step), fill=line, width=3)
    put(1173, footer, 39, "Body", accent)
    return sheet


def main():
    OUT.mkdir(exist_ok=True)
    fonts = font_files()
    workshop(fonts)
    notice(fonts, "COASTAL SURVEY", "Field notes", (
        "The collection point is Pier 7, North Gate.",
        "Fieldwork begins on 6 June 2027.",
        "Samples must be returned by 8 June 2027.",
    ), "Fictional fieldwork schedule", "#155D82").save(
        OUT / "Field-Notes.png", dpi=(216, 216), optimize=True
    )
    notice(fonts, "GÖZLEM LABORATUVARI", "Ekipman teslim fişi", (
        "Teslim edilen ekipman dijital mikroskoptur.",
        "Seri numarası MK-4821.",
        "Teslim alan kişi Deniz Kaya.",
        "İade tarihi 22 Mayıs 2027.",
    ), "Örnek belge olarak düzenlenmiştir.", "#853D27").save(
        OUT / "Teslim-Fisi.jpg", quality=94, dpi=(216, 216), subsampling=0, optimize=True
    )
    scan = notice(fonts, "VISITOR SERVICES", "Archive access", (
        "The archive access code is 7316.",
        "The reading room opens at 09:30.",
        "Lockers are on the ground floor.",
    ), "Fictional visitor notice", "#484848", mono=True).convert("L")
    # A single bitmap without hidden text forces the scanned PDF path.
    page_size = tuple(v / 3 for v in scan.size)
    c = Canvas(str(OUT / "Tarama.pdf"), pagesize=page_size, invariant=1)
    c.setTitle("Visitor notice")
    c.setAuthor("Visitor Services")
    c.drawImage(ImageReader(scan), 0, 0, width=page_size[0], height=page_size[1])
    c.showPage()
    c.save()


if __name__ == "__main__":
    main()
