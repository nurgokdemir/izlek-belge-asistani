"""Deterministic one-page test fixtures. No model input in file metadata."""
from functools import lru_cache
from pathlib import Path
from random import Random

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas


def _fonts():
    for directory, normal, bold in (
        ("C:/Windows/Fonts", "arial.ttf", "arialbd.ttf"),
        ("/usr/share/fonts/truetype/dejavu", "DejaVuSans.ttf", "DejaVuSans-Bold.ttf"),
        ("/System/Library/Fonts/Supplemental", "Arial.ttf", "Arial Bold.ttf"),
    ):
        paths = [Path(directory) / f for f in (normal, bold)]
        if all(p.is_file() for p in paths):
            for name, path in zip(("BenchBody", "BenchTitle"), paths):
                pdfmetrics.registerFont(TTFont(name, str(path)))
            return paths
    raise FileNotFoundError("Install Arial or DejaVu Sans.")


FONTS = _fonts()
WIDTH = 1080


@lru_cache(maxsize=36)
def _font(bold, size):
    return ImageFont.truetype(str(FONTS[int(bold)]), size)


def _layout(item, i):
    """Use identical point positions in the raster and text branches."""
    rng = Random(140191 + i)
    style = rng.randrange(4)
    ink = rng.choice(("#154756", "#21486b", "#582840", "#304334"))
    pad = rng.choice((58, 68, 76))
    pitch = rng.choice((62, 69, 76))
    height = 180 + pitch * len(item["lines"]) + 35
    bars = [(0, 0, WIDTH, 12, ink)]
    if style == 0:
        bars.append((pad, 124, WIDTH-pad, 127, ink))
    elif style == 1:
        bars.append((0, 12, WIDTH, 132, "#e8efed"))
    elif style == 2:
        bars.append((pad-30, 52, pad-22, 105, ink))
    else:
        bars.append((0, height-9, WIDTH, height, ink))
    body = rng.choice((31, 34, 36))
    rows = []
    for n, text in enumerate([item["title"], *item["lines"]]):
        face = "BenchBody" if n else "BenchTitle"
        size = min(body if n else 44, int((WIDTH-2*pad)/max(1, pdfmetrics.stringWidth(text, face, 1))))
        x, y = pad, (190+(n-1)*pitch if n else 93)
        if not n and style == 1:
            x = round((WIDTH-pdfmetrics.stringWidth(text, face, size))/2)
        if n and style == 2 and n % 2:
            bars.append((pad-14, y-40, WIDTH-pad+14, y+16, "#f0f2f1"))
        rows.append((x, y, text, size, not n, ink if not n else "#1b2127"))
    return height, bars, rows


def _photo(page, i):
    rng = Random(78301 + i)
    strength = rng.choice((0.15, 0.36, 0.60, 0.84, 1.0))
    w, h = page.size
    desk = rng.choice(("#ac9982", "#9dabae", "#c5c3b4"))
    canvas = Image.new("RGB", (w+132, h+144), desk)
    shadow = Image.new("L", canvas.size, 0)
    ImageDraw.Draw(shadow).rectangle((75, 80, w+75, h+80), fill=108)
    canvas.paste((38, 29, 21), (0, 0, *canvas.size), shadow.filter(ImageFilter.GaussianBlur(12)))
    canvas.paste(page, (66, 72))
    gradient = Image.linear_gradient("L").resize(canvas.size).point(
        lambda v: int(v * (0.15 + strength * 0.24)))
    if rng.randrange(2):
        gradient = gradient.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    canvas = Image.composite(Image.new("RGB", canvas.size, "#211b18"), canvas, gradient)
    angle = rng.choice((-1, 1)) * (0.4 + 3.1 * strength)
    canvas = canvas.rotate(angle, Image.Resampling.BICUBIC, fillcolor=desk)
    width = int(1200-350*strength)
    size = (width, round(width * canvas.height / canvas.width))
    return canvas.resize(size, Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(0.25+strength*0.6))


def render(item: dict, path: Path, kind: str, i: int) -> None:
    if kind not in {"pdf", "scan", "jpg", "png"}:
        raise ValueError(kind)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    height, bars, rows = _layout(item, i)
    if kind in {"pdf", "scan"}:
        c = Canvas(str(path), pagesize=(WIDTH/2, height/2), invariant=1, pageCompression=1)
        c.scale(0.5, 0.5)
    if kind == "pdf":
        for x, y, right, bottom, color in bars:
            c.setFillColor(HexColor(color))
            c.rect(x, height-bottom, right-x, bottom-y, stroke=0, fill=1)
        for x, y, text, size, bold, color in rows:
            c.setFillColor(HexColor(color))
            c.setFont("BenchTitle" if bold else "BenchBody", size)
            c.drawString(x, height-y, text)
        c.save()
        return

    page = Image.new("RGB", (WIDTH, height), "#fffefa")
    draw = ImageDraw.Draw(page)
    for x, y, right, bottom, color in bars:
        draw.rectangle((x, y, right, bottom), fill=color)
    for x, y, text, size, bold, color in rows:
        draw.text((x, y), text, font=_font(bold, size), fill=color, anchor="ls")
    if kind == "scan":
        scan = page.convert("L").filter(ImageFilter.GaussianBlur(0.55))
        c.drawImage(ImageReader(scan), 0, 0, width=WIDTH, height=height)
        c.save()
    elif kind == "jpg":
        _photo(page, i).save(path, "JPEG", quality=78+(i*11)%16)
    else:
        _photo(page, i).save(path, "PNG", compress_level=2)
