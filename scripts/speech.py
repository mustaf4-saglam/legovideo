"""Offline narration and timed lip keys for generated or recorded speech."""

import json
import math
import subprocess
import sys
import tempfile
import wave
from array import array
from dataclasses import dataclass
from pathlib import Path

from .animation_controller import _check_frame
from .character_controller import animate_expression
from .character_rig import VISEMES, get_character
from .settings import SPEECH


@dataclass(frozen=True)
class VoiceClip:
    path: Path
    # Offsets are PCM samples in the WAV, independent of the project's frame rate.
    phonemes: tuple[tuple[int, str], ...]


def synthesize_voice(
    text: str, output_path, *, voice: str = SPEECH["voice"], rate: int = SPEECH["rate"],
    pitch: int = SPEECH["pitch"], overwrite: bool = False,
) -> VoiceClip:
    """Generate a local PCM WAV and matching phoneme events without playing audio."""
    if not isinstance(text, str) or not text.strip() or "\x00" in text:
        raise ValueError("Supply non-empty speech text without NUL characters.")
    if not isinstance(voice, str) or not voice or type(rate) is not int or not 80 <= rate <= 450:
        raise ValueError("Supply an installed voice and a rate of 80..450 words per minute.")
    if type(pitch) is not int or not 0 <= pitch <= 99:
        raise ValueError("Voice pitch must be an integer in 0..99.")
    path = Path(output_path).expanduser().resolve()
    if path.suffix.lower() != ".wav":
        raise ValueError("Voice output must be a WAV file.")
    if path.exists() and not overwrite:
        raise FileExistsError(f"Voice file already exists: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    # eSpeak's callback and voice are global. Keep native state out of Blender.
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        candidate = Path(folder) / "voice.wav"
        request = {
            "text": text, "output": str(candidate), "library": SPEECH["library"],
            "voice": voice, "rate": rate, "pitch": pitch,
        }
        worker = subprocess.run(
            [sys.executable, "-I", Path(__file__).with_name("_espeak.py")],
            input=json.dumps(request), capture_output=True, text=True, timeout=120, check=False,
        )
        if worker.returncode:
            raise RuntimeError(f"eSpeak NG synthesis failed ({worker.returncode}): {worker.stderr.strip()}")
        events = tuple((offset, symbol) for offset, symbol in json.loads(worker.stdout))
        with wave.open(str(candidate)) as wav:
            if not wav.getnframes() or wav.getsampwidth() != 2 or not events:
                raise RuntimeError("Invalid synthesized WAV or missing phoneme data.")
        candidate.replace(path)
    return VoiceClip(path, events)


def _mouth(symbol):
    """Approximate Turkish IPA mouth shapes: open, wide, rounded, narrow."""
    symbol = symbol.strip("ˈˌː")
    if not symbol or symbol in {"p", "m", "b"}:
        return (0, 0, 0, 0)
    if symbol[0] in "oɔøœuyʊʏ":
        return (0, 0, 1, 0)
    if symbol[0] in "iɪeɛæ":
        return (0, 1, 0, 0)
    if symbol[0] in "aɑɐʌɯə":
        return (0.95, 0, 0, 0)
    if symbol[0] in "fvsʃzʒ" or symbol in {"tʃ", "dʒ"}:
        return (0, 0, 0, 0.9)
    return (0.28, 0, 0, 0)


def _speech_frames(wav, fps, phonemes):
    rate, count = wav.getframerate(), wav.getnframes()
    if wav.getsampwidth() != 2 or wav.getnchannels() not in (1, 2) or not count:
        raise ValueError("Use a non-empty 16-bit mono or stereo PCM WAV.")
    frame_count = math.ceil(count * fps / rate)
    if phonemes:
        previous = -1
        for offset, symbol in phonemes:
            if not isinstance(symbol, str) or not 0 <= offset <= count or offset < previous:
                raise ValueError("Invalid or unsorted phoneme times for this WAV.")
            previous = offset
        weights, index = [], 0
        for frame in range(frame_count):
            center = (frame + 0.5) * rate / fps
            while index < len(phonemes) and phonemes[index][0] <= center:
                index += 1
            weights.append(_mouth(phonemes[index - 1][1] if index else ""))
        return weights

    # No transcript or recognizer is needed for a recorded take. Estimate only
    # jaw opening from frame RMS; do not present these values as phonemes.
    levels = []
    for frame in range(frame_count):
        stop = min(count, round((frame + 1) * rate / fps))
        samples = array("h", wav.readframes(max(0, stop - wav.tell())))
        levels.append(math.sqrt(sum(x * x for x in samples) / max(1, len(samples))))
    peak = max(levels)
    if peak < 1:
        raise ValueError("The supplied recording contains no audible samples.")
    return [(min(1.0, max(0.0, (rms / peak - 0.035) * 1.85)), 0, 0, 0) for rms in levels]


def lip_sync(character_name: str, clip, *, start_frame: int, channel: int = 1, volume: float = 1.0):
    """Place a voice strip and key the same time range on the character's mouth."""
    import bpy

    scene = bpy.context.scene
    rig = get_character(character_name)
    _check_frame(start_frame)
    if type(channel) is not int or not 1 <= channel <= 128 or not 0 <= volume <= 1:
        raise ValueError("Use an audio channel in 1..128 and volume in 0..1.")
    if scene.frame_step != 1:
        raise ValueError("Speech synchronization requires frame_step=1.")
    path = clip.path if isinstance(clip, VoiceClip) else Path(clip).expanduser().resolve()
    events = clip.phonemes if isinstance(clip, VoiceClip) else ()
    fps = scene.render.fps / scene.render.fps_base
    with wave.open(str(path), "rb") as wav:
        end_frame = start_frame + math.ceil(wav.getnframes() * fps / wav.getframerate()) - 1
        _check_frame(end_frame)
        weights = _speech_frames(wav, fps, events)
    face = rig["studio_face"]
    if not face.data.shape_keys or any(name not in face.data.shape_keys.key_blocks for name in VISEMES):
        raise ValueError(f"Missing speech shape keys on {face.name}.")
    editor = scene.sequence_editor
    guard_before = start_frame > scene.frame_start
    guard_after = end_frame < scene.frame_end
    if editor:
        for existing in editor.strips:
            same_speaker = existing.get("studio_speaker") == rig.name
            stop = existing.right_handle
            if same_speaker:
                # Blender rounds strip length. Keep the last partial mouth frame
                # and don't insert rest keys on top of a neighbouring line.
                stop = max(stop, existing.left_handle + existing.get("studio_lip_frames", 0))
                guard_before &= stop != start_frame
                guard_after &= existing.left_handle != end_frame + 1
            overlaps = existing.left_handle <= end_frame and stop > start_frame
            if overlaps and (existing.channel == channel or same_speaker):
                raise ValueError("Speech overlaps an occupied channel or the same speaker.")
    editor = editor or scene.sequence_editor_create()
    strip = editor.strips.new_sound(f"{rig.name}: {path.stem}", str(path), channel, start_frame)
    strip.volume = volume
    strip.show_waveform = True
    strip["studio_speaker"] = rig.name
    strip["studio_lip_frames"] = len(weights)
    strip["studio_fps"] = fps
    scene.use_audio = True
    scene.render.use_sequencer = True
    try:
        for index, name in enumerate(VISEMES):
            keys = [(start_frame + frame, w[index]) for frame, w in enumerate(weights)]
            if guard_before:
                keys.insert(0, (start_frame - 1, 0))
            if guard_after:
                keys.append((end_frame + 1, 0))
            animate_expression(rig.name, name, keys)
    except Exception:
        editor.strips.remove(strip)
        raise
    scene.frame_set(scene.frame_current, subframe=scene.frame_subframe)
    return {
        "mode": "phonemes" if events else "amplitude",
        "start_frame": start_frame, "end_frame": end_frame, "channel": channel,
        "phonemes": len(events), "speaking_frames": sum(any(row) for row in weights),
    }
