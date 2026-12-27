"""Reusable area-light helpers with input validation."""

from __future__ import annotations

import math

from .scene_manager import aimed_basis, get_object, vector3


def _light_values(energy, color, size):
    if energy is not None:
        energy = float(energy)
        if not math.isfinite(energy) or energy < 0:
            raise ValueError("Light energy must be finite and non-negative.")
    if size is not None:
        size = float(size)
        if not math.isfinite(size) or size <= 0:
            raise ValueError("Light size must be finite and positive.")
    if color is not None:
        color = vector3(color, "Light color")
        if not all(0 <= component <= 1 for component in color):
            raise ValueError("Light color must be in the range 0..1.")
    return energy, color, size


def create_area_light(
    name: str = "KeyLight",
    *,
    location=(3.0, -4.0, 5.0),
    energy: float = 800.0,
    color=(1.0, 0.95, 0.85),
    size: float = 4.0,
    target_name: str | None = None,
):
    import bpy
    if not name:
        raise ValueError("Light name must not be empty.")
    if energy is None or size is None or color is None:
        raise ValueError("Light energy, size and color are required.")
    energy, color, size = _light_values(energy, color, size)
    location = vector3(location, "Light location")
    target = get_object(target_name) if target_name is not None else None
    light = get_object(name, required=False)
    if light is not None and (light.type != "LIGHT" or light.data.type != "AREA"):
        raise TypeError(f"Object '{name}' already exists and is not an area light.")
    pose = aimed_basis(light, location, target) if target is not None else None
    if light is None:
        data = bpy.data.lights.new(f"{name}Data", type="AREA")
        light = bpy.data.objects.new(name, data)
        bpy.context.scene.collection.objects.link(light)
    if pose is None:
        light.location = location
    else:
        light.matrix_basis = pose
    light.data.energy = energy
    light.data.color = color
    light.data.shape = "DISK"
    light.data.size = size
    return light


def set_lighting(
    light_name: str,
    *,
    energy: float | None = None,
    color: tuple[float, float, float] | None = None,
    size: float | None = None,
) -> None:
    light = get_object(light_name)
    if light.type != "LIGHT":
        raise TypeError(f"Object '{light_name}' is not a light.")
    energy, color, size = _light_values(energy, color, size)
    if size is not None and light.data.type != "AREA":
        raise TypeError(f"Size requires an area light: '{light_name}'.")
    if energy is not None:
        light.data.energy = energy
    if color is not None:
        light.data.color = color
    if size is not None:
        light.data.size = size
