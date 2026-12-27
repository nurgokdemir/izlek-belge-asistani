"""In-memory PDF, JPEG and PNG ingestion. No file paths are taken from uploads."""

from __future__ import annotations

from collections import Counter
from contextlib import closing
from io import BytesIO
import math
import os
from pathlib import Path
import shutil
import subprocess
import threading
import unicodedata

import pypdfium2 as pdf
from PIL import Image, ImageOps

from .digits import recognize


MAX_BYTES = 15 * 1024 * 1024
MAX_PAGES = 25
MAX_PIXELS = 24_000_000
MAX_EDGE = 12_000
MAX_CHARS = 400_000
LANG = "tur+eng"
_SEGMENTATION_MODES = (3, 6)  # Automatic layout, then single block for short notes.
_PDF_LOCK = threading.Lock()  # PDFium is not thread-safe, even for distinct documents.
_OCR_LOCK = threading.Lock()
_MISSING_OCR = "OCR kullanılamıyor. Tesseract ile Türkçe ve İngilizce dil paketlerini kurun."
_SIGNATURES = {".pdf": b"%PDF-", ".png": b"\x89PNG\r\n\x1a\n", ".jpg": b"\xff\xd8\xff", ".jpeg": b"\xff\xd8\xff"}


class ExtractionError(ValueError):
    """A safe, user-facing explanation of an upload failure."""


def _backend():
    """Prefer in-process bindings with explicit models, else the system CLI."""
    path = os.environ.get("TESSDATA_PREFIX")
    if path and all((Path(path) / (lang + ".traineddata")).is_file() for lang in LANG.split("+")):
        try:
            from tesserocr import PyTessBaseAPI
            return PyTessBaseAPI
        except (ImportError, OSError, UnicodeError):
            pass
    exe = shutil.which("tesseract")
    if exe:
        try:
            result = subprocess.run(
                [exe, "--list-langs"], capture_output=True, timeout=5, check=True,
            )
            if {b"tur", b"eng"} <= set(result.stdout.splitlines() + result.stderr.splitlines()):
                return exe
        except (OSError, subprocess.SubprocessError):
            pass
    return None


def ocr_ready() -> bool:
    return _backend() is not None


def _credible(text: str, confidence: float) -> bool:
    """Do not convert a handful of page lines or scanner noise into evidence."""
    lengths = [sum(c.isalnum() for c in word) for word in text.split()]
    size = sum(lengths)
    # With no neighbouring words to disambiguate short strings, use a
    # stricter floor. An isolated handwritten digit has its own classifier.
    if not size or confidence < (93 if size <= 3 else 50):
        return False
    if size > 3 and sum(n for n in lengths if n >= 2) < .3 * size:
        return False
    return True


def _tsv_text(output: str) -> str:
    """Reassemble lines and confidence from Tesseract's command-line TSV."""
    if not output.startswith("level\t"):
        return output  # Some CLI builds supply only plain text.
    lines, confidences = {}, []
    for row in output.splitlines()[1:]:
        cols = row.split("\t", 11)
        if len(cols) != 12 or cols[0] != "5" or not cols[-1].strip():
            continue
        try:
            confidence = float(cols[-2])
        except ValueError:
            continue
        lines.setdefault(tuple(cols[1:5]), []).append(cols[-1])
        confidences.append(confidence)
    text = "\n".join(" ".join(words) for words in lines.values())
    return text if confidences and _credible(text, sum(confidences) / len(confidences)) else ""


def _ocr(image: Image.Image) -> str:
    """Use automatic layout to avoid treating decoration as text."""
    low, high = image.getextrema()
    if high - low < 8:
        return ""
    image = ImageOps.autocontrast(image)
    if max(image.size) < 1450:
        image = image.resize((image.width * 2, image.height * 2), Image.Resampling.LANCZOS)
    backend = _backend()
    if backend is None:
        raise ExtractionError(_MISSING_OCR)
    try:
        with _OCR_LOCK:
            if isinstance(backend, str):
                stream = BytesIO()
                image.save(stream, format="PNG")
                for mode in _SEGMENTATION_MODES:
                    output = subprocess.run(
                        [backend, "stdin", "stdout", "-l", LANG, "--psm", str(mode), "--dpi", "240",
                         "-c", "tessedit_create_tsv=1"],
                        input=stream.getvalue(), capture_output=True, check=True, timeout=45,
                        env={**os.environ, "OMP_THREAD_LIMIT": "1"},
                    )
                    text = _tsv_text(output.stdout.decode("utf-8", errors="replace"))
                    if any(char.isalnum() for char in text):
                        return text
            else:
                with backend(path=os.environ["TESSDATA_PREFIX"], lang=LANG) as engine:
                    for mode in _SEGMENTATION_MODES:
                        engine.SetPageSegMode(mode)
                        engine.SetImage(image)
                        engine.SetSourceResolution(240)
                        text = engine.GetUTF8Text()
                        if _credible(text, engine.MeanTextConf()):
                            return text
    except subprocess.TimeoutExpired as exc:
        raise ExtractionError("OCR zaman aşımına uğradı. Daha küçük bir görsel deneyin.") from exc
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        raise ExtractionError("OCR işlemi başarısız oldu. Dil paketlerini ve dosyayı kontrol edin.") from exc
    return ""


