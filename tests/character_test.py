"""Validate two independent LDraw rigs, poses, expression keys and dialogue timing."""

import json
import math
import sys
import tempfile
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.ai_scene_api import (
    animate_expression,
    create_character,
    lip_sync,
    play_motion,
    render_mp4,
    set_animation_duration,
    set_expression,
    synthesize_voice,
    validate_ground_contact,
)
from scripts.character_rig import EXPRESSIONS, VISEMES
from scripts.motion_controller import MOTIONS
from scripts.scene_manager import world_bounds
from tests import new_test_scene
from tests.control_api_test import expect_error


def check_rig(scene, rig, other):
    assert len(rig.data.bones) == 9 and rig.data != other.data
    pieces = [obj for obj in rig.children if obj.get("ldraw_part")]
    assert len(pieces) == 10
    assert all(obj.parent_type == "BONE" and obj.data.polygons and obj.get("lego_asset_sha256") for obj in pieces)
    assert rig.data.bones["Hand.R"].parent.name == "Arm.R"
    assert rig.data.bones["Arm.R"].parent.name == "Torso"
    assert rig.data.bones["Head"].parent.name == "Torso"
    assert validate_ground_contact(rig.name, tolerance=1e-5)
    assert math.isclose(world_bounds(other)[0][0] - world_bounds(rig)[0][0], 2, abs_tol=1e-5)
    before = set(scene.objects)
    expect_error(lambda: create_character(rig.name), ValueError, "already in use")
    assert set(scene.objects) == before

    face = rig["studio_face"]
    keys = face.data.shape_keys.key_blocks
    assert face.parent_bone == "Head" and face.data != other["studio_face"].data
    for name in EXPRESSIONS + VISEMES:
        assert keys[name].value == 0
        assert any((a.co - b.co).length > 1e-5 for a, b in zip(keys[name].data, keys["Basis"].data))
    expect_error(lambda: set_expression(rig.name, "Missing"), LookupError, "no shape key")
    expect_error(lambda: animate_expression(rig.name, "Blink", [(1, 1), (2, 1.1)]), ValueError, "0..1")
    assert face.data.shape_keys.animation_data is None and keys["Blink"].value == 0
    set_expression(rig.name, "Frown", value=0.5)
    assert keys["Frown"].value == 0.5 and other["studio_face"].data.shape_keys.key_blocks["Frown"].value == 0
    set_expression(rig.name, "Frown", value=0)
    animate_expression(rig.name, "Blink", [(1, 0), (5, 1), (7, 0)])
    scene.frame_set(3)
    assert math.isclose(keys["Blink"].value, 0.5, abs_tol=1e-6)


def check_motion(scene, rig):
    expect_error(lambda: play_motion(rig.name, "walk", start_frame=3, end_frame=2), ValueError, "cycles")
    expect_error(lambda: play_motion(rig.name, "walk", start_frame=3, end_frame=11, distance=float("nan")),
                 ValueError, "distance")
    assert rig.animation_data is None
    for index, motion in enumerate(MOTIONS):
        start = 1 + 25 * index
        play_motion(rig.name, motion, start_frame=start, end_frame=start + 24)
        heights, poses = [], []
        for frame in range(start, start + 25):
            scene.frame_set(frame)
            heights.append(world_bounds(rig)[0][2])
            poses.append({bone.name: bone.rotation_quaternion.angle for bone in rig.pose.bones})
            # The hand must follow its arm, even as the wrist twists.
            arm, hand = rig.pose.bones["Arm.R"], rig.pose.bones["Hand.R"]
            assert (arm.tail - hand.head).length < 1e-5
        assert min(heights) >= -1e-5 and abs(heights[-1]) < 1e-5, (motion, heights)
        if motion == "walk":
            assert max(heights) < 1e-5 and rig.location.y < -0.4
        if motion in {"run", "jump"}:
            assert max(heights) > (0.30 if motion == "jump" else 0.05)
        if motion == "wave":
            assert max(p["Arm.R"] for p in poses) > 2 and max(p["Hand.R"] for p in poses) > 0.25
        if motion in {"nod", "look", "idle"}:
            assert max(p["Head"] for p in poses) > 0.02


