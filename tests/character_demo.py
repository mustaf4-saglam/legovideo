"""Generate the editable rig and a three-second Turkish dialogue check."""

import json
import math
import subprocess
import sys
import tempfile
import wave
from array import array
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.ai_scene_api import (
    aim_camera,
    animate_camera,
    animate_expression,
    create_area_light,
    create_camera,
    create_character,
    lip_sync,
    play_motion,
    render_mp4,
    render_scene,
    set_animation_duration,
    synthesize_voice,
    validate_camera_framing,
    validate_ground_contact,
)
from scripts.character_rig import VISEMES
from scripts.render_manager import configure_render
from scripts.settings import CHARACTER_MODEL, OUTPUT, SETTINGS
from tests import new_test_scene

LINE = "Merhaba! Bir, iki, üç."


def _backdrop(scene):
    import bpy

    # A seamless sweep from floor to wall, behind the character.
    section = [(-8, 0)]
    for i in range(25):
        angle = i * math.pi / 48
        section.append((1 + math.sin(angle), 1 - math.cos(angle)))
    section.append((2, 6))
    points = [(x, y, z) for y, z in section for x in (-8, 8)]
    mesh = bpy.data.meshes.new("Backdrop")
    mesh.from_pydata(points, [], [(i, i + 1, i + 3, i + 2) for i in range(0, len(points) - 2, 2)])
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    material = bpy.data.materials.new("Studio Blue")
    material.diffuse_color = (0.22, 0.4, 0.65, 1)
    shader = next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = material.diffuse_color
    shader.inputs["Roughness"].default_value = 0.91
    shader.inputs["Emission Color"].default_value = (0.15, 0.31, 0.55, 1)
    shader.inputs["Emission Strength"].default_value = 0.45
    mesh.materials.append(material)
    scene.collection.objects.link(bpy.data.objects.new("Backdrop", mesh))


def stage():
    import bpy

    scene = new_test_scene()
    scene.name = "Studio"
    configure_render("character", engine="CYCLES", use_gpu=False)
    set_animation_duration(3, fps=24)
    rig = create_character("Deniz")
    _backdrop(scene)
    scene.world = bpy.data.worlds.new("Studio World")
    scene.world.color = (0.55, 0.65, 0.85)
    target = bpy.data.objects.new("Aim", None)
    scene.collection.objects.link(target)
    target.location = (0, 0, 0.54)
    camera = create_camera("Studio Camera", location=(0.43, -3.18, 1.06), lens=50)
    aim_camera(camera.name, target.name)
    create_area_light("Key", location=(-1, -1.35, 2.35), size=1.6, energy=52, target_name=target.name)
    create_area_light("Rim", location=(1.3, 0.65, 2.05), size=1.1, energy=46,
                      color=(0.76, 0.9, 1), target_name=target.name)
    create_area_light("Fill", location=(0.3, -1.5, 1.1), size=1.9, energy=14,
                      color=(1, 1, 1), target_name=target.name)
    credits = bpy.data.texts.new("LDraw Credits.md")
    credits.write(CHARACTER_MODEL.with_name("README.md").read_text(encoding="utf-8"))
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            space.region_3d.view_perspective = "CAMERA"
            space.overlay.show_overlays = False
            space.shading.color_type = "MATERIAL"
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    return scene, rig, camera, target


def perform(scene, rig, camera, target, clip):
    rig.location.y = 0.45
    play_motion(rig.name, "walk", start_frame=1, end_frame=21, distance=0.45)
    play_motion(rig.name, "wave", start_frame=22, end_frame=71, cycles=2)
    play_motion(rig.name, "nod", start_frame=29, end_frame=43, strength=0.5)
    animate_expression(rig.name, "Smile", [(1, 0.72), (11, 0.26), (29, 0.72), (35, 0.16),
                                            (65, 0.24), (71, 1.0)])
    animate_expression(rig.name, "Blink", [(1, 0), (24, 0), (26, 1), (28, 0), (66, 0), (68, 1), (70, 0)])
    voice = lip_sync(rig.name, clip, start_frame=10)
    wide = {"location": tuple(camera.location), "rotation": tuple(camera.rotation_euler)}
    camera.location = (0.09, -1.52, 1.015)
    target.location = (-0.045, 0, 0.78)
    aim_camera(camera.name, target.name)
    animate_camera(camera.name, [
        {"frame": 1, **wide}, {"frame": 19, **wide},
        {"frame": 42, "location": tuple(camera.location), "rotation": tuple(camera.rotation_euler)},
    ])
    face = rig["studio_face"]
    used = set()
    for frame in range(1, scene.frame_end + 1):
        scene.frame_set(frame)
        if not validate_ground_contact(rig.name, tolerance=1e-5):
            raise RuntimeError(f"Ground contact failed at {frame}.")
        # The camera moves from a full shot to a portrait. Keep the raised
        # hand in view during the wave; it exits below the portrait as it lowers.
        subjects = [rig.name] if frame <= 21 else [face.name, f"{rig.name}.Hair"]
        if 34 <= frame <= 59:
            subjects.append(f"{rig.name}.Hand.R")
        for name in subjects:
            if not validate_camera_framing(name, margin=0.015)["visible"]:
                raise RuntimeError(f"Framing failed for {name} at frame {frame}.")
        active = {key for key in VISEMES if face.data.shape_keys.key_blocks[key].value > 0.1}
        if active and not voice["start_frame"] <= frame <= voice["end_frame"]:
            raise RuntimeError(f"Lips are moving outside the voice strip at {frame}.")
        used.update(active)
    if used != set(VISEMES):
        raise RuntimeError(f"Dialogue did not exercise every mouth shape: {used}")
    scene.frame_set(1)
    return voice


