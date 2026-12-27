"""Final unseen retrieval check on eight fictional everyday documents.

Run `python scripts/final_suite.py` to search all eight pages together.
Each answerable case has a literal reference fragment and source document.
None means the requested detail is missing from all pages. This tests
retrieval and refusal on clean text independently of document extraction.
"""
import sys

if __package__:
    from . import evaluate
else:
    import evaluate


DOCUMENTS = {
    "emanet": """Çamlık Spor Merkezi | Dolap kullanımı
Küçük dolapların günlük kirası 35 TL, büyük dolapların günlük kirası 60 TL.
Dolap anahtarı için 100 TL depozito alınır.
Anahtarlar en geç saat 21.30'da danışmaya geri bırakılmalıdır.
Dolapta unutulan eşyalar iki hafta boyunca idari ofiste saklanır.
Boş dolap numaraları girişteki ekranda gösterilir.""",
    "radyo": """Mahalle Radyosu | Cumartesi yayın akışı
Güne Merhaba programını Zeynep Baş sunuyor.
Saat 11.15'te başlayan Plak Kutusu, 45 dakika sürüyor.
Günün konuğu seramik sanatçısı Tolga Er, saat 13.00'te stüdyoya gelecek.
Canlı yayına katılmak için dinleyici formunu doldurmanız yeterli.
Plak Kutusu'nun tekrarı pazar akşamı saat 20.00'de yayınlanacak.""",
    "nakliye": """Poyraz Taşınma Planı
Taşınma günü 8 Ekim 2029 olarak belirlendi.
Ekip sabah 08.30'da eski evde olacak.
Mobilya montajı yeni adreste saat 15.00'te başlayacak.
Mutfak kolilerine sarı, çalışma odası kolilerine mavi etiket yapıştırılacak.
Kırılacak eşyaların paketlenmesinden Arda sorumlu.
Taşıma aracının plakası 35 PY 248.""",
    "yuzme": """Yelken Yüzme Kulübü | Başlangıç grubu
Başlangıç grubu salı ve perşembe günleri antrenman yapıyor.
Çocukların dersi saat 16.00'da, yetişkinlerin dersi saat 19.00'da başlıyor.
Her ders 50 dakika sürüyor.
Havuza girmeden önce duş almak ve bone takmak zorunlu.
Başlangıç grubunda en fazla 12 yüzücü bulunabilir.
Antrenörün adı Duygu Çelik.""",
    "seeds": """Brightleaf nursery | Growing basil indoors
Sow basil seeds 5 mm below the surface of the soil.
Keep the soil at 21 °C until the seeds sprout.
The first shoots usually appear in 7 to 10 days.
Place the pots beside a south-facing window after germination.
Water the plants when the top layer of soil feels dry.
Pinch off any flowers to encourage leaf growth.""",
    "tailor": """Maple Street Alterations | Price list
Shortening a pair of trousers costs £14.
Shortening jacket sleeves costs £22.
Replacing a jacket zip costs £31, including the new zip.
Standard alterations take five working days.
Express orders are ready in two working days for an extra £9.
Bring the shoes you plan to wear to your trouser fitting.""",
    "parcel": """Oak Lane parcel locker | Delivery notice
Your parcel is in locker 38 at the Oak Lane petrol station.
The collection PIN is 704193.
Enter the PIN on the screen, then pull the handle when the green light comes on.
Your parcel will be held until 6 pm on 19 August.
Uncollected parcels go back to the sender the following morning.
Your tracking reference is PK-6198.""",
    "walk": """Riverwatch | Self-guided nature walk
The short loop is 2.4 km long and the full loop covers 6.8 km.
Both routes start at the stone bridge opposite the visitor centre.
Follow the orange arrows for the short loop and the purple arrows for the full loop.
The wooden footpath beyond the mill is closed during heavy rain.
Drinking water is available at the old boathouse.
Dogs must stay on a lead throughout the walk.""",
}


