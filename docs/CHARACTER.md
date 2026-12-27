# Karakter, hareket ve Türkçe ses

## Blender’da düzenleme

[Sesli örneği izleyin](../output/characters/studio_demo.mp4). Yerel `output/characters/` dizininde iki Blender dosyası bulunur:

- `studio_character.blend`: Deniz, iskelet, stüdyo zemini, kamera ve ışıklar. Yeni bir çekim için bu dosyanın bir kopyasını açın.
- `studio_demo.blend`: hareket, yüz, kamera ve ses zamanlaması düzenlenebilir örnek. [Ses kaydı](../output/characters/voice_tr.wav) ayrıca dosyanın içine paketlenmiştir.

Dosyalar eksikse proje dizininde `python3 run_tests.py demo` ile yeniden üretebilirsiniz. Bu komut aynı adlı teknik çıktıları yeniler. Kendi sahnelerinizi `scenes/projects/` altında ayrı adla saklayın.

1. Blender’da **Studio** sahnesini açın. Boşluk tuşu zaman çizelgesini oynatır.
2. Outliner’dan **Deniz** iskeletini seçin. 3B görünümün sağ üstündeki **Overlays** düğmesini açarak kemikleri görünür hâle getirin. **Pose Mode** içinde bir kemiği seçip `R` ile döndürebilirsiniz.
3. Yüz için **Deniz.Face → Object Data Properties → Shape Keys** panelini kullanın. Animasyonlu örnekte ilgili anahtar kareleri de düzenleyin.
4. **Video Sequencer** içindeki ses şeridi tek başına taşınırsa ağız anahtarları zaman çizelgesinde kalır. İkisini aynı sayıda kare kaydırın.

## Python ile kullanma

Örnekler Blender’ın kendi Python ortamı içindir. Proje kökü `sys.path` içinde olmalıdır. Çağrıları yeni bir sahnede çalıştırın. Temiz karakter dosyası açıksa `create_character` satırının yerine `get_object("Deniz")` kullanın.

```python
from scripts.ai_scene_api import (
    animate_expression, create_character, get_object, lip_sync,
    play_motion, set_animation_duration, synthesize_voice,
)
from scripts.settings import OUTPUT

set_animation_duration(4, fps=24)
rig = create_character("Deniz")  # Temiz şablonda: rig = get_object("Deniz")
rig.location = (0, 0.45, 0)
play_motion(rig.name, "walk", start_frame=1, end_frame=25, distance=0.45)
play_motion(rig.name, "wave", start_frame=26, end_frame=88, cycles=2)
play_motion(rig.name, "nod", start_frame=40, end_frame=54, strength=0.5)
animate_expression(rig.name, "Smile", [(1, 0.1), (28, 0.7), (96, 0.3)])
animate_expression(rig.name, "Blink", [(10, 0), (12, 1), (14, 0)])

clip = synthesize_voice("Merhaba! Bir, iki, üç.", OUTPUT / "takes/deniz_01.wav")
lip_sync(rig.name, clip, start_frame=26, channel=1)
```

Ses dosyası zaten varsa yeni ad seçin. `overwrite=True` mevcut WAV’ı değiştirmeye açıkça izin verir. Kamera ve aydınlatması hazır bir sahnede çıktı almak için:

```python
from scripts.ai_scene_api import render_mp4

render_mp4(OUTPUT / "videos/deniz_01.mp4", preset="character",
           use_gpu=False, include_audio=True, full_decode=True)
```

## Hareket ve yüz kontrolleri

Figür, [LDraw modelindeki](../assets/characters/studio_figure.ldr) on parçanın dokuz kemiğe bağlanmasıyla oluşturulur. Bilek kolla birlikte hareket eder ve kendi ekseninde dönebilir. Plastik parçaların şekli korunur. Hips, Torso, Head ve sağ/sol Arm, Hand, Leg kemikleri ayrı ayrı kontrol edilir. Saç ve yüz baş kemiğini izler. Aynı sahnede her karaktere benzersiz bir ad verin.

