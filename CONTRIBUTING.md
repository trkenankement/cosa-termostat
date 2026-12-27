# Katkı rehberi

COSA Termostat'e katkıda bulunmak isteyen herkes hoş geldi. Kod yazmanız gerekmez.

| Ne yapabilirsiniz? | Nasıl? |
| --- | --- |
| Hata bildirmek | [Bildirim açın](https://github.com/trkenankement/cosa-termostat/issues/new/choose); form ne yazacağınızı sorar |
| Fikir vermek | Aynı yerden, ne yapmak istediğinizi anlatarak |
| Başka bir Cosa modelini denemek | Modeli, yazılım sürümünü ve gördüklerinizi bildirim olarak yazın |
| Metin ya da çeviri düzeltmek | [Metinler](#metinler) bölümüne bakın |
| Kod yazmak | Aşağıdan devam edin |

Bir şey paylaşmadan önce adresleri, seri numaralarını, kimlikleri, parolaları ve ev bilgilerini çıkarın. Güvenlik açıklarını [özel yoldan bildirin](SECURITY.md).

## Kod göndermek

1. Depoyu çatallayın (fork) ve bir dal açın.
2. Büyük bir değişiklikse önce bir bildirim açıp konuşalım; boşuna uğraşmayın.
3. Değişikliği ve testini yazın, aşağıdaki testleri çalıştırın.
4. Çekme isteği (pull request) açın: neyi, neden değiştirdiğinizi birkaç cümleyle anlatın. Görünüm değiştiyse ekran görüntüsü ekleyin.

Geliştirmek için Cosa cihazı gerekmez; entegrasyonun içindeki simülasyon ve testlerdeki yapay termostat yeter.

## Kodun haritası

Entegrasyon `custom_components/cosa_termostat/` klasöründedir.

| Yer | İçerik |
| --- | --- |
| `protocol_core/` | Cihazla konuşma: MQTT, eşleşme, komutlar ve onayları. Home Assistant'a bağlı değildir. |
| `ha_runtime.py`, `device_store.py` | Bir Cosa'nın çalışması ve kalıcı kaydı |
| `config_flow.py`, `flow_options.py`, `repairs.py` | Kurulum, **Yapılandır** ve Onarımlar pencereleri |
| `climate.py`, `sensor.py`, … | Home Assistant varlıkları |
| `local_control.py` | Programı Home Assistant'ın yürütmesi |
| `flow.py`, `flow_ha.py` | Petek suyu önerisi ve kombiye yazma |
| `statistics*.py` | İstatistiklerin toplanması ve saklanması |
| `efficiency.py`, `combustion.py`, `home_report.py`, `gas*.py` | Verim, ısı karnesi ve faturalar |
| `panel.py`, `control_panel.py` | Panelin sunucu tarafı |
| `frontend/` | Panel, termostat penceresi ve kart. Derleme adımı yoktur; dosyalar olduğu gibi yüklenir |

Panelde `panel.js` sayfayı ve okumaları yönetir, her sekmenin bir `tab-*.js` dosyası vardır. Metinler `texts.js`, görünüm `styles*.js` içindedir. Cihaza giden komutlar `commands.js` üzerinden tek tek gönderilir.

## Testler

Testler gerçek cihaza ya da buluta bağlanmaz. Linux ve macOS içindir; Windows'ta WSL kullanın.

```sh
# Birim testleri ve biçim denetimi (Python 3.13 veya üstü)
python3 -m pip install -r requirements_test.txt
ruff check . && ruff format --check .
python3 -m pytest -q tests --ignore=tests/ha --ignore=tests/browser

# Home Assistant içinde (Python 3.14.2 veya üstü, ayrı bir ortam)
python3 -m pip install --no-deps -r requirements_test_ha_harness.txt
python3 -m pip install -r requirements_test_ha.txt
python3 -m pytest -q tests/ha

# Panelin tarayıcı testleri
python3 -m pip install -r requirements_test_browser.txt
python3 -m playwright install chromium
python3 -m pytest -q tests/browser
```

- Tarayıcı testleri kurulu başka bir Chromium ile de çalışır: `COSA_TEST_CHROMIUM=/yol/chrome`.
- Gerçek bir Home Assistant, yapay bir termostat ve tarayıcıyla çalışan uçtan uca testler: [tests/e2e](tests/e2e/README.md).
- Çekme isteklerinde aynı testleri GitHub da çalıştırır; Home Assistant testleri hem en düşük desteklenen hem de güncel sürümle yapılır.

## Kod kuralları

- **Okunur yazın.** Kısa işlevler, satırda tek ifade, anlamı belli adlar. Yorum yalnız nedeni açıklar. Biçimi `ruff format` belirler.
- **Davranışı değiştiren her istek bir test ekler.** Test, değişiklik olmadan başarısız olmalıdır.
- **Cihaza yazılan her komut geri okunarak doğrulanır.** Doğrulanamayan komut kendiliğinden tekrarlanmaz.
- **Bulut yok.** Entegrasyon ev ağının dışına istek göndermez.
- **Kayıtlı veriler korunur.** Saklanan ayar ya da istatistiklerin biçimini değiştiren istek, var olan kaydı okumaya devam eder ve bunu test eder.

## Metinler

Kullanıcının gördüğü her metin Türkçe ve İngilizce yazılır:

- Pencereler ve bildirimler: `strings.json` ve `translations/`
- Panel ve kart: `frontend/texts.js` içinde `[Türkçe, İngilizce]` çiftleri

Türkçe metin "siz" der ve teknik sözcük kullanmaz. Eksik çeviriyi testler yakalar.

## Geliştirme ve sürüm hazırlığı

1. Özellikleri ayrı dallarda geliştirip çekme isteğiyle `dev` dalında toplayın.
2. Yeni sürüm için `CHANGELOG.md` başına `## Yayımlanmamış` bölümü ekleyip değişiklikleri madde madde yazın. Bu bölümde en az bir madde bulunmalıdır.
3. `dev` dalına gönderim yapıldığında Tests iş akışı İstanbul yılı ve o yıl yayımlanan en büyük sıra numarasını kullanarak sonraki sürümü hesaplar. Hem ilk başlığı hem `manifest.json` sürümünü günceller. Örneğin 2026.1 sonrasında 2026.2, yeni yılda 2027.1 gelir.
4. Otomatik işlem bitince güncel `dev` dalını alın. Yayımdan önce eklenen değişiklikleri hazırlanan başlığa yazın. Yeni bir başlık açmayın. `dev` dalından `main` dalına çekme isteği açıp son sürümdeki kontrollerin geçmesini bekleyin. Birleştirmede geçmişi korumak için merge commit kullanın.

## Sürüm yayımlamak

Depo sahibi GitHub'da **Actions → Tests → Run workflow** ile `main` dalını seçer. Sürüm numarası dosyadan okunur. Birleştirme tek başına yayın oluşturmaz.

Testler başarısızsa, ana dal ilerlediyse, sürüm sırası veya notları uyuşmuyorsa ya da etiket varsa yayın durur. Başarılı yayında etiketin başına `v` eklenir. Yıl değiştiyse henüz yayımlanmayan sürüm, sonraki `dev` gönderiminde yeni yıl için yeniden numaralandırılır.
