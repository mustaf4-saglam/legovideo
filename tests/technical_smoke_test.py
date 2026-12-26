"""Headless Blender smoke test using official LDraw part 3001 (no story content).

Run with: python3 run_tests.py smoke
"""

from __future__ import annotations

import json
import math
import resource
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.animation_controller import animate_transform
from scripts.asset_manager import import_ldraw_model
from scripts.camera_controller import aim_camera, create_camera, validate_camera_framing
from scripts.lighting_controller import create_area_light
from scripts.render_manager import configure_render, render_mp4
from scripts.scene_manager import (
    set_animation_duration,
    set_parent,
    validate_ground_contact,
    validate_scene,
    world_bounds,
)
from scripts.settings import LIBRARY, OUTPUT, TEST_MODEL
from tests import new_test_scene


def create_stage():
    import bpy

    scene = new_test_scene()
    if bpy.app.version < (5, 1, 0):
        raise RuntimeError(f"ldr_tools_blender requires Blender >=5.1; found {bpy.app.version_string}.")
    if not (LIBRARY / "parts/3001.dat").is_file():
        raise FileNotFoundError(f"Official 3001.dat part missing under '{LIBRARY}'.")
    configure_render("preview", engine="CYCLES", use_gpu=False)
    imported = import_ldraw_model(TEST_MODEL, collection_name="Technical LDraw Test")
    brick, = [obj for obj in imported if obj.type == "MESH"]
    root, = [obj for obj in imported if obj.parent is None]
    if (not brick.get("lego_asset_sha256") or len(brick.data.vertices) != 728
            or brick.active_material.name != "4 Red"):
        raise RuntimeError("Expected a single red LDraw 3001 mesh with 728 vertices.")

    # Translate only the imported root. Its children retain the LDraw scale and axes.
    root.location.z -= world_bounds(brick)[0][2]
    low, high = world_bounds(brick)
    center = tuple((a + b) / 2 for a, b in zip(low, high))
    pivot = bpy.data.objects.new("TestModelRoot", None)
    scene.collection.objects.link(pivot)
    pivot.location = center
    set_parent(root.name, pivot.name, keep_transform=True)

    # Neutral technical stage: simple floor, camera, and light only.
    bpy.ops.mesh.primitive_plane_add(size=20.0, location=(0.0, 0.0, 0.0))
    floor = bpy.context.object
    floor.name = "TestGround"
    floor_material = bpy.data.materials.new("TestGroundMaterial")
    floor_material.diffuse_color = (0.26, 0.30, 0.36, 1.0)
    floor.data.materials.append(floor_material)

    camera = create_camera("TestCamera", location=(1.25, -1.8, center[2] + 1.25), lens=56.0)
    aim_camera(camera.name, pivot.name)
    create_area_light(
        "TestKeyLight",
        location=(-0.8, -1.2, 1.9),
        energy=39.0,
        color=(1.0, 0.97, 0.94),
        size=1.25,
        target_name=pivot.name,
    )
    create_area_light(
        "TestFillLight",
        location=(0.45, 1.15, 1.35),
        energy=12.0,
        color=(0.94, 0.97, 1.0),
        size=0.9,
        target_name=pivot.name,
    )
    scene.world = bpy.data.worlds.new("TechnicalTestWorld")
    scene.world.color = (0.46, 0.50, 0.56)
    return scene, imported, brick, pivot, floor


def build_scene():
    scene, imported, brick, pivot, floor = create_stage()
    set_animation_duration(3, fps=24)

    # Five degrees per frame; the next loop starts without duplicating the first pose.
    animate_transform(pivot.name, [
        {"frame": frame, "rotation": (0, 0, math.radians(5 * (frame - 1)))}
        for frame in (1, 37, 72)
    ], interpolation="LINEAR")
    for frame in range(1, 73):
        scene.frame_set(frame)
        if not math.isclose(pivot.rotation_euler.z, math.radians(5 * (frame - 1)), abs_tol=1e-5):
            raise RuntimeError(f"Unexpected interpolated angle at frame {frame}.")
        framing = validate_camera_framing(brick.name, margin=0.02)
        if not framing["visible"]:
            raise RuntimeError(f"Camera framing failed at frame {frame}: {framing}")
        if not validate_ground_contact(brick.name, ground_z=floor.location.z, tolerance=1e-5):
            raise RuntimeError(f"Ground contact failed at animation frame {frame}.")

    scene.frame_set(1)
    return scene, imported, brick


def main() -> None:
    import bpy

    scene, imported, brick = build_scene()
    import ldr_tools_blender

    report = validate_scene(require_camera=True, require_objects=True)
    if report["frame_end"] - report["frame_start"] + 1 != 72:
        raise RuntimeError("Expected a 72-frame (3 second at 24 FPS) technical animation.")

    output = OUTPUT / "videos/technical_smoke_test.mp4"
    started = time.monotonic()
    rendered = render_mp4(output, preset="preview", engine="CYCLES", use_gpu=False,
                          include_audio=False, full_decode=True)
    result = {
        "blender_version": bpy.app.version_string,
        "python_version": sys.version.split()[0],
        "importer": "ldr_tools_blender " + ".".join(map(str, ldr_tools_blender.bl_info["version"])),
        "ldraw_part": "3001.dat (official 2x4 brick, color code 4)",
        "imported_objects": len(imported),
        "mesh_objects": 1,
        "mesh_vertices": len(brick.data.vertices),
        "frame_range": [scene.frame_start, scene.frame_end],
        "fps": scene.render.fps,
        "resolution": [n * scene.render.resolution_percentage // 100
                       for n in (scene.render.resolution_x, scene.render.resolution_y)],
        "video_codec": scene.render.ffmpeg.codec,
        "audio_codec": scene.render.ffmpeg.audio_codec,
        "duration_seconds": (scene.frame_end - scene.frame_start + 1) / scene.render.fps,
        "camera_checks": "passed at all 72 frames",
        "ground_contact_checks": "passed at all 72 frames",
        "rotation_checks": "5 degrees per frame, all 72 frames",
        "video_check": "ffprobe H.264 stream and full FFmpeg decode passed",
        "render_engine": scene.render.engine,
        "device": scene.cycles.device,
        "render_and_verify_seconds": round(time.monotonic() - started, 2),
        "blender_peak_rss_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
        "output": str(rendered),
        "output_bytes": rendered.stat().st_size,
        "scene_validation": report,
    }
    report_path = rendered.with_suffix(".json")
    report_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print("LEGO_STUDIO_SMOKE_TEST_RESULT=" + json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
