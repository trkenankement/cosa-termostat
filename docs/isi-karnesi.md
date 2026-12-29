# Isı karnesi, gaz ve faturalar

> **Kısaca**
> - Panelin **İstatistik** sekmesindeki iki kart, evinizin ısıyı nasıl tuttuğunu ve gazın nereye gittiğini gösterir.
> - Gaz miktarı ve tutarı Home Assistant'ın **Enerji** sayfasından okunur. Orada hiçbir şey değiştirilmez.
> - Isı talebi süreleri ve Enerji sayfasından okunan gaz miktarları kayıtlardır. Isınma hızı, tasarruflar, gazın kullanım alanına ayrılması ve ay sonu tahmini model hesaplarıdır; yeterli veri yoksa neyin eksik olduğu yazar.
> - Bu kartlar termostata komut göndermez.

## Gaz kaynağı

Faturanızı ya da sayacınızı Home Assistant'ta **Ayarlar → Panolar → Enerji → Gaz tüketimi** bölümüne eklediyseniz başka bir şey yapmanız gerekmez. Birden fazla gaz kaynağı varsa **Yapılandır → Gaz ve faturalar** bölümünde birini seçin.

| Ayar | Ne yapar? |
| --- | --- |
| Gaz verisini kullan | Kapalıysa kartlar yalnız Cosa'nın kayıtlarını kullanır |
| Gaz kaynağı | Boşsa ve tek kaynak varsa o kullanılır |
| Fatura kaydının tarihi neyi gösterir? | Dönemin sonunu ya da başını; yalnız elle girilen faturalar için |
| 1 m³ gazın enerjisi | m³ ile kWh arasında çevirmek için, başlangıçta 10,64 kWh |

**Birimler:** Gaz, Enerji sayfasına hangi birimle girildiyse o birimle gösterilir ve kendi geçmişiyle karşılaştırılır. m³, L, ft³ gibi hacimler ile kWh, MWh gibi enerjiler birbirine de çevrilir. Çevrilemeyen bir birimde yalnız kendi içinde karşılaştırma yapılır; yüzdeler birime bağlı değildir. 10,64 kWh/m³ başlangıç değeridir. Faturanızdaki veya sağlayıcınızın bildirdiği dönüşüm katsayısını girin.

**Dönemler:** Kayıtların arası genellikle 5 günden uzunsa bunlar fatura sayılır:

- Her fatura, bir önceki faturanın tarihinden kendi tarihine kadar olan günleri kapsar.
- Bütün faturalar ayın 1'inde kayıtlıysa her biri o takvim ayının faturası sayılır.
- İki kayıt arasında 130 günden fazla varsa arada eksik fatura olduğu kabul edilir ve dönem bir ay alınır.
- Sayaçta tüketim ve bedel yalnız tamamlanmış günlerden toplanır.
- Tutar başka bir güne yazılmışsa en çok 10 gün uzaktaki faturaya eklenir.

Günlük sayaç kayıtları takvim aylarına göre gruplanır. Tüketimin sıfır olduğu kayıtlı günler sayaç sıklığına dahildir. Kaydı olmayan günler dönemi böler.

## Isıyı tutma

Isıtmanın kapalı olduğu tam saatlerde odanın saatte kaç derece soğuduğu. Isıtma kapandıktan sonraki ilk saat, petekler hâlâ sıcak olduğu için sayılmaz. En az 12 saat gerekir; son 90 gün kullanılır. Güneşli saatler ve komşu daireler soğumayı yavaşlatır, bu yüzden değer yalnız binanın değil, evin yaşanan hâlidir.

## Isınma hızı

Ölçüm için oda başlangıçta hedeften en az 1 °C soğuk olmalıdır. İlk ısı talebi ve odanın hedefin 0,2 °C altına ulaştığını gösteren yeni sıcaklık bildirimi gerekir. Bu eşik yalnızca rapora aittir. Termostatın açma ve kapama ayarları değişmez.

Başlangıç ve bitişte en fazla beş dakikalık sıcaklık bilgisi kullanılır. Hedef, profil veya mod değişirse, havalandırma algılanırsa, istatistik kaydı 90 saniyeden uzun kesilirse ya da sıcaklık bilgisi 30 dakikadan fazla eskirse ölçüm kesilir. 12 saati aşan veya eşiğe ulaşmayan kayıtlar öğrenmeye girmez.