def _check_size(width: int, height: int) -> None:
    if width * height > MAX_PIXELS or max(width, height) > MAX_EDGE:
        raise ExtractionError("Görsel en fazla 24 megapiksel ve her kenarı en fazla 12.000 piksel olabilir.")


def _scan(image: Image.Image, number: int) -> dict:
    """Read isolated handwriting separately from ordinary printed text."""
    gray = image.convert("L")
    digit = recognize(gray)
    if digit is not None:
        return {**_record(number, digit, "ocr"), "kind": "digit"}
    return _record(number, _clean(_ocr(gray)), "ocr")


def _image_page(data: bytes, suffix: str) -> dict:
    kind = "PNG" if suffix == ".png" else "JPEG"
    with Image.open(BytesIO(data), formats=[kind]) as source:
        _check_size(*source.size)
        if getattr(source, "is_animated", False):
            raise ExtractionError("Hareketli PNG desteklenmiyor. Tek bir sayfa yükleyin.")
        source.verify()
    with Image.open(BytesIO(data), formats=[kind]) as source:
        image = ImageOps.exif_transpose(source)
        image.thumbnail((3400, 3400), resample=Image.Resampling.LANCZOS)
        if "A" in image.getbands() or "transparency" in image.info:
            rgba = image.convert("RGBA")
            image = Image.new("L", rgba.size, 255)
            image.paste(rgba.convert("L"), mask=rgba.getchannel("A"))
        return _scan(image, 1)


def _clean(text: str) -> str:
    text = unicodedata.normalize("NFC", text).replace("\x00", "")
    return "\n".join(" ".join(line.split()) for line in text.splitlines() if line.strip())


def _rows(page, textpage, native: str) -> str:
    """Reassemble simple tables even when a PDF emits cells in column order.

    Avoid a layout guess if object text differs from the cropped page, there
    are rotated or nested objects, or there is only one row of separated cells.
    """
    cells = []
    for obj in page.get_objects(filter=[pdf.raw.FPDF_PAGEOBJ_TEXT], textpage=textpage):
        if obj.level or len(cells) >= 500:
            return native
        matrix = obj.get_matrix()
        if abs(matrix.b) > 0.01 or abs(matrix.c) > 0.01:
            return native
        text = _clean(obj.extract())
        if text:
            left, bottom, right, top = obj.get_bounds()
            cells.append((matrix.f, left, right, top - bottom, text))
    if len(cells) < 4:
        return native
    ordered = sorted(cells, key=lambda cell: (-cell[0], cell[1]))
    rows = []
    for cell in ordered:
        if not rows or abs(cell[0] - rows[-1][0][0]) > 2.0:
            rows.append([])
        rows[-1].append(cell)
    lines = []
    wide_rows = 0
    for row in rows:
        line = ""
        end = None
        for _, left, right, height, text in sorted(row, key=lambda cell: cell[1]):
            if end is not None:
                gap = left - end
                line += " | " if gap > max(12, height * 1.5) else (" " if gap > 1.3 else "")
            line += text
            end = right
        wide_rows += int(" | " in line)
        lines.append(line)
    if wide_rows < 2:
        return native
    objects = "".join(cell[-1] for cell in cells)
    if Counter("".join(native.split())) != Counter("".join(objects.split())):
        return native
    return "\n".join(lines)


def _pdf_page(page, number: int) -> dict:
    width, height = page.get_size()
    if not all(math.isfinite(side) and 0 < side <= 14_400 for side in (width, height)):
        raise ExtractionError("PDF sayfasının boyutları desteklenmiyor.")
    with closing(page.get_textpage()) as textpage:
        if textpage.count_chars() > MAX_CHARS:
            raise ExtractionError("Belge 400.000 karakter sınırını aşıyor.")
        native = _clean(textpage.get_text_bounded())
        if native:
            try:
                native = _rows(page, textpage, native)
            except (pdf.PdfiumError, UnicodeError):
                pass  # The bounded text is still usable if a layout object is malformed.
    # Bound embedded raster sizes even for digital pages, which can be previewed.
    scan = False
    for image in page.get_objects(filter=[pdf.raw.FPDF_PAGEOBJ_IMAGE]):
        _check_size(*image.get_px_size())
        left, bottom, right, top = image.get_bounds()
        scan |= (right - left) * (top - bottom) >= 0.20 * width * height
    # A page number alone should not prevent OCR on a scan with a digital footer.
    if native and (not scan or sum(c.isalnum() for c in native) >= 40):
        return _record(number, native, "text")
    scale = min(240 / 72, 3400 / max(width, height))
    with closing(page.render(scale=scale, grayscale=True)) as bitmap:
        result = _scan(bitmap.to_pil(), number)
    if native and len(result["text"]) < len(native):
        return _record(number, native, "text", "Görseldeki ek metin doğrulanamadı.")
    return result


