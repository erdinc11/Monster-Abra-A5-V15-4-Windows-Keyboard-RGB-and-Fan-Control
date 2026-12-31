<p align="center">
  <img src="assets/hero.png" alt="Abra Kontrol — MONSTER ABRA A5 V15.4 için Windows klavye RGB ve fan kontrol uygulaması" width="100%">
</p>

<p align="center">
  <a href="#kurulum"><img src="https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0078D4?logo=windows&logoColor=white" alt="Platform"></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/UI-CustomTkinter-0A84FF" alt="Arayüz">
  <img src="https://img.shields.io/badge/cihaz-Monster%20Abra%20A5%20V15.4-FF9F0A" alt="Cihaz">
  <img src="https://img.shields.io/badge/lisans-MIT-30D158" alt="Lisans">
</p>

# Abra Kontrol — Windows

**MONSTER ABRA A5 V15.4** için **klavye RGB** ve **fan kontrol** uygulaması. CachyOS/Linux sürümünün Windows'a portudur; ek sürücü veya yönetici izni gerektirmez, Windows'un kendi USB HID ve ACPI WMI arayüzlerini kullanır.

2026 tasarım dili esintili (Liquid Glass) koyu arayüz: yüzen kenar çubuğu, yumuşak köşeli kartlar, büyük tipografi, iOS tarzı anahtarlar. Görev çubuğu ve tepsi simgesi **sadece CPU sıcaklık yazısını** gösterir ve her 2 saniyede güncellenir.

## 📸 Ekran Görüntüleri

| Klavye | Fanlar |
| :---: | :---: |
| <img src="assets/screenshots/keyboard.png" alt="Klavye sayfası: 4 bölge RGB, renk, parlaklık, efekt ve seçenekler" width="100%"> | <img src="assets/screenshots/fans.png" alt="Fanlar sayfası: Otomatik/Turbo/Boost, sabit L1-L3 ve anlık sıcaklık/hız değerleri" width="100%"> |
| 4 bölge RGB, renk önizlemesi, parlaklık, efektler, animasyon ve seçenekler | Otomatik / Turbo / Boost kartları, sabit L1–L3, canlı sıcaklık ve fan yüzdeleri |

## ✨ Özellikler

- **Klavye RGB:** 4 bölge (Tümü + Bölge 1–4), her kanal için 0–50 renk seçimi, canlı renk önizlemesi ve HEX kodu, 0–50 parlaklık.
- **Animasyonlar:** Statik renk, Gökkuşağı, Nefes alma ve Dört bölge dalga; 1–10 hız ayarı. Kapalıyken bile son animasyon tercihi hatırlanır.
- **Fan kontrolü:** Otomatik, Turbo ve Boost profilleri; bu cihazda doğrulanan sabit **L1–L3** seviyeleri. Her yazma EC'den geri okunarak doğrulanır.
- **Canlı izleme:** CPU/GPU sıcaklığı ve CPU/GPU fan yüzdeleri; otomatik profilde yanıt gecikmesi olmadan güncellenir.
- **Görev çubuğu & tepsi simgesi:** CPU sıcaklığı yalnızca yazı olarak, maksimum boyutta ve kalın dar fontla gösterilir. Renk sıcaklığa göre değişir (mavi → amber → mercan), her 2 saniyede bir güncellenir.
- **Her zaman hatırlar:** Renkler, bölge parlaklıkları, efekt, hız, fan modu/seviyesi, açık sayfa ve animasyon durumu her değişiklikte kaydedilir; uygulama açılışta **son ayarları otomatik uygular**.
- **Sistem ile başlat:** Oturum açılışında pencere görünmeden tepside başlar ve son ayarları uygular. Kayıt defteri girişi uygulama açılışında kendini kontrol eder.
- **Tepsi:** Kapat düğmesi uygulamayı tepsiye küçültür; tepsideki sağ tık menüsünden pencereyi geri açabilir veya tamamen çıkabilirsiniz.
- **Çıkışta güvenli dönüş:** İsteğe bağlı olarak uygulamadan çıkarken fan Otomatik moda döndürülür (varsayılan açık).
- **Bağımsız çalışma:** Ek kernel sürücüsü, DLL veya yönetici yetkisi gerekmez; PowerShell penceresi hiçbir zaman görünmez.

## 🖥️ Görev Çubuğu ve Tepsi Sıcaklık Simgesi

<p align="center">
  <img src="assets/temperature-icon.png" alt="Sıcaklık simgesi: yalnızca yazı, maksimum boyut, serin mavi / ılık amber / sıcak mercan" width="100%">
</p>

