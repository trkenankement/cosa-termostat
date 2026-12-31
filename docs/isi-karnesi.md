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
| Gaz kayıtları nedir? | Fatura mı sayaç mı olduğunu entegrasyon kendisi bulur; yanılırsa buradan seçin |
| Fatura kaydının tarihi neyi gösterir? | Dönemin sonunu ya da başını; yalnız elle girilen faturalar için |
| 1 m³ gazın enerjisi | m³ ile kWh arasında çevirmek için, başlangıçta 10,64 kWh |

**Birimler:** Gaz, Enerji sayfasına hangi birimle girildiyse o birimle gösterilir ve kendi geçmişiyle karşılaştırılır. m³, L, ft³ gibi hacimler ile kWh, MWh gibi enerjiler birbirine de çevrilir. Çevrilemeyen bir birimde yalnız kendi içinde karşılaştırma yapılır; yüzdeler birime bağlı değildir. 10,64 kWh/m³ başlangıç değeridir. Faturanızdaki veya sağlayıcınızın bildirdiği dönüşüm katsayısını girin.

**Dönemler:** Kayıtların arası genellikle 5 günden uzunsa ya da her gün kayıt olsa da tüketim genellikle 20 günde bir veya daha seyrek görünüyorsa (faturayı bir yardımcıya yazıyorsanız böyle olur) bunlar fatura sayılır:

- Her fatura, bir önceki faturanın tarihinden kendi tarihine kadar olan günleri kapsar.
- Bütün faturalar ayın 1'inde kayıtlıysa her biri o takvim ayının faturası sayılır.
- İki kayıt arasında 130 günden fazla varsa arada eksik fatura olduğu kabul edilir ve dönem bir ay alınır.
- Sayaçta tüketim ve bedel yalnız tamamlanmış günlerden toplanır.
- Tutar başka bir güne yazılmışsa en çok 10 gün uzaktaki faturaya eklenir.

Günlük sayaç kayıtları takvim aylarına göre gruplanır. Tüketimin sıfır olduğu kayıtlı günler sayaç sıklığına dahildir. Birkaç gün kayıt yoksa Home Assistant o günlerin gazını sonraki ilk kayda ekler. Boşluk aynı ay içindeyse ayın toplamı doğrudur ve dönem bölünmez. Boşluk ay sonunu aşıyorsa gaz iki aya paylaştırılamaz: o günler ve sonraki ilk kayıt hesaba katılmaz.

## Isıyı tutma

Isıtmanın kapalı olduğu tam saatlerde odanın saatte kaç derece soğuduğu. Isıtma kapandıktan sonraki ilk saat, petekler hâlâ sıcak olduğu için sayılmaz. Seçili dönemde en az 12 uygun tam saat gerekir; ısıtmasız ilk saat ve sonraki iki ölçüm dönemin içinde olmalıdır. Güneşli saatler ve komşu daireler soğumayı yavaşlatır, bu yüzden değer yalnız binanın değil, evin yaşanan hâlidir.

## Isınma hızı

Ölçüm için oda başlangıçta hedeften en az 1 °C soğuk olmalıdır. İlk ısı talebi ve odanın hedefin 0,2 °C altına ulaştığını gösteren yeni sıcaklık bildirimi gerekir. Bu eşik yalnızca rapora aittir. Termostatın açma ve kapama ayarları değişmez.

Başlangıç ve bitişte en fazla beş dakikalık sıcaklık bilgisi kullanılır. Hedef, profil veya mod değişirse, havalandırma algılanırsa, istatistik kaydı 15 dakikadan uzun kesilirse ya da sıcaklık bilgisi 30 dakikadan fazla eskirse ölçüm kesilir. 12 saati aşan veya eşiğe ulaşmayan kayıtlar öğrenmeye girmez.

Seçili dönemde başlayıp biten en az üç geçerli ölçümden derece başına dakika hesaplanır. Normalde bu sürelerin ortancası kullanılır. Dış sıcaklık kaydı olan en az sekiz ölçümde hava yeterince değişmişse ve daha sıcak havada süre kısalıyorsa tahmin hava koşullarına uyarlanır. Modelin öğrenme geçmişi seçili istatistik döneminden bağımsız olarak korunur.

## Isınma tahmininin hatası

