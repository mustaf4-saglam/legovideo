"""Reopen the delivered files on the remote builder and check their editable data."""

import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from park_blender import FRAMES, check_rigs
from scripts.ai_scene_api import play_motion, render_mp4, render_scene
from scripts.park_cast import CAST, MODELS
from scripts.settings import RENDER

OUT = ROOT / "Hazir"


def reopen(name):
    result = bpy.ops.wm.open_mainfile(filepath=str(OUT / (name + ".blend")), load_ui=False, use_scripts=False)
    assert "FINISHED" in result and "KAYNAKLAR.txt" in bpy.data.texts
    return bpy.context.scene


def main():
    if not bpy.app.background or bpy.data.filepath or "--factory-startup" not in sys.argv:
        raise RuntimeError("Use a separate, clean Blender process.")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(MODELS / "Kadro.glb"))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    assert {o.name.split(".")[0] for o in meshes if o.get("park_slot") == "Hair"} == set(CAST)
    assert all(o.data.polygons for o in meshes)

    for key, actor in CAST.items():
        scene = reopen("TekTek/" + key)
        rig, = [o for o in scene.objects if o.type == "ARMATURE"]
        check_rigs([rig])
        assert rig.name == actor.name and rig["park_id"] == key
        assert not rig.animation_data and rig["studio_face"].parent_bone == "Head"
        assert scene.objects[f"{rig.name}.Head"]["ldraw_part"] == "3626c.dat"
        assert scene.objects[f"{rig.name}.Hair"]["ldraw_part"] == actor.hair + ".dat"
        play_motion(rig.name, "jump", start_frame=1, end_frame=25)
        scene.frame_set(13)
        assert rig.location.z > 0.3

    scene = reopen("Aksesuarlar")
    props = {(o.get("park_bone"), o.get("park_slot")) for o in scene.objects if o.get("park_slot")}
    assert props == {(key, item) for key, actor in CAST.items() for item in actor.props}
    scene = reopen("Kadro")
    rigs = [scene.objects[a.name] for a in CAST.values()]
    check_rigs(rigs)
    assert all(not r.animation_data for r in rigs)
    for slot, parent in [
        ("Cansu.Gozluk", "Head"), ("Cansu.SirtCantasi", "Torso"), ("Zeynep.Kamera", "Torso"),
        ("Melisa.GunesGozlugu", "Head"), ("Melisa.Canta", "Hand.L"),
    ]:
        assert scene.objects[slot].parent_bone == parent
    scene = reopen("Prova")
    rigs = [scene.objects[a.name] for a in CAST.values()]
    assert all(r.animation_data.action for r in rigs)
    assert scene.frame_end == FRAMES and scene.render.fps == 24
    for frame in range(1, FRAMES + 1):
        scene.frame_set(frame)
        check_rigs(rigs)
    if "--preview" in sys.argv:
        scene.frame_set(24)
        RENDER["character"].update(resolution=[800, 300], samples=6)
        render_scene(OUT / "Prova.png", preset="character", use_gpu=False)
        RENDER["character"].update(resolution=[640, 240], samples=4)
        render_mp4(OUT / "Prova.mp4", preset="character", use_gpu=False, include_audio=False, full_decode=True)
    print("Park: beş bağımsız karakter, on aksesuar ve prova kontrol edildi.")


if __name__ == "__main__":
    main()
