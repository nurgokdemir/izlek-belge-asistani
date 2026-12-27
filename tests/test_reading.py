"""Photo reading, source bounds and prevention of unsupported conclusions."""
from io import BytesIO
import unittest

from izlek.extract import extract
from izlek.qa import answer
from izlek.web import create_app
from scripts.digit_benchmark import cases

if __package__:
    from .fake_ollama import FakeOllama
else:
    from fake_ollama import FakeOllama


def page(text="8", **updates):
    return {**dict(text=text, kind="digit", document_id="one", name="paper.jpg",
                   page=1, method="ocr"), **updates}


READING = (
    "fotoğrafta yazan rakam ne", "resimdeki rakam nedir", "bu ne resmi",
    "resimde ne yazıyo", "Görselde hangi rakam yazıyor?", "Ne yazmışım?",
    "Bu hangi sayı?", "Burada ne var?", "Resmi oku", "Bunu oku",
    "Rakam kaç?", "Hangi sayı yazılı?", "Görselde ne görüyorsun?",
    "resimdeki sayıyı söyler misin", "Kâğıtta ne yazıyor?", "Defterdeki rakam ne?",
    "What digit is this?", "What is written on this image?", "What picture is this?",
    "Which number is in this photo?", "Please read the handwriting", "What does it say?",
)
UNSUPPORTED = (
    "Bu rakamı kim yazmış?", "Bunu hangi tarihte yazdım?", "Kalem ne renk?",
    "Yaşım kaç?", "Fotoğrafı kim çekti?", "Bu notun fiyatı ne?",
    "Resimde hangi hayvan var?", "Bu sayının iki katı kaç?", "Beş mi?",
    "Bu rakam 7 mi?", "What is the total cost?", "What color is the paper?",
    "Who wrote this number?", "How many people are in the photo?",
)


class ReadingTests(unittest.TestCase):
    def test_reading_wording(self):
        for digit in "0123456789":
            for q in READING:
                with self.subTest(digit=digit, question=q):
                    result = answer(q, [page(digit)])
                    self.assertTrue(result["supported"])
                    self.assertEqual(result["answer"], digit)
                    self.assertEqual(result["sources"][0]["quote"], digit)
                    self.assertEqual(result["sources"][0]["document_id"], "one")

    def test_no_inferred_facts(self):
        for q in UNSUPPORTED:
            with self.subTest(question=q):
                result = answer(q, [page()])
                self.assertFalse(result["supported"])
                self.assertEqual(result["sources"], [])

    def test_multi_photo_sources(self):
        result = answer("Hangi rakamlar yazıyor?", [page("8"), page("4", document_id="two")])
        self.assertEqual(result["answer"], "8\n4")
        self.assertEqual([s["document_id"] for s in result["sources"]], ["one", "two"])

    def test_direct_transcription_preserves_numbers_and_lines(self):
        text = "Depo teslimatı\nSeri numarası MK-4821\nBölüm B3"
        p = page(text, kind=None)
        for q in ("Görselde ne yazıyor?", "Fotoğraftaki metni oku.", "Read this image"):
            with self.subTest(question=q):
                self.assertEqual(answer(q, [p])["answer"], text)
        self.assertEqual(answer("Hangi sayılar yazıyor?", [p])["answer"], text.split("\n", 1)[1])
        self.assertFalse(answer("Kargo bedeli ne kadar?", [p])["supported"])

    def test_excerpt_is_bounded_and_verbatim(self):
        p = page("Bir cümle. " * 210, kind=None)
        result = answer("Metni oku.", [p])
        self.assertTrue(result["supported"])
        self.assertLessEqual(len(result["answer"]), 1200)
        self.assertIn(result["answer"], p["text"])

    def test_uploaded_images_and_scoped_questions(self):
        llm = FakeOllama()
        client = create_app(llm=llm).test_client()
        ids = []
        h = {"X-Izlek": "1"}
        for i, (_, image, digit) in enumerate(cases()):
            if i >= 10:
                break
            with self.subTest(digit=digit):
                blob = BytesIO()
                ext = "png" if i % 2 else "jpeg"
                image.save(blob, format=ext.upper(), quality=93)
                upload = client.post("/api/documents", data=blob.getvalue(),
                                     headers={**h, "X-Filename": f"photo-{i}.{ext}"})
                self.assertEqual(upload.status_code, 201)
                doc = upload.json["document"]
                self.assertTrue(doc["digit"])
                self.assertEqual(doc["digit_value"], digit)
                ids.append((doc["id"], digit))
        for key, digit in ids:
            with self.subTest(document=key):
                p = client.get(f"/api/documents/{key}/pages/1").json
                self.assertEqual(p["text"], digit)
                self.assertEqual(p["kind"], "digit")
                for q in (*READING[:4], "resimde yazan rakam ned,r"):
                    result = client.post("/api/ask", headers=h,
                                         json={"question": q, "document_id": key}).json
                    self.assertEqual(result["answer"], digit)
                    self.assertEqual(result["sources"][0]["document_id"], key)
                    self.assertEqual(result["model"], llm.model)
        self.assertEqual(len(llm.prompts), len(ids) * 5)
