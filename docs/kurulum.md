# Kurulum ve güncelleme

Cosa v5 ve Home Assistant **2026.12.0 veya üzeri** gerekir.

## Başlamadan

- Home Assistant'ın yapılandırmasını içeren tam bir yedek alın. Yedek ve şifreleme anahtarı için [geri yükleme notlarına](#yedekleme-geri-yükleme-ve-adres-değişikliği) bakın.
- Modeminizde Home Assistant'ın IP adresini sabitleyin. Cosa bu adresi hatırlar.
- Cosa uygulamasındaki modu, profil sıcaklıklarını ve haftalık programı not edin.
- Isıtmanın kısa süre durması sorun olmayacak bir zaman seçin.
- Wi-Fi adınız, şifreniz ve [modemin Wi-Fi adresi](#modemin-wi-fi-adresi-bssid) yanınızda olsun.

## Paketi yüklemek

Home Assistant'ta **Ayarlar → Marketplace → Bağlantıdan ekle** yolundan `https://github.com/trkenankement/cosa-termostat` adresini girin. Tür sorulursa **Entegrasyon** seçin. Özel depo eklemek için Marketplace GitHub bağlantısı isteyebilir. COSA Termostat’ı yükleyin ve Home Assistant yeniden başlatma isterse tamamlayın. [Resmî Marketplace rehberi](https://www.home-assistant.io/integrations/marketplace/)

## Cihazsız denemek (simülasyon)

1. **Ayarlar → Cihazlar ve hizmetler → Entegrasyon ekle → COSA Termostat** yolunu açın.
2. **Önce simülasyonla dene (cihaz gerekmez)** seçeneğini seçin.

"COSA Termostat (Simülasyon)" adlı bir kayıt oluşur ve panelin başında **Simülasyon** etiketi görünür. Sahte ev ısınır, soğur ve programı izler. Değişiklikleriniz kombiye gitmez; istatistikler örnek olarak uydurulmuştur. İşiniz bitince kaydı **⋮ → Sil** ile silin.

## Cosa Local'dan geçiş

Eski `cosa_local` kurulumu bulunan evlerde **Mevcut Cosa Local kurulumundan geçiş** seçeneği bilgi verir; hiçbir kaydı veya dosyayı değiştirmez. Şimdilik otomatik geçiş desteklenmez.

- Aynı IP adresini yazmak, eski cihaz kimliği, eşleme ve bağlantı bilgilerini yeni kayda taşımaz. Yeni kurulum yeni kimlik üretir. Eski cihazın IP adresini bilmek tek başına yeterli değildir.
- Mevcut çalışan kurulumu koruyun. Eski kaydı silmeyin; Cosa'yı sıfırlamayın. Tek adreste iki entegrasyonu aynı anda çalıştırmak bağlantı çakışmasına neden olabilir. Önce tam, şifreli bir Home Assistant yedeği alın.
- Yeni bir eşlemeye geçmeyi ayrı olarak seçerseniz, olası kesinti için uygun bir zaman belirleyin. Eski entegrasyonu yalnız devre dışı bırakın (silmeyin); yeni cihazı kurup bağlantı ve ısıtma ayarlarını doğrulamadan eski kaydı kaldırmayın. Eşleme yeniden yapıldıysa eski kaydı açmak tek başına geri dönüş sağlamayabilir; yedek ve cihazın önceki bağlantı ayarları gerekir.
- Yeni kaydın varlık ve cihaz kimlikleri eski kayıttan farklı olabilir. **Ayarlar → Cihazlar ve hizmetler → Varlıklar** altında eski/yeni varlık kimliklerini karşılaştırın. Kontrol paneli kartları, otomasyon tetikleyicileri ve eylemleri, betikler, şablonlar, enerji ve geçmiş görünümlerindeki referansları tek tek kontrol edin; eski varlığı kaldırmadan önce yeni varlığın doğru cihazı yönettiğini doğrulayın. Eski geçmişin otomatik birleşmesi garanti edilmez.
- Gizli bağlantı dosyalarını elle kopyalamayın; kişisel erişim değerlerini hata bildirimlerine eklemeyin.

## Cosa'yı kurmak

1. **Ayarlar → Cihazlar ve hizmetler → Entegrasyon ekle → COSA Termostat** yolunu açın ve **Yeni ya da sıfırlanmış Cosa kur** seçeneğini seçin.
2. Home Assistant'ın IP adresini onaylayın. Cosa'nın IP adresini ve dış sıcaklık kaynağını bilmiyorsanız boş bırakın. **Gönder**'i seçince kayıt oluşur.
3. Aynı pencerede **Cosa'ya Wi-Fi bilgilerini gönder** seçeneğini seçin.
4. Kombinin yanındaki kontrol ünitesinde **Wi-Fi tuşuna** basın. Işık hızlı ve sarı yanıp sönmeye başlayınca Cosa hazırdır; başlamazsa tuşu 5 saniye basılı tutun ([resmî Cosa v5 kılavuzu](https://web-files.nuvia.com.tr/Cosa_v5_Kurulum_Kullanim_Kilavuzu.pdf), s. 26-27).
5. Wi-Fi adını, şifreyi ve modemin Wi-Fi adresini yazıp gönderin. Pencere, Cosa bağlanana kadar bekler ve bağlanınca **✓ Cosa bağlandı** yazar.

Bir şey ters giderse pencere nedenini söyler ve yazdıklarınız durur; yalnız şifreyi yeniden yazarsınız. **Daha sonra yapacağım** derseniz bağlama adımı **Yapılandır** altında sizi bekler.

Termostat kendi programını ve ayarlarını korur. Cosa hesabınız ya da konumunuz gerekmez. Termostat ile kontrol ünitesi birbirine eşli olmalıdır; üniteyi kuran kişi bunu yapmıştır.

> [!IMPORTANT]
> Cosa'nın ESPTouch kurulum yöntemi Wi-Fi şifresini kablosuz yayında şifrelemez. Kurulumu güvendiğiniz bir ortamda yapın. Ayrı bir cihaz ağı kullanıyorsanız Cosa'nın Home Assistant'a yerelden erişebildiğini doğrulayın. Entegrasyon Wi-Fi şifresini ayarlarında saklamaz. Ağ parolası değişirse Cosa'ya yeni bilgileri göndermeniz gerekir.

### Wi-Fi ağınızda gerekenler

- **Şifreleme:** WPA ya da WPA2 olmalı. Yalnız WPA3, WEP ya da kullanıcı adı isteyen kurumsal ağlara Cosa bağlanamaz.
- **2,4 GHz:** Cosa yalnız bu yayını kullanır. Modem 2,4 ve 5 GHz'i aynı adla yayınlıyorsa ve kurulum tamamlanmıyorsa 5 GHz'i kurulum bitene kadar kapatın.
- **MAC filtresi:** Açıksa Cosa'ya izin verin.
- **Kurulum yolu:** Wi-Fi'ye kontrol ünitesini bağlayın. Termostatı P08 menüsünden kendisi bağlanacak şekilde kurmayın; COSA Termostat bu düzende çalışmaz.
- **Yer:** Kontrol ünitesini kombinin gövdesinden ve başka metal yüzeylerden biraz uzağa koyun.

### Modemin Wi-Fi adresi (BSSID)

Cosa'nın bağlanacağı 2,4 GHz yayının adresidir; `aa:bb:cc:dd:ee:ff` biçiminde 12 haneden oluşur. Sırayla deneyin:

1. **Listeden seçin.** Home Assistant'ın çalıştığı makinede Wi-Fi varsa çevredeki ağlar listelenir. Kendi ağınızı seçin.
2. **Modeme bakın.** Modemin arayüzünde kablosuz ağ (2,4 GHz) sayfasında "BSSID" ya da "MAC adresi" olarak yazar.
3. **Windows bilgisayarla.** Bilgisayarı 2,4 GHz ağa bağlayın, Komut İstemi'ni açıp `netsh wlan show interfaces` yazın. "BSSID" satırındaki adrestir.
4. **Android telefonla.** Telefonu 2,4 GHz ağa bağlayın. Wi-Fi ayrıntılarında yazmıyorsa bir Wi-Fi analiz uygulaması ağların adreslerini gösterir.

Birden fazla erişim noktanız varsa kontrol ünitesine en yakın olanın adresini yazın. 2,4 GHz ve 5 GHz ağların adresleri farklıdır.

### Ağı önceden kontrol etmek

Kurulum menüsündeki **Ağımı kontrol et (kayıt oluşturmaz)** COSA Termostat’ın bu adreste çalışıp çalışamayacağını söyler. Hiçbir şey kaydetmez.

### Birden fazla Cosa

Her Cosa ayrı bir kayıttır ve Home Assistant'ın ayrı bir IP adresini ister. Kayıtlar "COSA Termostat", "COSA Termostat 2" adını alır; **⋮ → Yeniden adlandır** ile değiştirebilirsiniz.

## Bağlantıdan sonra

- Sol menüde **COSA Termostat** paneli görünür. Panel yalnız Home Assistant yöneticilerine açıktır. Nasıl kullanıldığı [kullanım kılavuzunda](kullanim.md).
- İlk oda ölçümü birkaç dakika gecikebilir; termostat pille çalışır ve seyrek bildirir.
- Küçük bir sıcaklık değişikliği yapın, termostatın ekranında gördükten sonra geri alın.
- Ardından [Cosa'nın internetini kapatın](tamamen-yerel.md).

İstatistik kaydını etkinleştirdikten sonra [akıllı ısıtmanın doğruluğunu](isi-karnesi.md#akıllı-ısıtma-doğruluğu) haftalık programla kullanabilirsiniz. Bu özellik için ek sensör veya gaz sayacı gerekmez. Ek ısı kaynağı kullanırken cihaz sayfasındaki **Öğrenmeyi duraklat** anahtarını açabilirsiniz.

Yapılandırma seçenekleri **Ayarlar → Cihazlar ve hizmetler → COSA Termostat → Yapılandır** altındadır:

| Seçenek | Ne işe yarar |
| --- | --- |
| Dış sıcaklık kaynağı | Hava durumu ya da kendi sensörünüz. Tek bir hava durumu varsa kendiliğinden kullanılır |
| Petek suyu sıcaklığı | [Öneri hesabı](petek-suyu-sicakligi.md) ve isteğe bağlı [kombiye yazma](otomatik-yazma.md) |
| Haftalık program ve manuel mod | [Programı Home Assistant yürütsün](tamamen-yerel.md#3-programı-home-assistant-yürütsün) |
| Gaz ve faturalar | [Enerji sayfasındaki gaz kaynağı](isi-karnesi.md#gaz-kaynağı) |
| İstatistik ve depolama | [Diske yazma aralığı ve saklama süresi](kullanim.md#kayıtların-saklanması) |
| Cosa'ya Wi-Fi bilgilerini gönder | İlk bağlantı; Wi-Fi ya da Home Assistant'ın adresi değişince yeniden |
| Cosa'nın bağlanmasına izin ver | Cosa bu adrese zaten yönlendirilmiş, ama bağlantısı kabul edilmiyorsa |
| Yerel ad ve saat hizmeti | Yalnız [saati Home Assistant'tan vermek](tamamen-yerel.md#2-saati-home-assistanttan-vermek) isterseniz |

## Güncelleme

1. Yapılandırmanızı yedekleyin.
2. Yeni sürümü **Ayarlar → Güncellemeler** ya da **Marketplace → COSA Termostat** üzerinden yükleyin ve Home Assistant'ı yeniden başlatın.
3. Paneli yenileyin. En altta çalışan sürüm, üstte **Bağlı** yazar; termostat kendiliğinden bağlanır.

COSA Termostat kaydını silmeyin: bağlantı, ayarlar ve istatistikler ona bağlıdır. Yenilikler [sürüm notlarında](../CHANGELOG.md) yazar.

## Yedekleme, geri yükleme ve adres değişikliği

Yedeğin Home Assistant yapılandırmasını içerdiğini ve saklandığı konumda şifreli olduğunu kontrol edin. Geri yükleme için gereken yedekleme acil durum kitini güvenli bir yerde saklayın. Home Assistant arayüzünden indirilen bir kopya şifresi çözülerek indirilebilir; `.tar` dosyasını ya da acil durum kitini destek bildirimiyle paylaşmayın. [Home Assistant yedekleri](https://www.home-assistant.io/common-tasks/general/backups/) · [Acil durum kiti](https://www.home-assistant.io/more-info/backup-emergency-kit/)

Yedeği başka bir makineye yüklerseniz ya da modem Home Assistant'a yeni bir adres verirse Onarımlar'da bir bildirim çıkar:

1. **Ayarlar → Cihazlar ve hizmetler → COSA Termostat → ⋮ → Yeniden yapılandır** adımında yeni IP adresini yazın.
2. **Yapılandır → Cosa'ya Wi-Fi bilgilerini gönder** adımını yapın; Cosa hâlâ eski adresi arar.

## Kaydı silmek

**⋮ → Sil** COSA Termostat kaydını ve kendi istatistik geçmişini kaldırır. Geçmişi saklamak için önceden panelin **İstatistik** sekmesinden CSV indirin veya yapılandırmayı yedekleyin. Home Assistant'ın Recorder geçmişi ayrı tutulur; erişim ve saklama süresi Recorder ayarlarına ve yeniden kurulan varlık kimliklerine bağlıdır.

## Sorun giderme

| Belirti | Çözüm |
| --- | --- |
| Kurulumda "8883 numaralı portu … başka bir program kullanıyor" | Aynı IP ve portu hangi hizmetin kullandığını kontrol edin. Mosquitto kullanıyorsanız durdurmadan veya portunu değiştirmeden önce ona bağlı cihazları ve otomasyonları belirleyin. COSA Termostat için ayrı bir yerel IP de kullanılabilir. |
| "Cosa yanıt vermedi" | Işığın hızlı yanıp söndüğünü, Wi-Fi adını, şifreyi ve [modemin Wi-Fi adresini](#modemin-wi-fi-adresi-bssid) kontrol edin. Modemin [Cosa'ya uygun ayarlandığından](#wi-fi-ağınızda-gerekenler) emin olun. Home Assistant kabloyla bağlıysa bazı modemler bu bilgiyi Wi-Fi'a iletmez; [bilgisayardan gönderebilirsiniz](#wi-fi-bilgilerini-bilgisayardan-göndermek). |
| "Cosa henüz bağlanmadı" | Kontrol ünitesinin elektriğini kesip verin. Cosa ve Home Assistant aynı ev ağında olmalı; misafir ağı olmaz. |
| Cosa'nın IP adresi değişti, artık bağlanmıyor | **Yapılandır → Yerel ad ve saat hizmeti** sayfasında adresi düzeltin ya da silin. |
| Cosa bağlanamıyor, günlükte "device login refused" | **Yapılandır → Cosa'nın bağlanmasına izin ver** adımını yapın ve pencereyi bağlanana kadar açık bırakın. |
| Onarımlar: "Cosa'nın yerel hizmeti çalışmıyor" | 53 (yerel ad) veya 80 (yerel saat) portu açılamıyor. **Yapılandır → Yerel ad ve saat hizmeti** sayfasında ilgili isteğe bağlı hizmeti kapatın. Home Assistant web arayüzüyle saat hizmeti aynı adres ve portu paylaşamaz. Termostat çalışır; [kendi saati veya Home Assistant programı](tamamen-yerel.md#saat) kullanılabilir. |
| Onarımlar: Cosa'nın saati yanlış ya da yok | Termostatın saatini düzeltin ya da termostatı ve kontrol ünitesini yeniden başlatın. Kalıcı çözüm için [saat seçeneklerine](tamamen-yerel.md#saat) bakın. |
| Cosa ısı istiyor ama petekler ısınmıyor | Kombi yaz modunda mı, su basıncı düşük mü, kombinin ekranında hata var mı bakın. Hepsi yolundaysa kontrol ünitesi ile kombi arasındaki kabloyu kombi servisine baktırın. |
| Termostatın kablosuz bağlantısı kesildi | Termostatın pilini ve kontrol ünitesinin elektriğini kontrol edin. Araya giren metal yüzeyler sinyali zayıflatır. |
| Petek suyu önerisi görünmüyor | **Yapılandır → Dış sıcaklık kaynağı** sayfasında "Şu anda kullanılan" satırı boşsa bir kaynak seçin. |
| Panelde ayarın doğrulanmadığı yazıyor | Termostattan onay gelmedi; COSA Termostat komutu kendiliğinden tekrarlamaz. Önce termostatın ekranına bakın, sonra paneldeki düğmeyle termostatın durumunu yeniden okutun. |

## Hata bildirmek

1. **Ayarlar → Cihazlar ve hizmetler → COSA Termostat → ⋮ → Tanılamayı indir** ile tanılama dosyasını indirin. COSA Termostat yalnız belirli durum ve sürüm alanlarını dışa aktarır. Home Assistant'ın eklediği bölümler için de paylaşmadan önce dosyanın tamamını gözden geçirin.
2. Gerekirse ayrıntılı günlüğü açın: `configuration.yaml` dosyasına ekleyip Home Assistant'ı yeniden başlatın, sorunu yeniden oluşturun, sonra **Ayarlar → Sistem → Günlükler** sayfasından ilgili satırları alın.

   ```yaml
   logger:
     default: warning
     logs:
       custom_components.cosa_termostat: debug
   ```

3. Olağan çalışma sorunları için [hata bildirimi](https://github.com/trkenankement/cosa-termostat/issues/new/choose) açın. Cihaz modeli ve sürümlerle başlayın. Gerekirse yalnız ilgili satırları ekleyin ve adres, kimlik, parola, erişim anahtarı, Wi-Fi bilgisi veya ev verilerini çıkarın. Ayrıntılı günlüğü topladıktan sonra tekrar kapatın. Güvenlik sorunları için [özel bildirim](../SECURITY.md) kullanın.

## Resmî uygulamaya dönmek

1. **Yapılandır → Yerel ad ve saat hizmeti** sayfasında iki hizmeti de kapatın.
2. Modeminizde, AdGuard Home ya da Pi-hole'da `time.nuvia.com.tr` ve `kiwi-iot.cosa.com.tr` için eklediğiniz kayıtları silin.
3. Modemde Cosa için koyduğunuz internet engelini kaldırın; IPv6 için ayrı bir kural eklediyseniz onu da.
4. Kontrol ünitesinde Wi-Fi tuşuna basın ve cihazı Cosa uygulamasıyla yeniden kurun. Sunucu adresi eski haline döner.
5. Cihaz uygulamada çevrimiçi görününce COSA Termostat kaydını [silin](#kaydı-silmek).

## İleri düzey

### Wi-Fi bilgilerini bilgisayardan göndermek

Home Assistant'ın gönderdiği bilgi Cosa'ya ulaşmıyorsa aynı Wi-Fi ağındaki bir bilgisayardan gönderebilirsiniz.

1. COSA Termostat kaydınızın 24 haneli kimliğini bulun: `.storage/cosa_termostat/<kayıt klasörü>/device.json` dosyasında `template → identity → endpoint` alanı. Dosyayı değiştirmeyin ve paylaşmayın.
2. **Yapılandır → Cosa'nın bağlanmasına izin ver** adımını onaylayın ve pencereyi açık bırakın. İzin 10 dakika sürer, pencereyi kapatınca sona erer.
3. Kontrol ünitesinde Wi-Fi tuşuna basın ve depodaki aracı çalıştırın. Şifreyi kendisi sorar:

   ```sh
   python3 tools/cosa_native_setup.py --ssid AGINIZ --bssid aa:bb:cc:dd:ee:ff \
       --local-ip BILGISAYARIN_IP --ha-ip HOME_ASSISTANT_IP --endpoint 24_HANELI_KIMLIK
   ```
