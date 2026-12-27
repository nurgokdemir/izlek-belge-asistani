# İzlek · 500 belgeli karşılaştırma

Tam deney arşivindeki **Izlek-500-Belge.html** dosyasını tarayıcıda açın. Hazır sonuçlar ve kaynak metinler dosyanın içindedir. İnternet gerektirmez. Tablo filtreleriyle soru dilini, dosya biçimini ve retleri karşılaştırabilirsiniz. Kaynak depoda özetler ve tablolar docs/benchmarks klasöründedir. Ham yanıtlar ve deneme dosyaları Izlek-Test-500.zip arşivindedir.

- Izlek-Test-Sonucu.md sayımları ve puanlama kapsamını açıklar.
- Izlek-1000-Soru.csv her soruyu, yanıtı ve dayandığı metni ayrı satırda içerir. Ayraç noktalı virgül, kodlama UTF-8 BOM'dur.
- docs klasörü yalnızca bu deneme için oluşturulmuş 500 sentetik belgeyi içerir.
- plan.json her belgenin özgün metnini, önceden belirlenen beklenen değeri, soru çiftini ve sorulma sırasını içerir.
- hashes.json belge dosyalarının SHA-256 özetlerini içerir.
- raw klasöründeki JSON dosyalarında yükleme, okunan sayfa ve iki sorunun API yanıtları vardır. Kişisel tarayıcı çerezleri kaydedilmemiştir.
- run-info.json ilk ölçümdeki model, işçi sayısı, başlangıç zamanı ve test planının özetiyle birlikte saklanır.
- release klasörü, aynı dosyaların 50 tanesine ait teslim sürümü kayıtlarını içerir. Izlek-Karsilastirma.md ve Izlek-Tekrar-100.csv iki koşunun karşılaştırmasını ve son yanıtları gösterir.

## Puanları yeniden üretmek

Arşivi bir klasöre çıkarın. Python 3.12 ile aşağıdaki komutlar sadece kaydedilmiş sonuçları okur. Ağ erişimi ve Ollama gerekmez.

```sh
python scoring.py
python publish.py
```

İkinci komut report klasöründe raporları ve arşivi yeniden üretir.

## Uygulamayı yeniden sınamak

Özgün sonuçları korumak için ayrı bir klasör oluşturun. Bu klasöre arşivden docs klasörünü, plan.json, hashes.json ve tüm Python dosyaları ile report.html ve README.md dosyalarını kopyalayın. raw, release, diagnostic.json veya run-info.json dosyalarını kopyalamayın. İzlek uygulamasının a3f03ce sürümünü ve aynı iki Ollama modelini başlatın. Yeni klasörde çalıştırın.

```sh
python run.py --port 8765 --workers 2
python publish.py
```

run.py aynı dizindeki tamamlanmış çiftleri atlar. Yarım kalan bir belgeyi baştan dener. Her belge bağımsız oturumda sınanır. Her çağrıda yalnızca o teste ait belge kimliği kullanılır. Uygulamanın kendi sunucusu CPU üzerinde çalıştığından bu ölçüm uzun sürebilir. Eşzamanlı iki işçi donanım ve yüke göre farklı süre ve yanıtlar üretebilir.

Sonra aynı portta teslim sürümünü başlatın. Aşağıdaki iki komut, seçimi ilk puanlara bakmadan yeniden yapar ve 50 belgeyi tekrar ölçer.

```sh
python recheck.py --port 8765
python compare.py
```

İki koşudan sonra python publish.py komutuyla karşılaştırma dahil tüm arşivi üretebilirsiniz. Tanılama deneyi için diagnostic.py, ilk sürümün Python ortamının ve belgelerin mevcut olmasını gerektirir. Bu betik kaydedilmiş altı soruyu yeniden sorar ve diagnostic.json dosyasını değiştirir.

## Verinin oluşturulması

content.py ve render.py belge içeriklerini ve dosyaları üretir. prepare.py sabit 483057 tohumuyla örneklemeyi düzenler. Aynı deney için paketlenmiş docs dosyalarını kullanın. Baştan üretmek için temiz klasörde Pillow 13, ReportLab 4.4.10 ve Arial veya DejaVu Sans gerekir. Farklı yazı tipleri ve kitaplık sürümleri OCR çıktısını ve dosya özetlerini değiştirebilir.

Bu kümede farklı kayıtlar ve 10 tekrarlanan içerik şablonu vardır. 1.000 soru birbirinden bağımsız 1.000 farklı kullanım durumu anlamına gelmez. Kaynaklı doğruluk tek bir hedef değerin otomatik olarak kontrolüne dayanır. Bunlar genel model yeteneği için bağımsız bir sınav ya da gerçek kullanıcı verisinde ölçülmüş bir başarı garantisi değildir.
