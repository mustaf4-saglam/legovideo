"""Scene and object utilities with validation and actionable errors."""

from __future__ import annotations

import math
from typing import Any

from .settings import RENDER


def _bpy():
    try:
        import bpy
    except ImportError as exc:  # pragma: no cover - only executes outside Blender
        raise RuntimeError("This operation must run inside Blender's Python runtime.") from exc
    return bpy


def get_object(name: str, *, required: bool = True):
    """Return a Blender object by exact name or raise a clear error."""
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Object name must be a non-empty string.")
    obj = _bpy().context.scene.objects.get(name)
    if obj is None and required:
        raise LookupError(f"Blender object '{name}' does not exist in the active scene.")
    return obj


def vector3(value, label: str, *, max_abs: float = 1_000_000.0) -> tuple[float, float, float]:
    """Validate before writing: Blender may otherwise clamp or retain invalid values."""
    try:
        if isinstance(value, (str, bytes)):
            raise TypeError
        x, y, z = value
        result = (float(x), float(y), float(z))
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{label} must contain exactly three numeric values.") from exc
    if not all(math.isfinite(component) for component in result):
        raise ValueError(f"{label} contains a non-finite coordinate: {result}")
    if any(abs(component) > max_abs for component in result):
        raise ValueError(f"{label} exceeds the safety limit {max_abs}.")
    return result


def move_object(name: str, location) -> None:
    """Move a named object after validating its destination coordinates."""
    obj = get_object(name)
    obj.location = vector3(location, f"Object '{name}' destination")


def rotate_object(name: str, rotation, *, degrees: bool = False) -> None:
    """Set a named object's Euler rotation (radians by default)."""
    obj = get_object(name)
    values = vector3(rotation, f"Object '{name}' rotation")
    if degrees:
        values = tuple(math.radians(value) for value in values)
    obj.rotation_mode = "XYZ"
    obj.rotation_euler = values


def aimed_basis(obj, location, target):
    """Compute the local pose of a camera or area light before writing it."""
    from mathutils import Matrix, Vector

    _bpy().context.view_layer.update()
    origin = Vector(location)
    point = target.matrix_world.translation.copy()
    scale = (1, 1, 1)
    if obj is not None:
        if obj == target:
            raise ValueError("An object cannot aim at itself.")
        origin += obj.delta_location
        scale = obj.matrix_basis.to_scale()
        if obj.parent is not None:
            parent_space = obj.parent.matrix_world @ obj.matrix_parent_inverse
            try:
                point = parent_space.inverted() @ point
            except ValueError as exc:
                raise ValueError(f"Parent '{obj.parent.name}' has a non-invertible transform.") from exc
    direction = point - origin
    if direction.length < 1e-7:
        raise ValueError("Object and target have the same world-space position.")
    return Matrix.LocRotScale(origin, direction.to_track_quat("-Z", "Y"), scale)


def validate_fps(fps: int) -> None:
    maximum = _bpy().context.scene.render.bl_rna.properties["fps"].hard_max
    if type(fps) is not int or not 1 <= fps <= maximum:
        raise ValueError(f"FPS must be an integer between 1 and {maximum}.")


def set_animation_duration(duration_seconds: float, *, fps: int = RENDER["video"]["fps"], start_frame: int = 1) -> int:
    """Set scene range from a duration in seconds; return the inclusive end frame."""
    duration = float(duration_seconds)
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Animation duration must be a finite positive number of seconds.")
    validate_fps(fps)
    if type(start_frame) is not int or start_frame < 0:
        raise ValueError("start_frame must be a non-negative integer.")
    if not math.isfinite(duration * fps):
        raise ValueError("Duration exceeds Blender's frame limit.")
    frame_count = round(duration * fps)
    if frame_count < 1:
        raise ValueError("Duration is shorter than one frame at the selected FPS.")
    end_frame = start_frame + frame_count - 1
    set_frame_range(start_frame, end_frame, fps=fps)
    return end_frame


def set_frame_range(start: int, end: int, *, fps: int | None = None) -> None:
    """Set a valid inclusive frame range and optionally the scene frame rate."""
    scene = _bpy().context.scene
    maximum = scene.bl_rna.properties["frame_end"].hard_max
    if type(start) is not int or type(end) is not int or not 0 <= start <= end <= maximum:
        raise ValueError(f"Invalid frame range {start}..{end}; expected 0 <= start <= end <= {maximum}.")
    if fps is not None:
        validate_fps(fps)
    scene.frame_start, scene.frame_end = start, end
    if fps is not None:
        scene.render.fps = fps
        scene.render.fps_base = 1.0


