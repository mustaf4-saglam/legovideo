"""Character-level animation helpers; characters are ordinary Blender hierarchies."""

from __future__ import annotations

from .animation_controller import _check_frame, animate_transform, set_interpolation
from .scene_manager import get_object, set_parent


def animate_character(root_name: str, keyframes: list[dict], *, interpolation: str = "BEZIER") -> None:
    """Animate a character root/empty so all parented LEGO parts move together."""
    root = get_object(root_name)
    animate_transform(root.name, keyframes, interpolation=interpolation)


def _expression_key(character_name, expression):
    if not expression:
        raise ValueError("Expression name must not be empty.")
    root = get_object(character_name)
    face = root.get("studio_face")
    candidates = [face] if face else [root, *root.children_recursive]
    for obj in candidates:
        shape_keys = getattr(getattr(obj, "data", None), "shape_keys", None)
        if shape_keys and shape_keys.key_blocks.get(expression):
            return shape_keys.key_blocks[expression]
    raise LookupError(
        f"Character '{character_name}' has no shape key named '{expression}'. "
        "Add the shape key to the character mesh before requesting this expression."
    )


def _weight(value):
    value = float(value)
    if not 0 <= value <= 1:
        raise ValueError("Expression value must be in the inclusive range 0..1.")
    return value


def set_expression(character_name: str, expression: str, *, value: float = 1.0) -> None:
    """Set a real shape key on the face or an existing character mesh."""
    _expression_key(character_name, expression).value = _weight(value)


def animate_expression(character_name: str, expression: str, keyframes: list[tuple[int, float]]) -> None:
    """Animate a single shape key with ordered (frame, weight) pairs."""
    key = _expression_key(character_name, expression)
    prepared = []
    for frame, value in keyframes:
        _check_frame(frame)
        if prepared and frame <= prepared[-1][0]:
            raise ValueError("Expression frames must be strictly increasing.")
        prepared.append((frame, _weight(value)))
    if not prepared:
        raise ValueError("Supply at least one expression keyframe.")
    for frame, value in prepared:
        key.value = value
        if not key.keyframe_insert("value", frame=frame, group="Face"):
            raise RuntimeError(f"Could not key {expression} at frame {frame}.")
    set_interpolation(key.id_data, {key.path_from_id("value"): {f for f, _ in prepared}}, "LINEAR")


def attach_to_character(character_name: str, object_name: str, *, keep_transform: bool = True):
    """Attach an accessory/prop object to a character root with cycle checks."""
    return set_parent(object_name, character_name, keep_transform=keep_transform)
