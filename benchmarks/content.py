"""Deterministic fictional records. Values and questions are defined before inference."""


def make(i, lang, subject, variant):
    assert lang in ("tr", "en") and 0 <= i < 500 and 0 <= subject < 10 and 0 <= variant < 50
    v = variant * 41 + i * 11 + subject * 7
    city = "Ankara Bursa İzmir Manisa Bolu Sivas Edirne Muğla Antalya Mersin Konya Trabzon Kayseri Samsun".split()[v % 14]
    other = "Van Kars Aydın Artvin Hatay".split()[(v // 3) % 5]
    name = "Selin Eren Çağla Melis Erdem İpek Ozan Özge Ece Cem Deniz Bahar Ömer Büşra".split()[(v // 5) % 14]
    date = f"{1 + v % 27:02}.{1 + (v // 7) % 12:02}.202{7 + v % 3}"
    time = f"{8 + (v // 11) % 9:02}:{[5,15,25,35,45,55][v % 6]:02}"
    code = ["SL", "FS", "TR", "KR", "DR", "GO", "RV", "KT", "BK", "SR"][subject] + f"-{3000+i}"
    a, b = str(410 + v % 97), str(123 + (v // 3) % 80)
    lines, facts = [], []

    def pair(tr, en):
        return tr if lang == "tr" else en

    def line(tr, en):
        lines.append(pair(tr, en))

    def fact(field, value, tr, en):
        facts.append(dict(field=field, value=value, tr=tr, en=en))

    if subject == 0:
        category = "Etkinlik"
        title = pair("Tasarım buluşması", "Design meetup")
        line(f"Etkinlik şehri {city}", f"Host city {city}")
        line(f"Toplantı {time} saatinde başlar.", f"The meeting starts at {time}.")
        line(f"Salon kapasitesi {a} kişidir.", f"The hall seats {a} people.")
        line(f"Koordinatör {name}", f"Coordinator {name}")
        line("Katılım için ön kayıt gereklidir.", "Advance registration is required.")
        fact("Şehir", city, "Etkinlik hangi şehirde?", "Which city hosts the event?")
        fact("Başlangıç", time, "Toplantı saat kaçta başlıyor?", "What time does the meeting start?")
        fact("Kapasite", a, "Salon kaç kişilik?", "How many people can the hall seat?")
        fact("Koordinatör", name, "Etkinliğin koordinatörü kim?", "Who coordinates the event?")
        missing = ("Bilet fiyatı ne kadar?", "What is the ticket price?")
    elif subject == 1:
        category = "Satış fişi"
        title = pair("Kırtasiye satış fişi", "Stationery receipt")
        line(f"Şube {city}", f"Branch {city}")
        line(f"Satış tarihi {date}", f"Sale date {date}")
        line(f"Defter seti   {a} TL", f"Notebook set   {a} TL")
        line(f"Kalem kutusu   {b} TL", f"Pencil case   {b} TL")
        line("Ödeme banka kartıyla yapıldı.", "Paid by debit card.")
        fact("Şube", city, "Satış hangi şehirde yapıldı?", "Which city was the sale made in?")
        fact("Tarih", date, "Satış tarihi nedir?", "What was the date of sale?")
        fact("Defter", a, "Defter seti kaç TL?", "How much was the notebook set in TL?")
        fact("Kalem kutusu", b, "Kalem kutusunun fiyatı ne kadar?", "What was the price of the pencil case?")
        missing = ("Kasiyerin adı nedir?", "What is the cashier's name?")
    elif subject == 2:
        category = "Ulaşım"
        title = pair("Otobüs bileti", "Bus ticket")
        line(f"Kalkış şehri {other}", f"Departure city {other}")
        line(f"Varış şehri {city}", f"Destination city {city}")
        line(f"Hareket saati {time}", f"Departure time {time}")
        line(f"Bilet ücreti {a} TL", f"Ticket price {a} TL")
        line("Peron bilgisi terminalde duyurulur.", "The platform is announced at the terminal.")
        fact("Kalkış", other, "Otobüs hangi şehirden kalkıyor?", "Which city does the bus leave from?")
        fact("Varış", city, "Otobüsün varış şehri neresi?", "What is the destination city?")
        fact("Saat", time, "Otobüs saat kaçta kalkıyor?", "What time does the bus depart?")
        fact("Ücret", a, "Bilet için kaç lira ödenmiş?", "How much did the ticket cost in TL?")
        missing = ("Yolculuk kaç saat sürüyor?", "How many hours does the journey take?")
    elif subject == 3:
        category = "Kargo"
        title = pair("Gönderi kaydı", "Shipment record")
        line(f"Çıkış deposu {other}", f"Origin warehouse {other}")
        line(f"Teslimat şehri {city}", f"Delivery city {city}")
        line(f"Alıcı {name}", f"Recipient {name}")
        line(f"Paket ağırlığı {a} gram", f"Package weight {a} grams")
        line("İçerik kırılabilir.", "Fragile contents.")
        fact("Teslimat", city, "Paket hangi şehre gönderiliyor?", "Which city is the package going to?")
        fact("Alıcı", name, "Alıcının adı nedir?", "What is the recipient's name?")
        fact("Ağırlık", a, "Paket kaç gram?", "How many grams does the package weigh?")
        fact("Kayıt kodu", code, "Gönderinin kayıt kodu nedir?", "What is the record code for this shipment?")
        missing = ("Kargo ücreti kaç TL?", "How much is the shipping fee in TL?")
    elif subject == 4:
        category = "Üniversite"
        title = pair("İstatistik sınavı", "Statistics exam")
        line(f"Sınav tarihi {date}", f"Exam date {date}")
        line(f"Başlangıç saati {time}", f"Start time {time}")
        line(f"Sınav süresi {b} dakika", f"Exam duration {b} minutes")
        line(f"Gözetmen {name}", f"Invigilator {name}")
        line("Öğrenci kartı zorunludur.", "Student ID required.")
        fact("Tarih", date, "Sınav hangi tarihte?", "What is the exam date?")
        fact("Başlangıç", time, "Sınav saat kaçta başlıyor?", "What time does the exam begin?")
        fact("Süre", b, "Sınav kaç dakika sürecek?", "How many minutes does the exam last?")
        fact("Gözetmen", name, "Sınav gözetmeni kim?", "Who is the exam invigilator?")
        missing = ("Geçme notu kaç?", "What is the passing grade?")
    elif subject == 5:
        category = "Saha gözlemi"
        title = pair("Kuş gözlem notu", "Bird survey notes")
        line(f"Gözlem ili {city}", f"Survey province {city}")
        line(f"Gözlemci {name}", f"Observer {name}")
        line(f"Gölde {a} martı sayıldı.", f"The team counted {a} gulls at the lake.")
        line(f"Kıyıda {b} ördek görüldü.", f"On the shore they saw {b} ducks.")
        line("Hava açık ve sakindi.", "The weather was clear and calm.")
        fact("İl", city, "Gözlem hangi ilde yapıldı?", "Which province was surveyed?")
        fact("Gözlemci", name, "Gözlemi kim yaptı?", "Who conducted the survey?")
        fact("Martı", a, "Gölde kaç martı sayıldı?", "How many gulls were counted at the lake?")
        fact("Ördek", b, "Kıyıda görülen ördek sayısı kaç?", "How many ducks were seen on the shore?")
        missing = ("Suyun sıcaklığı kaç derece?", "What was the water temperature?")
    elif subject == 6:
        category = "Konaklama"
        title = pair("Otel rezervasyonu", "Hotel reservation")
        line(f"Otelin bulunduğu şehir {city}", f"Hotel location {city}")
        line(f"Giriş tarihi {date}", f"Check-in date {date}")
        line(f"Oda numarası {b}", f"Room number {b}")
        line(f"Misafir {name}", f"Guest {name}")
        line("Kahvaltı fiyata dahildir.", "Breakfast is included.")
        fact("Şehir", city, "Otel hangi şehirde?", "Which city is the hotel in?")
        fact("Giriş", date, "Otele giriş tarihi nedir?", "What is the check-in date?")
        fact("Oda", b, "Misafire hangi oda numarası verilmiş?", "What room number was assigned to the guest?")
        fact("Misafir", name, "Misafirin adı ne?", "What is the guest's name?")
        missing = ("Çıkış tarihi nedir?", "What is the check-out date?")
    elif subject == 7:
        category = "Kütüphane"
        title = pair("Ödünç kitap formu", "Library loan form")
        line(f"Kitabı alan {name}", f"Borrower {name}")
        line(f"Kitabın sayfa sayısı {a}", f"Book length {a} pages")
        line(f"Son iade tarihi {date}", f"Return deadline {date}")
        line("Kitap danışmaya teslim edilmelidir.", "Return the book to the front desk.")
        fact("Okur", name, "Kitabı kim ödünç aldı?", "Who borrowed the book?")
        fact("Sayfa", a, "Kitap kaç sayfa?", "How many pages does the book have?")
        fact("İade", date, "Son iade tarihi nedir?", "What is the return deadline?")
        fact("Kayıt kodu", code, "Formun kayıt kodu ne?", "What is the record code on the form?")
        missing = ("Kitabın yazarı kim?", "Who wrote the book?")
    elif subject == 8:
        category = "Bakım"
        title = pair("Bisiklet bakım raporu", "Bicycle service report")
        line(f"Teknisyen {name}", f"Technician {name}")
        line(f"İşçilik bedeli {a} TL", f"Labour charge {a} TL")
        line(f"Yedek parça bedeli {b} TL", f"Spare parts cost {b} TL")
        line(f"Teslim saati {time}", f"Pickup time {time}")
        line("Frenler kontrol edildi.", "The brakes were inspected.")
        fact("Teknisyen", name, "Bakımı yapan teknisyen kim?", "Who serviced the bicycle?")
        fact("İşçilik", a, "İşçilik için kaç TL alındı?", "How much was charged for labour?")
        fact("Parça", b, "Yedek parçalar kaç TL tuttu?", "What was the cost of spare parts?")
        fact("Teslim", time, "Bisiklet saat kaçta teslim edilecek?", "What time is pickup?")
        missing = ("Garanti kaç ay sürüyor?", "How many months does the warranty last?")
    else:
        category = "Sergi"
        title = pair("Fotoğraf sergisi", "Photography exhibition")
        line(f"Sergi şehri {city}", f"Exhibition city {city}")
        line(f"Açılış tarihi {date}", f"Opening date {date}")
        line(f"Koleksiyonda {b} fotoğraf var.", f"The collection contains {b} photographs.")
        line(f"Küratör {name}", f"Curator {name}")
        line("Ziyaretçiler için giriş ücretsizdir.", "Free admission for visitors.")
        fact("Şehir", city, "Sergi hangi şehirde düzenleniyor?", "Which city hosts the exhibition?")
        fact("Açılış", date, "Serginin açılış tarihi nedir?", "What is the opening date of the exhibition?")
        fact("Fotoğraflar", b, "Koleksiyonda kaç fotoğraf var?", "How many photographs are in the collection?")
        fact("Küratör", name, "Serginin küratörü kim?", "Who is the curator?")
        missing = ("Sergi kaç gün sürecek?", "How many days will the exhibition last?")
    lines.insert(v % (len(lines) + 1), pair(f"Kayıt kodu {code}", f"Record code {code}"))
    return dict(category=category, title=title, lines=lines, facts=facts,
                missing=dict(tr=missing[0], en=missing[1]))
