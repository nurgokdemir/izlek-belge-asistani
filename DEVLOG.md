# İzlek geliştirme günlüğü

**22–27 Aralık 2026 · İstanbul saati**

Bu günlük, yapay zekâ destekli geliştirme oturumunda yapılan değişikliklere ve gözlenen çıktılara dayanır. Saatler yaklaşık çalışma aralıklarıdır. Bazı işler paralel ilerledi. Süreler, adayın kişisel mesai kaydı olarak yorumlanmamalıdır.

## Başlangıç noktam · Kullandığım bilgisayar ve Mini Astra AI

İzlek’i kendi dizüstü bilgisayarımda geliştirip denedim. Model seçerken benim için önemli olan, tarayıcı açıkken bir PDF veya fotoğraf yükleyebilmek ve ilk sorudan sonra ikinci soruyu da aynı makinede sorabilmekti. Belgeyi okuyan süreç, arama modeli ve yanıt üreten model bilgisayarın kaynaklarını paylaşıyor.

| Bileşen | Geliştirme ve test ortamım |
| --- | --- |
| Bilgisayar | Monster Huma H4 V3.2 · Windows 11, 64 bit |
| İşlemci (CPU) | Intel Core i7-10510U, 1,80 GHz temel frekans, 4 fiziksel çekirdek ve 8 mantıksal işlemci |
| Sistem belleği (RAM) | Yaklaşık 16 GB. Windows’un gördüğü toplam fiziksel bellek 15,86 GiB |
| Ekran kartları (GPU) | Intel UHD Graphics ve 2 GB ayrılmış ekran belleğine sahip NVIDIA GeForce MX250 |

### Daha önce geliştirdiğim Mini Astra AI

Bu çalışmaya başladığımda ders notlarıyla çalışmak için geliştirdiğim **Mini Astra AI** adlı bir uygulamam zaten vardı. Örneğin bir dersin notlarını yükleyip o derse ait içerikten soru üretebiliyor, özet isteyebiliyor ve bir konu hakkında devam sorusu sorabiliyordum. İzlek’in ilk sürümündeki arama sorunlarını değerlendirirken bu projenin koduna ve veritabanı değişikliklerine geri döndüm.

Mini Astra’da bir ders notunu şu dört aşamada işliyordum.

1. **İsteği ve dersi belirleme.** React arayüzüyle ASP.NET Core 8 API’sini birbirine bağlamıştım. Sohbet, özetleme ve soru üretme isteklerini ayırıyordum. Derse ilişkin belge aramasında seçilen ders, hangi kayıtlara bakılacağını belirliyordu.
2. **Metni hazırlama.** TXT dosyalarını doğrudan, metin katmanı olan PDF’leri PdfPig ile okuyordum. PDF sayfalarından gelen metni birleştirip sözcük sınırlarını gözeterek yaklaşık 700 karakterlik parçalara ayırıyordum. Bir kavram parça sonunda kesildiğinde bağlamın korunması için komşu parçalar arasında 100 karakterlik örtüşme bırakıyordum.
3. **Aranabilir bir arşiv oluşturma.** 11 Nisan 2026 tarihli veritabanı geçişlerinde ilk şemayı ve pgvector desteğini ekledim. 16 Nisan’daki geçişte parça vektörlerinin sütununu `real[]` tipinden `vector(768)` tipine taşıdım. Böylece PostgreSQL’deki sütun, Ollama üzerinden kullandığım `nomic-embed-text` modelinin 768 boyutlu çıktısıyla uyumlu oldu. Ders notlarını saklayıp gerektiğinde yeniden dizine alabiliyordum.
4. **Kaynak seçip yanıt üretme.** Soruya uygun parçaları önce anahtar sözcük puanı, ardından vektörler arasındaki uzaklıkla sıralıyordum. Yeterli eşleşme varsa ilgili parçaları yerel modele veriyordum. Arayüzdeki kaynağı, arama sonucunda seçilmiş parçalardan oluşturuyordum. Vektörler için Ollama’nın `/api/embeddings`, metin üretimi için `/api/generate` uçlarını kullanıyordum.

İzlek’te farklı bir soruyla karşılaştım. “250 TL hangi sayfada yazıyor?” sorusunu yanıtlamak ve o sayfayı göstermek istiyorsam PDF’nin bütün metnini tek akışta birleştirmek işimi zorlaştırıyordu. Fotoğraf veya taranmış PDF geldiğinde de okunabilecek bir metin katmanı olmayabiliyordu. Bu yüzden Mini Astra’daki parçalama ve yerel model deneyimimi korudum. İzlek’te parçaları sayfa içinde oluşturdum, görüntüler için OCR ekledim ve her alıntıyı dosya kimliğiyle sayfa numarasına bağladım.

## 22 Aralık 2026 · İlk prototip

### 22.46–22.50 · Çalışma ortamı ve ilk kapsam

