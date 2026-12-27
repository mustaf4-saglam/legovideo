"""Verify real part geometry, color, hierarchy and reuse for each import path."""

from __future__ import annotations

import json
import math
import sys
import tempfile
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.asset_manager import import_ldraw_model
from scripts.character_controller import set_expression
from scripts.scene_manager import world_bounds
from scripts.settings import LIBRARY, TEST_MODEL
from tests import new_test_scene


def check_brick(path: Path) -> dict:
    objects = import_ldraw_model(path, collection_name=f"Format {path.suffix}")
    meshes = [obj for obj in objects if obj.type == "MESH"]
    assert len(meshes) == 1, (path, meshes)
    brick = meshes[0]
    assert len(brick.data.vertices) == 728 and len(brick.data.polygons) > 0, path
    if path.suffix == ".mpd":
        assert brick.parent and brick.parent.parent, "Expected a nested submodel in the MPD"
    root, = [obj for obj in objects if obj.parent is None]
    low, high = world_bounds(root)
    extent = [b - a for a, b in zip(low, high)]
    assert all(math.isclose(x, y, abs_tol=1e-5) for x, y in zip(extent, (0.8, 0.4, 0.28))), extent
    material = brick.active_material
    if path.suffix == ".dat":
        assert material.name == "16 Main_Colour", material.name
    else:
        assert material.name == "4 Red", material.name
        # LDConfig.ldr #B40000 is sRGB; Blender stores linear RGB.
        expected_red = ((180 / 255 + 0.055) / 1.055) ** 2.4
        shader = next(node for node in material.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
        for rgba in (material.diffuse_color, shader.inputs["Base Color"].default_value):
            assert math.isclose(rgba[0], expected_red, abs_tol=1e-5) and rgba[1] == rgba[2] == 0, tuple(rgba)
    return {
        "format": path.suffix,
        "objects": len(objects),
        "vertices": len(brick.data.vertices),
        "material": material.name,
        "dimensions": [round(x, 4) for x in extent],
    }


def main() -> None:
    import bpy

    scene = new_test_scene()
    report = [check_brick(path) for path in (TEST_MODEL, TEST_MODEL.with_suffix(".mpd"), LIBRARY / "parts/3001.dat")]
    # Limited container test; no claim about files saved by the Studio application.
    with tempfile.TemporaryDirectory() as directory:
        container = Path(directory) / "minimal.io"
        with zipfile.ZipFile(container, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.write(TEST_MODEL, "model.ldr")
        report.append({**check_brick(container), "synthetic_container": True})

        empty = Path(directory) / "empty.ldr"
        empty.write_text("0 No geometry\n", encoding="utf-8")
        existing = set(scene.objects)
        try:
            import_ldraw_model(empty, collection_name="Empty import")
        except RuntimeError as exc:
            assert "No mesh faces" in str(exc), exc
        else:
            raise AssertionError("An empty LDraw model was accepted.")
        assert set(scene.objects) == existing and "Empty import" not in bpy.data.collections

    before = len(scene.objects)
    reused = import_ldraw_model(TEST_MODEL, collection_name="Format .ldr")
    assert len(scene.objects) == before and len(reused) == 2
    scaled = import_ldraw_model(TEST_MODEL, scene_scale=0.02)
    assert scaled != reused
    mesh = next(obj for obj in scaled if obj.type == "MESH")
    low, high = world_bounds(mesh)
    assert math.isclose(high[0] - low[0], 1.6, abs_tol=1e-5), (low, high)
    assert import_ldraw_model(TEST_MODEL) == reused
    assert import_ldraw_model(TEST_MODEL, scene_scale=0.02) == scaled

    # Simulate edits only on objects created in this isolated test scene.
    old_root, = [obj for obj in reused if obj.parent is None]
    old_mesh, = [obj for obj in reused if obj.type == "MESH"]
    old_mesh.data.clear_geometry()
    refreshed = import_ldraw_model(TEST_MODEL, collection_name="Format .ldr")
    assert old_root not in refreshed and old_root.name in scene.objects
    assert any(obj.type == "MESH" and len(obj.data.vertices) == 728 for obj in refreshed)
    removed, = [obj for obj in refreshed if obj.type == "MESH"]
    bpy.data.objects.remove(removed, do_unlink=True)
    repaired = import_ldraw_model(TEST_MODEL, collection_name="Format .ldr")
    assert len(repaired) == 2 and import_ldraw_model(TEST_MODEL) == repaired
    assert import_ldraw_model(TEST_MODEL, scene_scale=0.02) == scaled

    linked = import_ldraw_model(TEST_MODEL.with_name("linked_bricks.ldr"))
    left, right = [obj for obj in linked if obj.type == "MESH"]
    assert left != right and left.data == right.data
    instances = import_ldraw_model(TEST_MODEL, instance_type="GeometryNodes")
    assert any(mod.type == "NODES" for obj in instances for mod in obj.modifiers)
    assert any(obj.type == "MESH" and len(obj.data.vertices) == 728 for obj in instances)
    assert import_ldraw_model(TEST_MODEL, instance_type="GeometryNodes") == instances

    # Exercise expression lookup on an actual mesh hierarchy without producing a character.
    mesh.shape_key_add(name="Basis")
    key = mesh.shape_key_add(name="TestKey")
    set_expression(mesh.parent.name, key.name, value=0.75)
    assert key.value == 0.75

    result = {
        "blender_version": bpy.app.version_string,
        "ldr_formats": report,
        "repeat_import_deduplicated": True,
        "incomplete_cache_reloaded": True,
        "empty_import_rolled_back": True,
        "distinct_scales": True,
        "linked_mesh": True,
        "geometry_nodes": True,
        "shape_key": True,
    }
    print("LEGO_STUDIO_FORMAT_TEST_RESULT=" + json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
