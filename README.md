# AI LEGO Animation Studio — Environment

Blender Python API ile LDraw modellerini yüklemek, sahneyi yönetmek ve render almak için üretim altyapısı. Örnek çıktı, resmî `3001.dat` parçasıyla yapılan teknik bir dönüş testidir. Senaryo ve LLM entegrasyonu kapsam dışıdır.

[Test videosu](output/videos/technical_smoke_test.mp4) · [Test ölçümleri](output/videos/technical_smoke_test.json) · [Kurulum raporu](docs/SETUP_REPORT.md) · [Sahne API’si](docs/SCENE_CONTROL_API.md)

## Hızlı başlatma

Proje dizininden:

```bash
python3 run_tests.py control formats leocad render
python3 run_tests.py smoke
```

`run_tests.py` her testi ayrı bir Blender sürecinde, boş bir test sahnesinde çalıştırır. Betik hatasında sıfırdan farklı çıkış koduyla durur. Komutlara bir veya daha fazla test adı verilebilir:

| Test | Neyi denetler? |
|---|---|
| `control` | Nesneler, parent ilişkileri, kamera, ışık, keyframe ekleme/silme, ara kareler ve hatalı girdiler |
| `formats` | `.ldr`, alt modelli `.mpd`, `.dat` ve sentetik `.io` kapsayıcısı; renk, boyut, mesh paylaşımı, Geometry Nodes, eksik önbellek, farklı ölçekler ve shape key |
| `leocad` | LeoCAD’in ürettiği yeni OBJ/MTL dosyalarını Blender’da açar ve doğrudan LDraw aktarımıyla karşılaştırır. LeoCAD için grafik oturumu gerekir. |
| `render` | Önizleme ve final ayarları, taklit edilen GPU hatasından sonra CPU ile render, kare sayısı, ses akışı ve hatada önceki çıktının korunması |
| `smoke` | 72 karede açı, kadraj ve zemin teması; Cycles CPU ile sessiz 320×180, 24 fps MP4; FFprobe ve FFmpeg ile doğrulama |
| `gpu` | İsteğe bağlı `python3 run_tests.py gpu`: tek kare Cycles GPU testi. CPU’ya dönülürse GPU testi başarısız sayılır. |

`smoke` başarılı olduğunda `output/videos/technical_smoke_test.mp4` ve yanındaki JSON yenilenir. Çıktı doğrulanmadan mevcut MP4 değiştirilmez. `gpu` testi [önizleme karesini](output/previews/gpu_probe.png) yalnızca GPU’da render tamamlanırsa yeniler.

## Araç yolları

[config/settings.json](config/settings.json) içindeki `runtime_root` bu makinede `/run/media/mustafa/Yerel Disk/lego-animation-studio-runtime` dizinidir. Blender, LeoCAD, eklenti ve parça kütüphanesinin göreli yolları bu dizinden çözülür. Veri bölümü yeniden başlatma sonrası bağlı değilse dosya yöneticisinden **Yerel Disk** bölümünü açın. Testler disk bağlamaz veya sistem ayarlarını değiştirmez.

Araçlar taşınırsa `runtime_root` değerini güncelleyin veya yalnızca ilgili oturum için `LEGO_STUDIO_RUNTIME` değişkenini tanımlayın. Ortam değişkeni önceliklidir. FFmpeg ve FFprobe sistemdeki çalıştırılabilir dosyaları kullanır.

## Seçilen teknoloji zinciri

- **Blender 5.3.1** — resmi Linux x64 taşınabilir sürüm; Python API 5.3.1, Blender içindeki Python 3.13.13.
- **ldr_tools_blender 0.5.3** — LDraw/Studio içe aktarma eklentisi. `.ldr`, `.mpd`, `.dat` ve `.io` desteği. BrickLink Studio’da kaydedilmiş gerçek bir `.io` örneği henüz denenmedi.
- **LDraw resmi kütüphanesi 2026-11** — Blender ve LeoCAD tarafından ortak kullanılır.
- **LeoCAD 26.09** — LDraw/MPD modelleme ve OBJ/MTL aktarımı.
- **FFmpeg 9.0.3** — H.264 MP4 çıktısını doğrulamak için.
- **Git 2.56.1** — proje deposu.

Blender’ın EEVEE yolunda sürücü çökmesi gözlendi. Varsayılan motor Cycles, varsayılan aygıt CPU’dur. Önizleme ve final çözünürlüğü, örnek sayısı ve gürültü giderme ayarları `config/settings.json` içindedir.

## Sahne kontrol API’si

Blender içinden proje kökünü `sys.path` içine ekleyip yüksek seviyeli fonksiyonları içe aktarın:

```python
import sys
sys.path.insert(0, "/home/mustafa/lego-animation-studio")
from scripts.ai_scene_api import load_lego_model, move_object
from scripts.settings import TEST_MODEL

objects = load_lego_model(TEST_MODEL)
root, = [obj for obj in objects if obj.parent is None]
move_object(root.name, (0, 0, 0.24))
```

Nesneler aktif sahnede isimle aranır. LDraw hiyerarşisini korumak için modelin tamamını kök nesne üzerinden taşıyın. Döndürme için örnek testteki gibi bir üst pivot kullanmak, içe aktarıcının eksen dönüşümünü korur.

## Mevcut videoyu tekrar render almadan kontrol etme

```bash
# MP4 codec, kare sayısı, çözünürlük ve süresini incele
ffprobe -v error -show_streams -show_format output/videos/technical_smoke_test.mp4

# Dosyanın tamamını decode ederek bozuk kareleri yakala
ffmpeg -v error -xerror -i output/videos/technical_smoke_test.mp4 -f null -
```

Kurulum, kaynaklar, lisanslar, test sonuçları ve bilinen kısıtlar [`docs/SETUP_REPORT.md`](docs/SETUP_REPORT.md) içindedir.

## Proje yapısı

```text
assets/{characters,environments,props,ldraw,materials,audio}/
scenes/{templates,projects}/
scripts/{scene_manager,character_controller,animation_controller,camera_controller,
         lighting_controller,asset_manager,render_manager,ai_scene_api,settings}.py
config/settings.json
output/{previews,frames,videos}/
tests/{fixtures,technical_smoke_test.py,import_formats_test.py,control_api_test.py,
       leocad_test.py,render_output_test.py,gpu_render_probe.py}
run_tests.py
docs/{SETUP_REPORT.md,SCENE_CONTROL_API.md}
```

## Lisans ve marka notu

LDraw parça dosyaları tek tek yazar teliflidir; resmi kütüphane CC BY 4.0 ve bazı eski parçalar için CC BY 2.0/4.0 koşullarıyla gelir. Paylaşılan türev geometri/model verisinde yazarı, kaynak URL’sini ve lisansı belirtin; değişiklik yaptıysanız bunu açıklayın. LEGO® ve LDraw™ marka hakları ilgili sahiplerindedir; bu proje LEGO Group tarafından desteklenmez veya onaylanmaz. Ayrıntılar ve bağlantılar kurulum raporunda verilmiştir.
# legovideo