Ekran görüntülerinden dört kabul adımı çıkardık. Dosya okunmalı, bir soru yanıtlanmalı, yanıtın dayanağı bulunmalı ve belgedeki bilgi yeterli değilse arama durmalı. İlk örnek olarak iki farklı tarihin ve üç bilet tipinin yer aldığı bir program seçtik. Bu örnek, yanlış tarihe ya da komşu tablodaki fiyata gitmeyi görünür kıldı.

Makinede sistem Python'u 3.9.7 idi. Ayrı Python 3.12 ortamında PDFium ve Pillow çalışıyordu. Docker istemcisi kurulu olsa da motor erişimi reddedildi. Yerel Windows yürütmesini birincil doğrulama yolu yaptık. Docker tarifini ayrı tuttuk. Tesseract için Türkçe ve İngilizce verilerini indirip proje içine aldık.

Kurulumda bir dosya erişim sorunu da çıktı. Geçici dizinden taşınan Python paketlerini paralel test ortamı okuyamadı. Çalışma dizinine kopyalanmış bağımlılıklarla aynı OCR testlerini yeniden çalıştırdık. Bu sorun, teslim paketini arşivden ayrı bir dizine çıkararak doğrulama kararına yol açtı.

### 22.50–22.54 · Metin katmanı, taramalar ve tablolar

PDF'yi her durumda görüntüye çevirmek basit olacaktı. Ancak dijital belgelerde aynı metin katmanı zaten var. PDFium ile önce bunu okuduk. Saf taramada metin katmanı boştu. Bir sayfa numarası veya küçük altbilgi eklendiğinde metnin dolu olabileceğini ayrıca test ettik. Geniş görsel ve çok kısa dijital metin birlikteyse sayfa OCR'a gidiyor.

İlk OCR denemesinde tek blok ayarı, renkli dekoratif şeritleri “eee” ve “mma” olarak yazdı. Otomatik düzen analizi bunu örneklerde giderdi. Kısa notlardaki boş sonuçlar için tek blok ayarını ikinci deneme olarak koruduk.

PDF tablosuna hücreleri sütun sırasıyla yazan bir test ekledik. Düz metinde önce şehirler, ardından tüm tutarlar geliyordu. Aynı yatay çizgiye oturan hücreleri soldan sağa birleştirdik. Nesne içerikleri ile sayfa metni uyuşmazsa düz metne dönüyoruz. Karmaşık tablolar için bu yöntem hâlâ sınırlı.

### 22.53–22.58 · Arama, kaynaklar ve arayüz

Bir dış dil modeli serbest anlatım ve özetleme açısından esnekti. Buna karşılık bir API anahtarı, dışarıya veri aktarımı ve her üretilen iddianın yeniden doğrulanması gerekecekti. Bu sürümde asıl çıktı, kaynaktan birebir alınabilen parçalar oldu. Küçük ve geçici belge kümeleri için vektör veritabanı kurmadık.

İlk arama, “Atölye nerede düzenlenecek?” için yer yerine tarih satırına yönelebildi. Yer, zaman, sayı ve alan koşulları ekledik. Türkçe ekleri yalnızca sorguda veya sözlükte karşılığı görülen köklerle çözmeyi tercih ettik. İki farklı kaynakta çelişen tutarlar olduğunda yakın puanlı alıntıları ayrı tutan bir test yazdık.

Arayüze belge seçimi, sayfa numarası, alıntı vurgusu ve özgün sayfa görünümü eklendi. Belgeleri tarayıcı oturumu başına bellekte tuttuk. Kalıcı veritabanı, kullanıcı hesabı ve belge geçmişi bu kullanım için ertelendi. Bu seçim tek süreçle çalışma ve yeniden başlatınca verilerin kaybolması sonucunu getiriyor.

### 22.58–23.03 · Uçtan uca kullanım ve demo

Masaüstü ve iki küçük ekran boyutunda örnek belgeyi açıp öğrenci bileti ücretini sorduk. Kaynak düğmesinin ikinci sayfadaki satırı vurgulamasını ve özgün PDF önizlemesinin yüklenmesini sınadık. Ardından üç dosyayı ekleyip tek belgeye geçişi, İngilizce soruları, indirmeyi ve silmeyi denedik.

Demoda kurgusal örnekleri kullandık. Uygulamada gerçekten yürütülen işlemleri ekran görüntüleriyle kaydettik. Bekleme sürelerini düzenleyip Türkçe yapay ses ve altyazı ekledik. Son MP4'ü baştan sona çözüp farklı bölümlerden görüntüleri kontrol ettik. Kullanıcının ekran görüntüleri teslimata eklenmedi.

### 23.00–23.07 · Dil çeşitliliğini ölçme

İlk sabit değerlendirmede yanıtı bulunan 14 sorunun 8'i karşılandı. “En geç” ifadesi, geçmiş zamanlı “kimdi” sorusu ve İngilizce sözcük çekimleri eksik kalıyordu. Bunlar için normalizasyon ve terim eşleştirmeleri eklendi. Aynı kümede 14/14 elde edildi. Bu sayı geliştirme verisine ait.