def _record(number: int, text: str, method: str, warning: str = "") -> dict:
    if not any(c.isalnum() for c in text):
        text, warning = "", "Bu sayfada okunabilir metin bulunamadı."
    return {"page": number, "text": text, "method": method, "warning": warning}


def _pdf_pages(data: bytes) -> list[dict]:
    pages = []
    total = 0
    with _PDF_LOCK, pdf.PdfDocument(data) as document:
        if pdf.raw.FPDF_GetSecurityHandlerRevision(document) >= 0:
            raise ExtractionError("Şifreli PDF desteklenmiyor. Şifresiz bir kopya yükleyin.")
        if len(document) > MAX_PAGES:
            raise ExtractionError("PDF en fazla 25 sayfa olabilir.")
        for index in range(len(document)):
            with closing(document[index]) as page:
                result = _pdf_page(page, index + 1)
            total += len(result["text"])
            if total > MAX_CHARS:
                raise ExtractionError("Belge 400.000 karakter sınırını aşıyor.")
            pages.append(result)
    return pages


def extract(data: bytes, name: str) -> list[dict]:
    """Validate an upload, retain original page numbers, and reject blank files."""
    suffix = Path(name).suffix.lower()
    if not data:
        raise ExtractionError("Dosya boş.")
    if len(data) > MAX_BYTES:
        raise ExtractionError("Dosya boyutu 15 MB sınırını aşıyor.")
    if suffix not in _SIGNATURES:
        raise ExtractionError("Yalnızca PDF, JPG, JPEG ve PNG dosyaları desteklenir.")
    if not data.startswith(_SIGNATURES[suffix]):
        raise ExtractionError("Dosyanın içeriği uzantısıyla uyuşmuyor.")
    try:
        if suffix == ".pdf":
            pages = _pdf_pages(data)
        else:
            pages = [_image_page(data, suffix)]
    except ExtractionError:
        raise
    except pdf.PdfiumError as exc:
        if exc.err_code == pdf.raw.FPDF_ERR_PASSWORD:
            raise ExtractionError("Şifreli PDF desteklenmiyor. Şifresiz bir kopya yükleyin.") from exc
        raise ExtractionError("PDF okunamadı. Dosyanın bozuk olmadığını kontrol edin.") from exc
    except Image.DecompressionBombError as exc:
        raise ExtractionError("Görsel güvenli boyut sınırını aşıyor.") from exc
    except (OSError, SyntaxError, ValueError, OverflowError, EOFError) as exc:
        raise ExtractionError("Dosya okunamadı. Geçerli bir PDF veya görsel yükleyin.") from exc
    if not any(page["text"] for page in pages):
        raise ExtractionError("Okunabilir metin bulunamadı. Yazıyı yakından ve iyi ışıkta çekin. "
                              "El yazısı için tek bir rakamı çerçeveye alın.")
    return pages


def preview(data: bytes, name: str, page: int) -> bytes:
    """Raster preview for a previously validated upload, using one-based page numbers."""
    if page < 1:
        raise ExtractionError("Sayfa bulunamadı.")
    if name.lower().endswith(".pdf"):
        with _PDF_LOCK, pdf.PdfDocument(data) as document:
            if page > len(document):
                raise ExtractionError("Sayfa bulunamadı.")
            with closing(document[page - 1]) as source:
                scale = min(1600 / max(source.get_size()), 3)
                with closing(source.render(scale=scale)) as bitmap:
                    image = bitmap.to_pil().copy()
    else:
        if page != 1:
            raise ExtractionError("Sayfa bulunamadı.")
        with Image.open(BytesIO(data), formats=["PNG", "JPEG"]) as source:
            _check_size(*source.size)
            image = ImageOps.exif_transpose(source)
            if image.mode not in ("L", "RGB", "RGBA"):
                image = image.convert("RGBA")
    image.thumbnail((1600, 1600), resample=Image.Resampling.LANCZOS)
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()
