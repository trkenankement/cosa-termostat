# Kullanım kılavuzu

COSA Termostat kurulduktan sonra evde her gün kullanacağınız her şey bu sayfada. Henüz kurmadıysanız önce [kurulum rehberine](kurulum.md) bakın.

| Ne yapmak istiyorsunuz? | Nereye bakın? |
| --- | --- |
| Evi biraz ısıtmak ya da serinletmek | [Hedef sıcaklık](#hedef-sıcaklık) |
| Programı durdurup bir profil seçmek, sonra programa dönmek | [Program mı, elle mi?](#program-mı-elle-mi) |
| Pencereyi açmadan önce ısıtmayı durdurmak | [Havalandırma ve açık pencere](#havalandırma-ve-açık-pencere) |
| Isıtma saatlerini değiştirmek | [Haftalık program](#haftalık-program) |
| Ne kadar ısıttığını görmek, geçen yılla karşılaştırmak | [Geçmiş ve istatistikler](#geçmiş-ve-istatistikler) |
| Evin ısıyı nasıl tuttuğunu ve faturayı görmek | [Isı karnesi ve faturalar](#isı-karnesi-ve-faturalar) |
| Kombinin kalorifer suyunu ayarlamak | [Petek suyu sıcaklığı](#petek-suyu-sıcaklığı) |
| Termostatı ana ekrana koymak | [Ana ekran kartı](#ana-ekran-kartı) |
| Ekranda bir uyarı gördüm | [Bir mesaj görürseniz](#bir-mesaj-görürseniz) |

## Üç ekran

Üçü de aynı termostatı yönetir. Birinde yaptığınız değişiklik ötekilerde de görünür.

| Ekran | Nerede? | Ne için? |
| --- | --- | --- |
| Panel | Sol menüde **COSA Termostat** | Her şey: program, istatistikler, ayarlar |
| [Termostat penceresi](#termostat-penceresi) | Home Assistant'ta termostata dokununca | Sıcaklık, profil, havalandırma |
| [Ana ekran kartı](#ana-ekran-kartı) | Panonuza siz eklerseniz | Aynı işler, tek bakışta |

Panelin üstünde dört sekme vardır: **Genel**, **Program**, **İstatistik** ve **Cihaz**. Sağ üstteki yeşil nokta termostatın bağlı olduğunu söyler. Yanındaki yenileme düğmesi bilgileri yeniden okur, ısıtmada hiçbir şeyi değiştirmez.

## Hedef sıcaklık

**Genel** sekmesindeki kadranın ortasında hedef, altında odanın şimdiki sıcaklığı yazar. Kadrandaki küçük çizgi odanın sıcaklığını gösterir.

1. **+** ya da **−** düğmesine basın ya da kadranı sürükleyip bırakın.
2. Kısa bir an bekleyin. Art arda basarsanız yalnız son değer gönderilir.
3. Termostat onaylayınca **Cihaz değişikliği doğruladı** yazar.

Hedef 5 ile 32 °C arasında seçilebilir. Hedefi değiştirince ne olacağı kadranın altında yazar. İki durum vardır:

- **Özel profili haftalık programda kullanılmıyorsa** (çoğu evde böyledir): haftalık program durur, termostat Özel profile ve seçtiğiniz sıcaklığa geçer. Programa dönmek için **Haftalık program**'ı seçin.
- **Özel profili haftalık programda kullanılıyorsa**: o an çalışan profilin sıcaklığı kalıcı olarak değişir. Bu profili kullanan bütün saatler etkilenir, program çalışmaya devam eder.

Termostat kartı, pencere ve otomasyonlar da aynı kurala uyar.

## Program mı, elle mi?

**Genel** sekmesindeki **Nasıl ısıtsın?** bölümünde beş seçenek vardır:

| Seçenek | Ne olur? |
| --- | --- |
| **Haftalık program** | Saatlere göre kendiliğinden profil değiştirir. Şimdiki ve sonraki profil altında yazar |
| **Evde**, **Uyku**, **Dışarıda**, **Özel** | Haftalık program durur, siz değiştirene kadar o profil kalır |

- Tatile çıkarken **Dışarıda**'yı, dönünce **Haftalık program**'ı seçin.
- Haftalık programı termostat kendisi yürütür. Home Assistant kapalıyken de çalışır.
- İsterseniz programı [Home Assistant yürütür](tamamen-yerel.md#3-programı-home-assistant-yürütsün). O zaman elle seçtiğiniz profil yalnız sıradaki program saatine kadar kalır; saat ekranda yazar.

## Havalandırma ve açık pencere

**Havalandırma**, ısıtmayı kısa süre durdurur. Pencereyi açmadan önce **Genel** sekmesindeki **15 dk aç** düğmesine basın. Süre dolunca termostat eski haline kendiliğinden döner. Erken bitirmek için **Kapat**'a basın.

- Süreyi **Cihaz** sekmesinden değiştirebilirsiniz: 15, 30, 45, 60, 75 ya da 90 dakika.
- Havalandırma sırasında sıcaklık, profil ve program değiştirilemez.
- Cihazın kendi saatinden bu bağlantıda alınan, yeterince yeni ve mutlak farkı 5 dakikayı aşmayan ölçüm, yalnız havalandırmanın bitiş zamanına uygulanır. Bu, cihazın saatini değiştirmez. Fark bilinmiyorsa, daha büyükse veya başka bir bağlantıya aitse telafi yapılmaz.
- Düğmeye basılamıyorsa nedeni yanında yazar. Çoğu zaman **Cihaz** sekmesinde **Açık pencere algılama**'yı açmak yeter.

**Açık pencere algılama** açıksa, pencereyi haber vermeden açtığınızda termostat bunu kendisi fark edip ısıtmayı durdurur. Isıtma, aynı havalandırma süresi dolunca kaldığı yerden devam eder; pencereyi daha önce kapatsanız da beklemesi gerekebilir. Süreyi uzun seçtiyseniz bunu aklınızda tutun.

**Sıradaki program değişimi** ve **Havalandırma bitişi** ayrı birer sensördür; otomasyonlarda kullanabilirsiniz.

## Isıtma termostattan kapatılırsa

Isıtmayı termostatın üzerinden kapattığınızda panel, kart ve termostat varlığı **Kapalı** gösterir. Home Assistant ısıtmayı kendiliğinden açmaz; haftalık programı Home Assistant yürütüyor olsa da bekler. Elektrik kesilip gelse de program ısıtmayı başlatmaz. Açmak için haftalık programı ya da bir profili seçin; Home Assistant'ın kendi **Isıt** düğmesi haftalık programa döner.

- Home Assistant'tan kapatma düğmesi yoktur. Daha az ısıtmak için **Dışarıda**'yı seçin.
- Kapalı geçen süre istatistiklere eklenmez.
- Termostatta **Turbo** çalışırken durum görünür, ayarlar Turbo bitince açılır.

## Haftalık program

Program, haftanın her gününü 15 dakikalık adımlarla dört profile böler. Her renk bir profildir: **Evde**, **Uyku**, **Dışarıda**, **Özel**.

### Telefonda

1. **Program** sekmesinde değiştireceğiniz güne dokunun. O günün saatleri altta açılır.
2. Değiştireceğiniz satıra dokunup başlangıcı, bitişi ya da profili seçin.
3. Yeni bir saat eklemek için **+ Aralık ekle**'yi açın. Birden fazla günü birlikte seçebilirsiniz.
4. Günü çoğaltmak için **Başka günlere kopyala**'yı açın, günleri seçip **Kopyala**'ya basın.
5. Alttaki **Kaydet**'e basın.

### Bilgisayarda

Çizelgede fareyle saatleri sürükleyip seçin, sonra profili seçin. **Hafta içini seç** ve **Hafta sonunu seç** düğmeleri günleri topluca seçer. Telefondaki günlük liste burada da vardır.

### Oda ne zaman ısınır?

Haftalık programın altında, sıradaki sıcaklık artışından sonra odanın hedefe yaklaşık ne zaman ulaşacağı ve o saatte sıcak olması için ne zaman başlamak gerektiği yazar. Son 90 günde ölçülmüş en az üç ısınma gerekir. Yalnız bilgidir, programı değiştirmez; kaydedilmemiş taslak varken görünmez.

### Kaydetmek

- Yaptığınız değişiklikler önce **taslaktır**. **Kaydet**'e basana kadar termostata hiçbir şey gitmez.
- Altta neyin değiştiği yazar. **Geri al** son adımı, **Vazgeç** bütün değişiklikleri geri alır.
- Taslak, başka sayfaya geçseniz ya da Home Assistant yeniden başlasa da durur.
- Kaydedince programın tamamı tek seferde gider. Ya hepsi kaydedilir ya da hiçbiri; yarım program kalmaz.
- Siz kaydederken program termostatta da değişmişse ekran uyarır ve hangisinin kalacağını sorar.

### Profil sıcaklıkları

**Program** sekmesinde çizelgenin altındaki profile dokunun, **+** ve **−** ile sıcaklığını değiştirin. O rengi kullanan bütün saatler etkilenir. Bu değişiklik **Kaydet** beklemez, doğrudan termostata gider.

### Termostattaki hazır programlar

Termostatın P02 menüsünden hazır bir program seçtiyseniz panel onu gösterir, ama düzenlemez. Sıcaklık, profil ve havalandırma çalışmaya devam eder. Programı Home Assistant yürütüyorsa hazır programa karışmaz. Burada düzenlemek için P02 menüsünden kendi programınızı seçin.

### Hazır programlar

**Hazır programlar** bölümünde dört örnek vardır: **Mesai düzeni**, **Evden çalışma**, **Erken mesai**, **Akşam mesaisi**. **Uygula** yalnız taslağı değiştirir; sonra **Kaydet**'e basın.

Kendi programınızı da **Şu anki programı şablon olarak kaydet** ile saklayabilirsiniz, örneğin "Yaz" ve "Kış". En çok 20 tane saklanır. Şablonlar Home Assistant'ta durur; COSA Termostat kaydını silerseniz onlar da silinir.

## Geçmiş ve istatistikler

**İstatistik** sekmesinin üstünden dönemi seçin: **Gün**, **Hafta**, **Ay**, **Yıl** veya **Özel**. Önceki ve sonraki oklar takvim dönemini değiştirir. Hafta pazartesi başlar; ay ve yıl takvime göre hesaplanır. Devam eden dönem yalnız bugüne kadar olan kayıtları kapsar. Gün saatlik, hafta ve ay günlük, yıl aylık gösterilir. Gün, hafta, ay ya da yıl seçiminiz aynı tarayıcıda hatırlanır; sayfa her açılışta içinde bulunulan dönemi gösterir.

| Bölüm | Ne söyler? |
| --- | --- |
| **Isıtma süresi** | Termostatın ısı istediği süre. Brülörün yandığı süre ya da gaz tüketimi değildir |
| **Konfor** | Odanın yeterince sıcak olduğu süre: hedefte, üstünde ya da en çok seçtiğiniz fark kadar altında. Dışarıda profili ve havalandırma sayılmaz |
| **Tasarruf tahmini** | Kombinin tahmini verimi, odayı 1 °C düşürmenin ve programın kazancı. [Hesaptır](verim-ve-tasarruf.md), sayaç ölçümü değildir |
| **Ayrıntılar** | Dönemin ne kadarının kayıtlı olduğu |

- **Yıl** görünümünde içinde bulunduğunuz yıl, geçen yılla ay ay karşılaştırılır: günde ortalama ısıtma, dış sıcaklık ve oda. Süren ay, geçen yılın aynı gününe kadar olan kısmıyla karşılaştırılır.
- **Özel** bölümünde başlangıç ve bitiş seçilir; bir seferde en çok 3 yıl gösterilir. Daha eski kayıtlar silinmez, başka bir aralıkla açılır.
- Yeterli kayıt yoksa sayı yerine neyin eksik olduğu yazar. İlk günlerde bu normaldir.
- En altta seçili dönemi CSV olarak indirebilir ya da bütün kayıtları silebilirsiniz. Silmek geri alınamaz; petek suyu için öğrenilenler korunur.

### Ana ekranda ayrı özet değerleri

İstatistikler için yeni bir veritabanı, yardımcı, otomasyon veya ölçüm oluşturulmaz. Aşağıdaki beş isteğe bağlı sensör mevcut COSA saatlik istatistiklerini dakikada bir okur:

- **Bugünkü ısıtma talep süresi** ve **Bu ayki ısıtma talep süresi**: Home Assistant'ın zaman dilimindeki takvim günü/ayı içinde ölçülen talep saniyeleridir, gerçek brülör çalışma süresi değildir.
- **Bugünkü ısıtma talebi başlangıç sayısı**: Takvim gününde gözlenen kapalı → açık ısıtma talebi geçişlerinin sayısıdır. Brülör ateşleme sayısı değildir; bağlantı kesilmeden önce kapalı, bağlantı gelince açıksa ısıtma arada başlamıştır ve bir başlangıç sayılır.
- **Bugünkü ortalama ısıtma talebi çevrim süresi**: Bugünkü ısıtma talep süresinin çevrim sayısına bölümüdür. Alt ya da üst süre sınırı yoktur; bir dakikalık tek çalışma da bir dakika olarak görünür. Brülör yanma süresi değildir.
  - Kısa ya da uzun bir kesintiden önce ve sonra ısıtma açıksa aynı çevrim sürer. Görülmeyen süre eklenmez. Home Assistant'ın yeniden başlaması da böyledir.
  - Gece yarısını aşan ısıtma yeni günde de bir çevrim sayılır ve yalnız o güne düşen süresiyle hesaba girer. Başlangıç sayısını artırmaz.
  - Süren çevrim, ancak öbürlerinin ortalamasını aşınca hesaba girer. Böylece yeni bir ısıtma başladığında ortalama birden düşmez.
- **Son 24 saat ortalama oda sıcaklığı**: Ölçülen süreye göre ağırlıklı ortalamadır. Saatlik kayıtların kapsamı nedeniyle 24 saat penceresinin başlangıcındaki kısmi saat dahil edilmez; eksik ölçüm tahmin edilmez.

Normal yeniden başlatmada mevcut istatistiklerden hesaplanır. Kayıtlı veri yoksa sensör "Bilinmiyor" gösterir; gerçekten ölçülen sıfır ısıtma talebi ise 0'dır. Kesinti süresi, kaybolmuş ölçümler veya silinmiş geçmiş uydurulmaz.

Beş sensör varsayılan olarak kapalıdır: **Ayarlar → Cihazlar ve hizmetler → COSA Termostat → Cihaz → Varlıklar** bölümünde istediklerinizi etkinleştirip ayrı ayrı panonuza ekleyin. Home Assistant'ın kendi Recorder geçmişi etkin sensörlerin durumlarını kaydedebilir. Sensörlerde uzun vadeli istatistik sınıfı yoktur; ham durum geçmişini de istemiyorsanız Recorder yapılandırmanızın mevcut include/exclude kurallarına bu beş gerçek varlık kimliğini dahil etmeyecek şekilde ayarlayın ([Recorder belgeleri](https://www.home-assistant.io/integrations/recorder/#configure-filter)). Entegrasyon Recorder ayarlarını kendiliğinden değiştirmez. Mevcut Recorder yapılandırmasına, gerçek varlık kimliklerinizi kullanarak örneğin şunları ekleyebilirsiniz (ayrı bir ikinci `recorder:` bölümü oluşturmayın):

```yaml
recorder:
  exclude:
    entities:
      - sensor.cosa_termostat_bugunku_isitma_talep_suresi
      - sensor.cosa_termostat_bu_ayki_isitma_talep_suresi
      - sensor.cosa_termostat_son_24_saat_ortalama_oda_sicakligi
      - sensor.cosa_termostat_bugunku_isitma_talebi_baslangic_sayisi
      - sensor.cosa_termostat_bugunku_ortalama_isitma_talebi_cevrim_suresi
```

Bu kimlikler örnektir. Mevcut yapılandırmanız bir varlık listesini (`include`) kullanıyorsa bu beş varlığı o listeye eklememek de yeterlidir.

### Isı karnesi ve faturalar

Aynı sekmenin altındaki iki bölüm yalnız bilgi verir, termostata komut göndermez.

| Ne yazar? | Ne demek? | Ne gerekir? |
| --- | --- | --- |
| **1 °C soğuma süresi** | Isıtma kapalıyken odanın 1 °C soğuması ne kadar sürer. Uzun olması iyidir | 12 saat ısıtmasız kayıt |
| **1 °C ısınma süresi** | Isıtma çalışırken evin 1 °C ısınması ne kadar sürer. Kısa olması iyidir | 3 ısınma |
| **Isınma tahmininin hatası** | Tahmin edilen ısınma süresinin gerçekten ortalama ne kadar saptığı | Haftalık program ve son 90 günde 10 tahmin |
| **Isıtma çevrimleri** | Seçili dönemin son beş çevrimi: süresi, oda sıcaklığı ve eksikse nedeni | İstatistik kaydı |
| **Hava 1 °C soğuyunca ek gaz** | Dışarısı 1 °C soğudukça giden ek gaz | Gaz kaynağı ve dış sıcaklık kaydı |
| **Gaz ve faturalar** | Son dönemin öncekiyle farkı. **Havanın etkisi** soğuktan ya da ılıktan gelen kısımdır; **Kalan fark** oda sıcaklığı, program, misafir gibi geri kalan her şeydir | Gaz kaynağı |

Faturalarınız ya da sayacınız Home Assistant'ın **Enerji** sayfasındaysa buraya kendiliğinden gelir. m³ de kWh de olur. Yeterli gaz ve sıcaklık geçmişinde ay sonu gaz ve maliyet tahmini görünür; kaydedilen ve modellenen tüketim ayrıdır. Ayrıntısı: [ısı karnesi](isi-karnesi.md).

### Kayıtların saklanması

Kayıtları Home Assistant kendi içinde saklar. Bir yıl yaklaşık 1,5 MB yer tutar. Ayarları **Yapılandır → İstatistik ve depolama** sayfasındadır:

| Ayar | Seçenekler | Başlangıçta |
| --- | --- | --- |
| İstatistik topla | Açık / kapalı | Açık |
| Dış sıcaklığı da kaydet | Açık / kapalı | Açık |
| Diske yazma aralığı | 15, 30, 60, 120 dakika | 15 dakika |
| Saklama süresi | 7, 30, 90, 180 gün, sınırsız | Sınırsız |

- Diske yazma aralığı ölçüm sıklığını değiştirmez. Gözlemler bellekte birikir; normal kapanışta bekleyen kayıtlar yazılır. Ani kesintide son başarılı yazımdan beri biriken ölçümler (normal koşullarda yaklaşık seçilen aralık kadar) kaybolabilir. Disk yazma hatası veya gecikme varsa kayıp daha fazla olabilir.
- Saklama süresini kısaltırsanız eski kayıtlar silinir. Önce hangi tarihten öncesinin silineceği yazar ve onayınız istenir.
- Dış sıcaklık kaydını kapatırsanız tasarruf tahmini için kayıt birikmez.
- Kaydı Home Assistant'tan silerseniz istatistikler de silinir.

## Petek suyu sıcaklığı

Petek suyu sıcaklığı, kombinin panelinden ayarladığınız kalorifer suyu sıcaklığıdır. Hava ılıkken düşük tutmak yoğuşmalı kombide gaz kazandırır. COSA Termostat havaya ve evinize göre bir değer önerir; öneri **Cihaz** sekmesindedir.

1. Kombinin panelinde ayarlı değere bakın ve **+** / **−** ile **Kombide** alanına yazın.
2. Panel ne yapacağınızı söyler: **çıkarın**, **düşürebilirsiniz** ya da **yeterli**.
3. Kombide değiştirdikten sonra **Öneriyi kombiye girdim** düğmesine basın. Bu yalnız not alır, kombiye bir şey göndermez.

Öneri haftalıktır, her gün bakmanız gerekmez. Kendi değerinizi kullanmak isterseniz **Sabit tut**'u seçin; panel o değerin yetip yetmediğini söyler.

Kombiniz Home Assistant'a ayrıca bağlıysa değer [kendiliğinden yazılabilir](otomatik-yazma.md). Öneri için bir dış sıcaklık kaynağı gerekir: **Yapılandır → Dış sıcaklık kaynağı**. Hesabın ayrıntısı: [petek suyu sıcaklığı](petek-suyu-sicakligi.md).

## Cihaz sekmesi

| Ayar | Ne yapar? |
| --- | --- |
| **Açık pencere algılama** | Pencere açılınca ısıtmayı havalandırma süresi kadar durdurur. Havalandırma düğmesi için de açık olmalıdır |
| **Havalandırma süresi** | Havalandırma düğmesinde ve açık pencere algılanınca ısıtmanın duracağı süre |
| **Isıtma aralığı** (simülasyonda görünmez) | Oda hedefin ne kadar altına inince başlasın, ne kadar üstüne çıkınca dursun. Dar aralık odayı sabit tutar ama kombi sık çalışır |
| **+ ve − adımı** | Düğmelerin adımı: 0,1, 0,2, 0,5 ya da 1 °C. Yalnız kullandığınız tarayıcıda geçerlidir |

**Durum** bölümünde bağlantı, güç kaynağı, pil yüzdesi, sinyal, açık pencere ve çocuk kilidi yazar. Çocuk kilidi yalnız termostatın kendi menüsünden (P04) değişir. Pil yüzdesini termostat seyrek yollar; yenisi gelene kadar son bilinen değer yazar.

## Termostat penceresi

Home Assistant'ın herhangi bir yerinde Cosa termostatına dokununca açılır. Üstteki kapatma, geçmiş, ayar ve menü düğmeleri Home Assistant'ındır.

| Ne yaparsanız? | Ne olur? |
| --- | --- |
| Kadranı sürükleme | Bırakınca gönderilir |
| **−** ve **+** | 0,5 °C değiştirir; son basıştan yaklaşık 1 saniye sonra gönderilir |
| **Program** | Haftalık programa döner |
| **Evde**, **Uyku**, **Dışarıda**, **Özel** | O profil elle seçilir |
| **Havalandır** | Isıtmayı ayarlı süre kadar durdurur; düğme "bitir" olur |
| Program şeridi ya da "paneli aç" | Pencere kapanır, panel açılır |

Soluk görünen sayı, termostatın henüz onaylamadığı hedeftir. 15 saniyede onay gelmezse eski değer geri gelir; komut yeniden gönderilmez. Termostata ulaşılamıyorsa Home Assistant'ın kendi penceresi açılır.

## Ana ekran kartı

1. Panonuzda **Düzenle → Kart ekle** deyin.
2. Listeden **COSA Termostat**’ı seçin. Ayrıca bir şey kurmak gerekmez.
3. Boyunu seçin: **Büyük** kart programı, sıradaki değişimi, hedefi, profilleri ve havalandırmayı gösterir. **Küçük** kart tek satırdır.

Düğmeler penceredekiyle aynı çalışır. Sıcaklığa ya da program şeridine dokununca panel açılır. Kart kendiliğinden eklenmez ve öteki kartlarınıza dokunmaz.

## Kimler kullanabilir

| | Yönetici | Diğer kullanıcılar |
| --- | --- | --- |
| Panel | Evet | Hayır |
| Pencere ve kart | Evet | Evet, panoya ve termostata erişimleri varsa |
| Program şeridi ve bugünkü ısıtma süresi | Evet | Hayır |

Program evde olmadığınız saatleri ele verdiği için yalnız yöneticilere gösterilir.

## Kesintilerde ne olur?

| Ne kesildi? | Isıtma | COSA Termostat |
| --- | --- | --- |
| Home Assistant kapalı | Termostat kendi programıyla sürdürür | Açılınca kendiliğinden bağlanır |
| İnternet | Etkilenmez | Çalışır. Hava durumu internetten geliyorsa öneri son hesapta kalır |
| Wi-Fi | Termostat kendi programıyla sürdürür | Bağlantı gelince kendiliğinden bağlanır |

Programı Home Assistant yürütüyorsa, o kapalıyken program ilerlemez ve son profil kalır. Kesinti sırasında geçen süre istatistiklere eklenmez.

## Bir mesaj görürseniz

| Mesaj | Ne yapmalı? |
| --- | --- |
| **Son ayar doğrulanmadı** | Termostattan onay gelmedi; ayarlar kısa süre kilitlenir. Bekleyin ya da **Termostattan doğrula**'ya basın. Komut kendiliğinden yeniden gönderilmez |
| **… uygulanmadı** | Ekrandaki değer termostatın şimdiki durumudur. İsterseniz yeniden deneyin |
| **Termostata ulaşılamıyor** | Kontrol ünitesinin elektriğini ve Wi-Fi'ı kontrol edin. Bağlanınca sayfa kendiliğinden açılır |
| **Termostatın bağlanması bekleniyor** | Daha önce bağlanmış cihaz için yeniden kurulum gerekmez; kontrol ünitesinin elektriğini ve Wi-Fi bağlantısını kontrol edin |
| **Termostat bağlandı, bilgileri bekleniyor** | Birkaç dakika bekleyin. Sürerse termostatın pilini kontrol edin |
| **Termostat ile kontrol ünitesi arasındaki bağlantı kesildi** | İki cihazın gücünü, termostatın pilini kontrol edin. Kontrol ünitesini metal yüzeylerden uzaklaştırın |
| **Açık pencere algılandı, ısıtma durdu** | Pencereyi kapatın. Isıtma, havalandırma süresi dolunca kendiliğinden sürer |
| **Isıtma kapalı** | Isıtma termostattan kapatılmış. Açmak için haftalık programı ya da bir profili seçin |
| **Kaydedilmemiş taslağınız geri yüklendi** | Program değişikliğiniz duruyor. **Kaydet**'e basın ya da **Vazgeç** deyin |
| **Öneri için dış sıcaklık gerekiyor** | **Yapılandır → Dış sıcaklık kaynağı** sayfasında bir kaynak seçin |
| Home Assistant'ın **Onarımlar** sayfasında bir bildirim | Bildirimi açın; nedeni ve yapılacaklar içinde yazar |

Pencere boş görünüyorsa ya da kart listede yoksa sayfayı yenileyin; mobil uygulamada uygulamayı kapatıp açın. Bağlantı ve kurulum sorunları: [sorun giderme](kurulum.md#sorun-giderme).

## Güncelleme ve yedek

Yeni sürüm **Ayarlar → Güncellemeler** altında görünür. Yükleyin, Home Assistant'ı yeniden başlatın, sonra sayfayı yenileyin. Panelin en altında çalışan sürüm yazar. Program, ayarlar ve istatistikler yerinde kalır.

Home Assistant yedeği COSA Termostat’ın ayarlarını ve istatistiklerini de içerir. Adım adım: [güncelleme](kurulum.md#güncelleme) ve [yedekleme](kurulum.md#yedekleme-geri-yükleme-ve-adres-değişikliği).

## Daha fazlası

- [Kombi çalışmıyorsa](kurulum.md#sorun-giderme) bakılacak yerler.
- [Hazır otomasyonlar](ornekler.md): evde kimse yokken, iki saat daha ısıtmak, açık kalan pencere, kopan bağlantı.
- [Cosa'nın internetini kapatmak](tamamen-yerel.md) ve saat seçenekleri.
- [Bütün ayar sayfaları](kurulum.md#bağlantıdan-sonra).
