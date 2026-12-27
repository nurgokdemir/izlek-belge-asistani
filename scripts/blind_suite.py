"""Frozen bilingual retrieval benchmark over eight fictional one-page documents.

Run with `python scripts/blind_suite.py`. The evaluator searches the entire set
at once. These are clean, typed texts. No OCR or external data is involved.
Each row gives the gold document, the user utterance and an exact answer span.
None means that the requested information is absent from the entire set.
"""
import sys

if __package__:
    from . import evaluate
else:
    import evaluate


DOCUMENTS = {
    "ozgecmis": """Selin Kutlu | Özgeçmiş
Selin Kutlu, Ege Üniversitesi İstatistik Bölümünden 2019 yılında mezun oldu.
İlk işine 2020 yılında Limon Yazılım'da veri analisti olarak başladı.
Selin, Mart 2024'ten beri Ada Lojistik'te ürün yöneticisi olarak çalışıyor.
Yabancı dil bilgisi İngilizce C1 ve İspanyolca B2 düzeyindedir.
Kullandığı araçlar arasında SQL, Python ve Tableau yer alıyor.
Selin'in son projesi, depolardaki sipariş hatalarını yüzde 18 azalttı.""",
    "burs": """Tohum Eğitim Bursu | Başvuru kılavuzu
Tohum bursuna yalnızca lisans öğrencileri başvurabilir.
Başvurular 3 Şubat 2028 günü açılacak.
Başvurular için son gün 21 Şubat 2028, saat 17.00.
Not ortalaması 4 üzerinden en az 2,80 olmalıdır.
Başvuru formuna öğrenci belgesi ve güncel transkript eklenmelidir.
Burs sonuçları 15 Mart 2028'de adaylara e-postayla bildirilecek.
Hak kazananlara dokuz ay boyunca aylık 3.750 TL ödenecek.""",
    "matbaa": """Çınar Fotokopi | Baskı fiyatları
A4 siyah beyaz baskının tek yüzü 1,50 TL.
A4 renkli baskının tek yüzü 6 TL.
A3 renkli baskının tek yüzü 11 TL.
Spiral cilt ücreti kitapçık başına 45 TL.
Tek seferde 200 sayfa ve üzeri baskı siparişlerinde yüzde 12 indirim uygulanır.
İndirim, spiral cilt ücretini kapsamaz.
Fiyatlara KDV dahildir.""",
    "apartman": """Kardelen Apartmanı | Sakinlere duyuru
Su kesintisi 16 Temmuz Salı günü saat 09.00'da başlayacak.
Şebekeye yeniden saat 14.30'da su verilmesi bekleniyor.
Kesinti boyunca ortak kullanım için bahçe girişinde bir su deposu bulunacak.
Bisikletler için bodrum kattaki 3 numaralı oda ayrıldı.
Apartman yöneticisi Murat Sarp'tır.
Kapalı otoparkın kumandaları pazar günleri güvenlik kulübesinden alınabilir.""",
    "kettle": """Pebble electric kettle | Quick guide
The maximum fill level is 1.7 litres.
The minimum fill level is 0.4 litres.
For green tea, select the 80 °C setting.
The kettle keeps water warm for 25 minutes before switching off.
A blinking red light means the kettle has run dry.
To remove limescale, mix equal parts water and white vinegar.
The power base must never be immersed in water.""",
    "geography": """Geography class | The water cycle
Evaporation turns liquid water into water vapour.
During condensation, water vapour cools and forms tiny droplets.
Rain, snow and hail are examples of precipitation.
Water that flows over the land surface is called runoff.
The class collected 16 mm of rain on Monday and 9 mm on Tuesday.
The rain gauge stood beside the school greenhouse.
Hand in the weather chart by Friday afternoon.""",
    "bakery": """Juniper Bakery | Custom cakes
Our smallest cake serves six people.
The lemon cake costs £24 and the chocolate cake costs £29.
An edible photo adds £5 to the price.
Place custom cake orders at least 48 hours in advance.
Order collection is available from 10 am to 4 pm on Saturdays.
Pick up prepaid orders at the side entrance on Willow Street.
All cakes are made in a kitchen that handles nuts.""",
    "hostel": """Harbour House | Guest information
Check-in starts at 3 pm, and check-out is by 10 am.
Breakfast is served on the rooftop terrace from 7 am until 9 am.
The Wi-Fi network is called HarbourGuest.
Ask the front desk for the current Wi-Fi password.
Luggage storage is free until 6 pm on the day of departure.
The airport shuttle departs from the east courtyard every 40 minutes.
Quiet hours begin at 10:30 pm.""",
}