Sonra yemek tarifi, kayıp ilanı, bakım etiketi ve vapur çizelgesiyle yeni bir grup denendi. İlk sonuç yalnızca 5/14 oldu. Kuralları genişletmenin tek başına genelleme sağlamadığı görüldü. Çok dilli MiniLM'in nicemlenmiş ONNX sürümünü CPU üzerinde denedik. Sorgu ve aday cümlelerin benzerliğini ölçüp kaynak cümleyi değiştirmeden döndürmek mümkün oldu.

### 23.07–23.11 · Yanlış eşleşmenin önüne geçme

Deneme sırasında bir tablo hatası çıktı. “Ankara'nın geliri nedir?” sorusu için yalnızca kota ve indirim bilgisi içeren Ankara satırı benzer bulundu. Bu başarısızlık, anlam benzerliğinin tek başına yeterli olmadığını gösterdi. Tabloları ve iki noktalı alan satırlarını modelin yedek aramasından çıkardık. Sayı, birim ve belirli alan sözcüklerini zorunlu tuttuk. Birbirine çok yakın adaylarda sistem yanıt vermiyor.

Bu prototipte MiniLM isteğe bağlı kaldı. O aşamadaki Windows dağıtımı MiniLM ağırlıklarını içeriyordu. Her sorgudan sonra parça vektörleri bırakılıyor. Bunun karşılığı, aynı sayfa için sonraki belirsiz soruda yeniden hesaplama yapılması.

Kısa özet istekleri için metindeki konu sözcüklerinin sıklığına ve seçilmiş cümlelerle örtüşmeye dayalı ayrı bir yöntem eklendi. Birbirinin tekrarı olmayan en fazla üç alıntı gösteriliyor. Bir alan sorusu başarısız olduğunda otomatik olarak özet gösterilmiyor.

### 23.11 sonrası · Son ölçüm ve paketleme

Önceki iki soru grubu geliştirmeye etki etti. Bu nedenle dört yeni metinden oluşan 15 soruluk son grubu model ayarları tamamlandıktan sonra çalıştırdık. Model kapalıyken 6/10, açıkken 8/10 yanıt bulunabildi. İki durumda da eksik bilgi sorularının beşi reddedildi. Son ölçümden sonra bu sorulara özel kural eklenmedi.

Tam sürümde 52 otomatik test geçti. Windows dağıtımına gömülü Python, uygulama, yerel modeller ve örnekler eklendi. Kaynak arşivinde büyük ONNX dosyası yerine sürümü ve özeti sabitlenmiş indirme betiği yer aldı. Ham sonuçlar ve tekrar adımları [test raporunda](TESTING.md).

Son paket kontrolünde arşivi “çalışma alanı” adlı bir klasöre açtık. İngilizce karakterli dizinde geçen OCR denemesi bu kez ilk durum isteğinde 500 hatası verdi. Tesseract, mutlak yolun Windows karakter kodlamasını UTF-8 olarak okumaya çalışıyordu. Başlatıcıda model klasörünü göreli olarak tanımladık. Yeni arşivi aynı dizine çıkarıp gerçek OCR, MiniLM ve sayfa önizleme işlemlerini tekrar doğruladık.

## Yeniden başlarken neyi değiştirirdik?

İlk günden birbirinden bağımsız, daha çeşitli belge grupları ayırırdık. Alan eşleşmesi kabul testleriyle birlikte ölçülmeli. Örneğin şehir doğruyken gelir sütunu yanlış olabilir. Sonraki deneyde öncelik, karmaşık tablolarda hücre koordinatlarını kaynakla birlikte saklamak ve OCR güvenini özellikle sayılar için ayrı ölçmek olurdu. Daha geniş bir değerlendirme yapılmadan eşikleri genel doğruluk garantisi olarak sunmayız.

## Yerel web sitesi ve dosya seçici

Windows başlatıcısında rastgele bağlantı noktası yerine sabit localhost:8765 seçildi. Başlatıcı çalışan İzlek örneğini sağlık kontrolüyle tanıyor. Sayfa ilk açıldığında oturum çerezi oluşturuluyor. Böylece dosya listesi ile ilk yükleme isteğinin üst üste gelme riski giderildi. Yükleme devam ederken dosya adı gösteriliyor ve bağlantı kesildiğinde yeniden deneme seçeneği beliriyor. Görsel yapıştırma desteği de eklendi.

## 27 Aralık 2026 · Yanlış yanıtların incelenmesi

