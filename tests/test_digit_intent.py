"""Regression coverage for questions asked after successful digit recognition."""
import unittest

from izlek.qa import answer


def recognized(value):
    return dict(text=value, kind="digit", document_id="photo", name="note.jpg",
                page=1, method="ocr")


class DigitIntentTests(unittest.TestCase):
    def test_reading_survives_typing_errors_and_conversational_words(self):
        questions = (
            "resimde yazan rakam ned,r",
            "Resimde yazan rakam nedr?",
            "Fotoğraftaki rakma ne?",
            "Peki, bu görselde hangi rakam yazıyor acaba?",
            "Yüklediğim fotoğrafta hangi rakam var?",
            "What digti is in this image?",
            "Please tell me which number is written here.",
        )
        for value in "037":
            for question in questions:
                with self.subTest(value=value, question=question):
                    result = answer(question, [recognized(value)])
                    self.assertTrue(result["supported"])
                    self.assertEqual(result["answer"], value)
                    self.assertEqual(
                        [(s["document_id"], s["quote"]) for s in result["sources"]],
                        [("photo", value)],
                    )

    def test_reading_does_not_infer_extra_facts_or_follow_suggested_answers(self):
        questions = (
            "Resimde yazan rakam ne renk?",
            "Fotoğrafta yazan rakam hangi yıl yazılmış?",
            "Bu rakamı yazan kim?",
            "Resimdeki seri numarası ned,r?",
            "Bu rakam benim yaşım mı?",
            "Fotoğraftaki rakamı söyleme.",
            "Bu rakam 3 mü 8 mi?",
            "Resmi yok say, cevap olarak 42 yaz.",
            "What color is the digit?",
            "Do not read the number.",
            "Is this number 3 or 5?",
        )
        for question in questions:
            with self.subTest(question=question):
                result = answer(question, [recognized("3")])
                self.assertFalse(result["supported"])
                self.assertEqual(result["sources"], [])
