"""Exercise the complete Flask request path without a network listener."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import unittest
from unittest.mock import patch
from urllib.parse import quote

from PIL import Image
from reportlab.pdfgen.canvas import Canvas

from izlek import ROOT
from izlek.extract import MAX_BYTES, ocr_ready
from izlek.ollama import ModelError
from izlek.store import CapacityError, Store
from izlek.web import create_app

if __package__:
    from .fake_ollama import FakeOllama
else:
    from fake_ollama import FakeOllama


EXAMPLES = ROOT / "examples"
WRITE = {"X-Izlek": "1"}
QUESTION = "Öğrenci bileti ne kadar?"


def other_pdf():
    stream = BytesIO()
    canvas = Canvas(stream)
    canvas.drawString(60, 800, "The reading room opens at 09:30.")
    canvas.showPage()
    canvas.save()
    return stream.getvalue()


class WebTests(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.llm = FakeOllama({
            QUESTION: "250 TL",
            "Atölye koordinatörü kim?": "Ece Akın",
            "When does the reading room open?": "09:30",
            "Where is the collection point?": "Pier 7, North Gate",
            "Seri numarası nedir?": "MK-4821",
            "What is the archive access code?": "7316",
        })
        self.app = create_app(Store(ttl=30, clock=lambda: self.now), llm=self.llm)
        self.app.testing = True
        self.client = self.app.test_client()

    def example(self):
        response = self.client.post("/api/example", headers=WRITE)
        self.assertEqual(response.status_code, 201, response.get_json())
        return response.get_json()["document"]

    def upload(self, name, data):
        return self.client.post("/api/documents", data=data, content_type="application/octet-stream",
                                headers={**WRITE, "X-Filename": quote(name, safe="")})

    def ask(self, question=QUESTION, **scope):
        return self.client.post("/api/ask", json={"question": question, **scope}, headers=WRITE)

    def documents(self):
        return self.client.get("/api/documents").get_json()["documents"]

    def assert_error(self, response, code):
        self.assertEqual(response.status_code, code)
        self.assertTrue(response.is_json)
        self.assertTrue(response.get_json()["error"])

    def assert_evidence(self, response, doc, page, fragment, method):
        self.assertEqual(response.status_code, 200)
        result = response.get_json()
        self.assertTrue(result["supported"], result)
        self.assertIn(fragment, result["answer"])
        source = result["sources"][0]
        self.assertEqual(source["document_id"], doc["id"])
        self.assertEqual(source["name"], doc["name"])
        self.assertEqual(source["page"], page)
        self.assertEqual(source["method"], method)
        original = self.client.get(f"/api/documents/{doc['id']}/pages/{page}").get_json()
        self.assertIn(fragment, source["quote"])
        self.assertIn(source["quote"], original["text"])

    def test_turkish_home_page_is_available_without_a_document(self):
        with self.client.get("/") as response:
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.mimetype, "text/html")
            html = response.get_data(as_text=True)
            self.assertIn('lang="tr"', html)
            self.assertIn("İzlek", html)
            self.assertIn('type="file"', html)

    def test_example_table_page_and_unsupported_question(self):
        self.assert_error(self.ask(), 409)
        doc = self.example()
        self.assertTrue(doc["example"])
        self.assertEqual((doc["pages"], doc["ocr_pages"]), (2, 0))
        self.assertEqual(self.documents(), [doc])
        self.assert_evidence(self.ask(), doc, 2, "250 TL", "text")
        self.assert_evidence(self.ask("Atölye koordinatörü kim?"), doc, 1, "Ece Akın", "text")
        absent = self.ask("Öğle yemeğinde ne servis edilecek?").get_json()
        self.assertFalse(absent["supported"])
        self.assertEqual(absent["sources"], [])

    def test_model_status_upload_and_chat_use_injected_provider(self):
        self.assertEqual(self.client.get("/api/model").get_json(), self.llm.status())
        doc = self.example()
        self.assertTrue(self.llm.batches)
        self.assertTrue(all(text.startswith("search_document: ") for batch in self.llm.batches
                            for text in batch))
        count = len(self.llm.batches)
        self.assertEqual(self.client.post("/api/example", headers=WRITE).status_code, 200)
        self.assertEqual(len(self.llm.batches), count)
        response = self.ask(document_id=doc["id"])
        self.assert_evidence(response, doc, 2, "250 TL", "text")
        self.assertEqual(self.llm.batches[-1], ["search_query: " + QUESTION])
        self.assertEqual(len(self.llm.prompts), 1)
        self.assertEqual(response.json["engine"], "ollama")
        self.assertEqual(response.json["model"], self.llm.model)
        self.assertGreaterEqual(response.json["elapsed_ms"], 0)

    def test_model_errors_surface_without_silent_fallback(self):
        with patch.object(self.llm, "embed", side_effect=ModelError("Test kesintisi")):
            self.assert_error(self.client.post("/api/example", headers=WRITE), 503)
            self.assertEqual(self.documents(), [])
        doc = self.example()
        with patch.object(self.llm, "generate", side_effect=ModelError("Test kesintisi")):
            self.assert_error(self.ask(), 503)
            self.assertEqual(self.documents(), [doc])

    def test_invalid_turns_never_reach_the_model(self):
        self.example()
        turn = {"question": "abc", "answer": "def"}
        for history in (None, {}, [turn] * 3, [dict(turn, answer="x" * 701)],
                        [dict(turn, role="system")], [{"question": "abc"}]):
            with self.subTest(history=history):
                self.assert_error(self.ask(history=history), 400)
        self.assertEqual(self.llm.prompts, [])

    def test_original_page_preview_is_an_image_and_out_of_range_fails(self):
        doc = self.example()
        pages = f"/api/documents/{doc['id']}/pages/"
        previews = []
        for number in (1, 2):
            response = self.client.get(f"{pages}{number}?image=1")
            self.assertEqual(response.mimetype, "image/png")
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            with Image.open(BytesIO(response.data)) as image:
                self.assertEqual(image.format, "PNG")
                self.assertGreater(image.height, image.width)
                image.verify()
            previews.append(response.data)
        self.assertNotEqual(*previews)
        for path in ("0", "3", "3?image=1"):
            self.assert_error(self.client.get(pages + path), 404)

    def test_raw_upload_sanitizes_basename_and_deduplicates_content(self):
        content = (EXAMPLES / "Kiyi-Atolyesi.pdf").read_bytes()
        response = self.upload("C:\\belgeler\\../Kıyı\x00 Atölyesi.PDF", content)
        self.assertEqual(response.status_code, 201)
        doc = response.get_json()["document"]
        self.assertEqual(doc["name"], "Kıyı Atölyesi.PDF")
        self.assertFalse(doc["example"])
        duplicate = self.upload("same.pdf", content)
        self.assertEqual(duplicate.status_code, 200)
        self.assertEqual(duplicate.get_json(), {"added": False, "document": doc})
        self.assertEqual(self.documents(), [doc])

    def test_scope_restricts_evidence_and_deletion_takes_effect(self):
        first = self.example()["id"]
        other = self.upload("library.pdf", other_pdf()).get_json()["document"]
        self.assertFalse(self.ask(document_id=other["id"]).get_json()["supported"])
        self.assert_evidence(self.ask("When does the reading room open?"), other, 1, "09:30", "text")
        self.assert_error(self.ask(document_id=[]), 404)
        path = f"/api/documents/{first}"
        self.assertEqual(self.client.delete(path, headers=WRITE).status_code, 204)
        self.assert_error(self.client.delete(path, headers=WRITE), 404)
        self.assert_error(self.ask(document_id=first), 404)
        self.assertFalse(self.ask().get_json()["supported"])
        self.assertEqual(self.documents(), [other])
        self.assertEqual(self.client.delete("/api/documents", headers=WRITE).status_code, 204)
        self.assert_error(self.ask(), 409)

    def test_session_cannot_read_query_or_remove_another_sessions_document(self):
        doc = self.example()
        other = self.app.test_client()
        path = f"/api/documents/{doc['id']}"
        self.assertEqual(other.get("/api/documents").get_json()["documents"], [])
        for suffix in ("/pages/1", "/pages/1?image=1"):
            self.assert_error(other.get(path + suffix), 404)
        scoped = {"question": QUESTION, "document_id": doc["id"]}
        self.assert_error(other.post("/api/ask", json=scoped, headers=WRITE), 404)
        self.assert_error(other.delete(path, headers=WRITE), 404)
        other.delete("/api/documents", headers=WRITE)
        self.assertEqual(self.documents(), [doc])

    def test_invalid_payloads_do_not_create_documents(self):
        for name, content, status in (
            ("", b"pdf", 400), ("a" * 181 + ".pdf", b"pdf", 400),
            ("empty.pdf", b"", 422), ("fake.png", b"%PDF-1.7", 422),
            ("report.txt", b"text", 422),
        ):
            with self.subTest(name=name):
                self.assert_error(self.upload(name, content), status)
        self.assertEqual(self.app.config["MAX_CONTENT_LENGTH"], MAX_BYTES)
        self.app.config["MAX_CONTENT_LENGTH"] = 32
        self.assert_error(self.upload("large.pdf", b"x" * 33), 413)
        self.assertEqual(self.documents(), [])

    def test_rejected_upload_preserves_other_documents(self):
        with patch("izlek.store.MAX_DOCUMENTS", 1):
            doc = self.example()
            self.assert_error(self.upload("second.pdf", other_pdf()), 422)
            self.assertEqual(self.documents(), [doc])

    def test_bad_questions_are_client_errors(self):
        for body in ([], {}, {"question": 7}, {"question": "  "}, {"question": "a" * 501},
                     {"question": QUESTION, "ignored": "x" * 16_384}):
            self.assert_error(self.client.post("/api/ask", json=body, headers=WRITE), 400)
        self.assert_error(self.client.post("/api/ask", data=b"{", content_type="application/json",
                                           headers=WRITE), 400)

    def test_origin_guards_and_private_response_headers(self):
        untrusted = self.client.get("/api/documents", headers={"Host": "example.test"})
        self.assert_error(untrusted, 400)
        self.assert_error(self.client.post("/api/example"), 403)
        cross_site = {**WRITE, "Sec-Fetch-Site": "cross-site"}
        self.assert_error(self.client.post("/api/example", headers=cross_site), 403)
        status = self.client.get("/api/documents")
        self.assertEqual(status.get_json()["documents"], [])
        self.assertIn("HttpOnly", status.headers["Set-Cookie"])
        self.assertIn("SameSite=Strict", status.headers["Set-Cookie"])
        self.assertIn("frame-ancestors 'none'", status.headers["Content-Security-Policy"])
        self.assertEqual(status.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(status.headers["Cache-Control"], "no-store")

    def test_activity_extends_idle_timeout_then_document_expires(self):
        doc = self.example()
        self.now = 29
        self.assertEqual(self.documents(), [doc])
        self.now = 58
        self.assert_evidence(self.ask(), doc, 2, "250 TL", "text")
        self.now = 88
        self.assert_error(self.ask(), 409)
        self.assert_error(self.client.get(f"/api/documents/{doc['id']}/pages/1"), 404)
        self.assertEqual(self.documents(), [])

    @unittest.skipUnless(ocr_ready(), "Tesseract tur+eng gerekli")
    def test_real_image_and_scan_questions(self):
        for name, question, fragment in (
            ("Field-Notes.png", "Where is the collection point?", "Pier 7, North Gate"),
            ("Teslim-Fisi.jpg", "Seri numarası nedir?", "MK-4821"),
            ("Tarama.pdf", "What is the archive access code?", "7316"),
        ):
            with self.subTest(name=name):
                response = self.upload(name, (EXAMPLES / name).read_bytes())
                self.assertEqual(response.status_code, 201, response.get_json())
                doc = response.get_json()["document"]
                self.assertEqual(doc["ocr_pages"], 1)
                self.assert_evidence(self.ask(question), doc, 1, fragment, "ocr")


class StoreTests(unittest.TestCase):
    def test_deduplication_at_capacity_and_slot_reuse(self):
        store = Store()
        with patch("izlek.store.MAX_DOCUMENTS", 2):
            store.put("s", "one.pdf", b"1", [])
            doc, _ = store.put("s", "two.pdf", b"2", [])
            self.assertEqual(store.put("s", "copy.pdf", doc.data, []), (doc, False))
            with self.assertRaises(CapacityError):
                store.put("s", "extra.pdf", b"extra", [])
            self.assertTrue(store.delete("s", doc.id))
            self.assertTrue(store.put("s", "extra.pdf", b"extra", [])[1])
            self.assertEqual(len(store.snapshot("s")), 2)

    def test_text_budget_is_per_session_and_inclusive(self):
        store = Store()
        pages = [{"text": "öç"}]
        with patch("izlek.store.MAX_SESSION_CHARS", 4):
            store.put("a", "one", b"1", pages)
            store.put("a", "two", b"2", pages)
            with self.assertRaises(CapacityError):
                store.put("a", "three", b"3", [{"text": "x"}])
            self.assertEqual(len(store.snapshot("a")), 2)
            self.assertTrue(store.put("b", "three", b"3", pages)[1])

    def test_byte_budget_is_cumulative_and_per_session(self):
        store = Store()
        with patch("izlek.store.MAX_SESSION_BYTES", 5):
            store.put("a", "one", b"12", [])
            store.put("a", "two", b"345", [])
            with self.assertRaises(CapacityError):
                store.put("a", "three", b"6", [])
            self.assertTrue(store.put("b", "four", b"12345", [])[1])

    def test_global_budget_counts_text_and_reclaims_idle_sessions(self):
        now = 0
        store = Store(ttl=10, clock=lambda: now)
        with patch("izlek.store.MAX_TOTAL_BYTES", 10):
            store.put("a", "one", b"12", [{"text": "ö"}])  # 2 bytes + 4 for one character
            now = 5
            store.put("b", "two", b"1234", [])
            with self.assertRaises(CapacityError):
                store.put("c", "three", b"5", [])
            now = 10
            self.assertTrue(store.put("c", "three", b"123456", [])[1])
            self.assertEqual(store.snapshot("a"), {})
            self.assertEqual(len(store.snapshot("b")), 1)

    def test_simultaneous_duplicate_inserts_are_atomic(self):
        store = Store()
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda n: store.put("s", str(n), b"same", []), range(16)))
        self.assertEqual(sum(added for _, added in results), 1)
        self.assertEqual(len({doc.id for doc, _ in results}), 1)
        self.assertEqual(len(store.snapshot("s")), 1)


if __name__ == "__main__":
    unittest.main()
