# LDraw parça kütüphanesi

[LDraw Parts Library](https://www.ldraw.org/) proje deposunun dışında tutulur. Blender ve LeoCAD aynı kütüphaneyi kullanır. `scripts.settings.LIBRARY`, [ayar dosyasındaki](../../config/settings.json) `ldraw.library_path` yolunu `LEGO_STUDIO_RUNTIME` veya `runtime_root` altında çözer.

## Yeni bir dizine kurulum

1. [Resmî güncellemeler](https://library.ldraw.org/updates?latest) sayfasındaki [complete.zip](https://library.ldraw.org/library/updates/complete.zip) arşivini indirin. Bu bağlantı güncel sürümü verir. Burada test edilen **2026-11** arşivi araç dizininde `downloads/complete.zip` olarak tutulur.
2. Arşivi boş bir `ldraw/` dizinine açın. Arşivin kendi `ldraw/` köküyle birlikte beklenen yol `ldraw/ldraw/` olur. İçinde `LDConfig.ldr`, `parts/3001.dat`, `p/` ve lisans dosyaları olmalıdır.
3. Yol değiştiyse `ldraw.library_path` ayarını güncelleyin. Yeni Blender sürecinde `python3 run_tests.py formats leocad` ile aktarımı kontrol edin. Testler, seçilen kütüphane ve eklenti sürümünün geometrisini esas alır.

Parça başlıklarını, yazar ve lisans bilgilerini koruyun. [Park modelleri için kaynak ve lisans listesi](../park/models/KAYNAKLAR.txt) · [LDraw lisans bilgileri](https://www.ldraw.org/legal-info).
