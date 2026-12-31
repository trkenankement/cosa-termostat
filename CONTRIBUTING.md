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
| `efficiency.py`, `combustion.py`, `home_report.py`, `warm_up.py`, `gas*.py` | Verim, ısı karnesi ve faturalar |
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

### Yirmi yıllık benzetim

`tests/long_history.py` uydurma bir evin yirmi yılını üretir: farklı kışlar, kayıtsız günler, bir ay eksik dış sıcaklık, ağustos tatilleri, yedinci yılda yalıtım, dokuzuncu yılda 1 °C yüksek hedef. Evin gerçek değerleri bilindiği için panelin söylediği her sayı doğrusuyla karşılaştırılır (`tests/test_long_history.py`).

1. Bir istatistik ya da gaz formülünü değiştirmeden önce `python3 -m tests.long_history` çıktısını saklayın.
2. Değişiklikten sonra yeniden çalıştırıp yılları karşılaştırın.
3. `python3 -m pytest -q tests/test_long_history.py` geçmelidir. Bir sınırı gevşetmeniz gerekiyorsa nedenini çekme isteğine yazın.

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

1. Bu depoda yalnız `main` ve `dev` uzun ömürlü dallardır. Geçici `fix/`, `feature/` veya `chore/` dallarından `dev` dalına çekme isteği açın; tamamlanınca geçici dal silinebilir.
2. Yeni sürüm için `CHANGELOG.md` başına `## Yayımlanmamış` bölümü ekleyip değişiklikleri madde madde yazın. Bu bölümde en az bir madde bulunmalıdır.
3. Yayın hazırlığı için güncel `dev` tabanlı geçici dalda `gh api --paginate "repos/trkenankement/cosa-termostat/releases?per_page=100" --jq ' .[] | select(.draft == false and .prerelease == false) | .tag_name ' | bash tools/prepare_version.sh` komutunu çalıştırın. İstanbul saat dilimine göre `2027.01`, `2027.02` vb. hazırlanır, changelog ve manifest birlikte güncellenir. Eski kararlı etiketler de sıra hesabına katılır.
4. Hazırlanan iki dosyayı test edip `dev` dalına ayrı PR ile birleştirin; korumaları atlayan otomatik push yoktur. Yayımdan önce eklenen değişiklikleri hazır başlığa yazın. `dev` dalından `main` dalına PR açıp tüm gerekli kontrolleri ve depo sahibi onayını bekleyin.

## Testler ve bağımlılıklar

- Dependabot rutin sürüm güncellemeleri için yeni dal açmaz; güvenlik güncellemeleri gerektiğinde ayrı ve gruplu çekme isteği açabilir. Rutin bağımlılık güncellemelerini `dev` üzerinde inceleyin; Home Assistant ile birlikte sabitlenen paketleri birlikte değerlendirin.
- Actions özetinde birim ve her iki Home Assistant test grubunun Python satır kapsamı ayrı gösterilir. Her tablodaki Missing sütunu o grupta çalışmayan satırları gösterir. Yüzdeleri toplamayın.
- Çekme isteklerinde, `main` gönderimlerinde ve elle çalıştırmada geçici Home Assistant, Chromium ve yapay termostat ile üç kurulum senaryosu çalışır. [Test düzeneği](tests/e2e/README.md) evdeki cihaza bağlanmaz.

## Sürüm yayımlamak

GitHub'da **Actions → Tests → Run workflow** ekranında dalı ve kanalı seçin. Her yayın için testlerin ve simülasyonun geçmesi gerekir. Birleştirme otomatik yayın oluşturmaz.

| Kanal | Dal | Sonuç |
| --- | --- | --- |
| `check` | Her iki dal | Varsayılan seçim. Yalnız test eder. |
| `beta` | `dev` | GitHub ön sürümü oluşturur. Örneğin `2027.01.0b42` içindeki 42 iş akışının çalışma numarasıdır. Beta etiketinde yalnız manifest sürümü farklıdır. `.0b` biçimi Home Assistant sürüm ayrıştırıcısında beta olarak doğru tanınır. |
| `stable` | `main` | Hazırlanan kararlı sürümü yayımlar. Örneğin `2027.01`. |

Yayın notlarına yalnız `CHANGELOG.md` dosyasındaki ilgili sürümün maddeleri eklenir. Eski commit ve katkı listeleri otomatik eklenmez. Beta, kararlı sürüm sırasını ilerletmez. Dal ilerlerse, notlar ya da sıra uyuşmazsa veya etiket varsa yayın durur. Yıl değiştiğinde bekleyen sürüm sonraki sürüm hazırlık PR'ında yeniden numaralandırılır. Etiket ve yayın adında `v` öneki kullanılmaz; eski etiketler değiştirilmez.

## Önceki sürüme dönüş

1. Güncellemeden önce Home Assistant'ın tam yedeğini alın. Döneceğiniz sürümün kayıt biçimiyle uyumluluğunu kontrol edin.
2. **Actions → Rollback package → Run workflow** ekranında `main` dalını ve istediğiniz kararlı etiketi seçin. Örneğin `2027.01` veya eski `v2026.15`. Alanı boş bırakırsanız en son kararlı sürüm gelir. Sorunlu sürüm en yenisiyse önceki etiketi açıkça girin.
3. `cosa-rollback` çıktısını indirip dış arşivi açın. İçindeki ZIP dosyasını aynı dizinde `sha256sum -c cosa-2027.01.zip.sha256` ile kontrol edin. Dosya adını etikete göre değiştirin.
4. Home Assistant'ı durdurun. Mevcut `custom_components/cosa_termostat` klasörünü yapılandırma dizini dışına yedekleyin. İç ZIP'i yapılandırma dizinine açın. Eski ve yeni dosyaları üst üste kopyalamayın.
5. Home Assistant'ı başlatıp entegrasyon sürümünü ve bağlantıyı kontrol edin. Veriler uyumsuzsa güncelleme öncesi tam yedeğe dönün. İş akışı yalnız paket üretir. Cihazı, kayıtları ve Git geçmişini değiştirmez.