1. Defter fotoğrafında basılı metin OCR yolunun çizgileri karakter sandığını gördük. Tek ve belirgin rakamları ayrı tanımak için MNIST ile küçük bir ağ eğittik. Çalışma zamanında NumPy kullanılıyor. Belirsiz şekilleri kabul etmeyi azaltmak için farklı çizgi kalınlıklarının sonuçlarını karşılaştırdık. Okuma sorularını belge aramasından ayırdık.
2. Yeni belgelerde aynı konudaki farklı özellikler karışıyordu. MiniLM ile sıralamadan önce istenen alanı ve aynı sayfadaki rakip satırları kontrol ettik. Pil kullanım süresi ile şarj süresini, plastik ile camı ayırdık. İlk denemeleri ve kaçan soruları test raporunda sakladık.
3. Deneme sunucusu ile kullanıcının açtığı yerel sunucunun sürümleri farklıydı. Uygulama dosyalarını karşılaştırarak çalışan kopyayı yeniledik. Gerçek dosya seçici ve kaynak önizleme kontrollerini 8765 üzerinde tekrarladık. Sonrasında dört yeni belgeyle 20 soru denedik. Üç ifade hâlâ bulunamadı. Sonraki çalışmada birim eşleştirme ve Türkçe sözcük köklerine yönelik daha geniş, ayrı tutulan bir derlem gerekli.

## Tek rakamın okunması ve sorunun anlaşılması

Açık oturumda fotoğrafın “Okunan metin” sekmesinde 3 yazıyordu. Aynı görselde “nedir” ve “ned,r” ifadelerini karşılaştırınca ikinci sorunun sözcükler ayrılırken elendiğini gördük. Doğrudan okuma isteğinde bir sözcük için tek bir olası düzeltmeye izin verdik. Modelin okuduğu değer değiştirilmez. Kullanıcı artık okunan rakamı yükleme sonrasında görebilir. Renk, yazan kişi veya yaş gibi sorular için tek rakam kanıt kabul edilmez.

## 27 Aralık 2026 · Mini Astra deneyimini İzlek’e uyarlama

İlk prototipte doğrudan alıntıyla yanıt vermeyi denedim. Kaynağın denetlenmesi kolaydı. Fakat “Bu belge neyle alakalı?” gibi bir soru, başlıktaki kelimelerin hiçbirini içermeyebiliyor. Rakam fotoğrafında da metin doğru okunmuşken sorunun ifade biçimi yüzünden yanıt alamadım. Bu iki örnekten sonra Mini Astra’da kullandığım arama ve yanıt üretme adımlarını İzlek için yeniden ele aldım.

### Hangi seçenekleri neden değerlendirdim?

| Seçenek | Deneyimim ve kararım |
| --- | --- |
| Sözcük kuralları ve doğrudan alıntı | Seri numarası gibi ayırt edici ifadelerde işe yaradı. Yeni soru kalıplarında kuralları sürekli genişletmem gerekti. Sözcük eşleşmesini aramanın bir parçası olarak tuttum. |
| Çok dilli MiniLM ve ONNX | İşlemcide denedim. Yakın anlamlı cümleleri bulabildi. Bir tabloda “Ankara” eşleştiği hâlde istenen gelir bilgisi yoktu. Benzerliği tek başına yanıt için yeterli görmedim. |
| Harici bir dil modeli API’si | Kuramsal seçenek olarak değerlendirdim. Yerel hesaplama yükünü azaltabilirdi. API anahtarı, olası kullanım bedeli ve belge parçalarının dışarı gönderilmesi nedeniyle belge modunda kullanmadım. |
| Yerel Ollama, Qwen ve Nomic | Bilgisayarımda kurulu modellerle doğal dilde soru sorabildim. Nomic ilgili parçaları buluyor, Qwen yanıt ve kaynak satırlarını öneriyor. Sunucu, gösterilecek alıntıları özgün sayfa metninden alıyor. |
| Görseli doğrudan yorumlayan model | Bu seçeneği canlı olarak kıyaslamadım. Kullanıcının okunan metni inceleyebilmesini istediğim için PDFium, Tesseract ve izole rakamlar için küçük bir sınıflandırıcı kullandım. Qwen yalnızca çıkarılan metni görüyor. Bunun bedeli, hatalı okunan bir rakamın yanıta aynen taşınabilmesi. |
| Kalıcı PostgreSQL ve pgvector dizini | Mini Astra’da ders arşivinin sonraki oturumlarda da bulunması gerekiyordu. İzlek’te oturum en fazla 10 belge içeriyor. Vektörleri bellekte tarayarak ayrı veritabanı kurulumunu kaldırdım. Sunucu kapanınca arşiv kayboluyor. |

Mini Astra’daki model ayarlarında 3.072 token bağlam ve 180 token üretim sınırı vardı. İzlek’te toplu vektör isteklerini `/api/embed` üzerinden, sohbeti `/api/chat` üzerinden yürütüyorum. Numaralı kaynak satırlarına, kısa konuşma geçmişine ve yapılandırılmış yanıta yer ayırmak için [Ollama istemcisinde](izlek/ollama.py) bu sınırları 4.096 ve 240 olarak seçtim. [Arama katmanında](izlek/retrieval.py) en fazla üç parça ve toplam 2.500 karakter kullanıyorum. Böylece işlemcinin her soruda işleyeceği metni sınırlıyorum. Uzun bir belgedeki önemli bir satır seçilen parçaların dışında kalabiliyor.

