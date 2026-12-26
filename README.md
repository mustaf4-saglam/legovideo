# 80 Binde Devr-i Âlem Parkı · Film karakterleri

Konya’daki park için verilen model sayfasından uyarlanan beş karakter ve on aksesuar. Bu dalın adı `film/80-binde-devri-alem`.

## Arkadaşına ne göndermeli?

- **Sadece bakmak ve model indirmek için:** `teslim/BASLA.html`. Dosya doğrudan tarayıcıda açılır. Sağ ve sol oklarla ya da sürükleyerek döndür, ismini seç, **GLB indir** ile modeli al. Dosya çevrimdışı çalışacak şekilde tüm modelleri içerir. 3B görünüm WebGL 2 gerektirir.
- **Blender’da çalışmak için:** `teslim/Park-Karakterleri.zip`. Tümünü çıkarıp [ONCE-OKU.txt](ONCE-OKU.txt) ile başla. Windows için `Blender-Windows.cmd`, macOS ve Linux için `Blender-Mac-Linux.command` var. Başlatıcı kurulu Blender 5 ile `Hazir/` altında düzenlenebilir sahneler oluşturur. İlk açılışta ayrı bir işlem kullanır. Sonraki açılışlarda kaydedilen `Kadro.blend` dosyasını açar.
- **GitHub Actions çıktısı varsa:** `Park-Blender` arşivini indirip çıkarmak yeterli. İçindeki `Kadro.blend` doğrudan açılır. [Blender’da karakteri filme alma](BLENDER.txt).

`teslim/` ve `Hazir/` üretilen yerel klasörlerdir. Git’ten alınmış temiz bir kopyada HTML ve ZIP için `python3 tools/delivery.py` kullanılabilir. Bu komut mevcut modelleri paketler. Render almaz.

## Modeller

[Toplu kadro](assets/park/models/Kadro.glb) · [Aksesuarlar](assets/park/models/Aksesuarlar.glb) · [LeoCAD / LDraw kaynakları](assets/park/ldraw/)

| Model | Görünüm | Ayrı eşyalar |
|---|---|---|
| [Cansu](assets/park/models/Cansu.glb), 17 | Kahverengi at kuyruğu, gözlük, zeytin yeşili ceket, bej pantolon, sırt çantası | Dürbün, park planı |
| [Ayça](assets/park/models/Ayca.glb), 17 | At kuyruğu, kırmızı şapka ve ceket, lacivert pantolon | Telefon, patlamış mısır |
| [Zeynep](assets/park/models/Zeynep.glb), 17 | Koyu örgülü saç, sarı ceket, boyunda fotoğraf makinesi | Fotoğraf makinesi, büyüteç |
| [Defne](assets/park/models/Defne.glb), 16 | Kıvırcık kahverengi saç, mavi yelek, gri kollar | El feneri, katlı harita |
| [Melisa](assets/park/models/Melisa.glb), 17 | Dalgalı sarı saç, saç üstünde gözlük, pembe ceket, açık mavi pantolon ve çanta | El çantası, selfie çubuğu |

GLB dosyalarında baskılı yüzler ve eklem merkezlerine yerleştirilmiş ayrı parçalar bulunur. Blender betiği baskılı başı `3626c.dat` geometrisiyle değiştirir, eğrisel yüzü, dokuz kemikli iskeleti ve sekiz yüz kontrolünü ekler. Çizime en yakın mevcut saç ve baskılar seçildi. Bazı aksesuarlar ölçeklendi veya birkaç parçadan birleştirildi. Saçın omuzlara, gözlüğün saça ve çantanın ele göre duruşunu özellikle hareketli çekimlerde kontrol edin.

## Blender ve otomasyon

`park_blender.py` tek tek beş karakter, toplu kadro, aksesuarlar ve 48 karelik sessiz `Prova.blend` oluşturmak üzere hazırlanmıştır. Önceden var olan `Hazir/` klasörünün üzerine yazmaz. Başlatıcıların harici LDraw eklentisine, Python kurulumuna veya internete ihtiyacı yoktur. Ana stüdyonun diğer araçları için `LEGO_STUDIO_RUNTIME` yolunu tanımlayabilirsiniz.

Proje kökü Blender’ın Python arama yoluna eklendikten sonra, boş bir sahnede:

```python
from scripts.ai_scene_api import create_park_character, play_motion, set_animation_duration

set_animation_duration(2, fps=24)
ayca = create_park_character("Ayça")
play_motion(ayca.name, "wave", start_frame=1, end_frame=48)
```

Genel [hareket ve ses kontrolleri](docs/CHARACTER.md) ile [sahne API’si](docs/SCENE_CONTROL_API.md) aynı iskeleti kullanır. Temel stüdyodaki Deniz modeli `create_character()` ile ayrı tutulur.

[GitHub Actions iş akışı](.github/workflows/park.yml) bu film dalı GitHub’a gönderilirse GitHub’ın Ubuntu makinesinde çalışacak şekilde tanımlıdır. Blender arşivini SHA-256 ile denetler, sahneleri oluşturur, [dosyaları yeniden açar](tests/park_test.py), pozları kontrol eder ve CPU ile PNG ile iki saniyelik sessiz MP4 üretir. Başarılı çalışmanın `Park-Blender` çıktısı yedi gün saklanır. Depo görünürlüğü ve Actions kullanım kotası paylaşım öncesinde dikkate alınmalıdır.

## Model düzenleme ve lisans

`assets/park/ldraw/` altındaki `.ldr` kaynaklarını bir arada tutun. `0 // @` açıklamaları kemik ve parça adlarını belirtir. Kostümü değiştirirken `scripts/park_cast.py` içindeki karşılıklarını da güncelleyin. Yeniden paketleme için `python3 tools/pack_models.py /ldraw/kitapliginin/koku` ve ardından `python3 tools/delivery.py` kullanılır. Paketleyici bu model sayfalarının kullandığı üçgen ve dörtgenleri işler. Genel model içe aktarma için stüdyonun `ldr_tools_blender` yolu korunmuştur.

[LDraw 2026-11 kaynakları, yazarlar ve lisanslar](assets/park/models/KAYNAKLAR.txt) modellerle birlikte paylaşılmalıdır. LEGO® ve LDraw™ ilgili sahiplerinin markalarıdır. Proje bağımsızdır.
