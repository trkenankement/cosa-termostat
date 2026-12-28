# Isı karnesi, gaz ve faturalar

> **Kısaca**
> - Panelin **İstatistik** sekmesindeki iki kart, evinizin ısıyı nasıl tuttuğunu ve gazın nereye gittiğini gösterir.
> - Gaz miktarı ve tutarı Home Assistant'ın **Enerji** sayfasından okunur. Orada hiçbir şey değiştirilmez.
> - Hepsi tahmindir. Yeterli kayıt yoksa sayı yerine neyin eksik olduğu yazar.
> - Bu kartlar termostata komut göndermez.

## Gaz kaynağı

Faturanızı ya da sayacınızı Home Assistant'ta **Ayarlar → Panolar → Enerji → Gaz tüketimi** bölümüne eklediyseniz başka bir şey yapmanız gerekmez. Birden fazla gaz kaynağı varsa **Yapılandır → Gaz ve faturalar** bölümünde birini seçin.

| Ayar | Ne yapar? |
| --- | --- |
| Gaz verisini kullan | Kapalıysa kartlar yalnız Cosa'nın kayıtlarını kullanır |
| Gaz kaynağı | Boşsa ve tek kaynak varsa o kullanılır |
| Fatura kaydının tarihi neyi gösterir? | Dönemin sonunu ya da başını; yalnız elle girilen faturalar için |
| 1 m³ gazın enerjisi | m³ ile kWh arasında çevirmek için, başlangıçta 10,64 kWh |

**Birimler:** Gaz, Enerji sayfasına hangi birimle girildiyse o birimle gösterilir ve kendi geçmişiyle karşılaştırılır. m³, L, ft³ gibi hacimler ile kWh, MWh gibi enerjiler birbirine de çevrilir. Çevrilemeyen bir birimde yalnız kendi içinde karşılaştırma yapılır; yüzdeler birime bağlı değildir. 10,64 kWh/m³, doğal gaz faturalarında esas alınan 9155 kcal/m³ üst ısıl değerdir (EPDK 4416 sayılı karar). Faturanızda başka bir değer yazıyorsa onu girin.

**Dönemler:** Kayıtların arası genellikle 5 günden uzunsa bunlar fatura sayılır:

- Her fatura, bir önceki faturanın tarihinden kendi tarihine kadar olan günleri kapsar.
- Bütün faturalar ayın 1'inde kayıtlıysa her biri o takvim ayının faturası sayılır.
- İki kayıt arasında 130 günden fazla varsa arada eksik fatura olduğu kabul edilir ve dönem bir ay alınır.
- Sayaçta tüketim ve bedel yalnız tamamlanmış günlerden toplanır.
- Tutar başka bir güne yazılmışsa en çok 10 gün uzaktaki faturaya eklenir.

Her gün artan bir sayaçta dönemler takvim aylarıdır.

## Isıyı tutma

Isıtmanın kapalı olduğu tam saatlerde odanın saatte kaç derece soğuduğu. Isıtma kapandıktan sonraki ilk saat, petekler hâlâ sıcak olduğu için sayılmaz. En az 12 saat gerekir; son 90 gün kullanılır. Güneşli saatler ve komşu daireler soğumayı yavaşlatır, bu yüzden değer yalnız binanın değil, evin yaşanan hâlidir.

## Isınma hızı

Hedefin en az 1 °C altındayken başlayan her ısınma, oda hedefe 0,2 °C yaklaşana kadar ölçülür. Hedef değişirse, pencere açılırsa ya da kayıt kesilirse o ölçüm atılır. En az 3 ölçüm gerekir.

Kartın altındaki "ev yaklaşık 17:40 saatinde 22 °C olur" cümlesi bu ölçümlerden, odanın şimdiki sıcaklığından ve programdaki sıradaki ısıtmadan hesaplanır. En az 8 ölçüm farklı havalarda yapılmışsa dış sıcaklık da hesaba katılır. Tahmini bitişe kadar program hedefi değişirse saat gösterilmez. Ev çok erken ısınıyorsa programdaki saati geç, ısınmıyorsa erkene alabilirsiniz; COSA Termostat bunu kendisi yapmaz.

## Soğuğun bedeli

```text
bedel = (gaz − sıcak su payı) / Σ max(0, Ti − 2,8 − To) × 24          (1 °C ve gün başına)
```