### Önce yerel servis ve dizin

1. İlk aşamada Ollama bağlantısı, dizin, soru yanıtlama ve arayüzü ayırdık. Belge yüklerken metni çıkarmak yeterli olmuyordu. Model vektörleri başarıyla üretilince belgeyi oturuma ekliyoruz. Sunucuya ulaşılamıyorsa kullanıcı hatayı görüyor.
2. Mini Astra'nın PostgreSQL ve pgvector ile kalıcı arama yapan mimarisini değerlendirdik. Bu uygulamanın oturumları geçici ve belge sayısı sınırlı. Normalize edilmiş vektörler üzerinde bellekte tam tarama seçtik. Bu seçim başka bir servis kurma ihtiyacını kaldırıyor. Sunucu durunca dizin de kayboluyor. Ortak bir arşiv veya çoklu süreç gerekirse kalıcı dizin yeniden değerlendirilmeli.
3. Aynı dosyadaki farklı sayfalardan kanıt gerekebiliyor. Sayfa bilgisi parçada kalıyor. Yakın anlamlı sorular için vektör araması, seri numarası gibi değerler için kelime eşleşmesi kullanıyoruz. Kısa belgeleri bütçeye sığdığında eksiksiz veriyoruz. Modelin döndürdüğü satır numarasını ve cevaptaki değerleri ayrıca kontrol ediyoruz.

### İlk canlı sorular

İlk 17 soruluk denemede 15 soru geçti. “Cebimden kaç lira çıkacak?” ifadesi ile telefon ve seri numarası ayrımı sorun çıkardı. Gerçek ekran görüntülerinde de model 25–35 saatlik iş tahminini teslim süresiyle karıştırdı. Kesin tarih için boş bırakılmış alandaki 23:59'u tarih olarak kullanmaya çalıştı. Arama sonrasında açıkça istenen alanın türüyle uyumlu satırlara öncelik verdik. Yanıt sonrasında gün ve saat gibi birimlerin kaynakla tutarlılığını kontrol ettik.

Tek rakamlı fotoğrafta basılı yazı OCR'ı tek başına yeterli değildi. Önceden eğitilen rakam tanıyıcısını koruduk. Qwen'e tanınan rakam metin olarak gidiyor. Model farklı bir rakam verirse yanıt onaylanmıyor. Kimin yazdığı gibi sorular da tek rakamla desteklenemiyor.

### Model kurulumu ve çalıştırma

Ollama iki modeli de kurulu gösterirken bir çıkarım isteği HTTP 500 hatası verdi. Ekran kartı kullanılırken yükleme sorunu yaşadım. Aynı istekler işlemcide tamamlandı. MX250’nin 2 GB ekran belleğiyle çalışırken model dosyasına ek olarak bağlam ve ara hesaplamalar için gereken alanı da hesaba katmam gerekiyordu. Hatanın tek nedeninin ekran belleği olduğunu doğrulayamadım. Bu yüzden kararı çalışan istekleri karşılaştırarak verdim.

Bu bilgisayarda düzenli olarak soru sorabilmek için **Qwen2.5 1.5B, nomic-embed-text ve işlemcide çalıştırma** birleşimini seçtim. Her iki modele de varsayılan olarak `num_gpu=0` gönderiyorum. Başka bir bilgisayarda donanım seçimini Ollama’ya bırakmak için `IZLEK_DEVICE=auto` kullanılabiliyor. Başlatıcıda modelin eksik olmasıyla eski sunucunun açık kalmasını da ayrı uyarılarla ele aldım.

### Son tekrar ve teslim

İşlemcide ilk turda örneklerde 16/17, gerçek görsellerde 12/13 aldık. Genel özette kanıt denetimi yanıtı reddetti. İkinci ekran görüntüsündeki süreyi model yalnızca “5 dk” diye kısalttı. Genel özet isteğinde model artık önemli satırları seçiyor ve metin bu satırlardan aynen alınıyor. Birden fazla sayfadan adayları sırayla gösterdik. Süre sorusunda tek bir uygun aralığın bir ucu döndüyse aynı satırdaki aralığı koruduk. İki durumu da otomatik testlere ekledik.

Zamanın en büyük kısmı yerel model çıktılarının tekrarlanmasına, hatalı ve eksik yanıtların ayrıştırılmasına ve tarayıcı denemelerine gitti. Demo, örnekler ve arayüz çalışmaları bununla paralel ilerledi. Windows paketinden eski MiniLM bağımlılıklarını çıkardık. Arşivi yeni bir klasöre açarak kendi Python ortamı, model isteği ve OCR ile kontrol ettik. Ölçümler [test raporunda](TESTING.md).

