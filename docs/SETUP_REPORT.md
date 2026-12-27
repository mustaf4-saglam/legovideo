# Kurulum ve Teknik Doğrulama Raporu

**Kurulum:** 25 Aralık 2026 · **Karakter ve ses güncellemesi:** 26 Aralık 2026

**Proje dizini:** `/home/mustafa/lego-animation-studio`  
**Kapsam:** Üretim altyapısı, tuğla dönüş testi, karakter iskeleti, hareketler ve Türkçe konuşma testi.

## 1. Makine ve başlangıç durumu

| Bileşen | Tespit |
|---|---|
| İşletim sistemi | Fedora Linux 45 Workstation, x86_64; kernel `7.3.8-300.fc45.x86_64` |
| CPU | Intel Core i5-1135G7, 4 çekirdek / 8 thread |
| GPU | Intel Iris Xe (entegre) + NVIDIA GeForce MX450 (TU117M), 2 GB VRAM |
| NVIDIA sürücüsü | 620.85.02; `nvidia-smi` CUDA UMD 13.5 gösterdi |
| RAM | 11 GiB toplam; ilk incelemede 1,6 GiB, son test öncesinde yaklaşık 7,5 GiB kullanılabilir |
| Swap | 8 GiB zRAM; ilk incelemede 7,9 GiB kullanım, son test öncesinde 0 |
| Sistem diski | `/dev/sda4`, 78 GiB; ilk incelemede 1,3 GiB boştu. Karakter testi öncesinde 17 GiB boş (%77 dolu). |
| Ayrı veri bölümü | `/dev/nvme0n1p3`, NTFS, 238 GiB; son ölçümde 31 GiB boş (%88 dolu). Blender, LDraw ve LeoCAD burada tutuluyor. |
| FFmpeg | `/usr/bin/ffmpeg`, 9.0.3, H.264 encoder mevcut |
| Git | 2.56.1 |
| Blender / LeoCAD | İş öncesinde kurulu değildi; mevcut kullanıcı verilerinde LDraw kütüphanesi de bulunmadı. |

Sistem diski çok dolu olduğu için Fedora DNF transaction’ı **uygulanmadı**. Yalnızca `dnf install --assumeno blender` ile inceleme yapıldı; DNF tahmini 1 GiB indirme ve 2 GiB ek kurulu alan (80 paket) gösterdi. Sistem paketleri, NVIDIA ayarları, kalıcı mount yapılandırması ve kullanıcı tercihleri değiştirilmedi. Blender ve LDraw harici veri bölümüne yerleştirildi. Bu bölüm yeniden oturum açılışında bağlı değilse `udisksctl mount --block-device /dev/nvme0n1p3` ile geçici kullanıcı mount’u yapılabilir; `/etc/fstab` değiştirilmedi.

## 2. Kurulan / edinilen araçlar