CASES = [
    ("emanet", "Büyük dolap günlük kaç lira?", "60 TL"),
    ("emanet", "Anahtar depozitosu ne kadar?", "100 TL"),
    ("emanet", "Dolap anahtarını saat kaça kadar teslim edeyim?", "21.30"),
    ("emanet", "Unuttuğum eşyaları ne kadar süre tutuyorlar?", "iki hafta"),
    ("emanet", "Anahtarımı kaybedersem kaç TL ceza öderim?", None),
    ("emanet", "Büyük dolabın ölçüleri ne?", None),

    ("radyo", "Güne Merhaba'yı kim sunuyor?", "Zeynep Baş"),
    ("radyo", "Plak Kutusu kaç dakika?", "45 dakika"),
    ("radyo", "Radyonun bugünkü konuğu kim?", "Tolga Er"),
    ("radyo", "Plak Kutusu'nun tekrarını saat kaçta dinleyebilirim?", "20.00"),
    ("radyo", "Mahalle Radyosu hangi frekansta?", None),
    ("radyo", "Plak Kutusu'nun sunucusu kim?", None),

    ("nakliye", "Ne zaman taşınıyoruz?", "8 Ekim 2029"),
    ("nakliye", "Montaj saat kaçta başlıyor?", "15.00"),
    ("nakliye", "Mutfak kolilerine ne renk etiket yapıştıracağız?", "sarı"),
    ("nakliye", "Nakliye aracının plakası neydi?", "35 PY 248"),
    ("nakliye", "Taşınma toplam kaç liraya mal olacak?", None),
    ("nakliye", "Yatak odası kolilerine hangi renk etiket lazım?", None),

    ("yuzme", "Yetişkinlerin dersi kaçta?", "19.00"),
    ("yuzme", "Yüzme dersi ne kadar sürüyor?", "50 dakika"),
    ("yuzme", "Başlangıç grubuna en çok kaç kişi alıyorlar?", "12 yüzücü"),
    ("yuzme", "Antrenör kim?", "Duygu Çelik"),
    ("yuzme", "Havuzun derinliği kaç metre?", None),
    ("yuzme", "İleri grubun antrenmanı hangi gün?", None),

    ("seeds", "How deep should I plant the basil seeds?", "5 mm"),
    ("seeds", "What temperature should I keep the soil at?", "21 °C"),
    ("seeds", "How long before I see the first shoots?", "7 to 10 days"),
    ("seeds", "When should I water the plants?", "top layer of soil feels dry"),
    ("seeds", "How many seeds go in each pot?", None),
    ("seeds", "How many hours of sunlight does basil need?", None),

    ("tailor", "How much to shorten jacket sleeves?", "£22"),
    ("tailor", "How much is a new jacket zip fitted?", "£31"),
    ("tailor", "How long do standard alterations take?", "five working days"),
    ("tailor", "What's the extra fee for express service?", "£9"),
    ("tailor", "What does it cost to replace a trouser zip?", None),
    ("tailor", "Can I get a discount on two jackets?", None),

    ("parcel", "Which locker is my parcel in?", "locker 38"),
    ("parcel", "What's the collection PIN?", "704193"),
    ("parcel", "When's the last chance to pick up my parcel?", "6 pm on 19 August"),
    ("parcel", "Tracking number?", "PK-6198"),
    ("parcel", "How much does the parcel weigh?", None),
    ("parcel", "What time did the parcel arrive at the locker?", None),

    ("walk", "How long is the full loop?", "6.8 km"),
    ("walk", "Where do both routes start?", "stone bridge"),
    ("walk", "Which colour arrows do I follow for the short loop?", "orange"),
    ("walk", "Where can I refill my water bottle?", "old boathouse"),
    ("walk", "How long does the short loop take on foot?", None),
    ("walk", "What time does the visitor centre close?", None),
]


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    evaluate.DOCUMENTS = DOCUMENTS
    evaluate.CASES = CASES
    evaluate.main()