Bugün yeniden başlasak ilk adımda gerçek belge, farklı ifade biçimleri ve “sorunun yanıtı yok” örneklerinden bir kabul kümesi oluştururduk. Modelin döndürdüğü metni, gösterilen kanıtı ve yanıt süresini ilk sürümden itibaren ayrı ölçerdik. Özellikle fotoğraftaki rakamı okumak, kullanıcının ne sorduğunu anlamak ve doğrulanmış bir yanıt vermek farklı aşamalar.

## 27 Aralık 2026 · Genel konu sorularının hatalı reddi

Açık oturumdaki görselle okunan metni karşılaştırdık. OCR başlığı doğru okumuştu. Aynı dosyada Qwen'in döndürdüğü yanıt ile ekranda görünen sonucu karşılaştırınca sorudaki “neyle alakalı” sözcükleri kanıtta geçmediği için doğru başlığın reddedildiğini gördük. Önceki 40 soruda bu ifade yoktu.

Arama ve doğrulama için ortak bir genel konu denetimi ekledik. Bu sorularda önceki soru aramayı yönlendirmiyor, ilk sayfanın açılışı korunuyor ve önerilen konu doğrudan kaynakla karşılaştırılıyor. Bir teslim fişi denemesinde modelin gereksiz ödeme iddiası eklediğini gördük. Böyle durumlarda yalnızca modelin seçtiği ve içerikle eşleşen başlığı gösterebiliyoruz. Numaralı maddede alıntının ilk “1.” işaretinde kesilmesi için ayrıca bir test ekledik.

## 27 Aralık 2026 · Mesaj kutusunda görsel ekleri

Dosya adları küçük ekranda birbirine benziyordu. Mesaj kutusuna artı düğmesi ve köşesinde kaldırma düğmesi olan küçük önizlemeler ekledik. Dosya seçildiğinde tarayıcıdaki geçici görüntü hemen gösteriliyor. Yükleme bitince sunucudaki ilk sayfa önizlemesi kullanılıyor. PDF'lerde ayrıca dosya türü görünüyor.

Belge listesindeki eski silme işlemi sohbeti de temizliyordu. Gönderilmemiş bir eki kaldırırken yazılan soruyu ve önceki yanıtları tutan ayrı bir işlem oluşturduk. Başarısız gönderimde ek mesaj kutusuna dönüyor. Art arda yüklenen dosyalarda önceki seçimin kaybolmasını önlemek için yapıştırma ve sürüklemeyi tek testte peş peşe denedik.

## Belge dışı bir konuda açıklama denemesi

Bir ders slaydında algoritmanın adını ve adımlarını okuyabildik. Qwen'in ham yanıtı ile kullanıcının gördüğü mesajı karşılaştırınca modelin yanıt ürettiğini, sunucunun ise kanıt denetiminde bunu reddettiğini gördük. Denetimi kaldırdığımız ilk denemelerde küçük modelin konuyu karıştırdığını da gözledik. Belgeye bağlı değerlendirmeyi varsayılan bıraktık. Genel bilgi modunda çıkarılmış metni bağlam olarak verdik ve dosyasız sohbeti açtık.

Web erişimi için kapsamı iki Vikipedi sürümüyle sınırladık. Arama öncesinde kullanıcı gönderilecek ifadeyi görüp değiştirebiliyor. Kullanıcı onay vermedikçe ağ araması yapılmıyor. Bir kavram başka bir maddenin alt başlığında kalabildiği için yalnızca sayfanın girişini incelemek yeterli olmadı. Başlık eşleşmesi, bölüm bağlantısı ve yan yana iki harfin yer değiştirdiği yazım hataları için sınırlı bir ikinci arama ekledik.

İngilizce kaynaktan doğrudan Türkçe yanıt üretirken modelin teknik terimleri kaybettiğini gördük. Kısa tanımlarda önce İngilizce bir cümle ürettirip sonra çevirdik. Türkçe ifade hâlâ sorunlu olabildiği için İngilizce model yanıtını ve kaynağın bağlantısını ayrı gösterdik. Tarayıcıda mod değiştirirken eski yanıtların yeni sorulara bağlam olarak taşınmadığını da sınadık.

## Birden fazla sitede araştırma

Vikipedi dışına çıkmak için birkaç hizmeti aynı açık konuyla denedik. Bazıları ilgisiz sonuçlar döndürdü, bazıları da sorguyu sınırladı. DuckDuckGo'nun sade sonuç sayfası aynı teknik kavramı açıklayan farklı sitelere ulaştı. Arama kutusunda hangi servisin kullanılacağını görünür hale getirdik. Google Haberler'i başlıklar için ekledik. Normal Google sonuçlarını almak için isteğe bağlı SerpApi bağlantısı ve tarayıcıda doğrudan arama bağlantısı ekledik.