| Araç | Sürüm / konum | Kaynak ve doğrulama |
|---|---|---|
| Blender | 5.3.1, resmi Linux x64 taşınabilir arşivi; `/run/media/mustafa/Yerel Disk/lego-animation-studio-runtime/blender-5.3.1-linux-x64/` | [Blender resmi sürüm arşivi](https://download.blender.org/release/Blender5.3/). Arşiv SHA-256 `32949925325bb85ee4273ea4c05841aa7abad81c5549c1543409f6824bc182fe` ile resmi checksum eşleşti. Sistem paket yöneticisi kullanılmadı. |
| Blender Python API | `bpy` API 5.3.1; Blender içine gömülü CPython 3.13.13 | `--background` açılışı, Python sürümü ve `bpy.app.version` kontrol edildi. Sistem Python 3.15.2 ayrı kalır; `bpy` betikleri Blender ikilisinin Python’ında çalıştırılmalı. |
| `ldr_tools_blender` | 0.5.3; harici runtime `addons/ldr_tools_blender/` | [Resmî GitHub sürümü](https://github.com/ScanMountGoat/ldr_tools_blender/releases/tag/0.5.3). Linux x64 hazır paketi (Python 3.13 native extension) kullanıldı. Sürüm notlarında Blender 5.3 material import düzeltmesi var; Blender 5.1+ için yayımlanmış. Proje lisansı GPL-3.0. |
| LDraw resmi parça kütüphanesi | 2026-11; açılmış boyut yaklaşık 598 MiB; runtime `ldraw/ldraw/` | [Resmî LDraw `complete.zip`](https://library.ldraw.org/library/updates/complete.zip), indirme boyutu 137,100,624 bayt. `LDConfig.ldr`, `parts/`, `p/` mevcut. |
| LeoCAD | 26.09 Linux x86_64 AppImage; runtime `downloads/LeoCAD-Linux-26.09-x86_64.AppImage` | [Resmî GitHub release](https://github.com/leozide/leocad/releases/tag/v26.09). `--version` ve LDraw içe alıp OBJ dışa aktarma testleri başarılı. LeoCAD GPL-2.0. |
| FFmpeg | 9.0.3 | Önceden sistemde vardı; kurulmadı/değiştirilmedi. |
| Git | 2.56.1 | Önceden sistemde vardı; proje `main` dalında. |
| eSpeak NG | 1.52.0 | Sistemde mevcut `libespeak-ng.so.1` ve `tr` ses verisi. Yeni paket kurulmadı. |

Araçlar ve arşivler proje deposunun dışında tutulur. [config/settings.json](../config/settings.json) içindeki `runtime_root`, Blender, LeoCAD, eklenti ve kütüphanenin ortak köküdür. `LEGO_STUDIO_RUNTIME` ortam değişkeni tanımlıysa önceliklidir. [scripts/settings.py](../scripts/settings.py) bu yolları hem başlatıcı hem de Blender için çözer. Çıktı ve test modeli yolları `config/` dizinine göredir.

## 3. Eklenti seçimi ve alternatif

`ldr_tools_blender 0.5.3` sürümü, Blender 5.3’e özel materyal düzeltmesi ve Blender’ın Python 3.13 sürümüyle uyumlu Linux paketi nedeniyle seçildi. Aynı parça ve renkteki nesneler mesh verisini paylaşabilir. Eklenti `.ldr`, `.mpd`, `.dat` ve `.io` biçimlerini destekler.

[ImportLDraw](https://github.com/TobyLobster/ImportLDraw) 1.3.0 da incelendi. Resmî LDraw ZIP arşivini doğrudan okuyabilir ve `.l3b` desteği sunar. Bu projeye kurulmadı.

## 4. LDraw lisans ve atıf

Teknik testte kullanılan [3001.dat — Brick 2 × 4](https://library.ldraw.org/library/official/parts/3001.dat) parçasının dosya başlığında yazar **James Jessiman**, sürüm **2026-11** ve lisans **CC BY 4.0** olarak belirtilmiştir. Kaynak parça değiştirilmedi. Test modeli, bu parçaya LDraw renk kodu `4` ile başvurur.

LDraw Parts Library dosyaları kendi yazarlarının telifindedir. Resmî kütüphane `CAreadme.txt` koşulları uyarınca yeni/eski dosyalara göre **CC BY 4.0** veya bazı eski dosyalarda **CC BY 2.0 ve CC BY 4.0** koşullarına tabi olabilir; parça başlıkları/yazar bilgisi ve lisans dosyaları korunmalıdır. Kütüphane paylaşılan/türetilmiş dosyalarda kaynak LDraw.org, ilgili yazar, kaynak URL’si ve lisans belirtilmeli, değişiklik varsa açıklanmalıdır. Daha fazla bilgi: [LDraw legal info](https://www.ldraw.org/legal-info), [Contributor Agreement](https://www.ldraw.org/article/349.html), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/).

LDraw.org açıklamasında yalnızca modellerden alınan render edilmiş 2D görsellerin parça kütüphanesinin türevi sayılmadığı belirtilir; fakat Blender’a aktarılmış/parça geometrisi içeren dosyaların yeniden dağıtımı için atıf/lisans şartları uygulanır. Kütüphane bu yüzden Git’e eklenmedi. LDraw™, LEGO Group’un markası değildir; LEGO® ve LDraw™ ilgili hak sahiplerine aittir. LEGO Group bu projeyi desteklemez/onaylamaz.

## 5. Proje ve kontrol modülleri

İstenen ana dizin yapısı kuruldu:

- `assets/characters`, `environments`, `props`, `ldraw`, `materials`, `audio`
- `scenes/templates`, `scenes/projects`
- `scripts/scene_manager.py`, `character_controller.py`, `character_rig.py`, `motion_controller.py`, `speech.py`, `_espeak.py`, `animation_controller.py`, `camera_controller.py`, `lighting_controller.py`, `asset_manager.py`, `render_manager.py`, `ai_scene_api.py`, `settings.py`
- `config/settings.json`, `run_tests.py`
- `output/previews`, `output/frames`, `output/videos`, `output/characters`
- `tests/`, `docs/`, `requirements.txt`, `README.md`

Modüller Blender `bpy` nesnelerini kullanır. LDraw yükleme, sahne düzenleme, anahtar kareler, kadraj, ışık ve render işlevlerine [karakter ve ses işlevleri](CHARACTER.md) eklendi. API’de senaryo ayrıştırma veya LLM entegrasyonu yoktur.

### Önizleme ve final ayarları

- Önizleme: 640×360 taban çözünürlüğün %50’si, yani 320×180; Cycles, 8 örnek.
- Karakter: 640×360; Cycles, 12 örnek.
- Final: 1920×1080; Cycles, 64 örnek. Tüm profillerde CPU üzerinde OpenImageDenoise açık.
- Video: H.264 / MP4, varsayılan 24 fps. Tuğla testi sessizdir; karakter demosu AAC ses içerir.
- Varsayılan aygıt CPU; render için en fazla 4 iş parçacığı kullanılır.
- GPU seçimi: `render_scene(..., use_gpu=True)` veya `render_mp4(..., use_gpu=True)`. Önce OptiX, sonra CUDA aranır. Cihaz bulunamazsa CPU kullanılır. GPU render sırasında yakalanabilen `RuntimeError` hatasında işlem CPU ile yeniden denenir.

## 6. Gerçek parça ve biçim testleri

Proje dizininde kullanılan komutlar:

```bash
python3 run_tests.py control formats leocad render smoke gpu
python3 run_tests.py character demo
ruff check --no-cache scripts tests run_tests.py
```

[Başlatıcı](../run_tests.py) her test için `--background --factory-startup --python-exit-code 1` ile ayrı bir Blender süreci başlatır. Betikler yeni bir test sahnesinde çalışır ve açık `.blend` dosyası varsa durur. Araç dizini bulunamadığında başlatıcının hata mesajı ve çıkış kodu `2` doğrulandı.

### Kontrol API’si

[Kontrol testi](../tests/control_api_test.py) şu davranışları Blender içinde doğruladı:

- Üst nesneyi değiştirirken dünya konumunu koruma, yerel dönüşümü uygulama ve döngüleri reddetme.
- Blender 5’in Action slot API’siyle `LINEAR` ve `CONSTANT` eğrilerini ayrı kanallarda uygulama. 1–72 aralığında X konumu 0’dan 0,25’e giderken 19. karede `0,25 × 18 / 71` ölçüldü. Aynı karede sabit ölçek 1 olarak kaldı. Seçili kare silme de geçti.
- Hatalı FPS, sınır dışı koordinat ve son anahtar karesi geçersiz olan diziyi sahneye yazmadan reddetme.
- Kadraj, kamera kırpma düzlemleri, zemin teması, havada kalma ve zemine girme. Döndürülmüş bir üst nesneye bağlı ışığın hedef yönü kontrol edildi. Hedefle aynı konumdaki ışık isteği yeni nesne bırakmadı ve mevcut ışığı değiştirmedi.

### Blender’a aktarma, geometri ve materyal

`tests/import_formats_test.py`, seçilmiş Blender 5.3.1 ile çalıştırıldı ve başarılı sonuç verdi:

| Biçim/kaynak | Sonuç |
|---|---|
| `.ldr` test modeli, resmî `3001.dat` 2×4 tuğla, LDraw renk kodu 4 | 1 mesh, 728 köşe; materyal `4 Red` |
| `.mpd` içindeki alt model, üst modelden devralınan renk | 3 nesne, 1 mesh, 728 köşe; materyal `4 Red` |
| Doğrudan resmî `parts/3001.dat` dosyası | 1 mesh, 728 köşe; materyal `16 Main_Colour` |
| Sentetik `.io`: `model.ldr` içeren ZIP | 1 mesh, 728 köşe; materyal `4 Red`. BrickLink Studio’da kaydedilmiş dosya denenmedi. |
| Aynı `.ldr` ve aynı koleksiyon | Aynı nesneler döndürüldü. Mesh verisi boşaltıldığında veya nesne silindiğinde yeni grup yüklendi. |
| Farklı ölçekler | `0.01` ve `0.02` ölçekleriyle genişlik 0,8 ve 1,6 olarak ölçüldü. İki grup ayrı saklandı. |
| Tekrarlı parçalar | `LinkedDuplicates` ile iki nesne bir mesh paylaştı. `GeometryNodes` seçeneğinde gerçek parça ve düğüm tabanlı çoğaltıcı doğrulandı. |

Dört biçimde de dünya koordinatlarındaki boyutlar **0,8 × 0,4 × 0,28** Blender birimiydi. Renk kodu 4 için `LDConfig.ldr` dosyasındaki `#B40000` değerinin doğrusal RGB karşılığı hem materyalde hem de Principled BSDF düğümünde kontrol edildi. Test mesh’ine eklenen shape key üst nesne üzerinden `0.75` değerine ayarlandı. Geometrisiz bir `.ldr` reddedildi ve sahnede ek nesne kalmadı.

### LeoCAD ↔ LDraw/Blender

[LeoCAD testi](../tests/leocad_test.py) ortak LDraw kütüphanesini `--libpath` ile seçer. Her çalıştırmada `.ldr` ve alt modelli `.mpd` için geçici OBJ/MTL dosyaları üretip Blender’a aktarır. İki OBJ de 700 yüz içerdi. Dünya koordinatlarındaki alt ve üst sınırlar doğrudan LDraw aktarımıyla `0.00001` tolerans içinde eşleşti. OBJ’nin `Red` materyal adı ve renk bileşenleri ayrıca kontrol edildi.

### Hatalı çıktının engellenmesi

[Render testi](../tests/render_output_test.py) önizleme, karakter ve final profillerinin çözünürlük, örnek sayısı ve gürültü giderme ayarlarını Blender’da kontrol etti. Bir karelik geçerli MP4, iki kare beklenirken reddedildi. Sonra geçici bir denemede FFprobe yolu bilinçli olarak geçersiz kılındı. Doğrulama başarısız olduğunda önceki MP4 bayt düzeyinde korundu, Blender çıktı yolu geri yüklendi ve geçici dosyalar temizlendi.

AAC akışlı bir deneme dosyası sessiz video kontrolünden geçmedi. Blender’ın `CANCELLED` sonucu taklit edildiğinde önceden alınmış PNG korundu. Testler sonrasında eklentinin `preferences.json` dosyasının özeti ve değişim zamanı aynı kaldı.

### 3 saniyelik MP4

[Teknik test](../tests/technical_smoke_test.py), tek bir resmî kırmızı 2×4 tuğlayı, içe aktarılan hiyerarşinin kökünü taşıyarak Z=0 düzlemine yerleştirir. Kökün üstündeki pivot kare başına 5° döner. İlk kare 0°, son kare 355° olduğundan döngüde aynı poz art arda gösterilmez. Kamera kadrajı, dönüş açısı ve zemin teması **72 karenin tamamında** doğrulandı.

Önceki görüntüdeki aşırı parlaklığı ve kumlanmayı azaltmak için ana ışık 39 W, dolgu ışığı 12 W olarak ayarlandı. Önizlemede gürültü giderme açıldı. LDraw materyali korundu. Videonun sekiz farklı karesinde tuğla, gölgesi ve kadraj görsel olarak incelendi.

| Ölçüm | Sonuç |
|---|---|
| [Video](../output/videos/technical_smoke_test.mp4) | MP4, H.264, `yuv420p`, 320×180, 63.762 bayt |
| FFprobe | Tek görüntü akışı, ses akışı yok; 24 fps, 72/72 kare okundu. Video ve kapsayıcı süresi 3,000 saniye. |
| FFmpeg | `-xerror` ile akışın tamamı çözüldü, hata bildirilmedi. |
| [Blender ölçümleri](../output/videos/technical_smoke_test.json) | Cycles CPU, render ve doğrulama 61,74 saniye; Blender işleminin en yüksek yerleşik bellek kullanımı 494,1 MiB. |

### GPU ve render yolu

Blender, **NVIDIA GeForce MX450** için CUDA ve OptiX aygıtlarını listeledi. [GPU testi](../tests/gpu_render_probe.py) aynı gerçek parçayla **OptiX üzerinde tek kare** aldı: [320×180 PNG](../output/previews/gpu_probe.png), 75.177 bayt, `render_device=GPU`. CPU’ya dönülürse bu test başarısız sayılır ve önceki GPU önizlemesi korunur.

Ayrı bir testte yakalanabilir bir GPU hatası taklit edildi. İkinci denemede gerçek Cycles CPU render işlemi başarıyla PNG üretti. Aygıt taramasındaki AMD HIP kütüphanesi uyarısı OptiX işlemini engellemedi.

Önceki EEVEE/OpenGL denemesinde ilk karede `libnvidia-glcore.so.620.85.02` içinde SIGSEGV oluştu. Bu hata Blender sürecini sonlandırdığı için Python’daki CPU’ya geçiş mekanizması devreye giremez. Varsayılan ayar bu makinede Cycles CPU olarak bırakıldı.

26 Aralık’taki 640×360 karakter denemesinde MX450, tek kareleri üretti. Çok kareli deneme dördüncü kareden sonra `CUDA error 716: misaligned address` ile durdu. Aynı süreçte CPU’ya geçiş de `Failed to retain CUDA context` hatası verdi. Geçici dosyalar temizlendi. `demo` artık doğrudan Cycles CPU kullanıyor.

### İskelet, hareket ve ses

[Karakter testi](../tests/character_test.py) iki bağımsız figürde çalıştırıldı. Her figür [on resmî LDraw parçası](../assets/characters/README.md), dokuz kemik ve başı takip eden bir yüz mesh’i içerir. Yürüme, koşma, zıplama, el sallama, başla onaylama, iki yana bakma ve bekleme hareketleri tek tek değerlendirildi. Bileğin kolu izlemesi, yürüyüşte zemin teması, koşu ve zıplama sonrası iniş denetlendi. Dört ifade ve dört ağız şeklinin gerçek köşe konumlarını değiştirdiği doğrulandı.

Yerel Türkçe ses üretiminde eSpeak NG’nin fonem olayları WAV örnek numaralarıyla alındı. `a`, `ɪ`, `ø`, `tʃ` ve kapalı ağız durumları karelerde kontrol edildi. Aynı WAV, zaman bilgisi olmadan ikinci karaktere verilerek ses enerjisine bağlı ağız açıklığı da denendi. Aynı konuşmacı veya kanaldaki çakışan kayıtlar reddedildi.

### Sesli karakter demosu

[Deniz’in teknik demosu](../output/characters/studio_demo.mp4) yürüyüşle başlar. Kamera yaklaşırken Deniz el sallar, başını eğer, göz kırpar ve “Merhaba! Bir, iki, üç.” der. Cycles CPU ile üretilen videoda zemin ve kadraj kontrolleri 72 karede çalıştı. Sekiz kare ayrıca görsel olarak incelendi.

| Ölçüm | Sonuç |
|---|---|
| Görüntü | H.264, `yuv420p`, 640×360, 24 fps, 72/72 kare, 3,000 saniye |
| Ses | AAC, 48 kHz, stereo. Ses ve MP4 kapsayıcısı kodlama dolgusu dâhil 3,008 saniye. FFmpeg iki akışı da baştan sona hatasız çözdü. |
| [Kaynak WAV](../output/characters/voice_tr.wav) | 22.050 Hz, mono, 16 bit PCM, 51.000 örnek. Konuşma 10. karede (0,375 s) başlar. |
| [Ses ve ağız ölçümleri](../output/characters/studio_demo.json) | 23 fonem olayı, 10–65. kareler arasında 32 karede etkin ağız şekli. Kaynak ve çözülmüş sesin 10 ms aralıklarla hesaplanan enerji eğrileri arasındaki kosinüs benzerliği dört ondalık basamağa yuvarlandığında 1,0000. |

Her iki `.blend` dosyasının kopyası ayrı bir dizinde açıldı. `studio_character.blend` içinde iskelete yeni bir zıplama hareketi eklenebildi. `studio_demo.blend` içindeki paketlenmiş kayıt, harici WAV bulunmayan dizinde de kaynakla bayt düzeyinde eşleşti. Kamera, iskelet ve yüz anahtarları yeniden açıldıktan sonra doğrulandı.

## 7. Bilinen sınırlar

- Veri bölümünün yeniden başlatma sonrasında bağlı olması gerekir. [Araç yolları](../README.md#araç-yolları) bölümünde yolun nasıl değiştirileceği açıklanmıştır.
- MX450’de 2 GB VRAM vardır. Çok kareli karakter videosu için CPU kullanılmalıdır. 1080p final profilinin ayarları kontrol edildi; bu profille video render süresi ölçülmedi.
- `.io` denemesi sentetik kapsayıcıyla sınırlıdır. LeoCAD testi `.ldr`/`.mpd` → OBJ/MTL → Blender yolunu kapsar. LeoCAD’in yerel `.lcd` biçimi denenmedi.
- Kamera kontrolü kadraja sığmayı ölçer. Nesnelerin birbirini örtmesini veya çarpışmaları hesaplamaz. Yürüyüş düz zemine göre tasarlandı.
- Türkçe konuşma sentetiktir. Dışarıdan verilen WAV için ağız açıklığı ses seviyesine bağlıdır. Fonem eşlemesi `synthesize_voice()` ile üretilen zaman bilgilerini gerektirir.

**Kullanım:** [Karakter ve ses kılavuzu](CHARACTER.md) · [Sahne kontrol API’si](SCENE_CONTROL_API.md).
