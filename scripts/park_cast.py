"""Offline park characters, built from portable copies of the LDraw meshes."""

import math
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from .character_rig import _bind, _make_bones, _make_face
from .scene_manager import vector3

MODELS = Path(__file__).resolve().parents[1] / "assets" / "park" / "models"
UNIT = 0.01


@dataclass(frozen=True)
class Actor:
    name: str
    age: int
    role: str
    hair: str
    jacket: str
    props: tuple[str, str]
    smile: float
    head_lift: float = 0


CAST = {
    "Cansu": Actor("Cansu", 17, "Mantıklı • Lider", "87990", "973pcf", ("Durbin", "ParkPlani"), 0.32, 2.5),
    "Ayca": Actor("Ayça", 17, "Şakacı", "35660p01", "973p0n", ("Telefon", "Misir"), 0.94),
    "Zeynep": Actor("Zeynep", 17, "Meraklı • Gözlemci", "13750", "973p1u", ("Kamera", "Buyutec"), 0.45),
    "Defne": Actor("Defne", 16, "Tedirgin • Temkinli", "3886", "973phh", ("ElFeneri", "KatliHarita"), 0),
    "Melisa": Actor("Melisa", 17, "Tarzına düşkün", "95225", "973p7z", ("Canta", "SelfieCubugu"), 0.76),
}


def _actor(key):
    for stem, actor in CAST.items():
        if key.casefold() in (stem.casefold(), actor.name.casefold()):
            return stem, actor
    raise ValueError(f"Karakter bulunamadı: {key}. Seçenekler: {', '.join(CAST)}")


