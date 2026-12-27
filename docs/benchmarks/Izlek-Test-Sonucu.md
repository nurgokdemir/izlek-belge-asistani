# İzlek · 500 belge testinin sonuçları

Bu tam ölçüm a3f03ce sürümüne aittir. Teslim sürümünün sonuçları aynı deneyden seçilen 50 belge için ayrıca raporlanır.

**519/1000 (%51,9)** soru başarılı. Bilgisi bulunan sorularda kaynaklı doğru yanıt oranı **423/900 (%47,0)**, bilgi bulunmayan sorularda doğru ret oranı **96/100 (%96,0)**.

İki soruda da başarılı 54 belge, bir soruda başarılı 411 belge ve iki soruda da başarısız 35 belge vardı.

## Dil ve biçim kırılımı

| Küme | Toplam başarı | Bilgi var | Bilgi yok |
|---|---:|---:|---:|
| TR belge → TR soru | 233/250 (%93,2) | 210/225 (%93,3) | 23/25 (%92,0) |
| TR belge → EN soru | 29/250 (%11,6) | 4/225 (%1,8) | 25/25 (%100,0) |
| EN belge → TR soru | 29/250 (%11,6) | 4/225 (%1,8) | 25/25 (%100,0) |
| EN belge → EN soru | 228/250 (%91,2) | 205/225 (%91,1) | 23/25 (%92,0) |
| Aynı dil | 461/500 (%92,2) | 415/450 (%92,2) | 46/50 (%92,0) |
| Farklı dil | 58/500 (%11,6) | 8/450 (%1,8) | 50/50 (%100,0) |
| TR soru | 262/500 (%52,4) | 214/450 (%47,6) | 48/50 (%96,0) |
| TR belge | 262/500 (%52,4) | 214/450 (%47,6) | 48/50 (%96,0) |
| EN soru | 257/500 (%51,4) | 209/450 (%46,4) | 48/50 (%96,0) |
| EN belge | 257/500 (%51,4) | 209/450 (%46,4) | 48/50 (%96,0) |
| PDF | 265/500 (%53,0) | 217/450 (%48,2) | 48/50 (%96,0) |
| Fotoğraf | 254/500 (%50,8) | 206/450 (%45,8) | 48/50 (%96,0) |
| Metin PDF | 210/400 (%52,5) | 172/360 (%47,8) | 38/40 (%95,0) |
| Taranmış PDF | 55/100 (%55,0) | 45/90 (%50,0) | 10/10 (%100,0) |
| JPG | 125/250 (%50,0) | 100/224 (%44,6) | 25/26 (%96,2) |
| PNG | 129/250 (%51,6) | 106/226 (%46,9) | 23/24 (%95,8) |
| Bakım | 51/100 (%51,0) | 45/94 (%47,9) | 6/6 (%100,0) |
| Etkinlik | 56/100 (%56,0) | 42/86 (%48,8) | 14/14 (%100,0) |
| Kargo | 62/100 (%62,0) | 46/84 (%54,8) | 16/16 (%100,0) |
| Konaklama | 49/100 (%49,0) | 42/90 (%46,7) | 7/10 (%70,0) |
| Kütüphane | 49/100 (%49,0) | 44/94 (%46,8) | 5/6 (%83,3) |
| Saha gözlemi | 46/100 (%46,0) | 42/96 (%43,8) | 4/4 (%100,0) |
| Satış fişi | 43/100 (%43,0) | 33/90 (%36,7) | 10/10 (%100,0) |
| Sergi | 58/100 (%58,0) | 42/84 (%50,0) | 16/16 (%100,0) |
| Ulaşım | 52/100 (%52,0) | 46/94 (%48,9) | 6/6 (%100,0) |
| Üniversite | 53/100 (%53,0) | 41/88 (%46,6) | 12/12 (%100,0) |

## Başarısız sorular

- Belgede yanıt varken 467 gereksiz ret. Bunların 455 tanesinde aranan değer, uygulamanın çıkardığı metinde mevcuttu.
- 10 yanlış değer, 0 yetersiz kaynak, 4 bilgi yokken verilen yanıt ve 0 teknik hata.
- 477 başarısız olumlu sorunun 16 tanesinde beklenen değer okunan metinde bulunamadı. Bu sayım tek başına nedenselliği kanıtlamaz.
- Kaynak sunulan 437 yanıttan 437 tanesinde bütün alıntılar ilgili sayfanın çıkarılan metninde birebir mevcuttu. OCR'ın yanlış okuduğu bir alıntı da birebir eşleşebilir.

## Dosya okuma