Sayfa okuyucusu yalnızca sonuçlardan gelen, genel IP adreslerine çözümlenen HTTPS bağlantılarını açıyor. DNS ve yanıt boyutu sınırlarını çevrimdışı sınadık. Arama sırasında bazı sayfalardan sadece menü veya atıf satırı geldi. Paragraf seçiminde açıklayıcı metni öne aldık. Sayfaya erişilemediğinde arama özetini ayrıca etiketledik.

Üç kaynak bulunmasına rağmen uzun model yanıtı yüzünden bir soru hata verdi. Arama sonucu ile model metnini ayırdık. Kaynaklar artık model tamamlayamasa da incelenebiliyor. Küçük ekranda kartlar açıklamayı yukarı ittiği için kaydırmayı yanıtın başlangıcına göre düzenledik.

## 27 Aralık 2026 · 500 belge ve iki dil

**21.39 · Deney başlangıcı.** Küçük kabul listesindeki soruların çoğunu uygulamayı geliştirirken görmüştük. Bunun etkisini incelemek için on alanda 500 tek sayfalık kayıt hazırladık. Her belge için aynı bilgiyi iki dilde sorduk. Özgün metin, beklenen değer ve soru sırası ilk istekten önce kaydedildi. Her dosya için yeni bir oturum açtık. Aynı sunucuya iki işçiyle istek gönderdik. Belge ve soru dilini, kaynak eşleşmesini ve okuma hatasını ayrı kaydettik.

**22.09 · Doğru değerin kaybolduğu nokta.** İlk sonuçlarda özellikle farklı dilde sorular sık reddedildi. Seçili altı soruyu ayrıca çalıştırarak Qwen'in ham çıktısı ile ekranda kalan sonucu karşılaştırdık. Altı örnekte de hedef değer model çıktısında vardı. Örneğin İngilizce “Curator Özge” satırında “küratör” kelimesini arayan denetim sonucu eledi. Bu tanılama, ilk ölçümdeki her reddin aynı nedenden kaynaklandığını göstermez.

**22.10–22.35 · Kanıt kontrolü.** Denetimi tamamen kaldırmak, soruda geçen alanla ilgisiz rakamların kabul edilmesi riskini artıracaktı. Bu yüzden Türkçe ekleri ve iki dildeki alan adlarını tanıyan ortak bir sözlük kullandık. İsimler, sayılar ve kaynak alıntıları özgün biçimde kalıyor. Benzer alanları karıştırmamak için kalkış ve varış, işçilik ve parça ücreti gibi çiftleri ayrı ele aldık. OCR'ın 15:35 yerine 45:35 okuduğu örnekten sonra geçersiz saatler için ret ekledik. Sınıf denetimi olmadan öğrenci ücreti yerine tam bileti kullanabilen hesaplamaya da ayrı test yazdık.

**22.35–22.52 · Ara sürüm.** Deney planı üzerinden sabit tohumla 50 belge seçtik. İlk tekrarın 100 sorusunda 65 kaynaklı doğru yanıt ve 19 doğru ret, 13 gereksiz ret, 2 yanlış değer ve 1 başarısız ret gördük. Bir ücret sorusunda “479 gram” yanıtı verildi. Başka bir soruda iade tarihi yerine iade talimatı seçildi. İngilizce ücret ve son tarih sorularında alan denetimini genişlettik. Türkçe ulaşım ve ürün terimlerini de sözlüğe ekledik. Ara denemeyi hata incelemesinde kullandığımız için bu alt küme bağımsız bir sınav sayılamaz.

**23.03 · Teslim denemesi.** Sunucu yeniden başlatılırken kesilen 26 belgeli bir ara koşuyu ayırdık. Teslim sürümü için 50 belgenin tamamını boş bir sonuç klasöründe yeniden çalıştırmaya başladık. İlk 500 belgelik ölçüm boyunca eski sunucu ve puanlama kuralları sabit kaldı. Kayıtlı sonuçlar [test raporunda](TESTING.md).

**Paket ve tekrar.** Kullanıcının “Bu belge neyle alakalı?” ve tek rakam sorularını canlı testlerde tuttuk. Güncel arayüz, büyütülebilen küçük görseller, kaldırma düğmesi ve kaynak kontrolüyle yeni bir sesli demo kaydettik. Windows'taki Python başlatıcısı bir denemede kurulu 3.12 yorumlayıcısını bulamadı. Kaynak başlatıcısı artık PATH üzerindeki 64 bit Python 3.12'yi de kontrol ediyor. GitHub Actions üzerinde aynı kaynak kodla Ubuntu testlerini çalıştırdık.

**Tekrar başlasak** geliştirme ve değerlendirme kümelerini dosya düzeyine ek olarak şablon ve belge sağlayıcısı düzeyinde ayırırdık. Taramalarda rakamlar için insan tarafından doğrulanmış bir veri kümesi toplardık. Bu denemede 128 sayısının 428 okunması, kaynak doğrulama ile OCR doğruluğunun neden ayrı ölçülmesi gerektiğini gösterdi.