- Simgede kutu, arka plan veya logo yoktur; **yalnızca sıcaklık yazısı** (ör. `73°`) bulunur.
- Yazı simgeyi dolduracak şekilde **maksimum boyutta** seçilir: Bahnschrift Bold Condensed (yoksa Segoe UI Bold), sağ üstte küçük `°` işareti.
- Renk aralıkları: **< 65 °C mavi**, **65–84 °C amber**, **≥ 85 °C mercan**. Açık ve koyu görev çubuklarında okunabilirlik için ince koyu kontur kullanılır.
- `_icon_tick` zamanlayıcısı ve fan durum yoklaması **2 saniyede bir** çalışır; görev çubuğu düğmesi, başlık çubuğu ve tepsi simgesi aynı anda güncellenir.

## 🚀 Kurulum

**Gereksinimler:** Windows 10 veya 11 (64-bit), Python 3.10+ (Python 3.15 ile test edildi).

1. Bu depoyu indirin veya klonlayın.
2. `windows/setup.ps1` dosyasına sağ tıklayıp **PowerShell ile çalıştır** seçin. Bu betik:
   - `customtkinter`, `pillow` ve `pystray` paketlerini kurar,
   - Masaüstü ve Başlat menüsüne **Abra Kontrol** kısayollarını ekler.
3. Masaüstündeki **Abra Kontrol** kısayoluna çift tıklayın.

Kurulum betiği yerine doğrudan `windows/Baslat.bat` dosyasını da çalıştırabilirsiniz. Paketleri elle kurmak isterseniz:

```powershell
pip install customtkinter pillow pystray
python windows\abra_control_win.py
```

> **Not:** Kurulum ve günlük kullanım için yönetici izni gerekmez. Fan işlemleri Windows'un ACPI WMI arayüzü (`AcpiTest_MULong.GetSetULong`) üzerinden yapılır; klavye USB HID ile sürülür.

## 🎛️ Kullanım

### Klavye sayfası

- **Uygulama alanı:** Tüm klavye veya tek bir bölge (Bölge 1–4) seçin.
- **Renk:** Kırmızı, Yeşil ve Mavi kaydırıcıları (0–50) seçili bölgeye uygulanacak rengi belirler. Sağ üstteki renk kutusu ve HEX kodu anlık önizlemedir.
- **Rengi uygula:** Seçili bölge(ler)e rengi yazar ve kaydeder. **Klavye kapat:** Seçili bölgeyi kapatır (siyah).
- **Parlaklık:** 0–50 arası; kaydırıcı bırakıldıktan sonra kısa bir gecikmeyle uygulanır.
- **Efekt / Hız:** Animasyon türünü seçin, **Animasyonu başlat** ile başlatın/durdurun.
- **Seçenekler:** *Sistem ile başlat* ve *Çıkışta fanı Otomatik yap* anahtarları.

### Fanlar sayfası

- **Otomatik / Turbo / Boost** kartlarından birine tıklayın; mod anında EC'ye yazılır ve onaylanır.
- **Sabit fan seviyesi:** L1, L2 veya L3 seçip **Sabit seviyeyi uygula** düğmesine basın.
- **Anlık durum:** EC modu, CPU/GPU sıcaklığı, CPU/GPU fan yüzdeleri sürekli güncellenir.
- Seçim onaylanana kadar eski durum ekranda yanıp sönmez; "uygulanıyor" göstergesi görünür.

### Ayarlar ve otomatik başlatma

- Ayarlar `%LOCALAPPDATA%\AbraKontrol\settings.json` dosyasında tutulur.
- **Sistem ile başlat** açıkken `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` altında `AbraKontrol` girdisi oluşturulur (`--start-minimized`).
- Uygulama açılışta (gizli başlasa bile) klavye renkleri/parlaklığı, animasyonu ve fan modunu uygular; durum çubuğunda **"Son ayarlar uygulandı."** yazar.

## ⚙️ Nasıl Çalışır?