CASES = [
    ("ozgecmis", "Selin hangi bölümden mezun?", "İstatistik"),
    ("ozgecmis", "Selin'in mezuniyet yılı kaç?", "2019"),
    ("ozgecmis", "İlk çalıştığı yer neresi?", "Limon Yazılım"),
    ("ozgecmis", "Selin şu an ne iş yapıyor?", "ürün yöneticisi"),
    ("ozgecmis", "İspanyolcası ne seviyede?", "İspanyolca B2"),
    ("ozgecmis", "Son projede sipariş hataları ne kadar azalmış?", "yüzde 18"),
    ("ozgecmis", "Selin'in yüksek lisansı hangi üniversiteden?", None),
    ("ozgecmis", "Ada Lojistik'te kaç kişiyi yönetiyor?", None),

    ("burs", "Tohum bursuna kimler başvurabiliyor?", "lisans öğrencileri"),
    ("burs", "Burs başvuruları ne zaman başlıyor?", "3 Şubat 2028"),
    ("burs", "Son gün saat kaça kadar başvurabilirim?", "17.00"),
    ("burs", "Ortalama en az kaç olmalı?", "2,80"),
    ("burs", "Forma hangi belgeleri ekliyoruz?", "öğrenci belgesi ve güncel transkript"),
    ("burs", "Ayda kaç lira burs veriliyor?", "3.750 TL"),
    ("burs", "Burs için yaş sınırı kaç?", None),
    ("burs", "Bursun ilk taksiti hangi gün yatacak?", None),

    ("matbaa", "Siyah beyaz A4 kaç lira?", "1,50 TL"),
    ("matbaa", "A4 renkli baskı ne kadar?", "6 TL"),
    ("matbaa", "A3'ü renkli bastırsam sayfası kaç para?", "11 TL"),
    ("matbaa", "Spiral cilt ücreti nedir?", "45 TL"),
    ("matbaa", "Baskı indirimi kaç sayfadan başlıyor?", "200 sayfa"),
    ("matbaa", "Fiyatlara KDV dahil mi?", "KDV dahildir"),
    ("matbaa", "Siyah beyaz A3'ün fiyatı nedir?", None),
    ("matbaa", "Öğretmenlere ayrıca yüzde kaç indirim var?", None),

    ("apartman", "Sular saat kaçta kesilecek?", "09.00"),
    ("apartman", "Su ne zaman geri gelecek?", "14.30"),
    ("apartman", "Su deposu nerede olacak?", "bahçe girişinde"),
    ("apartman", "Bisikletleri hangi odaya koyacağız?", "3 numaralı oda"),
    ("apartman", "Apartman yöneticisinin adı ne?", "Murat Sarp"),
    ("apartman", "Otopark kumandasını nereden alayım?", "güvenlik kulübesinden"),
    ("apartman", "Apartman yöneticisinin telefon numarası ne?", None),
    ("apartman", "Su kesintisinin sebebi ne?", None),

    ("kettle", "How much water can the kettle hold at most?", "1.7 litres"),
    ("kettle", "What's the minimum fill level?", "0.4 litres"),
    ("kettle", "Which setting should I use for green tea?", "80 °C"),
    ("kettle", "How long will the water stay warm?", "25 minutes"),
    ("kettle", "Red light flashing. What does that mean?", "the kettle has run dry"),
    ("kettle", "What do I mix to descale the kettle?", "equal parts water and white vinegar"),
    ("kettle", "How many watts does the kettle use?", None),
    ("kettle", "What setting do I need for black tea?", None),

    ("geography", "What does evaporation turn liquid water into?", "water vapour"),
    ("geography", "What happens during condensation?", "cools and forms tiny droplets"),
    ("geography", "Give me some examples of precipitation.", "Rain, snow and hail"),
    ("geography", "What's water flowing over land called?", "runoff"),
    ("geography", "How much rain did we get on Tuesday?", "9 mm"),
    ("geography", "When's the weather chart due?", "Friday afternoon"),
    ("geography", "How much rain fell on Wednesday?", None),
    ("geography", "Who put the rain gauge outside?", None),

    ("bakery", "How many people does the smallest cake feed?", "six people"),
    ("bakery", "How much is the chocolate cake?", "£29"),
    ("bakery", "Is there an extra charge for an edible photo?", "£5"),
    ("bakery", "How far ahead do I need to order a custom cake?", "48 hours"),
    ("bakery", "Saturday pickup hours?", "10 am to 4 pm"),
    ("bakery", "I've already paid. Where do I pick up my order?", "side entrance on Willow Street"),
    ("bakery", "How much is a vanilla cake?", None),
    ("bakery", "How late can I collect my cake on Sunday?", None),

    ("hostel", "What time can I check in?", "3 pm"),
    ("hostel", "When do I need to check out?", "10 am"),
    ("hostel", "Where do we have breakfast?", "rooftop terrace"),
    ("hostel", "What's the Wi-Fi network called?", "HarbourGuest"),
    ("hostel", "How late can I leave my bags for free?", "6 pm"),
    ("hostel", "How often does the airport shuttle run?", "every 40 minutes"),
    ("hostel", "What's the actual Wi-Fi password?", None),
    ("hostel", "How long is the shuttle ride to the airport?", None),
]


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    evaluate.DOCUMENTS = DOCUMENTS
    evaluate.CASES = CASES
    evaluate.main()