Son 90 günde en az üç geçerli ölçümden derece başına dakika hesaplanır. Normalde bu sürelerin ortancası kullanılır. Dış sıcaklık kaydı olan en az sekiz ölçümde hava yeterince değişmişse ve daha sıcak havada süre kısalıyorsa tahmin hava koşullarına uyarlanır. Odanın program başlangıcına kadar ne kadar soğuyabileceği, yeterli ısıtmasız kayıt varsa hesaba katılır.

## Ön ısıtma sürelerini karşılaştır

1. Haftalık programı ve istatistik kaydını açın. Kendi dış sıcaklık kaynağınızı seçebilirsiniz. Gaz sayacı gerekmez.
2. **İstatistik → Evinizin ısı karnesi → Ön ısıtma sürelerini karşılaştır** bölümünü açın. Önümüzdeki 24 saatteki ilk uygun hedef artışı kullanılır. Tahmin tamamlanmadan hedef değişecekse saat gösterilmez.
3. Odanın hazır olmasını istediğiniz saati seçin. Programı zaten bir saat erkene aldıysanız varsayılan seçim uygundur. Program saati hazır olma saatiyse ilk seçeneği kullanın. Seçim yalnızca paneldeki hesabı değiştirir.
4. Örneğin 08.00 için sabit başlangıç 07.00 olur. Öğrenilen süre 40 dakika ise 07.20, 85 dakika ise 06.35 önerilir. Mevcut başlangıçla 10 dakikadan fazla gecikme beklenirse uyarı görünür.

Ana kart tam hedef saatini, karşılaştırma ise hedefin 0,2 °C altına yaklaşma süresini gösterir. Zamanlama hesabı mevcut programdaki koşulları kullanır. Saati değiştirmek başlangıç sıcaklığını da değiştirebilir.

Karşılaştırma için eski ve yeni hedeflerin haftalık programdaki geçişle eşleşmesi gerekir. Saat farkı için beş dakika pay bırakılır. Tahmin o ana kadarki ölçümlerle hesaplanır. Talep en geç beş dakika içinde görülmelidir. Süre hedef artışından başlar. Aynı gerçekleşen sürenin hem 60 dakikadan hem tahminden mutlak farkı alınır. Son 90 günde en fazla 100 sonuç tutulur. Kesintiler ve zaman aşımları ayrıca gösterilir. En az 10 tamamlanmış karşılaştırma sonrasında, ortalama mutlak hata daha düşükse ve 10 dakikadan uzun gecikmeler artmadıysa öğrenilen süre daha isabetli sayılır.

Bu bir zamanlama karşılaştırmasıdır. Gaz tasarrufunu ölçmez ve programı değiştirmez. Tüketim değerlendirmesi için benzer dış hava, konfor hedefi ve kullanım koşullarında ayrı sayaç verisi gerekir.

## Soğuğun bedeli

```text
bedel = (gaz − sıcak su payı) / Σ max(0, Ti − 2,8 − To) × 24          (1 °C ve gün başına)
```

