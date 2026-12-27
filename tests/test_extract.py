"""In-memory malformed inputs, PDF layout regressions and real bilingual OCR."""

from io import BytesIO
from pathlib import Path
from subprocess import CompletedProcess, TimeoutExpired
import unittest
from unittest.mock import patch

from PIL import Image
from reportlab.pdfgen.canvas import Canvas

from izlek.extract import MAX_BYTES, ExtractionError, extract, ocr_ready, preview


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def make_pdf(lines, **options):
    stream = BytesIO()
    canvas = Canvas(stream, pagesize=(400, 500), **options)
    for line in lines:
        if line:
            canvas.drawString(20, 450, line)
        canvas.showPage()
    canvas.save()
    return stream.getvalue()


class ExtractionTests(unittest.TestCase):
    def test_invalid_inputs(self):
        for data, filename in [
            (b"", "empty.pdf"),
            (b"%PDF-1.4\n", "broken.pdf"),
            (b"\x89PNG\r\n\x1a\n", "broken.png"),
            (b"\xff\xd8\xff", "broken.jpeg"),
            (b"\x89PNG\r\n\x1a\n", "false.jpg"),
            (b"<script>", "false.pdf"),
            (b"Sample", "text.txt"),
        ]:
            with self.subTest(filename=filename), self.assertRaises(ExtractionError):
                extract(data, filename)

    def test_size_limits(self):
        with self.assertRaisesRegex(ExtractionError, "15 MB"):
            extract(b"x" * (MAX_BYTES + 1), "large.pdf")
        with self.assertRaisesRegex(ExtractionError, "25 sayfa"):
            extract(make_pdf(["Sample"] * 26), "long.pdf")
        stream = BytesIO()
        Image.new("L", (12_001, 2), 255).save(stream, "PNG")
        with self.assertRaisesRegex(ExtractionError, "24 megapiksel"):
            extract(stream.getvalue(), "wide.png")

    def test_encrypted_pdf(self):
        with self.assertRaisesRegex(ExtractionError, "Şifreli"):
            extract(make_pdf(["Report"], encrypt="example"), "secret.pdf")

    def test_no_readable_text(self):
        stream = BytesIO()
        Image.new("RGB", (90, 90), "white").save(stream, "PNG")
        for data, name in [(stream.getvalue(), "white.png"), (make_pdf([""]), "white.pdf")]:
            with self.subTest(name=name), self.assertRaisesRegex(ExtractionError, "Okunabilir"):
                extract(data, name)

    def test_short_native_text_and_page_numbers(self):
        pages = extract(make_pdf(["ABC", "", "Room: 310"]), "rooms.PDF")
        self.assertEqual([p["page"] for p in pages], [1, 2, 3])
        self.assertEqual([p["text"] for p in pages], ["ABC", "", "Room: 310"])
        self.assertTrue(pages[1]["warning"])
        self.assertEqual(pages[2]["method"], "text")

    def test_column_major_table_and_page_order(self):
        stream = BytesIO()
        canvas = Canvas(stream, pagesize=(500, 500))
        for column, values in enumerate([["City", "Ankara", "Bursa"], ["Fee", "40 TL", "50 TL"]]):
            for row, value in enumerate(values):
                canvas.drawString(20 + 200 * column, 450 - 25 * row, value)
        canvas.showPage()
        canvas.save()
        page, = extract(stream.getvalue(), "table.pdf")
        self.assertEqual(page["text"].splitlines(), ["City | Fee", "Ankara | 40 TL", "Bursa | 50 TL"])

    def test_turkish_pdf_does_not_require_ocr(self):
        with patch("izlek.extract._ocr", side_effect=AssertionError("Unexpected OCR")):
            first, second = extract((EXAMPLES / "Kiyi-Atolyesi.pdf").read_bytes(), "program.pdf")
        self.assertIn("İzmir Tarihi Havagazı Fabrikası", first["text"])
        self.assertIn("Öğrenci bileti | 250 TL", second["text"])

    def test_scan_with_digital_footer_requires_ocr(self):
        stream = BytesIO()
        canvas = Canvas(stream, pagesize=(600, 500))
        canvas.drawImage(str(EXAMPLES / "Field-Notes.png"), 5, 30, width=590, height=400)
        canvas.drawString(30, 15, "1")
        canvas.showPage()
        canvas.save()
        with patch("izlek.extract._ocr", return_value="Field notes") as reader:
            result, = extract(stream.getvalue(), "hybrid.pdf")
        reader.assert_called_once()
        self.assertEqual(result["method"], "ocr")
        self.assertEqual(result["text"], "Field notes")

    def test_missing_ocr(self):
        with patch("izlek.extract._backend", return_value=None):
            self.assertFalse(ocr_ready())
            with self.assertRaisesRegex(ExtractionError, "OCR kullanılamıyor"):
                extract((EXAMPLES / "Field-Notes.png").read_bytes(), "file.png")

    @patch("izlek.extract._backend", return_value="/usr/bin/tesseract")
    @patch("izlek.extract.subprocess.run")
    def test_cli_retries_single_block_then_reports_timeout(self, run, backend):
        data = (EXAMPLES / "Field-Notes.png").read_bytes()
        run.side_effect = [CompletedProcess([], 0, b""), CompletedProcess([], 0, b"Q2 Report")]
        page, = extract(data, "scan.png")
        self.assertEqual(page["text"], "Q2 Report")
        self.assertEqual([call.args[0][6] for call in run.call_args_list], ["3", "6"])
        self.assertTrue(run.call_args.kwargs["input"].startswith(b"\x89PNG"))
        run.side_effect = TimeoutExpired("tesseract", 45)
        with self.assertRaisesRegex(ExtractionError, "zaman aşımı"):
            extract(data, "scan.png")

    def test_preview_is_bounded_and_one_based(self):
        for name, number in [("Kiyi-Atolyesi.pdf", 2), ("Field-Notes.png", 1), ("Teslim-Fisi.jpg", 1)]:
            with self.subTest(name=name):
                data = (EXAMPLES / name).read_bytes()
                result = preview(data, name, number)
                with Image.open(BytesIO(result)) as image:
                    self.assertEqual(image.format, "PNG")
                    self.assertLessEqual(max(image.size), 1600)
                    image.verify()
                for invalid in [0, number + 1]:
                    with self.assertRaisesRegex(ExtractionError, "Sayfa"):
                        preview(data, name, invalid)

    @unittest.skipUnless(ocr_ready(), "Tesseract tur+eng gerekli")
    def test_real_bilingual_ocr(self):
        for name, phrase in [
            ("Tarama.pdf", "7316"),
            ("Field-Notes.png", "6 June 2027"),
            ("Teslim-Fisi.jpg", "Deniz Kaya"),
        ]:
            with self.subTest(name=name):
                page, = extract((EXAMPLES / name).read_bytes(), name)
                self.assertEqual(page["method"], "ocr")
                self.assertIn(phrase, page["text"])


if __name__ == "__main__":
    unittest.main()
