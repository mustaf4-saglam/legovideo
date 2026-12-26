"""Preview/final rendering and MP4 export helpers."""

from __future__ import annotations

import json
import logging
import math
import os
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path

from .scene_manager import validate_fps, validate_scene
from .settings import RENDER, SETTINGS

PRESETS = {name: RENDER[name] for name in ("preview", "character", "final")}
DEFAULT_GPU = RENDER["device_default"] == "GPU"
LOG = logging.getLogger(__name__)


def configure_cycles_device(*, prefer_gpu: bool = True) -> str:
    """Select Cycles CUDA/OptiX when available; otherwise explicitly use CPU."""
    import bpy
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    if not prefer_gpu:
        return "CPU"
    addon = bpy.context.preferences.addons.get("cycles")
    if addon is not None:
        prefs = addon.preferences
        for backend in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = backend
                prefs.get_devices()
                devices = list(prefs.devices)
                if any(device.type == backend for device in devices):
                    for device in devices:
                        device.use = device.type == backend
                    scene.cycles.device = "GPU"
                    return backend
            except (TypeError, RuntimeError, ValueError) as exc:
                LOG.warning("Cycles %s unavailable: %s", backend, exc)
    LOG.warning("No compatible NVIDIA device found. Using Cycles CPU.")
    return "CPU"


def configure_render(preset: str = "preview", *, engine: str = RENDER["engine"], use_gpu: bool = DEFAULT_GPU) -> str | None:
    import bpy
    if preset not in PRESETS:
        raise ValueError(f"Unknown render preset '{preset}'; choose from {', '.join(PRESETS)}.")
    if engine == "BLENDER_EEVEE_NEXT":
        engine = "BLENDER_EEVEE"
    if engine not in {"CYCLES", "BLENDER_EEVEE"}:
        raise ValueError(f"Render engine '{engine}' is not supported by this Blender build.")
    scene = bpy.context.scene
    try:
        scene.render.engine = engine
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Render engine '{engine}' could not be activated by this Blender build.") from exc
    values = PRESETS[preset]
    scene.render.resolution_x, scene.render.resolution_y = values["resolution"]
    scene.render.resolution_percentage = values["resolution_percentage"]
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.render.use_file_extension = True
    scene.render.threads_mode = "FIXED"
    scene.render.threads = max(1, min(os.cpu_count() or 1, RENDER["max_threads"]))
    if engine == "CYCLES":
        scene.cycles.samples = values["samples"]
        scene.cycles.use_denoising = values["denoise"]
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
        scene.cycles.denoising_use_gpu = False
        return configure_cycles_device(prefer_gpu=use_gpu)
    if hasattr(scene, "eevee"):
        scene.eevee.taa_render_samples = values["samples"]
    return None


def _verify_mp4(path: Path, scene, full_decode: bool) -> None:
    """Check the video and, for silent exports, the container duration and streams."""
    tools = SETTINGS["ffmpeg"]
    render = scene.render
    fps = render.fps / render.fps_base
    frames = (scene.frame_end - scene.frame_start) // scene.frame_step + 1
    size = tuple(x * render.resolution_percentage // 100 for x in (render.resolution_x, render.resolution_y))
    try:
        probe = subprocess.run(
            [tools["probe"], "-v", "error", "-show_entries",
             "format=format_name,duration:stream=codec_type,codec_name,width,height,avg_frame_rate,nb_frames,duration",
             "-of", "json", path], capture_output=True, text=True, check=True, timeout=60,
        )
        data = json.loads(probe.stdout)
        stream, = [s for s in data["streams"] if s["codec_type"] == "video"]
        if not (
            "mp4" in data["format"]["format_name"].split(",")
            and stream["codec_name"] == "h264"
            and (stream["width"], stream["height"]) == size
            and int(stream["nb_frames"]) == frames
            and math.isclose(float(Fraction(stream["avg_frame_rate"])), fps, rel_tol=1e-5)
            and math.isclose(float(stream["duration"]), frames / fps, abs_tol=0.001, rel_tol=1e-5)
        ):
            raise RuntimeError(f"Expected H.264 {size}, {frames} frames at {fps} fps, got {stream}.")
        audio = [s for s in data["streams"] if s["codec_type"] == "audio"]
        if render.ffmpeg.audio_codec == "NONE":
            if audio:
                raise RuntimeError("Unexpected audio stream in silent MP4.")
            # AAC can add container padding; a silent MP4 should match the video.
            duration = float(data["format"]["duration"])
            if not math.isclose(duration, frames / fps, abs_tol=0.001, rel_tol=1e-5):
                raise RuntimeError(f"Expected silent MP4 duration {frames / fps}s, got {duration}s.")
        elif len(audio) != 1 or audio[0]["codec_name"] != "aac":
            raise RuntimeError(f"Expected a single AAC track, got {audio}.")
        if full_decode:
            subprocess.run(
                [tools["binary"], "-nostdin", "-v", "error", "-xerror", "-i", path,
                 "-map", "0:v:0", "-map", "0:a?", "-f", "null", "-"],
                check=True, capture_output=True, text=True,
            )
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(f"{exc.cmd[0]} rejected '{path.name}': {exc.stderr.strip()}") from exc
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, IndexError, ZeroDivisionError) as exc:
        raise RuntimeError(f"Cannot verify '{path.name}': {exc}") from exc