Isıtma yapılmayan günlerin (ısı talebi sürenin %1'inden az) ihtiyacı sıfır sayılır. Yalnız en az %80'inde dış sıcaklık kaydı olan ve ısıtma gerektiren dönemler sayılır. 2,8 K, güneş, insan ve cihazların ısısıdır ([kaynağı](verim-ve-tasarruf.md#bedava-ısı)).

**Sıcak su ve ocak payı** sırayla şuradan bulunur:

1. Haziran-Eylül faturalarının ortancası (güney yarım kürede Aralık-Mart).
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

İstatistik → Evinizin ısı karnesi bölümünde tamamlanan çevrimleri en yeniden başlayarak açabilirsiniz. Başlangıç ve bitişteki son bildirilen oda sıcaklığı, ilk hedef ve süre görünür. Kayıt boşluğu, yeniden başlatma, havalandırma veya hedef değişimi olan çevrimlerde süre gizlenir. Önceki saatlik verilerden çevrim üretilmez. Mevcut saklama ve silme ayarları geçerlidir.

## Kısa çevrimler

Listede tam izlenen taleplerden beş dakikadan kısa olanların payını ve bir saat içinde art arda üç kısa çevrim olup olmadığını gösterir. Bunlar inceleme eşikleridir. Brülör ateşlemesi veya arıza tespiti anlamına gelmez. Günlük ortalama sensörü kendi kurallarıyla çalışır.

## Öğrenmeyi duraklatma

Cihaz sayfasında **Öğrenmeyi duraklat** anahtarını açın. Ek ısı kaynağı etkisini yitirince kapatın. Otomasyonlar da aynı anahtarı kullanabilir. Seçim yeniden başlatmada korunur. Devam eden ısınma ve petek suyu öğrenme dönemleri kesilir. Önceki katsayılar korunur. Duraklamaya değen tam saatler soğuma hesabından çıkarılır. Isı talebi, fatura ve süre kayıtları devam eder.

## Talep sonrası artış

Son 50 çevrim içinde en az üç uygun ölçümden, kapanıştan sonraki net artışın ve ilk zirveye kadar geçen sürenin ortancası gösterilir. Kapanış ölçümü en çok beş dakikalık olmalıdır. Sonraki 45 dakika veya yeni talebe kadar en az iki yeni bildirim ve en az on dakikaya ulaşan gözlem gerekir. Kesinti, hedef değişimi, havalandırma ve duraklama ölçümü bozar. Güneş ve diğer kaynaklar da odayı ısıtabilir. Bu ölçüm petekteki enerjiyi doğrudan vermez.

## Hedef aşımı

Zirve ile hedef arasındaki pozitif farkın ortalaması ve en yüksek değeri gösterilir. Hedefe ulaşmayan çevrimlerde aşım sıfırdır. Cihazdan kapanışta üst aralık biliniyorsa hedefe bu pay eklenir. Bu sınırı geçenler ayrı sayılır. Örneğin 22 °C hedef, 0,2 °C pay ve 22,5 °C zirve için aşım 0,5 °C, sınırın üzerindeki fark 0,3 °C olur.

## Tahmin doğruluğu

Isınma başında hedefin 0,2 °C yakınına kadar gereken süre tahmin edilir ve sabitlenir. Geçerli başlangıç ve bitiş okumaları olan son 90 gündeki en çok 100 tamamlanmış ölçüm için ortalama mutlak hata, her defasında 60 dakika varsaymanın aynı ölçümlerdeki hatası ve ±10 dakika içindeki tahmin oranı verilir. Buradaki karşılaştırma süre tahminini sınar. Ev daha erken ısıtılsaydı ne kadar gaz yakılacağını göstermez.

## Güneş etkisi

Isı talebi kesildikten bir saat sonra, bir saatlik sıcaklık değişimleri karşılaştırılır. Güneş en az 10° yüksekteyken bulutluluğu ortalama %25 veya daha az ve %75 veya daha fazla olan dönemler eşlenir. Saat farkı en fazla bir saat, iç-dış sıcaklık farklarındaki ayrım en fazla 2 °C ve hedef farkı en fazla 0,5 °C olur. Her gün tek kez kullanılır. Üç çift oluşunca medyan fark gösterilir. Pozitif değer açık havada daha fazla ısınma veya daha az soğuma demektir. Bu bir ilişki ölçüsüdür. Seçili hava durumu veya tek bir hava durumu kaynağı, sun.sun ve dış sıcaklık kaydı gerekir. 90 günle ve seçilen saklama süresiyle sınırlıdır.

## Rüzgâr etkisi

Güneş ufkun en az 6° altındayken hedefe 0,5 °C yakın, sıcaklık değişimi en çok 0,3 °C olan tam saatler kullanılır. Talep süresinin saat içindeki payı iç ve dış sıcaklık farkına bölünür. Her gece tek ağırlık alır. En az altı gece ve sakin ve rüzgârlı üçte birlik gruplar arasında en az 15 km/sa fark gerekir. Hızı en az 5 km/sa farklı gece çiftlerinin eğimlerinin ortancası kullanılır. Her 10 km/sa için sonuç tahmini sakin hava değerine göredir. Su sıcaklığı ve kullanım değişiklikleri de talebi etkileyebilir. Kombi ayarı değişmez.

## Isı talebine rağmen yavaş ısınma

Oda en az 1 °C soğukken iki saat boyunca kesintisiz ısı talebine rağmen 0,2 °C ilerleme görülmezse cihaz sayfasındaki sorun sensörü açılır. Öğrenilen bir derece süresinin yarısı daha uzunsa bu kadar beklenir. Yeni bir sıcaklık bildirimi şarttır. Isı karnesi yenilendiğinde uyarı görünür. Bildirim için sensörü bir otomasyona bağlayabilirsiniz. Kesinti, pencere, hedef değişimi ve duraklama gözlemi keser. Kesin arıza teşhisi yapılmaz.
