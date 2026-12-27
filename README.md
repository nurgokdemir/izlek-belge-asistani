# İzlek · Yerel belge asistanı

Bir PDF, JPG ya da PNG yükleyin ve Türkçe veya İngilizce sorun. Yanıtın altındaki kaynağı açarak alıntıyı özgün sayfayla karşılaştırın. İzlek, metni çıkarıp ilgili bölümleri bulur ve bilgisayarınızdaki **Qwen2.5 1.5B** modeline iletir. **Yalnız belge** modunda kaynak yetersizse yanıt vermekten kaçınır. Herhangi bir bulut API anahtarı gerekmez.

[Demo · 4 dakika 26 saniye](docs/izlek-demo.mp4) · [Türkçe altyazı](docs/izlek-demo.srt) · [Test raporu](TESTING.md) · [Geliştirme günlüğü](DEVLOG.md) · [Teknik sunum](docs/SUNUM.md) · [Lisanslar](THIRD_PARTY.md)

![Öğrenci bileti sorusunun yanıtı ve ikinci sayfaya bağlantı](docs/izlek.png)

## İlk kurulum

[İzlek 1.0 sürüm sayfasından](https://github.com/nurgokdemir/izlek-belge-asistani/releases/tag/v1.0.0) Windows paketini, sesli demoyu ve test arşivini indirebilirsiniz. Bağlantı için özel depoya erişim gerekir.

Windows paketi ve kaynak kod ile çalıştırma seçenekleri aynı yerel [Ollama](https://ollama.com/download) hizmetini kullanır. Ollama'yı kurup açın. Terminalde modelleri bir kez indirin. `ollama list` çıktısında ikisi de varsa tekrar indirmeniz gerekmez.

```sh
ollama pull qwen2.5:1.5b
ollama pull nomic-embed-text
ollama list
```

**Windows x64 paketi** için `Izlek-Windows-x64.zip` arşivinin tamamını çıkarın. `Izlek/Baslat.cmd` dosyasına çift tıklayın. Python, Türkçe ve İngilizce OCR verileri ve tek rakam modeli pakettedir. Ollama ve iki büyük model ayrıca kurulur. Site açılmazsa [localhost:8765](http://localhost:8765/) adresini kullanın. Sunucu penceresi kullanım boyunca açık kalmalı. Kapatırsanız aynı dosyaya tekrar çift tıklayın.

**Kaynak kod ile Windows** için Python 3.12 x64 kullanın. Ollama açıkken bu klasördeki [Baslat.cmd](Baslat.cmd) dosyasına çift tıklayın. İlk çalıştırmada sanal ortam ve bağımlılıklar kurulur. Aynı kurulumu elle yapmak için `README.md` dosyasının bulunduğu klasörde PowerShell açın.

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m izlek --open
```

**Ubuntu üzerinde kaynak kod** için Python 3.12 ve Ollama çalışır durumda olmalı.

```sh
sudo apt-get update
sudo apt-get install -y python3-venv tesseract-ocr tesseract-ocr-tur tesseract-ocr-eng
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
export TESSDATA_PREFIX="$PWD/models"
python -m izlek --open
```

**Docker Compose** ayrı bir Ollama hizmeti ve model diski oluşturur. Bu seçenekte ana bilgisayarda kurulu Ollama kullanılmaz. Yerel İzlek açıksa önce kapatın. İlk model indirmelerini kapsayıcıda yapın.

```sh
docker compose up -d --build
docker compose exec ollama ollama pull qwen2.5:1.5b
docker compose exec ollama ollama pull nomic-embed-text
```

[Siteyi açın](http://localhost:8765/). Kapatmak için `docker compose down` çalıştırın. Model diski sonraki açılış için korunur. Bu seçeneğin yapılandırması doğrulandı. Canlı test ortamı Windows x64 idi.

## İlk deneme

1. **Örnekle dene** ile iki sayfalık etkinlik programını açın. “Öğrenci bileti ne kadar?” ve ardından “Peki ya tam bilet?” diye sorun. Kaynağı açıp ikinci sayfadaki 250 TL ve 450 TL satırlarını kontrol edin.
2. “Öğle yemeğinde ne servis edilecek?” diye sorun. Programda menü bulunmadığı için kanıt yetersizliği mesajı beklenir.
3. [Örneklerden](examples) `Field-Notes.png` dosyasını ekleyin. Belgeyi seçip “Where is the collection point?” diye sorun. Doğru nokta Pier 7, North Gate.
4. Mesaj kutusundaki **+** ile fotoğraf veya PDF ekleyin. Önizlemeyi açıp **Okunan metin** ile görseli karşılaştırın. Göndermeden önce **×** ile eki çalışma alanından kaldırabilirsiniz. Bilgisayardaki asıl dosya korunur. Gönderilen ekler ilgili sorunun üstünde görünür. Birden fazla dosyada arama kapsamını seçebilirsiniz.

## Yanıt modları

Mesaj kutusunda **+** düğmesinin yanındaki menüden seçim yapın.

| Seçenek | Qwen hangi bilgiyi kullanır? | İnternet |
| --- | --- | --- |
| **Yalnız belge** (varsayılan) | Yüklenen belgeler. Sunucu destek bulamazsa yanıtı reddeder. | Kapalı |
| [**Genel bilgi**](http://localhost:8765/?mode=general) | Qwen kendi bilgisiyle yanıt verir. Seçili dosyalar varsa ilgili bölümler bağlam olarak kullanılır. Dosyasız da çalışır. | Kapalı |
| [**Web + Qwen**](http://localhost:8765/?mode=web) | Qwen, seçilen arama hizmetinin sonuçlarını kullanır. Kartlarda kaynak adı, bağlantı ve okunan içeriğin türü görünür. | Her soru için ayrı onay |

### Web'de arama

Soruyu yazıp gönder düğmesine basın. Arama ifadesini düzenleyin, özel bilgileri çıkarın ve bir kaynak seçin. **Ara ve yanıtla** düğmesi araştırmayı başlatır. Yalnızca arama kutusundaki ifade arama hizmetine iletilir. Belge, OCR çıktısı ve sohbet geçmişi otomatik olarak gönderilmez. Sonuçtaki siteler sayfa isteklerini, arama sağlayıcısı sorgunuzu ve IP adresinizi görebilir.

- **Geniş web araması** varsayılan seçimdir. DuckDuckGo sonuçlarından en fazla üç farklı sitenin ilgili bölümleri okunur. Sayfa okunamazsa arama özeti kullanılabilir. Uygun sonuç gelmezse sırasıyla Google Haberler ve Vikipedi denenir. Gerçekte kullanılan hizmet yanıtın altında yazılıdır.
- **Google · SerpApi** seçeneği [SerpApi'nin Google aramasını](https://serpapi.com/search-api) kullanır. Kendi SerpApi anahtarınızı arama penceresine bir defalık girebilir veya sunucuyu başlatmadan önce `SERPAPI_API_KEY` ortam değişkenini tanımlayabilirsiniz. Uygulama girilen anahtarı kaydetmez, belgeye veya Qwen'e eklemez. SerpApi hesabınızın kota ve ücretleri geçerlidir. **Google’da aç** bağlantısı ise arama kutusundaki ifadeyi Google'da ayrı sekmede açar. Bu sekmenin sonuçları modele aktarılmaz.
- **Google Haberler** en fazla üç farklı yayıncının haber başlığını ve varsa yayın tarihini kullanır. Tam metni okumak için kartı açın.
- **Vikipedi** yalnızca Türkçe ve İngilizce Vikipedi'ye gider. Yazım varyasyonları ve makale başlığı da sorgulanabilir.

Arama motorları bazı istekleri sınırlayabilir. Üyelik isteyen veya JavaScript ile yüklenen içeriklere ve her web sayfasına erişim garanti edilmez. İzlek kaynak sayfaları için yalnızca herkese açık HTTPS adreslerini dener. Yönlendirmeleri izlemez. Arama tamamlanıp model yanıtı üretilemezse bulunan bağlantılar hata açıklamasıyla gösterilir.

Genel bilgi ve Web + Qwen açıklamalarında belgedeki satırlara dayalı doğrulama yapılmaz. Model yanlış bilgi verebilir. İngilizce kaynak başlıklarıyla eşleşen kısa Türkçe tanım sorularında Qwen önce web sonuçlarından İngilizce bir tanım çıkarır, ardından Türkçeye çevirir. İngilizce tanımda kaynaklara ek olarak modelin ön bilgisi de kullanılabilir. Açılır alandaki İngilizce metin de model üretimidir. Mod değiştirince önceki mesajlar görünür kalır, yeni moda bağlam olarak aktarılmaz.

## Yalnız belge modunda bir soru nasıl yanıtlanır?

| Adım | Davranış |
| --- | --- |
| Dosya okuma | PDFium, metin katmanını ve tablo satırlarını çıkarır. Taramalar ve resimler için Tesseract `tur+eng` çalışır. Ayrı bir küçük ağ, izole el yazısı rakamlarını değerlendirir. |
| Dizin | Metin sayfa sınırları içinde 700 karakterlik, 100 karakter örtüşen parçalara bölünür. `nomic-embed-text` her parçayı 768 boyutlu vektöre dönüştürür. Geçici dizin bellekteki belgeye aittir. |
| Arama | Sorunun vektörü ile sözcük eşleşmesi birlikte puanlanır. Temel ağırlıklar %60 kosinüs ve %40 sözcük eşleşmesidir. En fazla üç parça ve 2.500 karakter seçilir. Kısa sayfalar bütçeye sığıyorsa korunur. |
| Yanıt | `qwen2.5:1.5b` numaralı kaynak satırlarını, soruyu ve varsa aynı kapsamdaki son iki başarılı turu alır. Genel özette model önemli satırları seçer ve arayüz bunları aynen gösterir. Normal soruda model yanıt metnini ve satır numaralarını üretir. |
| Denetim | Sunucu kaynakları gerçek sayfa metninden seçer. Sayıları, birimleri, bilet türlerini ve bazı alanların Türkçe ve İngilizce karşılıklarını kontrol eder. Geçersiz saatleri eler. Açık adet ve tek anlamlı birim fiyat varsa çarpımı kod hesaplar. Yeterli destek yoksa yanıtı reddeder. Model servis hatası ayrıca görünür. |

Tarayıcı yalnızca İzlek sunucusuyla konuşur. Sunucu varsayılan olarak `http://127.0.0.1:11434/api/tags` üzerinden kurulumu denetler. Vektörler için `POST /api/embed`, yanıt için `POST /api/chat` kullanır. Compose içinde aynı yollar `ollama:11434` üzerindedir. Modele çıkarılan metin gönderilir. Fotoğraf piksellerini Qwen görmez.

`POST /api/ask` için `mode` alanı verilmezse `document` seçilir. Diğer seçenekler `general` ve `web`. Yalnızca `web` isteği `web_topic` ve `web_confirmed: true` gerektirir. [Arama hizmeti](izlek/research.py) `web_provider` alanında `wide`, `google`, `news` veya `wikipedia` bekler. Önceki arayüzden gelen, sağlayıcı belirtmeyen istekler yalnızca Vikipedi'ye gider. Tek kullanımlık anahtar yalnızca Google modunda `X-Izlek-Search-Key` başlığına konur. [Serbest açıklamalar](izlek/knowledge.py) her zaman `supported=false`, `sources=[]` döner. Tüm web kaynakları `references` dizisinde, ilk sonuç ayrıca `reference` alanındadır. `search_only=true` yalnızca bağlantıların mevcut olduğunu bildirir.

## Sınırlar ve sorun giderme

- **Erişilemiyor** uyarısında başlatıcıyı yeniden açın. Eski sürüm 8765 portunu kullanıyorsa eski sunucu penceresini kapatın. [Sağlık denetimi](http://localhost:8765/api/health) `izlek-ready` döndürmeli. Yerel adres yalnızca sunucunun çalıştığı bilgisayarda geçerlidir.
- **Model bağlantısı** için [model durumuna](http://localhost:8765/api/model) ve `ollama list` çıktısına bakın. Kurulu görünmek belleğe başarıyla yüklendiğini garanti etmez. İlk sorgu uzun sürebilir. Çıkarım sorunu olduğunda uygulama hatayı bildirir. Sessizce başka bir yanıt motoruna geçmez.
- Varsayılan işlemci modudur. Uygun donanımda Ollama'nın aygıt seçimini denemek için başlatmadan önce `IZLEK_DEVICE=auto` ayarlayın. Başka bir kurulu yerel sohbet modelini `IZLEK_CHAT_MODEL` ile seçebilirsiniz. Canlı ölçümlerde varsayılan model kullanıldı.
- Dosya başına 15 MiB, PDF başına 25 sayfa, oturum başına en çok 10 belge ve 50 MiB. Tek sunucu süreci kullanın. Bir saat işlem yapılmayan oturumlar temizlenir. Sunucu durunca oturumlar silinir. Dışa aktarılan sohbetler indirme klasöründe kalır.
- Fotoğraf tanıma basılı metin ve izole bir el yazısı rakamıyla sınırlı. Genel nesne tanıma, el yazısı paragrafları, karmaşık tablolar ve düşük kaliteli taramalarda güvenilirlik sınırlı. Küçük model soru bağlamını kaçırabilir. Kaynak satırı gerçek olsa da yorum yanlış olabilir. Uzun belgelerde özet yalnızca seçilen bölümleri kapsar.

## Geliştirme ve test

[500 belge ve 1.000 soruluk ilk ölçüm](docs/benchmarks/Izlek-Test-Sonucu.md) ile [aynı 50 belgenin iki sürümdeki karşılaştırması](docs/benchmarks/Izlek-Karsilastirma.md) ayrı raporlandı. [Deney betikleri](benchmarks) ve [örnek belgeler](examples) depoda. Sentetik fotoğraflar ve tekrarlı şablonlar gerçek dünyadaki tüm belgeleri temsil etmez.

Etkin sanal ortamda aşağıdaki komutları çalıştırın. Son iki komut için site ve Ollama açık olmalı.

```sh
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python scripts/live_ollama.py --port 8765
python scripts/live_topics.py --port 8765
```

[Web uçları](izlek/web.py) → [okuma](izlek/extract.py) → [arama](izlek/retrieval.py) → [Ollama bağlantısı](izlek/ollama.py) → [kanıt denetimi](izlek/grounded.py). Önceki sürümün `qa.py`, `semantic.py`, `reading.py` ve `spelling.py` modülleri eski testlerin tekrarı için kaynak depoda tutulur. Canlı sunucu bunları kullanmaz. Eski MiniLM bağımlılıkları kurulum için gerekmez.