def check_audio(video, clip, offset, fps):
    """Compare the decoded AAC and source WAV energy in 10 ms windows."""
    with wave.open(str(clip.path)) as wav:
        rate = wav.getframerate()
        reference = array("h", wav.readframes(wav.getnframes()))
    decoded = subprocess.run(
        [SETTINGS["ffmpeg"]["binary"], "-nostdin", "-v", "error", "-xerror", "-i", video,
         "-map", "0:a:0", "-ac", "1", "-ar", str(rate), "-f", "s16le", "-"],
        check=True, capture_output=True, timeout=60,
    ).stdout
    audio = array("h", decoded)
    start = round(offset * rate / fps)
    if len(audio) < start + len(reference):
        raise RuntimeError("AAC is shorter than the scheduled voice.")
    step = round(0.01 * rate)

    def envelope(samples):
        return [math.sqrt(sum(x * x for x in samples[i:i + step])) for i in range(0, len(samples), step)]

    a = envelope(reference)
    b = envelope(audio[start:start + len(reference)])
    norm = math.sqrt(sum(x * x for x in a) * sum(x * x for x in b))
    similarity = sum(x * y for x, y in zip(a, b, strict=True)) / norm if norm else 0
    if similarity < 0.94:
        raise RuntimeError(f"Decoded voice timing/level mismatch: {similarity:.3f}.")
    return round(similarity, 4)


def save_copy(path):
    import bpy

    status = bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True, copy=True, relative_remap=False)
    if "FINISHED" not in status or not path.stat().st_size:
        raise RuntimeError(f"Could not save {path.name}.")


def main():
    import bpy

    scene, rig, camera, target = stage()
    output = OUTPUT / "characters"
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output, prefix=".render-") as folder:
        work = Path(folder)
        scene.render.filepath = "//character_preview.png"
        save_copy(work / "studio_character.blend")
        clip = synthesize_voice(LINE, work / "voice_tr.wav")
        voice = perform(scene, rig, camera, target, clip)
        bpy.ops.file.pack_all()
        strip, = scene.sequence_editor.strips
        if not strip.sound.packed_file:
            raise RuntimeError("The voice WAV could not be embedded in the demo.")
        scene.frame_set(47)
        render_scene(work / "studio_demo.png", preset="character", use_gpu=False)
        scene.frame_set(1)
        video = render_mp4(work / "studio_demo.mp4", preset="character", engine="CYCLES",
                           use_gpu=False, include_audio=True, full_decode=True)
        score = check_audio(video, clip, voice["start_frame"] - scene.frame_start, scene.render.fps)
        device = scene.cycles.device
        scene.frame_set(1)
        scene.cycles.device = "CPU"
        scene.render.filepath = "//character_render.mp4"
        strip.sound.filepath = "//voice_tr.wav"
        save_copy(work / "studio_demo.blend")
        result = {
            "line": LINE, "voice": voice, "audio_envelope_similarity": score,
            "bones": list(rig.pose.bones.keys()), "frames": scene.frame_end, "fps": scene.render.fps,
            "render_device": device, "video_bytes": video.stat().st_size,
            "phoneme_sample_offsets": clip.phonemes,
        }
        (work / "studio_demo.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
        for path in work.iterdir():
            path.replace(output / path.name)
    print("LEGO_STUDIO_CHARACTER_DEMO=" + json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
