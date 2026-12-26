"""Validate reusable control functions against actual Blender objects."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.ai_scene_api import (
    aim_camera,
    animate_camera,
    animate_character,
    clear_keyframes,
    create_area_light,
    create_camera,
    get_object,
    insert_transform_keyframe,
    move_object,
    rotate_object,
    set_animation_duration,
    set_frame_range,
    set_lighting,
    set_parent,
    validate_camera_framing,
    validate_ground_contact,
    validate_scene,
)
from tests import new_test_scene


def expect_error(callable_, error_type, message_part: str) -> None:
    try:
        callable_()
    except error_type as exc:
        if message_part not in str(exc):
            raise AssertionError(f"Expected error containing {message_part!r}; received {exc!r}.") from exc
    else:
        raise AssertionError(f"Expected {error_type.__name__} containing {message_part!r}.")


def main() -> None:
    import bpy
    from mathutils import Vector

    scene = new_test_scene()
    root = bpy.data.objects.new("ApiCharacterRoot", None)
    child = bpy.data.objects.new("ApiAccessory", None)
    target = bpy.data.objects.new("ApiTarget", None)
    for obj in (root, child, target):
        scene.collection.objects.link(obj)
    target.location = (0.0, 0.0, 0.0)
    move_object(root.name, (2.0, 0.0, 0.0))
    move_object(child.name, (1.0, 0.0, 0.0))
    rotate_object(root.name, (0.0, 0.0, 45.0), degrees=True)
    set_parent(child.name, root.name, keep_transform=True)
    assert math.isclose(child.matrix_world.translation.x, 1.0, abs_tol=1e-6)
    set_parent(child.name, None)
    assert math.isclose(child.matrix_world.translation.x, 1.0, abs_tol=1e-6)
    set_parent(child.name, root.name, keep_transform=False)
    assert math.isclose(child.matrix_world.translation.x, 2 + math.sqrt(0.5), abs_tol=1e-6)
    set_animation_duration(3.0, fps=24)
    expect_error(lambda: set_frame_range(2, 5, fps=0), ValueError, "FPS")
    assert (scene.frame_start, scene.frame_end, scene.render.fps) == (1, 72, 24)
    expect_error(lambda: move_object(root.name, (1e8, 0, 0)), ValueError, "safety limit")
    assert tuple(root.location) == (2, 0, 0)
    expect_error(lambda: animate_character(root.name, [
        {"frame": 1, "location": (3, 0, 0)},
        {"frame": 73, "rotation": (0, 0, 1)},
    ]), ValueError, "outside")
    assert root.animation_data is None and tuple(root.location) == (2, 0, 0)
    expect_error(lambda: insert_transform_keyframe(root.name, True, scale=(1, 1, 1)), ValueError, "outside")
    animate_character(root.name, [
        {"frame": 1, "location": (0.0, 0.0, 0.0)},
        {"frame": 72, "location": (0.25, 0.0, 0.0)},
    ], interpolation="LINEAR")
    for frame, scale in ((1, 1), (72, 2)):
        insert_transform_keyframe(root.name, frame, scale=(scale,) * 3, interpolation="CONSTANT")
    scene.frame_set(19)
    assert math.isclose(root.location.x, 0.25 * 18 / 71, abs_tol=1e-6), root.location.x
    assert math.isclose(root.scale.x, 1.0), root.scale.x
    insert_transform_keyframe(child.name, 20, location=(1, 2, 3))
    expect_error(lambda: clear_keyframes(child.name, frames=[20, 73]), ValueError, "outside")
    assert clear_keyframes(child.name, frames=[20]) == 1
    assert clear_keyframes(child.name, frames=[20]) == 0

    expect_error(lambda: create_camera("BadLens", lens=0.5), ValueError, "lens")
    assert "BadLens" not in scene.objects and scene.camera is None
    camera = create_camera("ApiCamera", location=(3.0, -5.0, 3.0))
    aim_camera(camera.name, target.name)
    animate_camera(camera.name, [
        {"frame": 1, "location": (3.0, -5.0, 3.0)},
        {"frame": 72, "location": (4.0, -5.0, 3.0)},
    ])
    expect_error(
        lambda: create_area_light("BadLight", location=(0, 0, 0), target_name=target.name),
        ValueError, "same world-space position",
    )
    assert "BadLight" not in scene.objects
    light = create_area_light("ApiKeyLight", location=(2.0, -3.0, 4.0), target_name=target.name)
    set_lighting(light.name, energy=600.0, color=(1.0, 0.9, 0.8), size=2.0)
    expect_error(lambda: set_lighting(light.name, energy=5, size=-1), ValueError, "size")
    expect_error(
        lambda: create_area_light(light.name, location=(0, 0, 0), target_name=target.name),
        ValueError, "same world-space position",
    )
    assert light.data.energy == 600 and tuple(light.location) == (2, -3, 4)
    set_parent(light.name, root.name, keep_transform=False)
    create_area_light(light.name, location=(2, -3, 4), target_name=target.name)
    bpy.context.view_layer.update()
    axis = light.matrix_world.to_3x3() @ Vector((0, 0, -1))
    toward_target = target.matrix_world.translation - light.matrix_world.translation
    assert axis.normalized().dot(toward_target.normalized()) > 0.99999
    scene.camera = camera
    scene.frame_set(1)
    bpy.context.view_layer.update()

    if scene.frame_end != 72:
        raise AssertionError(f"Duration setup produced frame_end={scene.frame_end}, expected 72.")
    if child.parent is not root:
        raise AssertionError("Parent assignment did not use the requested Blender objects.")
    if not validate_ground_contact(target.name, ground_z=0.0):
        raise AssertionError("Ground check did not report contact for the origin target.")
    if not validate_camera_framing(target.name)["visible"]:
        raise AssertionError("Camera framing check did not include the active target.")
    camera.data.clip_end = 2.0
    assert not validate_camera_framing(target.name)["visible"]
    camera.data.clip_end = 100.0
    move_object(target.name, (0, 0, -1))
    expect_error(lambda: validate_ground_contact(target.name), ValueError, "penetrates")
    move_object(target.name, (0, 0, 1))
    assert not validate_ground_contact(target.name)
    move_object(target.name, (0, 0, 0))
    expect_error(lambda: get_object("NoSuchObject"), LookupError, "does not exist")
    expect_error(lambda: set_parent(root.name, child.name), ValueError, "cycle")
    expect_error(lambda: move_object(root.name, (float("nan"), 0.0, 0.0)), ValueError, "non-finite")
    scene_report = validate_scene(require_camera=True, require_objects=True)
    print("LEGO_STUDIO_CONTROL_API_RESULT=" + json.dumps({
        "scene": scene_report,
        "duration_end_frame": scene.frame_end,
        "parent_check": "passed",
        "camera_and_light": "passed",
        "ground_and_framing": "passed",
        "linear_constant_and_delete": "passed",
        "validation_before_mutation": "passed",
        "missing_object_cycle_and_nonfinite_checks": "passed",
    }, sort_keys=True))


if __name__ == "__main__":
    main()
