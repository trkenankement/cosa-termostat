# COSA Termostat

[![Tests](https://github.com/trkenankement/cosa-termostat/actions/workflows/tests.yml/badge.svg?branch=main&event=push)](https://github.com/trkenankement/cosa-termostat/actions/workflows/tests.yml)
[![Sürüm](https://img.shields.io/github/v/release/trkenankement/cosa-termostat?label=s%C3%BCr%C3%BCm)](https://github.com/trkenankement/cosa-termostat/releases/latest)
[![Marketplace](https://img.shields.io/badge/Marketplace-%C3%96zel%20depo-41BDF5.svg)](https://www.home-assistant.io/integrations/marketplace/)
[![Lisans: MIT](https://img.shields.io/badge/lisans-MIT-blue.svg)](LICENSE)

Cosa v5 termostatınızı Home Assistant üzerinden yerel ağda yönetin. Isıtma kontrolü için Cosa hesabı gerekmez. Kontrol ünitesinin saat eşitlemesi için [internet erişimi ve yerel saat seçeneklerini](docs/tamamen-yerel.md) inceleyin.

**[Wiki – Ana kullanım kılavuzu](https://github.com/trkenankement/cosa-termostat/wiki)** · **[Kurulum](docs/kurulum.md)** · **[Kullanım kılavuzu](docs/kullanim.md)** · [English](README.en.md)

## Özellikler

- **Sıcaklık ve profiller:** Hedef sıcaklığı değiştirin; Evde, Uyku, Dışarıda ve Özel profilleri arasında geçin.
- **Haftalık program:** Isıtma saatlerini telefondan ya da bilgisayardan düzenleyin. Hazır programlardan başlayın, kendi programlarınızı şablon olarak saklayın.
- **Havalandırma ve açık pencere:** Pencere açılınca ısıtma ayarladığınız süre kadar durur, sonra kaldığı yerden sürer.
- **İstatistikler:** Isıtma süresi, konfor ve geçen yılla karşılaştırma.
- **[Isı karnesi ve faturalar](docs/isi-karnesi.md):** Isınma hızı, son 5 tamamlanan ısı talebi (50 kayda kadar ayrıntı), gaz tüketiminde havanın etkisi ve yeterli veri varsa yerel ay sonu gaz/maliyet tahmini. Sabit bir saat ile öğrenilen ön ısıtma süresini programı değiştirmeden karşılaştırın.
- **[Petek suyu önerisi](docs/petek-suyu-sicakligi.md):** Havaya ve evinize göre kombi ayarı. Kombiniz Home Assistant'a bağlıysa isterseniz [kendiliğinden yazılır](docs/otomatik-yazma.md).
- **Ana ekran kartı ve termostat penceresi:** Aynı işler, Home Assistant'ın her yerinden.
- **[Otomasyonlar](docs/ornekler.md):** Termostat Home Assistant'ta olağan bir `climate` varlığıdır.

### İstatistik ekranı

Seçili dönemdeki ısı talebi, oda/hedef sıcaklığı, konfor, model tasarrufları ve yeterli kayıt varsa ısıtma karnesi ile çevrimler birlikte gösterilir. Ay sonu gaz/maliyet tahmini ve bu ayın önceki üç takvim ayıyla karşılaştırması her zaman güncel aya aittir; tarih filtresinden bağımsızdır. Eksik kayıtlarda değer uydurulmaz. [Hesaplama ve kapsam](docs/isi-karnesi.md).

## Nasıl çalışır?

```mermaid
flowchart LR
    T[Oda termostatı] <-- radyo --> U[Kombi kontrol ünitesi]
    U <-- "MQTT / TLS 8883" --> HA[Home Assistant<br/>COSA Termostat]
    U --> K[Kombi]
    U -. "internet kapalı" .-x B[(Cosa bulutu)]
```

Kontrol ünitesi normalde üreticinin sunucusuna bağlanır. COSA Termostat bu bağlantıyı Home Assistant'ın yerel adresine taşır.

- **Isıtma kararı cihazda kalır.** Home Assistant hedefi ve programı bildirir; kombiyi yine kontrol ünitesi yönetir. Termostata kaydedilen program Home Assistant kapalıyken de çalışır. Programı Home Assistant yönetiyorsa saatli geçişler için sistemin açık kalması gerekir.
- **Cihazın yazılımı değişmez.** Yalnız bağlandığı adres değişir. İstediğinizde [resmî uygulamaya dönebilirsiniz](docs/kurulum.md#resmî-uygulamaya-dönmek).
- **Resmî uygulama cihazı çevrimdışı gösterir.** Uzaktan erişim Home Assistant üzerinden olur.

## Gerekenler

- Isıtma modunda çalışan bir Cosa v5 kontrol ünitesi ve termostatı
- Sabit IP adresli bir Home Assistant (2026.12 veya üstü)
- Cihaz için 2,4 GHz Wi-Fi
- Petek suyu önerisi ve tasarruf tahmini için bir hava durumu entegrasyonu ya da dış sıcaklık sensörü

## Kurulum

1. Home Assistant'ta **Ayarlar → Marketplace → Bağlantıdan ekle** yolunu açın ve `https://github.com/trkenankement/cosa-termostat` adresini girin.
2. **COSA Termostat**’ı yükleyin, istenirse Home Assistant'ı yeniden başlatın.
3. **Ayarlar → Cihazlar ve hizmetler → Entegrasyon ekle → COSA Termostat** yolunu açın ve **Yeni ya da sıfırlanmış Cosa kur** seçeneğini seçin.
4. Aynı pencerede **Cosa'ya Wi-Fi bilgilerini gönder** adımını yapın. Pencere, Cosa bağlanınca haber verir.

Cihazınız yoksa ya da önce bakmak isterseniz üçüncü adımda **Önce simülasyonla dene (cihaz gerekmez)** seçeneğini seçin.

Ayrıntılı adımlar ve sorun giderme: [kurulum rehberi](docs/kurulum.md). Cihazın internete hiç çıkmaması için: [tamamen yerel kullanım](docs/tamamen-yerel.md).

## Belgeler

| Sayfa | Ne anlatır? |
| --- | --- |
| [Kullanım kılavuzu](docs/kullanim.md) | Panel, termostat penceresi ve kart, adım adım |
| [Kurulum ve güncelleme](docs/kurulum.md) | Kurmak, güncellemek, yedeklemek, sorun gidermek |
| [Tamamen yerel kullanım](docs/tamamen-yerel.md) | Cihazın internetini kapatmak ve saatini ayarlamak |
| [Örnekler ve otomasyonlar](docs/ornekler.md) | Yapıştırıp kullanabileceğiniz otomasyonlar |
| [Petek suyu sıcaklığı](docs/petek-suyu-sicakligi.md) | Önerinin nasıl hesaplandığı ve ayarları |
| [Kombiye otomatik yazma](docs/otomatik-yazma.md) | Ne zaman yazar, ne zaman durur |
| [Isı karnesi, gaz ve faturalar](docs/isi-karnesi.md) | Kartların nasıl hesaplandığı |
| [Isıtma performansı ve tasarruf önerileri](docs/verim-ve-tasarruf.md) | Formüller ve kaynaklar |

## Bilinmesi gerekenler

- Cosa v5 (`KKU1_230V`, yazılım 3.4.0) ile çalışır. Kontrol ünitesi ile ayrı bir termostat gerekir; tek parça 230 V modeller, klima modelleri ve başka yazılımlar denenmedi.
- Çocuk kilidi yalnız termostatın kendi menüsünden (P04) değişir; COSA Termostat durumunu gösterir.
- İstatistikler termostatın ısı istediği süreyi gösterir. Bu, brülörün yandığı süre ya da gaz tüketimi değildir.
- Tasarruf ve verim sayıları tahmindir.

## Katkı

Hata bildirmek, başka bir Cosa modelini denemek, çeviriyi düzeltmek ya da kod yazmak isterseniz hoş geldiniz. Nereden başlayacağınız [katkı rehberinde](CONTRIBUTING.md) yazar. Hata ve öneriler için [bildirim açın](https://github.com/trkenankement/cosa-termostat/issues/new/choose), güvenlik açıkları için [özel yolu](SECURITY.md) kullanın.

## Sorumluluk reddi

COSA Termostat bağımsız bir projedir; Cosa'nın ya da Nuvia'nın resmî bir ürünü değildir ve onlarla bir bağlantısı yoktur. "Cosa" ve "Nuvia" sahiplerinin markalarıdır, burada yalnız cihazı tanımlamak için geçer. Depoda üreticiye ait yazılım, sertifika, anahtar ya da logo bulunmaz.

Isıtma sisteminizde yaptığınız değişiklikler sizin sorumluluğunuzdadır ve üreticinin garanti koşullarını etkileyebilir. Kombinin ve kontrol ünitesinin kendi güvenlik düzenekleri devre dışı bırakılmaz.

## Lisans

[MIT](LICENSE)
