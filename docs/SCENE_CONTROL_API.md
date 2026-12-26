# Sahne kontrol API’si

Sahne çağrıları Blender’ın Python 3.13 ortamında çalışır. Proje kökünü `sys.path` içine ekledikten sonra `scripts.ai_scene_api` modülünü kullanın. Ayarlar, Python süreci modülü ilk kez yüklerken [config/settings.json](../config/settings.json) dosyasından okunur. Testleri sistem Python’ından `python3 run_tests.py control formats` ile başlatabilirsiniz.

## Model yükleme

Park karakterleri için [taşınabilir modelleri](../README.md) kullanabilirsiniz. `create_park_character("Ayça")` bir Blender iskeleti, `create_park_props()` ise karakter kodu ve eşya adıyla erişilen nesneler döndürür. Park için GLB dosyaları dalda hazırdır. Aşağıdaki genel LDraw örneği ayrıca harici parça kitaplığı ve eklentiyi gerektirir.

```python
from scripts.ai_scene_api import load_lego_model
from scripts.settings import TEST_MODEL

objects = load_lego_model(TEST_MODEL, collection_name="Technical")
root, = [obj for obj in objects if obj.parent is None]
brick, = [obj for obj in objects if obj.type == "MESH"]
```

`load_lego_model()` bir Blender nesne listesi döndürür. `library_path` ve `addon_root` otomatik çözülür; gerekirse çağrıda değiştirilebilir. `LinkedDuplicates` seçeneğinde bir modelde aynı parça ve renge sahip nesneler mesh verisini paylaşır.

Önbellek, aktif sahnede kaynak yolunu ve SHA-256 özetini, kütüphane yolunu, `LDConfig.ldr` değişim zamanını ve aktarım seçeneklerini karşılaştırır. Aynı modele `scene_scale=0.02` verildiğinde `0.01` ölçekli nesneler korunur, farklı boyutta yeni bir grup oluşturulur. Bir nesnesi silinen veya mesh verisi boşaltılan grup yeniden yüklenir. Haricî bir alt model veya `.dat` içeriği yerinde değiştirildiyse `reuse=False` ile yeni grup yükleyin. Eski nesneler sahnede kalır.

## Nesne ve hiyerarşi

```python
from scripts.ai_scene_api import get_object, move_object, rotate_object, set_parent

obj = get_object(brick.name)  # aktif sahnede yoksa LookupError
move_object(root.name, (0.0, 0.0, 0.24))
# Aşağıdaki çağrılar, adı verilen nesnelerin sahnede hazır olduğunu varsayar.
rotate_object("CharacterRoot", (0.0, 0.0, 90), degrees=True)
set_parent("Accessory", "CharacterRoot", keep_transform=True)
set_parent("Accessory", None, keep_transform=True)
```

Konum ve Euler açıları yereldir. Varsayılan açı birimi radyan, konum birimi Blender sahne birimidir. `scene_scale=0.01` için 80 LDraw birimi 0,8 sahne birimine karşılık gelir. Üçlü vektörler yazılmadan önce kontrol edilir; NaN, sonsuz veya mutlak değeri 1.000.000’u aşan bileşenler reddedilir.

`set_parent` döngüleri engeller. `keep_transform=True` mevcut dünya dönüşümünü korur. `False` ile nesnenin yerel dönüşümü yeni üst nesneye göre uygulanır. `validate_ground_contact()` dünya koordinatlarındaki sınır kutusunun en düşük Z değerini zeminle karşılaştırır: temas için `True`, havada ise `False`, toleransın altında ise `ValueError` verir. Düzlemsel bu kontrol, eğimli veya düzensiz geometriler için yaklaşık sonuç verir.

## Animasyon

`create_character`, `play_motion`, `animate_expression`, `synthesize_voice` ve `lip_sync` kullanımı için [karakter ve ses kılavuzuna](CHARACTER.md) bakın. Aşağıdaki çağrılar sahnede adı verilen kök nesnenin hazır olduğunu varsayar.

```python
from scripts.ai_scene_api import (
    animate_character, insert_transform_keyframe, clear_keyframes,
    set_animation_duration,
)

end_frame = set_animation_duration(3.0, fps=24, start_frame=1)  # dahilî bitiş=72
animate_character("CharacterRoot", [
    {"frame": 1, "location": (0, 0, 0), "rotation": (0, 0, 0)},
    {"frame": 72, "location": (1, 0, 0), "rotation": (0, 0, 3.14)},
], interpolation="BEZIER")
clear_keyframes("CharacterRoot", frames=[72])
# Tam eylem temizliği gerekiyorsa clear_keyframes(name, clear_all=True)
```

