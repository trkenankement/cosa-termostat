# Sürüm notları

## Unreleased

- Home Assistant 2027.1 Enerji panosunun yeni kaynak biçiminden doğal gaz verilerini okuma; mevcut sürümler ve kaynak tercihleri korunur.

## 2027.01

- Depo katkı ve yayın süreçleri ortak standarda uyumlu hale getirildi.
- Sürüm etiketleri dört basamaklı yıl ve en az iki basamaklı sıra biçimine geçti; eski sürümlere dönüş desteği korundu.

## 2026.15

- İstatistik sayfası artık her açılışta içinde bulunulan günü, haftayı, ayı ya da yılı gösterir. Oklarla gidilen eski tarih saklanıyor ve sayfa sonraki açılışta orada kalıyordu. Telefon uygulamasına 10 dakikadan uzun bir aradan sonra dönünce de aynısı geçerlidir.
- "Bu değer evi ısıtıyor mu?" satırı ve ısıtma sayıları kalktı. Petek suyu kartı artık yalnız ne yapacağınızı söyler: ev bu değerle ısınıyorsa değiştirmeye gerek olmadığını, yetmiyorsa hangi değeri deneyeceğinizi. Söyleyecek bir şey yoksa boş satır göstermez.
- Gaz kartında "Geçen yıl aynı ay (kayıtlı)" yazısı "Geçen yıl aynı ay" oldu.
- "Isınma hızı" (dk/°C) ve "Soğuma hızı" (°C/sa) artık aynı biçimde yazılır: **1 °C ısınma süresi** ve **1 °C soğuma süresi**, saat ve dakika olarak.

## 2026.14

- Elle ayarlanan kombide petek suyu önerisi artık 5'in katına yuvarlanmaz: 52 °C gerekiyorsa 52 °C yazar. Tasarruf kartındaki karşılaştırma da bu değeri kullanır. Kombideki değer haftaya zaten yetiyorsa, öneriyi izlerken eskisi gibi değiştirmeniz istenmez.
- "Son 3 saatte bu değer" satırının yerini **"Bu değer evi ısıtıyor mu?"** aldı. Son 7 günde bu değerle kaç ısıtma yapıldığını ve kaçında hedefe ulaşıldığını yazar. Kayıtlardan geldiği için yeniden başlatmada boşalmaz.

## 2026.13

- "Sık açılıp kapanma kaybı" artık eksi işaretiyle yazılmaz: −%0,1 yerine %0,1.
- Önerilen petek suyu sıcaklığı, Home Assistant açıldıktan sonra bir dakika beklemeden, termostat bağlanıp hava durumu gelince görünür.
- Elle ayarlanan kombide petek suyu önerisi artık **gelecek haftanın hava tahminine** göre verilir: önümüzdeki günlerin en soğuk gecesine yetecek tek bir değer. Tahmin en az dört günü söylemiyorsa geçen haftanın en soğuk saati kullanılır.
- Bu öneri her dakika değil, günde bir hesaplanır. Kombide ayarlı değer, konfor hedefi, seçenekler ya da öğrenilen değer değişince gün beklemez. Home Assistant'ın ayarladığı kombide 10 dakikada bir hesaplanır.
- Elle ayarlanan kombide önerilen petek suyu sensörü, o ana ait ara değerleri (`calculated`, `curve`, `outdoor`, `room_correction`, `return_estimate`, `condensing`, `limit`) artık taşımaz; bunlar panelin teknik ayrıntılarında güncel görünür.
- Termostat bağlıyken gösterilecek değeri olmayan sensörler artık "Kullanılamıyor" değil "Bilinmiyor" gösterir. Örnekler: program çalışmıyorken sıradaki program değişimi, ısıtma olmayan günde ortalama çevrim süresi, bildirilmeyen çocuk kilidi. "Kullanılamıyor" yalnız termostata ulaşılamadığında görünür.
- Cihaz saat farkı ve cihaz saat kaynağı sensörleri yeni kurulumlarda kapalı gelir. Saat sorunları zaten Onarımlar'da bildirilir. Var olan kurulumlarda değişmez.

## 2026.12

- Ay sonu gaz tahmini, yaz ayları da kayıtlıysa artık boş yere "hesaplanamıyor" demez. Yaz aylarının gazındaki oynamalar, örneğin tatilde geçen bir ay, modeli reddettiriyordu.
- Ay sonu gaz tahmini artık mevsimin gidişini evin kendi kayıtlarından öğrenir; ilkbaharda fazla, sonbaharda az söylüyordu.
- Ay sonu gaz tahmini, Home Assistant'taki hava durumu kaynağının gelecek günler tahminini de kullanır. Tahmin veren her hava durumu entegrasyonu olur.
- Tatil, gaz hesaplarını artık bozmaz. Sayacın sıfır gösterdiği günler ölçülmüş sayılır, sıcak su payı en az gaz yakılan yaz ayları çıkarılarak bulunur.
- "Bu ay ve önceki 3 ay" kartının yerini "Bu ayın gazı" aldı. Bu ayı geçen yılın aynı ayıyla karşılaştırır; havanın etkisini, oda sıcaklığını ve maliyeti yanında gösterir. Önceki ay yalnız havanın etkisi güvenilir biçimde ayrılabiliyorsa yazar.
- Yazın tek bir kısa ısı talebi, o ayın sıcak su ve ocak payı hesabından çıkarılmasına yol açmaz. Sınır artık günde ortalama bir dakikadır.

