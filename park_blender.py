"""Build editable copies in a fresh Blender process without rendering."""

import shutil
import sys
import tempfile
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from scripts.ai_scene_api import (
    aim_camera,
    animate_expression,
    create_area_light,
    create_camera,
    create_park_character,
    create_park_props,
    play_motion,
    set_animation_duration,
    validate_camera_framing,
    validate_ground_contact,
    validate_scene,
)
from scripts.character_rig import EXPRESSIONS, VISEMES
from scripts.park_cast import CAST, MODELS

FRAMES = 48


def stage(title, *, single=False, props=False):
    # main() permits only a fresh, separate background process.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = title
    set_animation_duration(FRAMES / 24, fps=24)
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 12
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = (
        (800, 800) if single else (1440, 360) if props else (1440, 540)
    )
    scene.render.resolution_percentage = 100
    scene.render.filepath = f"//Cekimler/{title}_"
    scene.world = bpy.data.worlds.new("Gün ışığı")
    scene.world.color = (0.62, 0.74, 0.92)
    focus = bpy.data.objects.new("Odak", None)
    scene.collection.objects.link(focus)
    focus.location = (0.1, 0, 0.35) if props else (0, 0, 0.54)
    camera = create_camera("Kamera", location=(focus.location.x, -5, focus.location.z + 0.42))
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 1.45 if single else 5.96 if props else 4.5
    aim_camera(camera.name, focus.name)
    create_area_light("Ana ışık", location=(-2, -3, 4.5), energy=230, size=4, target_name=focus.name)
    create_area_light("Dolgu", location=(2.8, -2, 2), energy=110, size=3,
                      color=(0.78, 0.89, 1), target_name=focus.name)
    create_area_light("Arka ışık", location=(0, 2, 3.2), energy=195, size=3, target_name=focus.name)
    if not props:
        bpy.ops.mesh.primitive_plane_add(size=50)
        floor = bpy.context.object
        floor.name = "Zemin"
        floor.hide_select = True
        material = bpy.data.materials.new("Buz mavisi")
        material.diffuse_color = (0.52, 0.69, 0.82, 1)
        if material.node_tree is None:
            material.use_nodes = True
        shader = next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        shader.inputs["Base Color"].default_value = material.diffuse_color
        floor.data.materials.append(material)
    bpy.data.texts.new("KAYNAKLAR.txt").write((MODELS / "KAYNAKLAR.txt").read_text(encoding="utf-8"))
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                view = area.spaces.active
                view.region_3d.view_perspective = "CAMERA"
                view.overlay.show_overlays = False
                view.shading.type = "SOLID"
                view.shading.color_type = "MATERIAL"
    return scene


def check_rigs(rigs):
    validate_scene(require_camera=True, require_objects=True)
    if len({rig.data for rig in rigs}) != len(rigs) or len({rig["studio_face"].data for rig in rigs}) != len(rigs):
        raise RuntimeError("İskelet veya yüz başka bir karakterle paylaşılıyor.")
    for rig in rigs:
        keys = rig["studio_face"].data.shape_keys.key_blocks
        if len(rig.pose.bones) != 9 or any(key not in keys for key in EXPRESSIONS + VISEMES):
            raise RuntimeError(f"{rig.name}: eksik kemik veya yüz şekli")
        if any(child.parent_type != "BONE" or not child.parent_bone for child in rig.children):
            raise RuntimeError(f"{rig.name}: iskelete bağlanmamış parça")
        if not validate_ground_contact(rig.name, tolerance=0.001):
            raise RuntimeError(f"{rig.name}: zemin teması hatalı")
        if not validate_camera_framing(rig.name, margin=0.01)["visible"]:
            raise RuntimeError(f"{rig.name}: kadraj dışında")


def save(path, active):
    bpy.ops.object.select_all(action="DESELECT")
    active.select_set(True)
    bpy.context.view_layer.objects.active = active
    path.parent.mkdir(parents=True, exist_ok=True)
    result = bpy.ops.wm.save_as_mainfile(filepath=str(path), copy=True, compress=True, relative_remap=False)
    if "FINISHED" not in result or not path.stat().st_size:
        raise RuntimeError(f"{path.name} kaydedilemedi.")


def rehearsal(scene, rigs):
    motions = {
        "Cansu": ("nod", 0.55), "Ayca": ("wave", 0.95), "Zeynep": ("look", 0.43),
        "Defne": ("look", 0.24), "Melisa": ("idle", 0.9),
    }
    for i, rig in enumerate(rigs):
        motion, strength = motions[rig["park_id"]]
        play_motion(rig.name, motion, start_frame=1, end_frame=FRAMES, strength=strength)
        t = 6 + i * 7
        animate_expression(rig.name, "Blink", [(1, 0), (t, 0), (t + 2, 1), (t + 4, 0), (FRAMES, 0)])
    for f in range(1, FRAMES + 1):
        scene.frame_set(f)
        check_rigs(rigs)
    scene.frame_set(1)


def build(folder):
    for stem, actor in CAST.items():
        stage(actor.name, single=True)
        rig = create_park_character(stem)
        check_rigs([rig])
        save(folder / "TekTek" / f"{stem}.blend", rig)
    stage("Aksesuarlar", props=True)
    props = create_park_props()
    validate_scene(require_objects=True)
    save(folder / "Aksesuarlar.blend", props["Cansu", "Durbin"])
    scene = stage("Kadro")
    rigs = [create_park_character(key, location=((i - 2) * 0.84, 0, 0)) for i, key in enumerate(CAST)]
    check_rigs(rigs)
    save(folder / "Kadro.blend", rigs[0])
    rehearsal(scene, rigs)
    scene.name = "Prova"
    scene.render.filepath = "//Cekimler/Prova_"
    save(folder / "Prova.blend", rigs[1])
    shutil.copyfile(MODELS / "KAYNAKLAR.txt", folder / "KAYNAKLAR.txt")
    shutil.copyfile(ROOT / "BLENDER.txt", folder / "OKU.txt")


def main():
    if not bpy.app.background or bpy.data.filepath or "--factory-startup" not in sys.argv:
        raise RuntimeError("Bu betiği açık projede çalıştırmayın. Paketteki başlatıcıyı kullanın.")
    if bpy.app.version < (5, 0, 0):
        raise RuntimeError("Blender 5 veya daha yeni bir sürüm gerekiyor.")
    target = ROOT / "Hazir"
    if target.exists():
        raise FileExistsError("Hazir klasörü zaten var. Dosyalarınızın üzerine yazılmadı.")
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".park-") as tmp:
        folder = Path(tmp) / "Hazir"
        build(folder)
        folder.rename(target)
    print(f"Park: {target / 'Kadro.blend'}")


if __name__ == "__main__":
    main()