Seçili dönemden bağımsız olarak son 90 günde gerçekleşen süresi kayıtlı program artışlarının tahmin hatası kullanılır. Karşılaştırma için eski ve yeni hedeflerin haftalık programdaki geçişle eşleşmesi gerekir. Saat farkı için beş dakika pay bırakılır. Tahmin o ana kadarki ölçümlerle hesaplanır. Talep en geç beş dakika içinde görülmelidir. Süre hedef artışından başlar. En fazla 100 sonuç tutulur. Kesintiler ve zaman aşımları doğruluğa katılmaz. En az 10 tamamlanmış ölçüm yoksa hata hesaplanmaz.

Bu bir zamanlama karşılaştırmasıdır; gaz tasarrufunu ölçmez ve programı değiştirmez.

## Hava 1 °C soğuyunca ek gaz

```text
bedel = (gaz − sıcak su payı) / Σ max(0, Ti − 2,8 − To) × 24          (1 °C ve gün başına)
```

Isıtma yapılmayan günlerin (ısı talebi sürenin %1'inden az) ihtiyacı sıfır sayılır. Yalnız seçili takvim aralığının bütünüyle içindeki tamamlanmış gaz dönemleri, bu dönemlerin en az %80'inde dış sıcaklık kaydı varsa ve ısıtma gerekiyorsa sayılır. Ayı kapsayan fatura bir güne/haftaya orantısal olarak bölünmez. Soğuğun parasal bedeli gösteriliyorsa oran yalnız bu uygun dönemlerin tamamında geçerli maliyet kaydı varken toplam tutarın toplam kWh'ye bölünmesiyle elde edilir; güncel ay fiyatı geçmiş döneme uygulanmaz. Sıcak su payının belirlenmesinde seçili dönemin bitiminden sonraki kayıtlar kullanılmaz. 2,8 K, güneş, insan ve cihazların ısısıdır ([kaynağı](verim-ve-tasarruf.md#bedava-ısı)).

**Evin kendi bedava ısısı.** Bu pay evden eve değişir. En az 5 haftasında ısıtma yapılmış kayıt varsa 0-10 K arasındaki değerler denenir ve haftalık ısıtma süresini en iyi açıklayan seçilir. Fatura analizinde kullanılan PRISM yönteminin (değişken tabanlı derece-gün) termostat kaydına uygulanmış hâlidir. Bulunan değer 2,8 K'nin yerine ancak evin gerçek gaz dönemlerini belirgin biçimde daha iyi açıklıyorsa (açıklanamayan kısım en az %40 azalıyorsa) geçer; bunun için en az 4 uygun gaz dönemi gerekir. Kombi her saatte aynı ısıyı vermediğinden ısıtma süresi tek başına yanıltabilir. Ek gaz, sıcak su payı, aylık karşılaştırma ve ay sonu tahmini aynı değeri kullanır.

**Sıcak su ve ocak payı** sırayla şuradan bulunur:

1. Haziran-Eylül aylarına (güney yarım kürede Aralık-Mart) en az %90 oranında denk gelen, en az 14 günlük dönemler alınır. En az gaz yakılan %40'ı tatil sayılıp çıkarılır, kalanların günlük tüketim ortalaması kullanılır. Hollanda İstatistik Kurumu da tatilin etkisini, en düşük iki ayı çıkararak giderir. Dönemin en az %80’inde termostat kaydı olmalı ve ısı talebi günde ortalama bir dakikayı geçmemelidir.
2. En az 4 kayıtlı dönem varsa gaz ile soğuk arasındaki doğrunun, soğuk sıfırken gösterdiği değer. Doğru, gazdaki değişimin en az %65'ini açıklamalıdır (R² ≥ 0,65).
3. İkisi de yoksa sıcak su payı bilinmez. Hava 1 °C soğuyunca ek gaz ve hava etkisi hesaplanmaz, yalnız toplam günlük tüketim farkı gösterilir.

## Bu ayın gazı

Kart, seçili istatistik döneminden bağımsız olarak bu ayın günlük ortalama gazını **geçen yılın aynı ayıyla** karşılaştırır. Yanında iki dönemin maliyeti, gaz fiyatındaki değişim, dış sıcaklığı ve oda sıcaklığı yazar. Geçen yılın ayı bütün olarak alınır; ay sınırını aşan faturalar bölünmez. Bu ayın kaydı geriden geliyorsa son kayıtlı güne kadar olan bölüm kullanılır. Ayın ilk 7 günü kaydedilmeden karşılaştırma yapılmaz.

Fark ikiye ayrılır:

- **Havanın etkisi**, geçen yılın ısınma gazının iki ayın soğuğuna oranla ne kadar değişmesi gerektiğidir.
- **Hava dışı fark**, geriye kalandır: oda sıcaklığı, yalıtım, kombi ayarı, sıcak su ve ölçüm hatası birlikte. Yanındaki tutar bu ayın kayıtlı günleri içindir ve bu ayın gaz fiyatıyla hesaplanır. %5'in altındaki fark tahminin hata payı içindedir; renksiz ve tutarsız yazılır.

Bu ayrım şu koşulların hepsi varsa yapılır; yoksa yalnız gaz farkı yazar:

1. İki ayın da en az %80'inde sıcaklık kaydı vardır ve sıcak su payı bilinir.
2. Karşılaştırılan ayda gazın en az %60'ı ısınmaya gitmiştir.
3. Aylardan birinin soğuğu diğerinin iki katını geçmez.

**Önceki ay** yalnız bu koşullarda görünür. Bir aydan ötekine gazı en çok mevsim değiştirir; hava ayrılmadan bu fark ev hakkında bir şey söylemez. Yirmi yıllık benzetimde, evde hiçbir şey değişmediği hâlde ekim-nisan aylarında ham farkın %10'u aşma sıklığı önceki üç ayla %92, önceki ayla %80, geçen yılın aynı ayıyla %50'dir. Hava ayrılınca geçen yılla karşılaştırmada bu oran %4'e iner.

Dış hava farkı bir nedensellik veya tasarruf kanıtı değildir. Isıtma süresi gaz değildir: petek suyu sıcaklığı değişirse aynı sürede farklı gaz yanabilir.

## Kaynaklar

- Enerji Piyasası Düzenleme Kurulu, 4416 sayılı karar (23.05.2013). https://www.lexpera.com.tr/mevzuat/kurul-kararlari/enerji-piyasasi-duzenleme-kurulunun-23-5-2013-tarihli-ve-4416-sayili-karari-4416
- Sıcak su payında tatil aylarının çıkarılması: Statistics Netherlands (CBS), *Updated method for disaggregating domestic natural gas consumption by end use using smart meter data*, 2025. https://www.cbs.nl/-/media/_pdf/2025/29/updated_method_for_disaggregating_domestic_natural_gas_consumption_by_end_use_using_smart_meter_data.pdf
- Kalan günlerde olağan havanın esas alınması: [ha-gaszaehler](https://github.com/parei002/ha-gaszaehler). O proje geçmiş yılların aynı günlerine bakar. Yıllık eğri; İstanbul, Ankara, Erzurum, İzmir ve Amsterdam'ın yirmişer yıllık gerçek sıcaklıklarıyla karşılaştırıldı: geçmiş yıllar kadar iyi ve ilk yılda da çalışıyor.
- Yakın günler için hava tahmini: [heating_analytics](https://github.com/thuemah/heating_analytics). Tahminlerin sapması: [Open-Meteo Previous Runs](https://open-meteo.com/en/docs/previous-runs-api).
- Evin kendi taban sıcaklığı: M. F. Fels, *PRISM: An Introduction*, Energy and Buildings 9, 1986.
- Derece-gün ve enerji imzası yöntemi: [verim ve tasarruf tahmini](verim-ve-tasarruf.md#kaynaklar).

### Aynı gaz için iki ayrı kayıt

Enerji panosundaki gaz kaynağı tek kalmalıdır. Fatura ya da sayaç sistemi aynı tüketimi hem kWh hem m³ olarak kaydediyorsa, Cosa gaz ayarlarında isteğe bağlı ikinci istatistiği seçin. Yalnızca aynı gaz tüketimine ait, diğer birimdeki birikimli kaydı kullanın. İki günlük kayıt aynı güne, dönemsel faturalar aynı dönem sınırlarına göre birleştirilir. İki değer mevcutsa gerçek kaydedilmiş değerler gösterilir; biri eksikse yalnızca eksik birim belirtilen katsayıyla hesaplanır. Kapsamlar farklı olduğunda çakışan faturalar iki kez sayılmaz; farklı kayıt sıklıklarında ana kaynak kullanılır. Maliyet Enerji'deki ana kaynaktan bir kez alınır.

## Isıtma çevrimleri

Isı talebi grafiğinin üstündeki ortalama çevrim süresi seçili döneme aittir. Aynı değer Ayrıntılar bölümünde de yer alır.

**İstatistik → Isıtma çevrimleri** bölümünü açtığınızda, tutulan son 50 kayıt arasından seçili aralığın tamamında gerçekleşen son beş çevrim görünür. Turuncu çubuklar süreyi listedeki en uzun çevrime göre karşılaştırır. Eksik çevrimin yanında nedeni yazar: hedef ya da mod değişmiş, kayıt kesilmiş veya başlangıcı görülmemiştir. Öncesinde ve sonrasında ısıtma açıksa 15 dakikaya kadar süren kopma ya da yeniden başlatma çevrimi eksik saymaz. Beş dakikadan eski uç sıcaklıklar çizgiyle gösterilir. Önceki saatlik verilerden çevrim üretilmez; liste boşsa bu, o dönemde hiç ısı talebi olmadığı anlamına gelmez. Mevcut saklama ve silme ayarları geçerlidir.

## Kısa çevrimler

Seçili dönemin tutulan tam kayıtlarından beş dakikadan kısa taleplerin sayısı ve toplam kayıtlı tam çevrim sayısını ve bir saat içinde art arda üç kısa çevrim olup olmadığını gösterir. Bunlar inceleme eşikleridir. Brülör ateşlemesi veya arıza tespiti anlamına gelmez. Günlük ortalama sensörü kendi kurallarıyla çalışır.

## Öğrenmeyi duraklatma

Cihaz sayfasında **Öğrenmeyi duraklat** anahtarını açın. Ek ısı kaynağı etkisini yitirince kapatın. Otomasyonlar da aynı anahtarı kullanabilir. Seçim yeniden başlatmada korunur. Devam eden ısınma ve petek suyu öğrenme dönemleri kesilir. Önceki katsayılar korunur. Duraklamaya değen tam saatler soğuma hesabından çıkarılır. Isı talebi, fatura ve süre kayıtları devam eder.

## Ay sonu gaz ve maliyet tahmini

İstatistik → Bu ay gaz ve maliyet kartındaki hesap **güncel takvim ayını** kapsar, tarih filtresinden bağımsızdır; fatura kesim gününe ilişkin kesin fatura tahmini değildir. Yalnız mevcut Cosa saatlik kayıtları ve Home Assistant Enerji gaz/maliyet dönemleri okunur. Bugün ve ilerideki kayıtlar kullanılmaz, tamamlanmamış veya çakışan gaz dönemleri çift sayılmaz. Ayın en az 7 tam günü ve son 7 günün her biri için en az %80 sıcaklık kaydı gerekir; ayın tamamlanmış günlerinin de en az %80'i kayıtlı olmalıdır.

- **Derece-saat modeli:** Son 400 gündeki en az 4 ayrı 14–45 günlük tamamlanmış gaz döneminden (en az 60 gün toplam) günlük tüketim ile kaydedilen ısı ihtiyacı arasında dönem uzunluğuyla ağırlıklandırılmış doğrusal ilişki kurulur. Her dönemde en az %80 gün yeterli kayıtlı olmalıdır. Isı ihtiyacı farkı en az 48 K·saat/gün ölçeğinde olmalı; R² en az 0,65, eğim pozitif olmalı, sabit tüketim negatif olmamalıdır. Isıtma gerekmeyen dönemlerin en az gaz yakılan %40'ı, geriye en az 4 dönem kalıyorsa, tatil sayılıp modele alınmaz. Son haftanın ortanca ısı ihtiyacı kalibrasyon aralığından çok uzaksa model uygulanmaz.
- **Ölçülmüş tüketim:** Takvim ayına bütünüyle giren tamamlanmış ve çakışmayan gaz dönemlerinin toplamı doğrudan kullanılır; ay sınırından geçen fatura oransal biçimde bölünmez. Sayacın sıfır gösterdiği günler de ölçülmüş gündür. Yeterli mevcut ay gazı varsa modelin kalan tahmini mevcut tüketimle, ısınmanın gazdaki payı kadar kalibre edilir. Isıtma aylarında %50'den büyük uyumsuzlukta model gösterilmez. Yazın az tüketim evde kimsenin olmadığını gösterir; kalan günlerin de az olacağı anlamına gelmez. Kayıtlı kısım ile modellenen gün sayısı ayrıdır.
- **Mevsimsel alternatif:** Model kalibre edilemezse önce önceki yılın aynı ayının, sonra önceki ayın eksiksiz takvim dönemine bakılır. Mevcut hava koşullarıyla ölçülmüş karşılaştırma (en az %80 kayıt, fark en fazla 24 K·saat/gün ya da büyük değerin %25'i) yapılır. Karşılaştırılabilir bir dönem bulunmazsa sayı verilmez.
- **Tahmin aralığı:** Model hatası ve son 7 gün içindeki ısı ihtiyacı değişiminden oluşan senaryo aralığıdır; mevsimsel alternatifte modellenen kısım için ±%30 senaryo gösterilir. İstatistiksel güven aralığı değildir. Hava tahmini de yanılabilir; İstanbul'da 2024-2026'da verilen tahminler ertesi gün için 0,5, yedinci gün için 1,6 °C saptı. Derece-saat modelinde önce Home Assistant'taki hava durumu kaynağının yarından başlayan en çok 7 günlük tahmini kullanılır. Günlük, günde iki kez ya da saatlik tahmin veren her hava durumu entegrasyonu olur (Met.no, Open-Meteo, AccuWeather, OpenWeatherMap gibi). Tek kaynak okunur: dış sıcaklık için seçtiğiniz hava durumu. Sıcaklık sensörü seçtiyseniz evdeki tek hava durumu kaynağına bakılır; birden çoksa tahmin kullanılmaz. Kaynak yoksa ya da yanıt vermezse hesap yalnız kayıtlarla yapılır. Tahminin yetmediği günler için mevsimin olağan sıcaklığı esas alınır. Bu, evin kendi kayıtlarındaki günlük dış sıcaklıklardan geçen yıllık bir eğridir. Hava tahmininin, yoksa son haftanın olağandan farkı eklenir ve her gün %10 azalır. Eğri için en az 90 kayıtlı gün gerekir; yetmiyorsa ya da kayıtlar mevsimin gidişini göstermiyorsa yalnız son hafta kullanılır. Mevsimsel alternatif son koşulların süreceğini varsayar; değişen hava, kullanım, kombi ayarı ve binanın durumu sonucu etkiler.
- **Maliyet:** En son 90 gün içinde tamamlanmış fiyat kaydı olan geçmiş dönemin toplam maliyeti/kWh oranı kullanılır. Bu, gerçekleşmiş ortalama birim maliyettir, resmi güncel tarife değildir. Tarife, sabit bedeller, vergiler ve fatura kesim günü değişirse gerçek harcama farklılaşır. Günlük sayaçta maliyet kaydının dönemin bütün günlerini kapsaması gerekir; aynı ay içindeki eksik günlerin tutarı sonraki kayıtla gelir. Eksik tutarlar sıfır sayılmaz. Yakın dönem maliyet kaydı yoksa para tahmini yapılmaz.

Tüm hesaplar yereldir; yeni bir dış servise bağlanılmaz; kayıt dosyası, sensör veya termostat komutu oluşturulmaz. Hava tahmini, Home Assistant'ta zaten kurulu olan kaynaktan okunur. Gaz tahmininin ısıtma ve sıcak su/ocak payları ayrı model tahminleridir, sayaç ölçümü değildir.

Yeterli sıcaklık kaydı olmadığında, önceki yılın aynı takvim ayı eksiksiz gaz kayıtlarıyla tamamen örtüşüyorsa o ayın gerçek kayıtlı gazı ayrı bir tarihsel kıyas olarak gösterilir. Hava düzeltmesi, güncel ay tüketimi veya tahmin değildir; kısmi veya takvim ayı sınırlarını aşan faturalar bölünmez.