## 2026.11

- Termostatın pil yüzdesi ve gerilimi Home Assistant'a eklendi; yüzde Cihaz sayfasında da yazar. Termostat bunları seyrek yolladığı için ilk değer birkaç saat sonra gelebilir, yeniden başlatmada son değer korunur.
- Termostat kısa süre kopup geri geldiğinde basılan ilk düğme artık "Durum bu sırada değişti" hatası vermez. Ayarlar aynıysa komut gönderilir; farklıysa eskisi gibi önce yeni durum gösterilir.

## 2026.10

- "Bu ay ve önceki 3 ay" karşılaştırması ayın ilk 7 günü kaydedilene kadar bekler; tek günlük gaz büyük ve yanıltıcı bir yüzde gösterebiliyordu.
- Isı raporu, hiçbir ekranda gösterilmeyen eski dönem karşılaştırmasını artık hesaplamaz.

## 2026.9

- Program sayfası, sıradaki sıcaklık artışından sonra odanın ne zaman ısınacağını ve o saatte sıcak olması için ne zaman başlamak gerektiğini yazar. Yalnız bilgidir, programı değiştirmez.
- "Akıllı ısıtma doğruluğu" artık "Isınma tahmininin hatası" adını taşır ve her zaman son 90 güne bakar; gün ve hafta görünümünde hiç dolamıyordu.
- Home Assistant'ı yeniden başlatmak süren ısınma ölçümünü artık silmez.
- İstatistik kartlarının adları ve açıklamaları sadeleşti. Anlaşılmayan °C·sa satırları, süre ölçeği ve yinelenen bilgiler kalktı.
- Gaz kaydı bir iki gün geriden gelince "Bu ay ve önceki 3 ay" karşılaştırması artık boş kalmaz; son kayıtlı güne kadar karşılaştırır. Ay sonu tahmini yapılamıyorsa bu ayın kayıtlı tüketimi yazar.
- Çevrim listesindeki ayrı ortalama kalktı; üstteki ortalama çevrim süresiyle çelişiyordu.
- Panelde gösterilmeyen metinler silindi.

## 2026.8

- Isıtma çevrimi listesi artık kaydı eksik çevrimleri gizlemez, nedenini yanına yazar. Kısa bir kopma ya da yeniden başlatma (15 dakikaya kadar) çevrimi eksik saymaz.
- "Hedefe yakınlık" odanın kendiliğinden sıcak kaldığı süreyi saymaz; gece hedef düşünce termostat hatalıymış gibi görünüyordu.
- "Çevrim istikrarı 0 / 1" yerine "Kısa çevrim: Yok" yazar.

## 2026.7

- Tasarruf tahminindeki kayıt süresi yukarı yuvarlanmaz; üç gün dolmadan "72 sa" yazabiliyordu.
- Yeni istatistik saatleri bellekte daha az yer tutar.

## 2026.6

- Home Assistant bağlantısı kopup gelince İstatistik sayfası kendiliğinden ve hemen yenilenir; önceden kayıtlar bir dakikaya, ısı karnesi 10 dakikaya kadar boş kalabiliyordu.
- Bağlantı yokken İstatistik sayfası artık "okunuyor" göstermez, yalnızca bağlantının koptuğunu söyler.
- İstatistikler panel açılınca arkada hazırlanır; sekmeye basınca beklenmez. Dönem değiştirince sayfa artık boşalıp yeniden dolmaz, kayıtlar ve gaz birlikte görünür.
- Dönemler arasında gezerken gaz verisi bir dakika içinde yeniden okunmaz; yenile düğmesi her zaman günceli getirir.
- İstatistikte yıl ve uzun tarih aralıkları çok daha hızlı hesaplanır; az kayıtla bile saniyenin beşte birini buluyordu.

## 2026.5

