"""LDraw model import and simple asset lookup/caching helpers."""

from __future__ import annotations

import hashlib
import importlib
import json
import os
import sys
from contextlib import contextmanager
from copy import copy
from pathlib import Path
from time import time_ns

from .settings import ADDONS, IMPORTER, LIBRARY


def find_asset(name: str, *, collection=None):
    import bpy
    if not name:
        raise ValueError("Asset name must not be empty.")
    if collection is not None:
        return collection.objects.get(name)
    return bpy.context.scene.objects.get(name)


def _load_ldr_addon(addon_root: str | os.PathLike | None) -> None:
    import bpy

    def operator_is_registered() -> bool:
        try:
            bpy.ops.import_scene.importldr.get_rna_type()
            return True
        except (AttributeError, RuntimeError, KeyError):
            return False

    if operator_is_registered():
        return
    if addon_root:
        root = str(Path(addon_root).expanduser().resolve())
        if not Path(root, "ldr_tools_blender", "__init__.py").is_file():
            raise FileNotFoundError(f"ldr_tools_blender add-on package not found under '{root}'.")
        if root not in sys.path:
            sys.path.insert(0, root)
    try:
        addon = importlib.import_module("ldr_tools_blender")
        addon.register()
    except Exception as exc:
        raise RuntimeError(f"Could not load/register ldr_tools_blender: {exc}") from exc
    try:
        bpy.ops.import_scene.importldr.get_rna_type()
    except (AttributeError, RuntimeError, KeyError) as exc:
        raise RuntimeError("LDraw add-on registered, but import_scene.importldr is unavailable.") from exc


@contextmanager
def _session_preferences():
    """ldr_tools 0.5.3 normally writes every scripted import to its UI preferences."""
    module = sys.modules.get("ldr_tools_blender.operator")
    if module is None:
        yield
        return
    operator = module.ImportOperator
    saved = operator.preferences
    path = module.Preferences.preferences_path
    try:
        operator.preferences = copy(saved)
        module.Preferences.preferences_path = os.devnull
        yield
    finally:
        operator.preferences = saved
        module.Preferences.preferences_path = path


def _has_geometry(objects) -> bool:
    # Geometry Nodes uses point-only instancers alongside actual part meshes.
    meshes = [obj.data for obj in objects if obj.type == "MESH"]
    return all(len(mesh.vertices) for mesh in meshes) and any(len(mesh.polygons) for mesh in meshes)


def import_ldraw_model(
    filepath: str | os.PathLike,
    *,
    library_path: str | os.PathLike = LIBRARY,
    addon_root: str | os.PathLike | None = ADDONS,
    instance_type: str = IMPORTER["instance_type"],
    stud_type: str = IMPORTER["stud_type"],
    primitive_resolution: str = IMPORTER["primitive_resolution"],
    add_gap_between_parts: bool = IMPORTER["add_gap_between_parts"],
    scene_scale: float = IMPORTER["scene_scale"],
    collection_name: str | None = None,
    reuse: bool = True,
) -> list:
    """Import a real .ldr/.mpd/.dat/.io model through ldr_tools_blender.

    Only reuse complete imports of the same source, library and geometry options.
    Pass reuse=False after editing an external submodel or library part in place.
    """
    import bpy
    model_path = Path(filepath).expanduser().resolve()
    library = Path(library_path).expanduser().resolve()
    if model_path.suffix.lower() not in {".ldr", ".mpd", ".dat", ".io"}:
        raise ValueError(f"Unsupported LDraw model extension: '{model_path.suffix}'.")
    if not model_path.is_file():
        raise FileNotFoundError(f"LDraw model file not found: '{model_path}'.")
    if not (library / "LDConfig.ldr").is_file() or not all((library / d).is_dir() for d in ("p", "parts")):
        raise FileNotFoundError(
            f"LDraw library '{library}' is invalid; expected LDConfig.ldr, parts/ and p/."
        )
    if instance_type not in {"LinkedDuplicates", "GeometryNodes"}:
        raise ValueError("instance_type must be 'LinkedDuplicates' or 'GeometryNodes'.")
    if stud_type not in {"Disabled", "Normal", "Logo4", "HighContrast"}:
        raise ValueError("Unsupported stud_type.")
    if primitive_resolution not in {"Low", "Normal", "High"}:
        raise ValueError("primitive_resolution must be Low, Normal, or High.")
    if not 0 < float(scene_scale) <= 100:
        raise ValueError("scene_scale must be greater than 0 and no greater than 100.")

    with model_path.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    options = {
        "filepath": str(model_path),
        "ldraw_path": str(library),
        "instance_type": instance_type,
        "stud_type": stud_type,
        "primitive_resolution": primitive_resolution,
        "add_gap_between_parts": add_gap_between_parts,
        "scene_scale": float(scene_scale),
    }
    identity = (digest, options, (library / "LDConfig.ldr").stat().st_mtime_ns)
    cache_key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    scene = bpy.context.scene
    collection = bpy.data.collections.get(collection_name) if collection_name else None
    if collection is not None and collection not in scene.collection.children_recursive:
        raise ValueError(f"Collection '{collection_name}' is outside the active scene.")
    if reuse:
        batches = {}
        for obj in scene.objects:
            if (obj.get("lego_asset_key") == cache_key and "lego_asset_batch" in obj
                    and "lego_asset_index" in obj):
                batches.setdefault(obj["lego_asset_batch"], []).append(obj)
        for batch in sorted(batches, reverse=True):
            cached = sorted(batches[batch], key=lambda obj: obj["lego_asset_index"])
            if collection_name and not all(collection in obj.users_collection for obj in cached):
                continue
            complete = all(
                obj.get("lego_asset_count") == len(cached) and obj["lego_asset_index"] == index
                for index, obj in enumerate(cached)
            )
            if complete and _has_geometry(cached):
                return cached

    _load_ldr_addon(addon_root)
    before = {obj.as_pointer() for obj in bpy.data.objects}
    try:
        with _session_preferences():
            result = bpy.ops.import_scene.importldr("EXEC_DEFAULT", **options)
        if "FINISHED" not in result:
            raise RuntimeError(f"Importer returned {result}.")
        imported = [obj for obj in scene.objects if obj.as_pointer() not in before]
        if not _has_geometry(imported):
            raise RuntimeError("No mesh faces were imported. Check the part and submodel references.")
    except Exception as exc:
        for obj in list(scene.objects):
            if obj.as_pointer() not in before:
                bpy.data.objects.remove(obj, do_unlink=True)
        raise RuntimeError(f"LDraw import failed for '{model_path.name}': {exc}") from exc

    if collection_name and collection is None:
        collection = bpy.data.collections.new(collection_name)
        scene.collection.children.link(collection)
    batch = str(time_ns())
    for index, obj in enumerate(imported):
        obj["lego_asset_source"] = str(model_path)
        obj["lego_asset_sha256"] = digest
        obj["lego_asset_key"] = cache_key
        obj["lego_asset_batch"] = batch
        obj["lego_asset_index"] = index
        obj["lego_asset_count"] = len(imported)
        if collection is not None:
            for owner in list(obj.users_collection):
                owner.objects.unlink(obj)
            collection.objects.link(obj)
    return imported