def _render(destination: Path, *, video: bool, full_decode: bool = False) -> Path:
    """Only publish a new file after Blender finished and its output was verified."""
    import bpy

    scene = bpy.context.scene
    validate_scene(require_camera=True, require_objects=True)
    previous = scene.render.filepath
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(dir=destination.parent, prefix=".render-") as work:
            staged = Path(work) / destination.name
            scene.render.filepath = str(staged)
            try:
                status = bpy.ops.render.render(animation=video, write_still=not video)
            except RuntimeError as exc:
                if scene.render.engine != "CYCLES" or scene.cycles.device != "GPU":
                    raise
                LOG.warning("GPU render failed: %s. Retrying on CPU.", exc)
                scene.cycles.device = "CPU"
                staged = Path(work) / f"cpu-{destination.name}"
                scene.render.filepath = str(staged)
                status = bpy.ops.render.render(animation=video, write_still=not video)
            if "FINISHED" not in status or not staged.is_file() or not staged.stat().st_size:
                raise RuntimeError(f"No completed render (operator: {status}).")
            if video:
                _verify_mp4(staged, scene, full_decode)
            staged.replace(destination)
    except (OSError, RuntimeError) as exc:
        raise RuntimeError(f"Render failed for '{destination}': {exc}") from exc
    finally:
        scene.render.filepath = previous
    return destination


def render_scene(output_path: str | os.PathLike, *, preset: str = "preview", use_gpu: bool = DEFAULT_GPU) -> Path:
    """Render the current frame as a PNG."""
    destination = Path(output_path).expanduser().resolve().with_suffix(".png")
    configure_render(preset, use_gpu=use_gpu)
    return _render(destination, video=False)


def render_mp4(
    output_path: str | os.PathLike,
    *,
    preset: str = "preview",
    fps: int | None = None,
    engine: str = RENDER["engine"],
    use_gpu: bool = DEFAULT_GPU,
    include_audio: bool = True,
    full_decode: bool = False,
) -> Path:
    """Publish an H.264 MP4 after checking its streams and optional full decode."""
    import bpy
    destination = Path(output_path).expanduser().resolve()
    if destination.suffix.lower() != ".mp4":
        raise ValueError("Video output path must end in .mp4.")
    if fps is not None:
        validate_fps(fps)
    scene = bpy.context.scene
    if include_audio and scene.sequence_editor:
        current_fps = scene.render.fps / scene.render.fps_base
        output_fps = fps if fps is not None else current_fps
        for strip in scene.sequence_editor.strips:
            if "studio_speaker" in strip and (
                scene.frame_step != 1 or not math.isclose(strip.get("studio_fps", current_fps), output_fps, rel_tol=1e-5)
            ):
                raise ValueError("Keep the original speech FPS and frame_step=1 or retime the lip keys.")
    configure_render(preset, engine=engine, use_gpu=use_gpu)
    if fps is not None:
        scene.render.fps = fps
        scene.render.fps_base = 1.0
    if scene.frame_end < scene.frame_start:
        raise ValueError(f"Invalid animation frame range {scene.frame_start}..{scene.frame_end}.")
    scene.render.image_settings.media_type = "VIDEO"
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
    scene.render.ffmpeg.audio_codec = "AAC" if include_audio else "NONE"
    scene.render.use_file_extension = True
    return _render(destination, video=True, full_decode=full_decode)