| Biçim | Okunabilir metin | Beklenen değer bulundu | Karakter hata oranı |
|---|---:|---:|---:|
| Metin PDF | 200/200 (%100,0) | 180/180 (%100,0) | %0,0 |
| Taranmış PDF | 50/50 (%100,0) | 45/45 (%100,0) | %0,4 |
| JPG | 125/125 (%100,0) | 107/112 (%95,5) | %1,6 |
| PNG | 125/125 (%100,0) | 110/113 (%97,3) | %1,0 |
| OCR toplamı | 300/300 (%100,0) | 262/270 (%97,0) | %1,1 |
| Tümü | 500/500 (%100,0) | 442/450 (%98,2) | %0,7 |

Metin okuma, dosyadan boş olmayan bir sayfa metni çıkarılmasıdır. Karakter hata oranı, boşluklar sadeleştirildikten sonra Levenshtein düzenleme uzaklıkları toplamının özgün karakter sayısına oranıdır. Düşük değer daha iyidir.

## Koşul ve ölçütler

- Türkiye saatiyle 27.12.2026 21:38:55 – 27.12.2026 23:08:33. Süre 1:29:38.
- Yerel sunucuya iki paralel işçiyle HTTP istekleri gönderildi. Her belge ayrı oturumda tek başına yüklendi, iki soru boş geçmişle soruldu ve belge kaldırıldı. Ortanca soru süresi 9.02 sn, yüzde 95 dilimi 17.88 sn. Yükleme bu sürelere dahil değildir.
- İzlek a3f03ce, Yalnız belge modu, Tesseract tur+eng, PDFium, nomic-embed-text ve qwen2.5:1.5b. 1000 istekte yerel model etiketli geçerli uygulama yanıtı alındı. Web araması ve genel bilgi modu ölçülmedi.
- 10 şablonun her birinden 50 tek sayfalık sentetik belge. 200 metin PDF, 50 görüntülü PDF, 125 JPG ve 125 PNG. Fotoğraf benzetimlerinde açı, gölge, netlik ve aydınlatma değişti. Gerçek kamerayla çekilen bağımsız örnekler değiller.
- Her dilde 50 soru kalıbı vardır. Aynı bilgiye yönelik iki dildeki sorular eşleştirilmiştir. TR ve EN belgeleri bağımsız sentetik kayıtlardır. Bulgular bu küme ile sınırlıdır.
- Sorular ve beklenen değerler ilk istekten önce kaydedildi. Her belgede tek hedef kullanıldı. Olumlu soruda uygulamanın destekli yanıtı beklenen değeri içermeli ve değer, aynı dosya ve sayfadan doğrulanan alıntıda da yer almalı. Harf büyüklüğü, aksanlar, yaygın tarih ve saat gösterimleri ile kod ayraçları normalleştirildi. Cümlelerin tamamının doğruluğu, yanıt dili veya çeviri kalitesi ayrıca puanlanmadı.
- Olumsuz soruda uygulamanın bilgi yetersizliği mesajı vermesi, supported=false ve sources=[] döndürmesi gerekir. Servis hataları doğru ret sayılmaz.
- Bu çalışma tek belgede hedef bilgi bulmayı ölçer. Çoklu belge karşılaştırması, uzun metin özeti, el yazısı, tam tablo yorumlama, internet araştırması ve 500 eşzamanlı kullanıcı kapsam dışıdır.

## Ek inceleme · Altı ret örneği

Ana ölçümde reddedilen altı soru, çıkarılan metin ve aynı yerel modelle ayrıca çalıştırıldı. Aşağıdaki ham metinler bu ikinci denemeye aittir. Orijinal HTTP yanıtında modelin ara çıktısı saklanmaz. Seçilen örnekler 1.000 soruluk puana tekrar eklenmedi.

| Belge | Soru | Hedef | Qwen’in ikinci denemedeki ham yanıtı | Uygulama |
|---|---|---|---|---|
| D280 | Serginin küratörü kim? | Özge | Özge | Ret |
| D245 | What time does the exam begin? | 11:05 | 11:05 | Ret |
| D382 | Satış hangi şehirde yapıldı? | İzmir | Şube İzmir | Ret |
| D210 | Who is the curator? | Ozan | Ozan | Ret |
| D106 | How many ducks were seen on the shore? | 176 | 176 | Ret |
| D024 | Paket hangi şehre gönderiliyor? | Edirne | Çıkış deposu Artvin ve Teslimat şehri Edirne | Ret |

Bu denemelerin her birinde beklenen değer ham yanıtta vardı. D024 örneği çıkış şehrini de içeriyordu. Denetim katmanı altı yanıtı da eledi. İzlek’te grounded.py içindeki _align işlevi çoğu soru için soru ile kaynak satırı arasında sözcük benzerliği arıyor. Örneğin “Serginin küratörü kim?” ile “Curator Özge” aynı kelimeleri içermiyor. Bu denetim farklı dillerde veya eş anlamlı ifadelerde doğru değerin elenmesine yol açabiliyor. Bu altı seçili örnek bütün retlerin sebebini göstermez.