Isıtma yapılmayan günlerin (ısı talebi sürenin %1'inden az) ihtiyacı sıfır sayılır. Yalnız en az %80'inde dış sıcaklık kaydı olan ve ısıtma gerektiren dönemler sayılır. 2,8 K, güneş, insan ve cihazların ısısıdır ([kaynağı](verim-ve-tasarruf.md#bedava-ısı)).

**Sıcak su ve ocak payı** sırayla şuradan bulunur:

1. Haziran-Eylül aylarına (güney yarım kürede Aralık-Mart) en az %90 oranında denk gelen, en az 14 günlük dönemlerin günlük tüketim ortancası alınır. Dönemin en az %80’inde termostat kaydı olmalı ve kayıtlarda hiç ısı talebi görülmemelidir.
2. En az 4 kayıtlı dönem varsa gaz ile soğuk arasındaki doğrunun, soğuk sıfırken gösterdiği değer.
3. İkisi de yoksa sıcak su payı bilinmez. Soğuğun bedeli ve hava etkisi hesaplanmaz, yalnız toplam günlük tüketim farkı gösterilir.

## Önceki döneme göre karşılaştırma

Son dönem, bir yıl önceki aynı dönemle, o yoksa ondan önceki dönemle gün başına karşılaştırılır:

```text
havanın etkisi = ısıtma_önce × (soğuk_şimdi / soğuk_önce − 1) / gaz_önce
kalan fark     = toplam değişim − havanın etkisi
```

`soğuk`, iki dönemde de aynı oda sıcaklığıyla (ısıtma yapılan günlerin ortalaması) hesaplanan derece-saattir. Böylece odayı daha serin tutmak ya da programı değiştirmek "Kalan fark" bölümünde görünür. Bu bölüme misafir, tatil, rüzgâr ve güneş gibi hesaba girmeyen her şey de dâhildir. Cosa kaydı olmayan eski faturalarda yalnız toplam fark yazar.

Gaz kaynağı yoksa iki takvim ayının ısıtma süreleri aynı yöntemle karşılaştırılır; her iki ayda da en az 7 gün kayıt gerekir. Isıtma süresi gaz değildir: petek suyu sıcaklığı değişirse aynı sürede farklı gaz yanar.

## Kaynaklar

- Enerji Piyasası Düzenleme Kurulu, 4416 sayılı karar (23.05.2013). https://www.lexpera.com.tr/mevzuat/kurul-kararlari/enerji-piyasasi-duzenleme-kurulunun-23-5-2013-tarihli-ve-4416-sayili-karari-4416
- Derece-gün ve enerji imzası yöntemi: [verim ve tasarruf tahmini](verim-ve-tasarruf.md#kaynaklar).

### Aynı gaz için iki ayrı kayıt

Enerji panosundaki gaz kaynağı tek kalmalıdır. Fatura ya da sayaç sistemi aynı tüketimi hem kWh hem m³ olarak kaydediyorsa, Cosa gaz ayarlarında isteğe bağlı ikinci istatistiği seçin. Yalnızca aynı gaz tüketimine ait, diğer birimdeki birikimli kaydı kullanın. İki günlük kayıt aynı güne, dönemsel faturalar aynı dönem sınırlarına göre birleştirilir. İki değer mevcutsa gerçek kaydedilmiş değerler gösterilir; biri eksikse yalnızca eksik birim belirtilen katsayıyla hesaplanır. Kapsamlar farklı olduğunda çakışan faturalar iki kez sayılmaz; farklı kayıt sıklıklarında ana kaynak kullanılır. Maliyet Enerji'deki ana kaynaktan bir kez alınır.

## Son 50 ısı talebi çevrimi

Isı talebi grafiğinin üstündeki ortalama çevrim süresi seçili döneme aittir. Aynı değer Ayrıntılar bölümünde de yer alır.

İstatistik → Son 5 tamamlanan ısıtma çevrimi bölümünde son beş tam çevrim açık görünür. Turuncu çubukların uzunluğu, görünen çevrimlerin en uzununa göre süreyi karşılaştırır. Son 50 ısı talebi çevrimi altında tam ve kısmi çevrimlerin geçmişini açabilirsiniz. Bu liste seçili takvim dönemiyle sınırlı değildir. Başlangıç ve bitişteki son bildirilen oda sıcaklığı, ilk hedef ve süre görünür. Kayıt boşluğu, yeniden başlatma, havalandırma veya hedef değişimi olan çevrimlerde süre gizlenir. Beş dakikadan eski uç değerler çizgiyle gösterilir. Bildirim sayısı aynı sıcaklık kaydının tekrar okunmasını içermez. Önceki saatlik verilerden çevrim üretilmez. Mevcut saklama ve silme ayarları geçerlidir.

## Kısa çevrimler

Listede tam izlenen taleplerden beş dakikadan kısa olanların payını ve bir saat içinde art arda üç kısa çevrim olup olmadığını gösterir. Bunlar inceleme eşikleridir. Brülör ateşlemesi veya arıza tespiti anlamına gelmez. Günlük ortalama sensörü kendi kurallarıyla çalışır.

## Öğrenmeyi duraklatma

Cihaz sayfasında **Öğrenmeyi duraklat** anahtarını açın. Ek ısı kaynağı etkisini yitirince kapatın. Otomasyonlar da aynı anahtarı kullanabilir. Seçim yeniden başlatmada korunur. Devam eden ısınma ve petek suyu öğrenme dönemleri kesilir. Önceki katsayılar korunur. Duraklamaya değen tam saatler soğuma hesabından çıkarılır. Isı talebi, fatura ve süre kayıtları devam eder.

## Ay sonu gaz ve maliyet tahmini

İstatistik → Gaz kartındaki hesap **takvim ayını** kapsar; fatura kesim gününe ilişkin kesin fatura tahmini değildir. Yalnız mevcut Cosa saatlik kayıtları ve Home Assistant Enerji gaz/maliyet dönemleri okunur. Bugün ve ilerideki kayıtlar kullanılmaz, tamamlanmamış veya çakışan gaz dönemleri çift sayılmaz. Ayın en az 7 tam günü ve son 7 günün her biri için en az %80 sıcaklık kaydı gerekir; ayın tamamlanmış günlerinin de en az %80'i kayıtlı olmalıdır.

- **Derece-saat modeli:** Son 400 gündeki en az 4 ayrı 14–45 günlük tamamlanmış gaz döneminden (en az 60 gün toplam) günlük tüketim ile kaydedilen ısı ihtiyacı arasında dönem uzunluğuyla ağırlıklandırılmış doğrusal ilişki kurulur. Her dönemde en az %80 gün yeterli kayıtlı olmalıdır. Isı ihtiyacı farkı en az 48 K·saat/gün ölçeğinde olmalı; R² en az 0,65, eğim pozitif ve sabit tüketim negatif olmamalıdır. Son haftanın ortanca ısı ihtiyacı kalibrasyon aralığından çok uzaksa model uygulanmaz.
- **Ölçülmüş tüketim:** Takvim ayına bütünüyle giren tamamlanmış ve çakışmayan gaz dönemlerinin toplamı doğrudan kullanılır; ay sınırından geçen fatura oransal biçimde bölünmez. Yeterli mevcut ay gazı varsa modelin kalan tahmini mevcut tüketimle kalibre edilir; %50'den büyük uyumsuzlukta model gösterilmez. Kayıtlı kısım ile modellenen gün sayısı ayrıdır.
- **Mevsimsel alternatif:** Model kalibre edilemezse önce önceki yılın aynı ayının, sonra önceki ayın eksiksiz takvim dönemine bakılır. Mevcut hava koşullarıyla ölçülmüş karşılaştırma (en az %80 kayıt, fark en fazla 24 K·saat/gün ya da büyük değerin %25'i) yapılır. Karşılaştırılabilir bir dönem bulunmazsa sayı verilmez.
- **Tahmin aralığı:** Model hatası ve son 7 gün içindeki ısı ihtiyacı değişiminden oluşan senaryo aralığıdır; mevsimsel alternatifte modellenen kısım için ±%30 senaryo gösterilir. İstatistiksel güven aralığı değildir. Gelecekteki hava bilinmez, son haftanın gözlenmiş koşulları varsayılır; değişen hava, kullanım, kombi ayarı ve binanın durumu sonucu etkiler.
- **Maliyet:** En son 90 gün içinde tamamlanmış fiyat kaydı olan geçmiş dönemin toplam maliyeti/kWh oranı kullanılır. Bu, gerçekleşmiş ortalama birim maliyettir, resmi güncel tarife değildir. Tarife, sabit bedeller, vergiler ve fatura kesim günü değişirse gerçek harcama farklılaşır. Günlük sayaçta dönemin her günü için geçerli maliyet kaydı gerekir. Eksik tutarlar sıfır sayılmaz. Yakın dönem maliyet kaydı yoksa para tahmini yapılmaz.

Tüm hesaplar yereldir; yeni dış servis, hava tahmini, kayıt dosyası, sensör veya termostat komutu oluşturulmaz. Gaz tahmininin ısıtma ve sıcak su/ocak payları ayrı model tahminleridir, sayaç ölçümü değildir.

Yeterli sıcaklık kaydı olmadığında, önceki yılın aynı takvim ayı eksiksiz gaz kayıtlarıyla tamamen örtüşüyorsa o ayın gerçek kayıtlı gazı ayrı bir tarihsel kıyas olarak gösterilir. Hava düzeltmesi, güncel ay tüketimi veya tahmin değildir; kısmi veya takvim ayı sınırlarını aşan faturalar bölünmez.
