# Abra Kontrol — Windows sürümü

MONSTER ABRA A5 V15.4 için klavye RGB ve fan kontrol uygulaması (Linux/CachyOS sürümünün Windows'a portu).

Bu cihazda doğrulandı: ABRA A5 V15.4, ITE 8291 klavye denetleyicisi (`048d:ce00`, MI_01 arayüzü), Tongfang EC fan denetimi (`0x751`).

## Çalıştırma

1. Python 3 kurulu olmalı.
2. Masaüstünde `setup.ps1`'i sağ tık → "PowerShell ile çalıştır" ile bir kez çalıştırın (gerekli paketleri kurar, kısayol oluşturur). Ya da doğrudan `Baslat.bat`'a çift tıklayın.
3. **Abra Kontrol** kısayolundan açın.

Gerekli paketler: `customtkinter`, `pillow`, `pystray` (tepsi için). Ek sürücü gerekmez: klavye USB HID üzerinden, fan ACPI WMI (`AcpiTest_MULong`) üzerinden denetlenir.

## Arayüz (2026 / Liquid Glass esintili)

Koyu, yumuşak köşeli "cam" kartlar, yüzen kenar çubuğu, büyük tipografi ve iOS tarzı anahtarlarla yeniden tasarlandı. Çalışma mantığı (HID paketleri, EC kayıtları, animasyon formülleri, ayar şeması) önceki sürümle aynıdır.

## Özellikler

- **Klavye:** 4 bölge (Tümü + Bölge 1–4), her kanal 0–50 renk (renk önizlemesi ve HEX kodu ile), parlaklık 0–50, efektler (Statik, Gökkuşağı, Nefes alma, Dört bölge dalga) ve hız 1–10.
- **Fanlar:** Otomatik / Turbo / Boost profil kartları, sabit L1–L3 seviyeleri, CPU/GPU sıcaklığı ve fan yüzdeleri. EC kaydı `0x751`, her yazma doğrulama okumasıyla birlikte yapılır.
- **Görev çubuğu simgesi:** Yalnızca CPU sıcaklığı yazısı (kutu/simge arka planı yok), maksimum boyutta kalın dar fontla; renk sıcaklığa göre mavi/amber/mercan. Her 2 saniyede bir güncellenir. Tepsi simgesi de aynı büyük yazıyı gösterir.
- **Her zaman hatırlar:** Renkler, bölge parlaklıkları, efekt, hız, fan modu/seviyesi, açık sayfa ve animasyon durumu her değişiklikte kaydedilir; uygulama açılışta (sistemle başladığında da) son ayarları otomatik uygular.
- **Sistem ile başlat:** Kayıt defteri `HKCU\...\Run` anahtarına `--start-minimized` ile eklenir; pencere görünmeden tepside başlar, son ayarları uygular.
- Pencere kapat düğmesi uygulamayı sistem tepsisine küçültür. Tepsiden **Abra Kontrol'ü aç** / **Kapat**.
- Ayarlar `%LOCALAPPDATA%\AbraKontrol\settings.json` dosyasına kaydedilir.
- Uygulamadan tamamen çıkarken (seçenek açıksa) fan Otomatik moda döner.

## Dosyalar

| Dosya | Açıklama |
|---|---|
| `abra_control_win.py` | Ana uygulama (Python + CustomTkinter + PIL; klavye HID, fan WMI, arayüz, görev çubuğu simgesi) |
| `fan_helper.ps1` | Fan yardımcısı: ACPI WMI üzerinden EC okuma/yazma (Linux'taki `abra-control-fan` ile aynı JSON protokolü; `-Serve` kalıcı hızlı mod) |
| `setup.ps1` | Bağımlılıkları kurar, masaüstü/Başlat menüsü kısayolu oluşturur |
| `Baslat.bat` | Çift tıkla başlat |

## Notlar

- Klavye parlaklığı donanımda tek değerdir; yazılan bölgenin parlaklığı kullanılır (Linux sürücüsündeki davranışın aynısı).
- Fan işlemleri yönetici onayı gerektirmez; Windows'un ACPI WMI arayüzü kullanılır. Bilgisayar yeniden başladığında fan varsayılan (EC Otomatik) davranışa döner, uygulama açılışta kayıtlı son ayarı yeniden uygular.
- Uygulama kimliği (`Monster.AbraKontrol`) Windows görev çubuğunun canlı simgeyi göstermesi için ayarlanır.