@contextmanager
def _collection(name):
    import bpy

    if bpy.context.mode != "OBJECT":
        raise RuntimeError("Önce Object Mode'a geçin.")
    if not name.strip() or len(name.encode()) > 40 or name in bpy.data.objects or name in bpy.data.collections:
        raise ValueError(f"Geçersiz veya kullanılan ad: {name}")
    active, selected = bpy.context.view_layer.objects.active, list(bpy.context.selected_objects)
    group = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(group)
    try:
        yield group
    except Exception:
        for obj in list(group.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.collections.remove(group)
        raise
    finally:
        for obj in bpy.context.selected_objects:
            obj.select_set(False)
        for obj in selected:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = active


def _meshes(stem, group):
    """Detach the portable pivots at their rest transforms. Keep only real meshes."""
    import bpy

    path = MODELS / f"{stem}.glb"
    if not path.is_file():
        raise FileNotFoundError(f"{path.name} eksik. ZIP'i bütün klasörleriyle çıkarın.")
    before = set(bpy.data.objects)
    collections = set(bpy.data.collections)
    meshes = []
    try:
        status = bpy.ops.import_scene.gltf(filepath=str(path), import_shading="NORMALS")
        if "FINISHED" not in status:
            raise RuntimeError(f"GLB açılamadı: {path.name}")
        bpy.context.view_layer.update()
        for obj in set(bpy.data.objects) - before:
            if obj.type != "MESH":
                continue
            if not obj.get("park_slot") or not obj.get("park_source") or not obj.data.polygons:
                raise ValueError(f"Eksik parça bilgisi: {obj.name}")
            world = obj.matrix_world.copy()
            obj.parent = None
            obj.matrix_world = world
            if group not in obj.users_collection:
                group.objects.link(obj)
            for owner in list(obj.users_collection):
                if owner != group:
                    owner.objects.unlink(obj)
            obj["ldraw_part"] = obj["park_source"]
            meshes.append(obj)
        if not meshes:
            raise RuntimeError(f"Modelde geometri bulunamadı: {path.name}")
    finally:
        for obj in set(bpy.data.objects) - before - set(meshes):
            bpy.data.objects.remove(obj, do_unlink=True)
        for col in set(bpy.data.collections) - collections:
            if not col.objects and not col.children:
                bpy.data.collections.remove(col)
    return meshes


def _glasses(rig, group, ink, lift):
    """Follow the curved surface of the unprinted head, leaving the eyelids free."""
    import bpy

    data = bpy.data.curves.new(f"{rig.name}.Gozluk", type="CURVE")
    data.dimensions = "3D"
    data.bevel_depth = 0.31 * UNIT
    data.bevel_resolution = 2
    data.materials.append(ink)

    def line(points, closed=False):
        spline = data.splines.new("POLY")
        spline.points.add(len(points) - 1)
        for point, (x, z) in zip(spline.points, points, strict=True):
            point.co = (x * UNIT, -math.sqrt(13.65**2 - x*x) * UNIT, (z + lift) * UNIT, 1)
        spline.use_cyclic_u = closed

    for side in (-1, 1):
        circle = [math.tau * i / 40 for i in range(40)]
        line([(side * 5.1 + 3.82 * math.cos(a), 87.2 + 3.04 * math.sin(a)) for a in circle], True)
        line([(side * x, 87.8 + (x - 9) * 0.24) for x in (8.85, 10, 11, 12, 13)])
    line([(-1.35, 87.8), (0, 88.1), (1.35, 87.8)])
    obj = bpy.data.objects.new(data.name, data)
    group.objects.link(obj)
    return obj


def _style_face(face, stem, actor):
    keys = face.data.shape_keys.key_blocks
    keys["Smile"].value = actor.smile
    if stem == "Defne":
        # Anxious inward-raised brows, including during a blink or a speaking pose.
        for key in keys:
            for point in key.data:
                x, _, z = point.co / UNIT
                if z > 89.5:
                    point.co.z += (5.1 - abs(x)) * 0.35 * UNIT
        keys["Frown"].value = 0.22
    if stem in {"Ayca", "Melisa"}:
        lips = face.data.materials[0].copy()
        lips.name = f"{face.name}.Dudak"
        lips.diffuse_color = (0.29, 0.024, 0.048, 1) if stem == "Melisa" else (0.11, 0.025, 0.02, 1)
        shader = next(n for n in lips.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        shader.inputs["Base Color"].default_value = lips.diffuse_color
        face.data.materials.append(lips)
        for polygon in face.data.polygons:
            if polygon.center.z < 85 * UNIT:
                polygon.material_index = len(face.data.materials) - 1


def create_park_character(key: str, *, name: str | None = None, location=(0, 0, 0)):
    """Create one independent, speech-ready rig. Accept both Ayca and Ayça."""
    import bpy

    stem, actor = _actor(key)
    origin = vector3(location, "Karakter konumu")
    name = actor.name if name is None else name
    with _collection(name) as group:
        meshes = _meshes(stem, group)
        parts = {obj["park_slot"]: obj for obj in meshes}
        if len(parts) != len(meshes) or not {"Head", "Hair", "Torso"} <= parts.keys():
            raise ValueError(f"Eksik ya da tekrarlanan parça: {stem}")
        if parts["Hair"]["ldraw_part"] != actor.hair + ".dat" or parts["Torso"]["ldraw_part"] != actor.jacket + ".dat":
            raise ValueError(f"Saç veya kıyafet uyuşmuyor: {stem}")
        # Keep the printed face on the standalone models only. Two sets of eyes
        # would otherwise overlap as soon as expression keys start moving.
        bpy.data.objects.remove(parts.pop("Head"), do_unlink=True)
        head, = _meshes("Bas", group)
        head.location.z += actor.head_lift * UNIT
        parts["Head"] = head
        rig = bpy.data.objects.new(name, bpy.data.armatures.new(name))
        group.objects.link(rig)
        _make_bones(rig, UNIT)
        if not set(rig.data.bones.keys()) <= parts.keys():
            raise ValueError(f"İskelet için eksik parça: {stem}")
        face = _make_face(rig, group, UNIT)
        _style_face(face, stem, actor)
        face.location.z = actor.head_lift * UNIT
        if stem == "Cansu":
            parts["Gozluk"] = _glasses(rig, group, face.data.materials[0], actor.head_lift)
        bpy.context.view_layer.update()
        for slot, obj in parts.items():
            obj.name = f"{name}.{slot}"
            _bind(obj, rig, "Head" if slot == "Gozluk" else obj["park_bone"])
        _bind(face, rig, "Head")
        rig["studio_face"] = face
        rig["ldraw_unit"] = UNIT
        rig["park_id"] = stem
        rig["Karakter"] = actor.name
        rig["Yaş"] = actor.age
        rig["Rol"] = actor.role
        rig["Aksesuarlar"] = ", ".join(actor.props)
        rig.location = origin
        bpy.context.view_layer.update()
        return rig


def create_park_props():
    """Ten standalone props. Each multi-part accessory can be moved as one mesh."""
    with _collection("Park Aksesuarları") as group:
        objects = _meshes("Aksesuarlar", group)
        by_owner = {(item["park_bone"], item["park_slot"]): item for item in objects}
        expected = {(stem, label) for stem, actor in CAST.items() for label in actor.props}
        if by_owner.keys() != expected or len(objects) != len(expected):
            raise ValueError("Aksesuar listesi kadroyla eşleşmiyor.")
        for (stem, slot), item in by_owner.items():
            item.name = f"{CAST[stem].name} · {slot}"
        return by_owner
