"""Stable high-level entry points for future script-to-scene orchestration.

This module intentionally contains no story parser or LLM integration.
All functions operate on real Blender objects and raise clear errors for
missing objects, invalid transforms, or render failures.
"""

from __future__ import annotations

from .animation_controller import (
    animate_transform,
    clear_keyframes,
    insert_transform_keyframe,
)
from .asset_manager import import_ldraw_model
from .camera_controller import (
    aim_camera,
    animate_camera,
    create_camera,
    validate_camera_framing,
)
from .character_controller import animate_character, animate_expression, set_expression
from .character_rig import create_character
from .lighting_controller import create_area_light, set_lighting
from .motion_controller import play_motion
from .park_cast import create_park_character, create_park_props
from .render_manager import configure_cycles_device, render_mp4, render_scene
from .scene_manager import (
    get_object,
    move_object,
    rotate_object,
    set_animation_duration,
    set_frame_range,
    set_parent,
    validate_ground_contact,
    validate_scene,
)
from .speech import lip_sync, synthesize_voice

load_lego_model = import_ldraw_model

__all__ = [
    "aim_camera",
    "animate_camera",
    "animate_character",
    "animate_expression",
    "animate_transform",
    "clear_keyframes",
    "configure_cycles_device",
    "create_area_light",
    "create_camera",
    "create_character",
    "create_park_character",
    "create_park_props",
    "get_object",
    "import_ldraw_model",
    "insert_transform_keyframe",
    "lip_sync",
    "load_lego_model",
    "move_object",
    "play_motion",
    "render_mp4",
    "render_scene",
    "rotate_object",
    "set_animation_duration",
    "set_expression",
    "set_frame_range",
    "set_lighting",
    "set_parent",
    "synthesize_voice",
    "validate_camera_framing",
    "validate_ground_contact",
    "validate_scene",
]
