"""Export fresh LeoCAD meshes, then compare their geometry in Blender with native LDraw."""

import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.asset_manager import import_ldraw_model
from scripts.scene_manager import world_bounds
from scripts.settings import IMPORTER, LEOCAD, LIBRARY, TEST_MODEL
from tests import new_test_scene


def main():
    import bpy

    new_test_scene()
    results = []
    with tempfile.TemporaryDirectory() as folder:
        for source in (TEST_MODEL, TEST_MODEL.with_suffix(".mpd")):
            dest = Path(folder) / f"{source.name}.obj"
            subprocess.run(
                [LEOCAD, "--libpath", LIBRARY, "--export-wavefront", dest, source],
                check=True, timeout=120,
            )
            assert dest.is_file() and dest.with_suffix(".mtl").is_file(), dest
            objects = import_ldraw_model(source)
            native, = [obj for obj in objects if obj.type == "MESH"]
            status = bpy.ops.wm.obj_import(
                filepath=str(dest), up_axis="Z", forward_axis="NEGATIVE_Y", global_scale=IMPORTER["scene_scale"]
            )
            assert "FINISHED" in status
            exported, = [obj for obj in bpy.context.selected_objects if obj.type == "MESH"]
            assert len(exported.data.polygons) > 0
            # Blender appends .001 on the second import. LeoCAD rounds sRGB to two decimals.
            assert "usemtl Red" in dest.read_text().splitlines()
            assert exported.active_material.name.split(".")[0] == "Red" and native.active_material.name == "4 Red"
            rgb = tuple(exported.active_material.diffuse_color)[:3]
            assert all(abs(a - b) < 0.005 for a, b in zip(rgb, (180 / 255, 0, 0))), rgb
            for actual, expected in zip(world_bounds(exported), world_bounds(native)):
                assert all(math.isclose(a, b, abs_tol=1e-5) for a, b in zip(actual, expected)), (actual, expected)
            results.append({"source": source.suffix, "obj_faces": len(exported.data.polygons), "bounds_match": True})
    print("LEGO_STUDIO_LEOCAD_RESULT=" + json.dumps(results))


if __name__ == "__main__":
    main()