def validate_object_transform(name: str, *, max_abs: float = 1_000_000.0):
    """Validate location, rotation, and scale for NaN/Inf and extreme values."""
    obj = get_object(name)
    for label, vector in (("location", obj.location), ("rotation", obj.rotation_euler), ("scale", obj.scale)):
        vector3(vector, f"Object '{name}' {label}", max_abs=max_abs)
    return obj


def world_corners(obj) -> list:
    """Use the evaluated meshes of a hierarchy, including rigid bone attachments."""
    from mathutils import Vector
    bpy = _bpy()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    objects = [obj]
    if obj.type in {"EMPTY", "ARMATURE"}:
        scene = bpy.context.scene
        objects = [child for child in obj.children_recursive
                   if child.type == "MESH" and child.name in scene.objects and not child.hide_render]
        if not objects:
            return [obj.evaluated_get(depsgraph).matrix_world.translation.copy()]
    corners = []
    for item in objects:
        evaluated = item.evaluated_get(depsgraph)
        corners.extend(evaluated.matrix_world @ Vector(corner) for corner in evaluated.bound_box)
    return corners


def bounds_from_corners(corners) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    mins = tuple(min(float(c[i]) for c in corners) for i in range(3))
    maxs = tuple(max(float(c[i]) for c in corners) for i in range(3))
    return vector3(mins, "World minimum"), vector3(maxs, "World maximum")


def world_bounds(obj) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """Return evaluated world-space axis-aligned bounds."""
    return bounds_from_corners(world_corners(obj))


def validate_ground_contact(name: str, *, ground_z: float = 0.0, tolerance: float = 0.02) -> bool:
    """Check that an object's lowest world-space point is at (or above) a ground plane."""
    if not math.isfinite(ground_z) or not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError("ground_z must be finite and tolerance must be finite and non-negative.")
    obj = get_object(name)
    mins, _ = world_bounds(obj)
    if mins[2] < ground_z - tolerance:
        raise ValueError(
            f"Object '{name}' penetrates the ground: bottom Z={mins[2]:.4f}, "
            f"ground Z={ground_z:.4f}, tolerance={tolerance:.4f}."
        )
    return abs(mins[2] - ground_z) <= tolerance


def set_parent(child_name: str, parent_name: str | None, *, keep_transform: bool = True):
    """Parent objects by name while rejecting cycles and preserving world transforms."""
    child = get_object(child_name)
    parent = get_object(parent_name) if parent_name is not None else None
    if child == parent:
        raise ValueError("An object cannot be parented to itself.")
    cursor = parent
    while cursor is not None:
        if cursor == child:
            raise ValueError(f"Parenting '{child_name}' to '{parent_name}' would create a cycle.")
        cursor = cursor.parent
    from mathutils import Matrix
    _bpy().context.view_layer.update()
    world = child.matrix_world.copy() if keep_transform else None
    inverse = Matrix.Identity(4)
    if keep_transform and parent is not None:
        try:
            inverse = parent.matrix_world.inverted()
        except ValueError as exc:
            raise ValueError(f"Parent '{parent_name}' has a non-invertible transform.") from exc
    child.parent = parent
    child.matrix_parent_inverse = inverse
    if world is not None:
        child.matrix_world = world
    _bpy().context.view_layer.update()
    return child


def validate_scene(*, require_camera: bool = True, require_objects: bool = False) -> dict[str, Any]:
    """Validate basic scene readiness and return a compact diagnostic report."""
    scene = _bpy().context.scene
    errors: list[str] = []
    if scene.frame_start < 0 or scene.frame_end < scene.frame_start:
        errors.append(f"Invalid animation range {scene.frame_start}..{scene.frame_end}.")
    if require_camera and (scene.camera is None or scene.camera.type != "CAMERA"
                           or scene.camera.name not in scene.objects):
        errors.append("The active scene has no usable camera.")
    if require_objects and len(scene.objects) == 0:
        errors.append("The active scene contains no objects.")
    for obj in scene.objects:
        validate_object_transform(obj.name)
        seen: set[int] = set()
        cursor = obj
        while cursor is not None:
            pointer = cursor.as_pointer()
            if pointer in seen:
                errors.append(f"Parent cycle detected from '{obj.name}'.")
                break
            seen.add(pointer)
            cursor = cursor.parent
    if errors:
        raise RuntimeError("Scene validation failed:\n- " + "\n- ".join(errors))
    return {
        "scene": scene.name,
        "objects": len(scene.objects),
        "frame_start": scene.frame_start,
        "frame_end": scene.frame_end,
        "camera": scene.camera.name if scene.camera else None,
        "valid": True,
    }
