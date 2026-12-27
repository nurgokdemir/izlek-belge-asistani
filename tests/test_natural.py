"""Conversational retrieval regression cases, with hard negative neighbours."""
import unittest

from izlek.qa import answer


def page(text, name="guide", number=1):
    return dict(document_id=name, name=name + ".pdf", page=number,
                text=text, method="text")


GUIDE = [
    page("Kıyı Atölyesi\nKıyı Atölyesi 18 Mayıs 2027 tarihinde düzenlenecek.\n"
         "Etkinlik yeri İzmir Tarihi Havagazı Fabrikası.\nAtölye saat 10.00'da başlayacak.\n"
         "Atölye koordinatörü Ece Akın.\nKatılımcı kapasitesi 48 kişi."),
    page("Bilet ve kayıt\nSon başvuru tarihi 12 Mayıs 2027.\nBilet türü | Ücret\n"
         "Tam bilet | 450 TL\nÖğrenci bileti | 250 TL\nÇevrim içi bilet | 150 TL\n"
         "Öğrenci indirimi için geçerli bir öğrenci kartı gerekiyor.", number=2),
]

GUIDE_CASES = [
    ("Selam, bana atölyenin saat kaçta başladığını söyler misin?", "10.00"),
    ("kiyi atolyesi kacta basliyo", "10.00"),
    ("Atölye kaçta?", "10.00"),
    ("Atölyenin başlangıç saati kaç acaba?", "10.00"),
    ("Etkinlik hangi gün yapılacak?", "18 Mayıs"),
    ("Kıyı Atölyesi hangi şehirde yapılıyor?", "İzmir"),
    ("Etkinliğin düzenleneceği yer neresi?", "İzmir"),
    ("Bu atölye nerdeydi ya?", "İzmir"),
    ("Kapasite kaç kişilik?", "48 kişi"),
    ("Atölyeye en fazla kaç kişi katılabiliyor?", "48 kişi"),
    ("Atölyenin koordinatörünün ismini öğrenebilir miyim?", "Ece Akın"),
    ("Atolye koordinatoru kim acaba", "Ece Akın"),
    ("Öğrenci bileti kaç lira?", "250 TL"),
    ("Ogrnci biletinin fiyati nedir", "250 TL"),
    ("Öğrenci biltei kaç TL?", "250 TL"),
    ("Online katılım bileti kaç para?", "150 TL"),
    ("Tam biletin ücreti neymiş?", "450 TL"),
    ("Kıyı Atölyesi için son başvuru ne zaman?", "12 Mayıs"),
    ("Kayıtlar ne zaman sona eriyor?", "12 Mayıs"),
    ("Could you please tell me how much a student ticket costs?", "250 TL"),
    ("What time does the workshop start?", "10.00"),
    ("Which city is the workshop in?", "İzmir"),
    ("How many people can attend the workshop?", "48 kişi"),
    ("What date is the workshop?", "18 Mayıs"),
]

OTHER = [
    page("Yaz okulu duyurusu\nKurs 03.09.2028 tarihinde başlayacak.\n"
         "Kurs saat 15:45'te başlayacak.\nKurs süresi 3 saat.\n"
         "Kurs ücreti 950 TL.\nEğitim dili İngilizce.\n"
         "Çanta rengi: turuncu.\nAmblem rengi: yeşil.", "school"),
    page("The library opens at 08:40.\nThe library closes at 17:00.\n"
         "The membership fee is 12.50 USD.\n"
         "The information desk is located in the east wing.\n"
         "The staff uniform is dark blue.\n"
         "The library membership card is valid for two years.", "library"),
    page("Mimarlık yarışmasına katılmak isteyen adayların\n"
         "taslak başvurularını göndermeleri için belirlenen\n"
         "son tarih 26 Ağustos 2029.\n"
         "Kargo adresi:\n"
         "Bağlar Caddesi 16, Eskişehir.", "competition"),
]

OTHER_CASES = [
    ("Kurs saat kaçta başlıyor?", "15:45"),
    ("Kurs hangi tarihte başlayacak?", "03.09.2028"),
    ("Kurs kaç saat sürüyor?", "3 saat"),
    ("Eğitim hangi dilde verilecek?", "İngilizce"),
    ("Çantanın rengi neydi?", "turuncu"),
    ("Amblem ne renk?", "yeşil"),
    ("Kargonun adresini söyleyebilir misiniz?", "Bağlar Caddesi"),
    ("Mimarlık yarışmasına son başvuru tarihi nedir?", "26 Ağustos"),
    ("Hi, what time does the library open?", "08:40"),
    ("Could you tell me when the library closes, please?", "17:00"),
    ("How much is the membership fee?", "12.50 USD"),
    ("Where's the information desk?", "east wing"),
    ("What colour is the staff uniform?", "dark blue"),
    ("How long is the library membership card valid for?", "two years"),
]