| `play_motion` adı | Hareket |
|---|---|
| `walk` | Karşılıklı kol ve bacak hareketleriyle yürüyüş; düz zeminde ayak yüksekliği düzeltilir. |
| `run` | Daha geniş adımlar, kol salınımı ve kısa havalanma. |
| `jump` | Kolları kaldırarak sıçrama ve başlangıç düzlemine iniş. |
| `wave` | Sağ omuz ve bilekle el sallama. |
| `nod` | Başla onay hareketi. |
| `look` | Başı iki yana çevirip ortaya getirme. |
| `idle` | Hafif gövde ve baş hareketleri. |

`cycles` tekrar sayısıdır. `strength` sıfırdan büyük ve en fazla 1 olmalıdır. Yürüyüş ve koşuda `distance` sahne birimidir; `0` yerinde hareket sağlar. İleri yön başlangıçta −Y’dir. Hareketler düz zemine ve dik duran karaktere göre tasarlanmıştır. Eğimli yüzey, engel veya ayak kaymasını otomatik çözen bir sistem yoktur.

Hareketler doğrudan anahtar karelere yazılır. Aynı kemiğin aynı karelerine son yazılan değer geçerli olur. El sallama ile baş hareketleri eş zamanlı kullanılabilir. Yüz ifadeleri `Smile`, `Frown`, `Blink` ve `Surprise` adlarını taşır. `set_expression` sabit bir değer, `animate_expression` ise artan `(kare, ağırlık)` çiftleri alır. Ağırlıklar 0–1 aralığındadır. Konuşmada `Surprise` ve yüksek ağırlıklı ağız şekillerinin üst üste binmesi şekli bozabilir.

![Üstte gülümseme ve kaş çatma, altta göz kırpma ve şaşırma](../output/previews/character_expressions.png)

## İki ses girişi

**Yazıdan ses:** `synthesize_voice` yerel eSpeak NG kütüphanesini ayrı bir Python sürecinde çalıştırır. Varsayılanlar `voice="tr"`, `rate=170`, `pitch=52`. Metin ağ üzerinden gönderilmez. Ses sentetiktir. Dönen `VoiceClip`, WAV yolunu ve aynı üretimde alınan fonemlerin örnek numaralarını taşır. Bu nesneyi doğrudan `lip_sync` işlevine verin.

**Kendi kaydınız:** Mono veya stereo 16 bit PCM WAV yolunu doğrudan verin:

```python
lip_sync("Deniz", "/tam/yol/kayit.wav", start_frame=1, channel=1, volume=0.9)
```

Bu örnek yazıdan ses seçeneğinin yerine kullanılabilir. WAV tek başına verildiğinde ağız açıklığı kare başına ses enerjisinden hesaplanır. Fonem zamanları bulunan `VoiceClip` kullanıldığında dört şekil (`MouthOpen`, `MouthWide`, `MouthRound`, `MouthTeeth`) seçilir. Sessizlik ve b, p, m sesleri için konuşma ağırlıkları sıfırlanır. Bu, oyuncak yüze uyarlanmış yaklaşık bir eşlemedir.

FPS ve sahne uzunluğunu ses eklemeden önce belirleyin. `frame_step=1` kullanın. Kayıt son kareyi aşıyorsa veya aynı kanal ya da konuşmacıyla çakışıyorsa işlem reddedilir. Konuşmanın zamanlamasını bozan FPS değişiklikleri sesli MP4 aktarımında engellenir. Farklı konuşmacıların aynı anda konuşması için ayrı kanallar kullanın. Yeni kayıtlar için taşınabilir `.blend` dosyası kaydederken **File → External Data → Pack Resources** ile sesi paketleyin.

## Doğrulama

`python3 run_tests.py character` iki figürü, tüm hareket ve şekilleri, kanal çakışmasını ve WAV yolunu kontrol eder. `python3 run_tests.py demo` 72 karelik 640×360 H.264/AAC örnek üretir. [Ölçüm dosyası](../output/characters/studio_demo.json) fonemlerin örnek numaralarını ve kodlama sonrasında karşılaştırılan sesin zamanlamasını içerir. Bu karşılaştırma ses kaymasını denetler; telaffuz kalitesini ölçmez.

[Parça kaynakları ve lisanslar](../assets/characters/README.md) · [Sahne API’si](SCENE_CONTROL_API.md)