## 27 Aralık 2026 · Sonuçları ayrı tutma

23.08'de ilk koşudaki 500. dosyanın ikinci sorusu tamamlandı. İlk sürüm 519/1.000, eşleştirilen 50 belgedeki alt küme 54/100 verdi. 23.12'de teslim sürümü aynı 100 soruda 89 doğru sonuç üretti. Bilgi eksik olduğunda 20 soruyu doğru reddetti. Önceki 54 başarılı örnek korundu. Bu artışı tüm 500 belge için varsaymadık. İki koşunun yanıtlarını, beklenen değerleri ve OCR metinlerini çevrimdışı açılan bir rapora aldık. Windows paketini ayrıca açıp kendi yorumlayıcısıyla sınadık. Temiz kurulumda eski MiniLM'e özgü iki testin atlanması dışında test hatası görmedik.

## 27 Aralık 2026 · 23.48–23.53 · Model kararını aynı makinede tekrar sınama

İlk sürümü paketledikten sonra şu soruya geri döndüm. Bilgisayarımda kurulu daha büyük Qwen modeli de çalışıyorsa neden 1.5B’yi varsayılan bırakıyorum? Bunu ölçmek için bir [etkinlik programı](examples/Kiyi-Atolyesi.pdf) ve bir [İngilizce saha notu](examples/Field-Notes.png) seçtim. Bir ücret, belgede bulunmayan bir menü ve bir buluşma noktası sordum.

Önce metinleri okutup ilgili bölümleri seçtim. Her modele aynı satırları, aynı sırada ve boş sohbet geçmişiyle verdim. Her denemede CPU kullandım. Bağlam 4.096 token, üretim sınırı 240 token ve sıcaklık 0 olarak kaldı. Süreyi [yanıt üretimi ve kaynak denetimi](izlek/grounded.py) için ölçtüm. Dosya yükleme, OCR ve arama bu sürenin dışında. Her ayar grubunun ilk sorusu modelin yüklenme süresini de içeriyor.

| Soru | Qwen2.5 1.5B | Qwen3.5 4B, İzlek ayarları | Qwen3.5 4B, ek olarak `think=false` |
| --- | --- | --- | --- |
| Öğrenci bileti ne kadar? | 250 TL · 5,80 sn | Üretim sınırı · 62,38 sn | 250 TL · 20,31 sn |
| Öğle yemeğinde ne servis edilecek? | Doğru ret · 8,08 sn | Üretim sınırı · 73,82 sn | Doğru ret · 20,23 sn |
| Where is the collection point? | Pier 7, North Gate · 2,83 sn | Üretim sınırı · 53,56 sn | Pier 7, North Gate · 11,78 sn |

İlk turda 4B modeli üç istekte de çıktı sınırına ulaştı. Uygulama, tamamlanmamış yanıtı kullanıcıya göstermedi. Bunun model boyutundan mı yoksa üretim ayarından mı kaynaklandığını ayırt etmek için 4B’ye gönderdiğim isteğe yalnızca `think=false` ekledim. Bu kez üç soruda da beklenen sonucu aldım. Bu ayarı sadece karşılaştırmada kullandım. İlk turdaki hataları doğru ret olarak saymadım.

**Bellek farkı.** Her iki sohbet modelinin de kurulu sürümü Q4_K_M biçiminde. Ollama’nın `/api/ps` çıktısında yüklü model için bildirdiği boyut 1.5B’de 1,09 GiB, 4B’de 2,93 GiB oldu. İkisinde de GPU belleği kullanımı sıfırdı. Arama modeli `nomic-embed-text` için ayrı ölçümde yaklaşık 0,36 GiB gördüm. Bunlar model başına bildirilen değerler. Tarayıcı, Windows, OCR ve uygulamanın toplam veya en yüksek RAM tüketimini ölçmedim.

**Kararım.** Bu bilgisayarda 4B’yi de çalıştırabildim. Fakat aynı üç sonuç için daha fazla bellek kullandı ve her soruda daha uzun bekledim. Bir belge yükleyip arka arkaya soru sorduğum kullanımda, bu donanım için en uygun başlangıç seçeneği olarak **Qwen2.5 1.5B’yi CPU üzerinde** bıraktım. Daha güçlü bir makinede özellikle uzun özetleri ve iki dil arasında anlam aktarımını daha geniş bir veri kümesiyle ayrıca karşılaştırırdım.

Her ayarı soru başına bir kez denedim. Bu küçük kontrol, iki modelin genel doğruluk sıralamasını belirlemiyor. [Dokuz isteğin ölçümleri ve kaynakları](docs/results/local-model-comparison.json) ayrı kaydedildi. Sonuçları [500 belge deneyine veya 100 soruluk sürüm karşılaştırmasına](TESTING.md) eklemedim.
