"""Keyframe helpers that operate on real Blender objects."""

from __future__ import annotations

from .scene_manager import get_object, vector3

_CHANNELS = {"location": "location", "rotation": "rotation_euler", "scale": "scale"}


def _check_frame(frame: int) -> None:
    import bpy
    if type(frame) is not int or not bpy.context.scene.frame_start <= frame <= bpy.context.scene.frame_end:
        raise ValueError(
            f"Frame {frame!r} is outside the scene range "
            f"{bpy.context.scene.frame_start}..{bpy.context.scene.frame_end}."
        )


def insert_transform_keyframe(
    object_name: str,
    frame: int,
    *,
    location=None,
    rotation=None,
    scale=None,
    interpolation: str = "BEZIER",
) -> None:
    """Set any supplied transforms and insert keyframes at a validated frame."""
    key = {"frame": frame, "location": location, "rotation": rotation, "scale": scale}
    animate_transform(object_name, [key], interpolation=interpolation)


def clear_keyframes(object_name: str, *, frames: list[int] | None = None, clear_all: bool = False) -> int:
    """Delete keyframes for selected transform channels or clear all animation."""
    obj = get_object(object_name)
    if clear_all:
        obj.animation_data_clear()
        return 1
    if not frames:
        raise ValueError("Provide one or more frames, or set clear_all=True.")
    for frame in frames:
        _check_frame(frame)
    removed = 0
    for frame in frames:
        for channel in _CHANNELS.values():
            if not obj.animation_data or not obj.animation_data.action:
                return removed
            try:
                removed += int(obj.keyframe_delete(data_path=channel, frame=frame))
            except (RuntimeError, TypeError) as exc:
                raise RuntimeError(f"Could not delete {channel} keyframe from '{object_name}' at frame {frame}: {exc}") from exc
    return removed


def animate_transform(object_name: str, keyframes: list[dict], *, interpolation: str = "BEZIER") -> None:
    """Apply a sequence of {frame, location?, rotation?, scale?} keyframes."""
    obj = get_object(object_name)
    if interpolation not in {"BEZIER", "LINEAR", "CONSTANT"}:
        raise ValueError("Interpolation must be BEZIER, LINEAR, or CONSTANT.")
    if not keyframes:
        raise ValueError("At least one transform keyframe is required.")
    # Validate the complete request before changing any transform or animation data.
    prepared = []
    previous = -1
    for key in keyframes:
        if not isinstance(key, dict) or "frame" not in key:
            raise ValueError("Each keyframe must be a mapping containing 'frame'.")
        frame = key["frame"]
        _check_frame(frame)
        if frame <= previous:
            raise ValueError("Keyframe frames must be strictly increasing and unique.")
        previous = frame
        unknown = key.keys() - _CHANNELS.keys() - {"frame"}
        if unknown:
            raise ValueError(f"Unknown channels at frame {frame}: {unknown}.")
        channels = {
            path: vector3(key[name], f"{object_name} {name} at frame {frame}")
            for name, path in _CHANNELS.items() if key.get(name) is not None
        }
        if not channels:
            raise ValueError(f"Supply a transform channel at frame {frame}.")
        if "rotation_euler" in channels and obj.rotation_mode in {"QUATERNION", "AXIS_ANGLE"}:
            raise ValueError(f"Object '{object_name}' must use Euler rotation for rotation keyframes.")
        prepared.append((frame, channels))

    changed = {}
    for frame, channels in prepared:
        for path, value in channels.items():
            setattr(obj, path, value)
            if not obj.keyframe_insert(data_path=path, frame=frame, group="LEGO Animation"):
                raise RuntimeError(f"Could not key '{object_name}.{path}' at frame {frame}.")
            changed.setdefault(path, set()).add(frame)

    set_interpolation(obj, changed, interpolation)


def set_interpolation(owner, changed: dict[str, set[int]], interpolation: str) -> None:
    """Edit only the requested frames in the action slot of an object or Key."""
    from bpy_extras.anim_utils import action_get_channelbag_for_slot

    anim = owner.animation_data
    bag = action_get_channelbag_for_slot(anim.action, anim.action_slot)
    if bag is None:
        raise RuntimeError(f"No animation channel bag for '{owner.name}'.")
    for curve in bag.fcurves:
        frames = changed.get(curve.data_path)
        if frames:
            for point in curve.keyframe_points:
                if point.co.x in frames:
                    point.interpolation = interpolation
            curve.update()