def check_dialogue(scene, rig, other, folder):
    path = folder / "voice.wav"
    text = "Merhaba! Bir, iki, üç."
    voice = synthesize_voice(text, path)
    expect_error(lambda: synthesize_voice(text, path), FileExistsError, "already exists")
    expect_error(lambda: synthesize_voice("  ", path), ValueError, "speech text")
    expect_error(lambda: lip_sync(rig.name, voice, start_frame=scene.frame_end), ValueError, "outside")
    silent = folder / "silent.wav"
    with wave.open(str(silent), "wb") as wav:
        wav.setparams((2, 2, 48000, 0, "NONE", "not compressed"))
        wav.writeframes(bytes(4800 * 2 * 2))
    expect_error(lambda: lip_sync(rig.name, silent, start_frame=5), ValueError, "no audible samples")
    scene.frame_step = 2
    expect_error(lambda: lip_sync(rig.name, voice, start_frame=5), ValueError, "frame_step=1")
    scene.frame_step = 1
    assert scene.sequence_editor is None
    report = lip_sync(rig.name, voice, start_frame=5)
    assert report["mode"] == "phonemes" and report["speaking_frames"] > 10
    strip, = scene.sequence_editor.strips
    assert strip.left_handle == 5 and strip.channel == 1 and strip.type == "SOUND"
    assert strip["studio_lip_frames"] == report["end_frame"] - report["start_frame"] + 1
    assert strip["studio_fps"] == scene.render.fps / scene.render.fps_base
    expect_error(lambda: lip_sync(other.name, path, start_frame=5), ValueError, "overlaps")
    expect_error(lambda: lip_sync(rig.name, path, start_frame=5, channel=2), ValueError, "overlaps")
    expect_error(lambda: render_mp4(folder / "wrong-fps.mp4", fps=30), ValueError, "speech FPS")
    scene.render.fps = 30
    expect_error(lambda: render_mp4(folder / "changed-fps.mp4"), ValueError, "speech FPS")
    scene.render.fps = 24
    assert len(scene.sequence_editor.strips) == 1

    # The same audio without its text/timing data exercises the recorded-WAV path.
    take = lip_sync(other.name, path, start_frame=5, channel=2)
    assert take["mode"] == "amplitude" and take["speaking_frames"] > 10
    with wave.open(str(path)) as wav:
        rate = wav.getframerate()
    keys = rig["studio_face"].data.shape_keys.key_blocks
    other_keys = other["studio_face"].data.shape_keys.key_blocks
    checked = set()
    for frame in range(1, report["end_frame"] + 3):
        scene.frame_set(frame)
        values = [keys[name].value for name in VISEMES]
        assert max(other_keys[name].value for name in VISEMES[1:]) == 0
        if frame < 5 or frame > report["end_frame"]:
            assert not any(values) and other_keys["MouthOpen"].value == 0
            continue
        sample = (frame - 5 + 0.5) * rate / scene.render.fps
        sound = next((s for i, s in reversed(voice.phonemes) if i <= sample), "").strip("ˈˌː")
        if sound in {"", "m", "b", "p"}:
            assert not any(values)
            checked.add("closed")
        if sound in {"a", "ɪ", "ø", "tʃ"}:
            index = {"a": 0, "ɪ": 1, "ø": 2, "tʃ": 3}[sound]
            assert values[index] > 0.8, (frame, sound, values)
            checked.add(VISEMES[index])
    assert checked == {"closed", *VISEMES}

    # Consecutive WAV takes must not overwrite the last shape of the prior take.
    short = folder / "short.wav"
    with wave.open(str(path)) as src, wave.open(str(short), "wb") as dst:
        dst.setparams(src.getparams())
        src.setpos(round(rate * 0.10))
        dst.writeframes(src.readframes(rate // 12))
    lip_sync(rig.name, short, start_frame=80)
    lip_sync(rig.name, short, start_frame=82)
    scene.frame_set(81)
    assert keys["MouthOpen"].value > 0
    return report


def main():
    scene = new_test_scene()
    set_animation_duration(10, fps=24)
    rig = create_character("A")
    other = create_character("B", location=(2, 0, 0))
    check_rig(scene, rig, other)
    check_motion(scene, rig)
    with tempfile.TemporaryDirectory() as directory:
        report = check_dialogue(scene, rig, other, Path(directory))
    print("LEGO_STUDIO_CHARACTER_RESULT=" + json.dumps({
        "independent_rigs": 2, "motions": MOTIONS, "expressions": EXPRESSIONS,
        "visemes": VISEMES, "speech": report, "wav_amplitude": "passed",
    }))


if __name__ == "__main__":
    main()
