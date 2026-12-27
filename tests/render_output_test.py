"""Check render settings, CPU retry, and failed exports in an isolated scene."""

import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.render_manager import _render, _verify_mp4, configure_render, render_mp4
from scripts.scene_manager import set_frame_range
from scripts.settings import RENDER, SETTINGS
from tests.control_api_test import expect_error
from tests.technical_smoke_test import create_stage


def check_cpu_retry(scene, path):
    import bpy

    # Inject a recoverable operator error, then let Cycles render the actual CPU frame.
    render = bpy.ops.render.render
    devices = []

    def fail_gpu(**options):
        devices.append(scene.cycles.device)
        if scene.cycles.device == "GPU":
            raise RuntimeError("Simulated GPU error for the CPU retry test")
        return render(**options)

    scene.cycles.device = "GPU"
    with patch.object(bpy, "ops") as ops:
        ops.render.render.side_effect = fail_gpu
        _render(path, video=False)
    previous = path.read_bytes()
    assert devices == ["GPU", "CPU"] and previous.startswith(b"\x89PNG\r\n\x1a\n")
    with patch.object(bpy, "ops") as ops:
        ops.render.render.return_value = {"CANCELLED"}
        expect_error(lambda: _render(path, video=False), RuntimeError, "CANCELLED")
    assert path.read_bytes() == previous


def main():
    scene, *_ = create_stage()
    original = scene.render.filepath
    for preset in ("final", "character", "preview"):
        device = configure_render(preset, engine="CYCLES", use_gpu=False)
        assert device == "CPU"
        profile = RENDER[preset]
        assert [scene.render.resolution_x, scene.render.resolution_y] == profile["resolution"]
        assert scene.render.resolution_percentage == profile["resolution_percentage"]
        assert scene.cycles.samples == profile["samples"]
        assert scene.cycles.use_denoising == profile["denoise"]

    with tempfile.TemporaryDirectory() as folder:
        with tempfile.TemporaryDirectory(dir=folder) as images:
            check_cpu_retry(scene, Path(images) / "fallback.png")
        path = Path(folder) / "existing.mp4"
        set_frame_range(1, 1, fps=24)
        render_mp4(path, use_gpu=False, include_audio=False, full_decode=True)
        previous = path.read_bytes()
        assert previous and scene.render.filepath == original
        scene.render.ffmpeg.audio_codec = "AAC"
        expect_error(lambda: _verify_mp4(path, scene, False), RuntimeError, "single AAC")
        scene.render.ffmpeg.audio_codec = "NONE"
        set_frame_range(1, 2)
        expect_error(lambda: _verify_mp4(path, scene, False), RuntimeError, "2 frames")

        # Let Blender write a fresh movie, then fail the check before publication.
        with patch.dict(SETTINGS["ffmpeg"], probe=str(Path(folder) / "missing-ffprobe")):
            expect_error(
                lambda: render_mp4(path, use_gpu=False, include_audio=False),
                RuntimeError, "Cannot verify",
            )
        assert path.read_bytes() == previous and scene.render.filepath == original
        assert list(Path(folder).iterdir()) == [path]

        set_frame_range(1, 1)
        render_mp4(path, use_gpu=False, include_audio=True)
        scene.render.ffmpeg.audio_codec = "NONE"
        expect_error(lambda: _verify_mp4(path, scene, False), RuntimeError, "Unexpected audio")

    print("LEGO_STUDIO_RENDER_RESULT=" + json.dumps({
        "presets": "passed",
        "cpu_retry_after_simulated_gpu_error": "passed",
        "frame_and_audio_checks": "passed",
        "previous_output_preserved": "passed",
    }))


if __name__ == "__main__":
    main()