- İstatistik sayfasında bu ayın gaz ve maliyet tahmini görünür. Bu ay, önceki üç ayla havanın etkisi ayrılarak karşılaştırılır.
- Isı karnesi ve son çevrimler seçilen tarih aralığını izler. Sayfa telefonda ve geniş ekranda yeniden düzenlendi.
- Gaz sayacı birkaç gün kayıt vermezse ayın toplamı doğru kalır. Ay sonunu aşan boşluklar iki ayın hesabını bozmaz.
- Her gün kayıt üreten bir yardımcıya yazılan faturalar artık sayaç sanılmaz. Gaz ayarlarından kayıtların fatura mı sayaç mı olduğu da seçilebilir.
- Yarıda kalan bir adres değişikliğinden sonra bağlantı sertifikası kendiliğinden yenilenir.
- Bağlantının kesik olduğu süre artık "cihaz saati eksik" uyarısına sayılmaz.
- Havalandırma bitince cihazın kendi seçtiği profile dönmesi ve USB ile beslenen termostat tanınır.
- Isıtma termostattan kapatılınca Home Assistant artık **Kapalı** gösterir ve ısıtmayı kendiliğinden açmaz; elektrik kesintisinden sonra da bekler. **Isıt** düğmesi haftalık programa döner. Önceden bütün varlıklar kullanılamıyordu.
- Termostatın hazır haftalık programları (P02) ve Turbo tanınır; bu durumlarda da sıcaklık ve sensörler görünür.
- Açık pencere algılama kapalıyken gelen pencere bildirimi artık ayarları kilitlemez. Eski bir bildirim, bağlantı yenilenince cihaza geri gönderilmez.
- Üç yeni varlık: sıradaki program değişimi, havalandırma bitişi ve termostatın kontrol ünitesiyle kablosuz bağlantısı. Cihaz sayfasında termostatın yazılım sürümü de yazar.
- Home Assistant'ın saat dilimi değişirse Cosa bir sonraki başlangıçta yenisini alır.
- Kurulum, 8 karakterden kısa Wi-Fi şifresini baştan söyler. Kılavuza Wi-Fi koşulları ve kombi çalışmadığında bakılacaklar eklendi.
- Açık pencere açıklamaları düzeltildi: ısıtma, seçilen havalandırma süresi dolunca sürer.
- Petek suyu ayarlarında ileri bölüme yanlış bir sayı yazılınca uyarı artık Gönder düğmesinin üstünde görünür; önceden ekranın dışında kalıyordu.
- İstatistik kayıtları silinince ısı karnesi ve son çevrimler de hemen yenilenir; önceden 10 dakikaya kadar eski kayıtları gösteriyordu.

## 2026.4

- Haftalık program için sabit bir saatlik ön ısıtma ile öğrenilen süre karşılaştırılabilir. Panel, seçilen hazır olma saatine göre başlangıç önerisi ve gecikme uyarısı gösterir.
- Isı karnesi son 50 ısı talebini, sıcaklık bildirimlerini ve kısa çevrimleri gösterir.
- Geçersiz, kesintili ve zaman aşımına uğrayan ısınmalar öğrenmeden çıkarılır. Öğrenme cihaz sayfasından duraklatılabilir.

## 2026.3

- Ortalama çevrim süresi artık ilk ısıtmadan itibaren görünür. En az üç çevrim koşulu kaldırıldı; bir dakikalık çalışma da sayılır.
- Bağlantı kısa süre kesilince ya da Home Assistant yeniden başlayınca süren çevrim ortalamadan düşmez.
- Bağlantı yokken başlayan ısıtma da başlangıç sayısına eklenir.

## 2026.2

- Kurulumda eski Cosa Local kaydı ve yerel bağlantı sorunları için yönlendirme eklendi. Ayarlardan değişiklikleri kaydetmeden geri dönülebilir.
- Aynı gaz tüketiminin kWh ve m³ kayıtları birlikte kullanılabilir. Eksik ölçümlerde dönüşüm yapılır.
- İstatistiklerde gün, hafta, ay ve yıl arasında gezinme ve son seçimi hatırlama eklendi.
- Isıtma talebi ve oda sıcaklığı için isteğe bağlı beş sensör eklendi. Bağlantı durumu ve diske yazma aralığı açıklamaları güncellendi.
- Havalandırma bitişinde güncel cihaz saati için en fazla beş dakikalık fark telafi edilir.

## 2026.1

Cosa v5 termostatı Home Assistant'tan, tamamen yerel ağda yönetin. Isıtma kontrolü için Cosa hesabı gerekmez.

- **Panel:** Mod, sıcaklık, haftalık program, havalandırma ve cihaz durumu tek sayfada. Termostat penceresi ve ana ekran kartı da vardır.
- **İstatistik:** Isıtma süresi, konfor, çevrimler ve geçen yılla karşılaştırma. Kayıtlar yalnız kendi Home Assistant'ınızda durur.
- **Gaz ve ısı karnesi:** Enerji sayfasındaki gaz kaydınızdan ya da faturalarınızdan evin ısı ihtiyacını hesaplar.
- **Petek suyu önerisi:** Dış sıcaklığa göre kombi suyu için öneri verir, isterseniz kendisi yazar.
- **Güvenlik:** Bağlantı şifrelidir ve yalnız eşleştirdiğiniz cihaz kabul edilir. Cihazın parolası saklanmaz.
- **Kılavuzlar:** [Kurulum](https://github.com/trkenankement/cosa-termostat/blob/main/docs/kurulum.md) ve [kullanım](https://github.com/trkenankement/cosa-termostat/blob/main/docs/kullanim.md).