Kare numaraları sahne aralığı içinde, benzersiz ve artan tam sayılar olmalıdır. Bütün dizi uygulanmadan önce kontrol edilir. Süre `round(seconds * fps)` ile kare sayısına çevrilir. `BEZIER`, `LINEAR` ve `CONSTANT` seçenekleri Blender 5’in aktif Action slotundaki ilgili eğrilere uygulanır. `rotation` için nesne Euler modunda olmalıdır.

`clear_keyframes(name, frames=[...])` konum, Euler dönüşü ve ölçek kanallarında seçilen kareleri siler. `clear_all=True` ilgili nesnenin tüm animasyon verisini (sürücüler ve NLA dâhil) temizler.

## Kamera, ışık ve ifade

```python
from scripts.ai_scene_api import (
    create_camera, aim_camera, animate_camera, validate_camera_framing,
    create_area_light, set_lighting, set_expression,
)

camera = create_camera("Camera_Main", location=(3, -5, 3), lens=50)
aim_camera(camera.name, "CharacterRoot")
animate_camera(camera.name, [
    {"frame": 1, "location": (3, -5, 3)},
    {"frame": 72, "location": (4, -4, 3)},
])
create_area_light("KeyLight", location=(2, -3, 4), energy=500, target_name="CharacterRoot")
set_lighting("KeyLight", energy=700, color=(1.0, 0.9, 0.75), size=3)
framing = validate_camera_framing("CharacterRoot", margin=0.02)
if not framing["visible"]:
    raise ValueError(f"Kadraj uygun değil: {framing}")
set_expression("CharacterRoot", "Smile", value=1.0)  # mesh üzerinde shape key mevcut olmalı
```

Kadraj kontrolü, perspektif ve ortografik kameralarda sınır kutusu köşelerini ekran kenarları ve yakın/uzak kırpma düzlemlerine göre değerlendirir. `EMPTY` ve `ARMATURE` köklerde alt mesh’ler hesaba katılır. Başka nesnelerin hedefi örtüp örtmediğini ölçmez.

`aim_camera` ve hedefli `create_area_light` yönü hesaplarken üst nesnenin dönüşümünü dikkate alır. Hedefle aynı konuma yerleştirilmek istenen ışık için işlem değişiklik yapılmadan reddedilir. Yön mevcut kare için hesaplanır; sürekli takip için sonraki karelerin yönleri ayrıca tanımlanmalıdır.

`set_expression` mevcut shape key’i nesnede veya alt mesh’lerinde arar. Eşleşme yoksa `LookupError` verir.

## Render ve doğrulama

```python
from scripts.ai_scene_api import render_scene, render_mp4, configure_cycles_device, validate_scene

validate_scene(require_camera=True, require_objects=True)
render_scene("/path/to/preview.png", preset="preview")
render_mp4("/path/to/preview.mp4", preset="preview", fps=24, include_audio=False, full_decode=True)
# GPU istenirse; başarısız/uyumsuz cihazda seçim CPU'ya düşer.
backend = configure_cycles_device(prefer_gpu=True)
render_mp4("/path/to/gpu_or_cpu.mp4", preset="preview", use_gpu=True)
```

`preview`: 320×180, 8 örnek. `character`: 640×360, 12 örnek. `final`: 1920×1080, 64 örnek. Tüm profillerde CPU üzerinde OpenImageDenoise kullanılır. Varsayılan render aygıtı Cycles CPU’dur. `use_gpu=True` ile önce OptiX, ardından CUDA aranır. Aygıt bulunamazsa CPU seçilir. Cycles GPU render sırasında yakalanabilen bir `RuntimeError` verirse CPU ile tekrar denenir. CUDA bağlamı bozulduysa veya süreç SIGSEGV ile kapandıysa yeni bir Blender sürecinde `use_gpu=False` ile başlamak gerekir.

`render_scene()` ve `render_mp4()` önce hedef dizinde geçici bir çıktı oluşturur. Blender işleminin tamamlandığı ve dosyanın boş olmadığı doğrulanır. MP4 için FFprobe ile H.264, çözünürlük, hız, kare sayısı ve video süresi de kontrol edilir. `full_decode=True` ayrıca FFmpeg ile görüntüyü ve varsa sesi baştan sona çözer. Varsayılan `include_audio=True` için tek bir AAC akışı beklenir. `include_audio=False` kullanıldığında ses akışı bulunmadığı ve kapsayıcı süresinin video süresiyle eşleştiği doğrulanır. Tüm kontroller geçince dosya hedefin yerini alır.

Kadraj ve zemin kontrollerini, hedef nesneyi seçerek ilgili karelerde çağırın; [teknik test](../tests/technical_smoke_test.py) bunu 72 karede yapar.
