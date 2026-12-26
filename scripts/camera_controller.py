"""Active-camera creation, animation, aiming, and framing checks."""

from __future__ import annotations

import math

from .animation_controller import animate_transform
from .scene_manager import (
    aimed_basis,
    bounds_from_corners,
    get_object,
    vector3,
    world_corners,
)


def create_camera(name: str = "StudioCamera", *, location=(4.0, -6.0, 4.0), lens: float = 50.0):
    import bpy
    if not name:
        raise ValueError("Camera name must not be empty.")
    lens = float(lens)
    limits = bpy.types.Camera.bl_rna.properties["lens"]
    if not math.isfinite(lens) or not limits.hard_min <= lens <= limits.hard_max:
        raise ValueError(f"Camera lens must be between {limits.hard_min} and {limits.hard_max} mm.")
    location = vector3(location, "Camera location")
    existing = get_object(name, required=False)
    if existing is not None:
        if existing.type != "CAMERA":
            raise TypeError(f"Object '{name}' already exists and is not a camera.")
        camera = existing
    else:
        data = bpy.data.cameras.new(f"{name}Data")
        camera = bpy.data.objects.new(name, data)
        bpy.context.scene.collection.objects.link(camera)
    camera.location = location
    camera.data.lens = lens
    bpy.context.scene.camera = camera
    return camera


def aim_camera(camera_name: str, target_name: str) -> None:
    import bpy
    camera = get_object(camera_name)
    target = get_object(target_name)
    if camera.type != "CAMERA":
        raise TypeError(f"Object '{camera_name}' is not a camera.")
    camera.matrix_basis = aimed_basis(camera, camera.location, target)
    bpy.context.view_layer.update()


def animate_camera(camera_name: str, keyframes: list[dict], *, interpolation: str = "BEZIER") -> None:
    camera = get_object(camera_name)
    if camera.type != "CAMERA":
        raise TypeError(f"Object '{camera_name}' is not a camera.")
    animate_transform(camera_name, keyframes, interpolation=interpolation)


def validate_camera_framing(target_name: str, *, margin: float = 0.02) -> dict:
    """Report whether every target bounding-box corner lies inside the camera."""
    import bpy
    from bpy_extras.object_utils import world_to_camera_view

    scene = bpy.context.scene
    camera = scene.camera
    if camera is None or camera.type != "CAMERA" or camera.name not in scene.objects:
        raise RuntimeError("Cannot validate framing: active scene has no camera.")
    if not 0.0 <= margin < 0.5:
        raise ValueError("Camera framing margin must be in the range [0, 0.5).")
    target = get_object(target_name)
    corners = world_corners(target)
    camera = camera.evaluated_get(bpy.context.evaluated_depsgraph_get())
    if camera.data.type not in {"PERSP", "ORTHO"}:
        raise ValueError("Framing checks support perspective and orthographic cameras.")
    projected = [world_to_camera_view(scene, camera, corner) for corner in corners]
    behind = [point for point in projected if point.z <= 0]
    clipped = [point for point in projected if not camera.data.clip_start <= point.z <= camera.data.clip_end]
    outside = [point for point in projected if point.x < margin or point.x > 1 - margin or point.y < margin or point.y > 1 - margin]
    return {
        "target": target.name,
        "visible": not clipped and not outside,
        "behind_camera_corners": len(behind),
        "clipped_corners": len(clipped),
        "outside_frame_corners": len(outside),
        "bounds": bounds_from_corners(corners),
    }