| Bileşen | Yöntem |
| --- | --- |
| Klavye RGB | USB HID `048D:CE00` (ITE 8291) MI_01 arayüzüne 8 baytlık kontrol paketleri, 9 baytlık feature report olarak gönderilir (`HidD_SetFeature`). Bölge modu: renk tanımı `0x14 00 <bölge> <R> <G> <B>`, durum `0x08 02 01 03 <parlaklık> 08 00 00`, açılış `0x1A 00 01 04 00 00 00 01`. |
| Fan kontrolü | Tongfang/Uniwill gömülü denetleyicisi (EC), ACPI WMI `root\wmi` → `AcpiTest_MULong.GetSetULong` üzerinden okunur/yazılır. Okuma: `(0x100 << 32) \| adres`; yazma: `(değer << 16) \| adres`. |
| EC kayıtları | Fan modu `0x751`: Otomatik `0x00`, Turbo `0x10`, Boost `0x40`, sabit L1–L3 `0x81`–`0x83`. CPU sıcaklığı `0x43E`, ham fan değerleri `0x1804` (CPU) ve `0x1809` (GPU); yüzde = değer / 2. |
| Fan yardımcısı | `windows/fan_helper.ps1` Linux'taki `abra-control-fan` ile aynı JSON protokolünü konuşur. `-Serve` kalıcı modu sayesinde sorgular hızlıdır ve PowerShell penceresi hiç açılmaz. Yazma sonrası mod 3 kez geri okunarak doğrulanır. |
| Sıcaklık simgesi | PIL ile şeffaf zemine metin çizilir (`build_temp_icon`), `iconphoto` + pystray ile uygulanır. Windows görev çubuğu için `SetCurrentProcessExplicitAppUserModelID("Monster.AbraKontrol")` kullanılır. |
| Arayüz | Python + CustomTkinter; simgeler PIL ile 4x süper örneklemeden çizilir. Klavye HID erişimi `ctypes` ile standart kütüphanededir. |

## 📁 Proje Yapısı

```text
Monster-Abra-A5-V15-4-Windows-Keyboard-RGB-and-Fan-Control/
├─ README.md                     ← bu dosya
├─ LICENSE                       ← MIT lisansı
├─ assets/
│  ├─ hero.png                   ← kapak görseli
│  ├─ logo.png                   ← uygulama logosu
│  └─ screenshots/
│     ├─ keyboard.png            ← Klavye sayfası
│     └─ fans.png                ← Fanlar sayfası
└─ windows/
   ├─ abra_control_win.py        ← ana uygulama (arayüz + HID + WMI + simge)
   ├─ fan_helper.ps1             ← EC fan köprüsü (tek seferlik veya -Serve)
   ├─ setup.ps1                  ← bağımlılıklar + kısayollar
   ├─ Baslat.bat                 ← çift tıkla başlat
   └─ README.md                  ← Windows sürümü kısa kılavuzu
```

## ❓ SSS

**Ek sürücü kurmam gerekiyor mu?** Hayır. Windows'ta klavye USB HID, fan ise ACPI WMI üzerinden çalışır; Linux sürümündeki `ite_8291` sürücüsüne ihtiyaç yoktur.

**Yönetici olarak çalıştırmalı mıyım?** Gerekmez. WMI sınıfı `root\wmi` altında kullanıcı erişimine açıktır.

**Klavye bölge parlaklığı neden tek bir değer gibi davranıyor?** Donanım (ITE 8291 bölge modu) tek bir parlaklık baytı kullanır; yazma sırasında o anki bölgenin parlaklığı gönderilir. Bu, Linux sürücüsündeki davranışın aynısıdır.

**Bilgisayarı yeniden başlattığımda fan ayarım kalır mı?** EC, yeniden başlatmada donanım varsayılanına döner. Uygulama oturum açılışında çalışıyorsa kayıtlı son fan modunu/seviyesini otomatik uygular.

**Başka modellerde çalışır mı?** Bu sürüm MONSTER ABRA A5 V15.4 (ITE 8291 `048d:ce00`, EC kaydı `0x751`) üzerinde uçtan uca doğrulanmıştır. Farklı Tongfang/Uniwill modellerinde EC adresleri değişebilir.

**Windows 11'de çalışır mı?** Arayüz CustomTkinter ve Win32/WMI çağrıları Windows 10 ve 11 ile uyumludur; geliştirme ve test Windows 10 Pro 64-bit üzerinde yapılmıştır.

## 🙏 Teşekkürler

- Orijinal CachyOS/Linux projesi: [erdinc11/Monster-Abra-a5-15.4-Keyboard-And-Fan-Control-CachyOs](https://github.com/erdinc11/Monster-Abra-a5-15.4-Keyboard-And-Fan-Control-CachyOs)
- ITE 8291 bölge protokolü için [TUXEDO Computers / tuxedo-drivers](https://github.com/tuxedocomputers/tuxedo-drivers) (`ite_8291.c`)
- Arayüz: [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter), [Pillow](https://python-pillow.org/), [pystray](https://github.com/moses-palmer/pystray)

## 📄 Lisans

[MIT](LICENSE) © 2026 Erdinç Coşkun

---

<sub>**English:** Windows keyboard RGB and fan control app for the MONSTER ABRA A5 V15.4 (ITE 8291 `048d:ce00` + Tongfang EC over ACPI WMI). 4-zone RGB, effects, Auto/Turbo/Boost and fixed L1–L3 fan levels, live temperatures, auto-start with last settings restored, and a text-only taskbar/tray CPU temperature icon updated every 2 seconds. Requires Python 3.10+ and `pip install customtkinter pillow pystray` — no kernel driver or admin rights needed.</sub>