ABSENT = [
    ("Atölye kaç saat sürüyor?", GUIDE),
    ("What is the duration of the workshop?", GUIDE),
    ("Atölye saat kaçta bitiyor?", GUIDE),
    ("Atölye hangi ülkede?", GUIDE),
    ("Atölyenin koordinatörü kaç yaşında?", GUIDE),
    ("Öğrenci bileti kaç Euro?", GUIDE),
    ("Öğrenci bileti kaç dakika geçerli?", GUIDE),
    ("Öğrenci biletinin rengi nedir?", GUIDE),
    ("Çocuk bileti kaç lira?", GUIDE),
    ("Öğrenci biletinden kaç tane var?", GUIDE),
    ("Atölye koordinatörünün e-posta adresi nedir?", GUIDE),
    ("Kurs ücreti kaç dolar?", OTHER),
    ("How long is the library open?", OTHER),
    ("When is the membership fee due?", OTHER),
    ("What time is the membership fee paid?", OTHER),
    ("What color is the library card?", OTHER),
    ("Öğrenci kaç kişi?", [page("Öğrenci | 240 TL")]),
    ("Kargo adresi nedir?", [page("Kargo adresi:\nTelefon: 123 45 67")]),
    ("Toplantı saat kaçta?", [page("Toplantı tarihi 09.07.2030.")]),
    ("Kayıt ne zaman?", [page("Kayıt ücreti 2026 TL.")]),
    ("Atölye kaç para?", [page("Atölye 11 Temmuz 2027 tarihinde yapılacak.")]),
    ("Kütüphane kaçta açılıyor?", [page("Kütüphane 18.05.2027 tarihinde açılıyor.")]),
    ("Öğrenci indirimi ne kadar?", [page("Öğrenci bileti | 350 TL")]),
]


class NaturalQuestions(unittest.TestCase):
    def positives(self, pages, cases):
        for question, expected in cases:
            with self.subTest(q=question):
                result = answer(question, pages)
                self.assertTrue(result["supported"], result["answer"])
                self.assertIn(expected, result["answer"])
                self.assertEqual(len(result["sources"]), 1)
                source = result["sources"][0]
                self.assertEqual(source["quote"], result["answer"])
                self.assertTrue(any(
                    p["document_id"] == source["document_id"] and p["page"] == source["page"]
                    and source["quote"] in p["text"] for p in pages
                ))

    def test_conversational_questions(self):
        self.positives(GUIDE, GUIDE_CASES)

    def test_dates_units_languages_and_wrapping(self):
        self.positives(OTHER, OTHER_CASES)

    def test_nearby_but_missing_information(self):
        for question, pages in ABSENT:
            with self.subTest(q=question):
                result = answer(question, pages)
                self.assertFalse(result["supported"], result["answer"])
                self.assertEqual(result["sources"], [])

    def test_prices_are_not_hours_or_counts(self):
        for question, text in (
            ("How much is the adult ticket?", "Adult ticket sales begin at 09:00."),
            ("Öğrenci bileti ne kadar?", "Öğrenci bileti 7 gün geçerlidir."),
            ("Tam bilet kaç para?", "Tam bilet | 26 adet"),
            ("What time does the office open?", "The office opens on 21.09.2027."),
        ):
            with self.subTest(q=question):
                self.assertFalse(answer(question, [page(text)])["supported"])
        self.positives([page("Tam bilet 320₺.\nÖğrenci bileti €12.")], [
            ("Tam bilet kaç TL?", "320₺"), ("Öğrenci bileti kaç avro?", "€12")])

    def test_numbers_must_belong_to_requested_column(self):
        rows = [page("Şehir | Kontenjan | İndirim\nKars | 32 | %5\nMalatya | 15 | %8")]
        self.positives(rows, [("Kars kontenjanı kaç?", "Kars | 32"),
                              ("Malatya indirimi yüzde kaç?", "Malatya | 15 | %8")])
        for q in ("Malatya kontenjanı 8 mi?", "Kars indirimi %32 mi?", "Malatya indirimi %5 mi?"):
            with self.subTest(q=q):
                self.assertFalse(answer(q, rows)["supported"])
