"""Independent evidence checks with controlled model answers."""
import unittest
from unittest.mock import Mock

from izlek.grounded import answer


class EvidenceTests(unittest.TestCase):
    def ask(self, question, page, reply, row=1):
        llm = Mock()
        llm.generate.return_value = dict(answer=reply, lines=[row])
        result = answer(llm, question, [dict(document_id="doc", page=1, method="text",
                                             name="note.pdf", quote=page)], [])
        llm.generate.assert_called_once()
        return result

    def test_evidence_can_be_in_the_other_language(self):
        cases = [
            ("Serginin küratörü kim?", "Modern art\nCurator Mari", "Mari"),
            ("What is the record code?", "Güney bölgesi\nKayıt kodu KM-707", "KM-707"),
            ("Who is the technician?", "Görev formu\nTeknisyen Barış", "Barış"),
            ("Şube hangi şehirde?", "Regional office\nBranch Kocaeli", "Kocaeli"),
            ("Who borrowed the book?", "Book files\nKitabı alan Suat", "Suat"),
            ("Which city does the train leave from?", "Varış Konya\nKalkış Mardin", "Mardin"),
            ("Uçuş saat kaçta başlıyor?", "Departure board\nStart time 18:42", "18:42"),
            ("How many minutes does the exam last?", "Duyuru\nSınav süresi 40 dakika", "40 minutes"),
            ("What is the name of the company?", "Belge\nFirma Denizcilik", "Denizcilik"),
        ]
        for question, text, raw in cases:
            with self.subTest(question=question):
                r = self.ask(question, text, raw)
                self.assertTrue(r["supported"])
                self.assertIn(text.splitlines()[1], [s["quote"] for s in r["sources"]])

    def test_no_substitution_for_different_roles_or_directions(self):
        for q, src, raw in [
            ("Kitabın yazarı kim?", "Kitabı alan Narin", "Narin"),
            ("Who is the author of this book?", "Book borrower Kim", "Kim"),
            ("Otobüsün varış şehri neresi?", "Departure city Ankara", "Ankara"),
            ("What is the check-out date?", "Check-in date 15.05.2027", "15.05.2027"),
            ("Yedek parça bedeli kaç TL?", "İşçilik bedeli 505 TL", "505 TL"),
            ("Who is the recipient?", "Sender Emma", "Emma"),
            ("What is the event budget?", "Event ticket 500 TL", "500 TL"),
            ("What is the code?", "Service report 500", "500"),
        ]:
            with self.subTest(question=q):
                self.assertFalse(self.ask(q, src, raw)["supported"])

    def test_time_must_be_valid_and_cannot_be_part_of_a_date(self):
        for value in ("45:35", "09:72", "24:01", "02.08.2028"):
            with self.subTest(value=value):
                r = self.ask("What time does the meeting start?", "Meeting starts at "+value, value)
                self.assertFalse(r["supported"])
        self.assertTrue(self.ask("What time is pickup?", "Pickup time 00:00", "00:00")["supported"])

    def test_deadline_is_not_a_return_instruction(self):
        q = "What is the application deadline?"
        instruction = "Submit your application at the office."
        self.assertFalse(self.ask(q, instruction, instruction)["supported"])
        for value in ("06.11.2028", "16:40", "Thursday"):
            with self.subTest(value=value):
                page = f"Application deadline {value}\n{instruction}"
                result = self.ask(q, page, value)
                self.assertTrue(result["supported"])
                self.assertEqual(result["sources"][0]["quote"], page.splitlines()[0])

    def test_transport_and_retail_terms_across_languages(self):
        for q, page, value in [
            ("What time does the train depart?", "Hareket saati 20:25", "20:25"),
            ("What is the price of a notebook?", "Kalem 50 TL\nDefter 95 TL", "95 TL"),
        ]:
            with self.subTest(q=q):
                self.assertTrue(self.ask(q, page, value)["supported"])

    def test_older_unit_checks_still_hold_across_languages(self):
        self.assertFalse(self.ask("What is the delivery fee?", "Parcel weight 25 grams", "25 grams")["supported"])
        self.assertFalse(self.ask("Sınav kaç dakika?", "Exam duration 12 hours", "12 dakika")["supported"])
        self.assertTrue(self.ask("Sınav kaç dakika?", "Exam duration 12 minutes", "12 dakika")["supported"])
        self.assertFalse(self.ask("Gözlemci kim?", "Observer Ceyda", "Azra")["supported"])
