"""Rigid Blender armature for the studio's unprinted LDraw minifigure."""

import math

from .asset_manager import import_ldraw_model
from .scene_manager import get_object, vector3
from .settings import CHARACTER_MODEL, IMPORTER, LIBRARY

EXPRESSIONS = ("Smile", "Frown", "Blink", "Surprise")
VISEMES = ("MouthOpen", "MouthWide", "MouthRound", "MouthTeeth")
_PARTS = {
    "3815b": "Hips", "973": "Torso", "3626c": "Head", "99930": "Head",
    "3816c": "Leg.R", "3817c": "Leg.L", "3818": "Arm.R", "3819": "Arm.L",
}


def _face_geometry(shape, unit):
    """Draw curved ink on the 13 LDU head cylinder; each key has identical topology."""
    vertices, faces, inks = [], [], []

    def stroke(x, z, width, height, bend=0.0, *, white=False, slope=0.0):
        first = len(vertices)
        radius = 13.15 if white else 13.07
        for index in range(25):
            t = (index - 12) / 12
            dx = x + t * width
            center = z + bend * t * t + slope * t
            half = height * math.sqrt(max(0.001, 1 - t * t))
            y = -math.sqrt(radius * radius - dx * dx)
            for dz in (center - half, center + half):
                vertices.append((dx * unit, y * unit, dz * unit))
            if index:
                v = first + 2 * index
                faces.append((v - 2, v, v + 1, v - 1))
                inks.append(int(white))

    blink = shape == "Blink"
    surprised = shape == "Surprise"
    for side in (-1, 1):
        x = 5.1 * side
        stroke(x, 87.3, 1.24, 0.22 if blink else 1.56, -0.35 if blink else 0)
        stroke(x - 0.30, 87.3 if blink else 87.93, 0.02 if blink else 0.36,
               0.01 if blink else 0.39, white=True)
        tilt = 0.76 if shape == "Frown" else -0.15
        stroke(x, 91.5 if surprised else 90.7, 2.1, 0.39, -0.47, slope=tilt * side)

    # Width, half-height and curvature in LDraw units. Smile and speech can mix.
    width, height, bend = {
        "Smile": (4.4, 0.52, 1.95),
        "Frown": (4.4, 0.45, -1.35),
        "Surprise": (1.7, 1.75, 0.0),
        "MouthOpen": (3.6, 2.35, 0.32),
        "MouthWide": (4.9, 1.20, 0.64),
        "MouthRound": (2.05, 2.15, 0.02),
        "MouthTeeth": (3.7, 0.84, 0.04),
    }.get(shape, (4.4, 0.42, 0.44))
    stroke(0, 82.25, width, height, bend)
    return vertices, faces, inks


def _make_face(rig, collection, unit):
    import bpy

    mesh = bpy.data.meshes.new(f"{rig.name}.Face")
    face = bpy.data.objects.new(mesh.name, mesh)
    collection.objects.link(face)
    vertices, polygons, inks = _face_geometry("Basis", unit)
    mesh.from_pydata(vertices, [], polygons)
    for label, rgb in (("Ink", (0.007, 0.004, 0.009)), ("Glint", (1, 1, 1))):
        material = bpy.data.materials.new(f"{rig.name}.{label}")
        material.diffuse_color = (*rgb, 1)
        material.roughness = 0.8
        if material.node_tree is None:
            material.use_nodes = True
        shader = next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        shader.inputs["Base Color"].default_value = material.diffuse_color
        shader.inputs["Roughness"].default_value = material.roughness
        shader.inputs["Specular IOR Level"].default_value = 0.1
        mesh.materials.append(material)
    for polygon, ink in zip(mesh.polygons, inks):
        polygon.material_index = ink
    mesh.update()
    face.shape_key_add(name="Basis")
    for name in EXPRESSIONS + VISEMES:
        key = face.shape_key_add(name=name, from_mix=False)
        key.value = 0.0
        positions, _, _ = _face_geometry(name, unit)
        for point, position in zip(key.data, positions, strict=True):
            point.co = position
    return face


def _make_bones(rig, unit):
    import bpy
    from mathutils import Vector

    bones = rig.data.edit_bones

    def add(name, head, tail, parent=None):
        bone = bones.new(name)
        bone.head, bone.tail = Vector(head) * unit, Vector(tail) * unit
        if parent:
            bone.parent = bones[parent]

    for obj in bpy.context.selected_objects:
        obj.select_set(False)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        add("Hips", (0, 0, 28), (0, 0, 40))
        add("Torso", (0, 0, 40), (0, 0, 72), "Hips")
        add("Head", (0, 0, 72), (0, 0, 96), "Torso")
        for side, sign in (("R", -1), ("L", 1)):
            wrist = (sign * 23.69, -9.898, 45.226)
            add(f"Arm.{side}", (sign * 15.552, 0, 63), wrist, "Torso")
            add(f"Hand.{side}", wrist, (sign * 24.89, -16.968, 38.266), f"Arm.{side}")
            add(f"Leg.{side}", (sign * 10, 0, 28), (sign * 10, 0, 0), "Hips")
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
    rig.data.display_type = "STICK"
    rig.show_in_front = True


def _bind(obj, rig, bone_name):
    from mathutils import Matrix

    # Blender evaluates a rigid bone parent at its tail. Cancel that rest transform.
    bone = rig.data.bones[bone_name]
    world = obj.matrix_world.copy()
    obj.parent = rig
    obj.parent_type = "BONE"
    obj.parent_bone = bone_name
    obj.matrix_parent_inverse = (bone.matrix_local @ Matrix.Translation((0, bone.length, 0))).inverted()
    obj.matrix_basis = world


def create_character(name: str = "Studio", *, location=(0, 0, 0)):
    """Build a fresh, independently animatable rig, facing -Y with its feet at location."""
    import bpy

    if bpy.context.mode != "OBJECT":
        raise RuntimeError("Switch to Object Mode before creating a character.")
    location = vector3(location, "Character origin")
    if not isinstance(name, str) or not name.strip() or len(name.encode()) > 40:
        raise ValueError("Provide a character name of 1 to 40 UTF-8 bytes.")
    if name in bpy.data.objects or name in bpy.data.collections:
        raise ValueError(f"Character name '{name}' is already in use.")
    for part in (*_PARTS, "3820"):
        if not (LIBRARY / f"parts/{part}.dat").is_file():
            raise FileNotFoundError(f"Required LDraw part missing: {part}.dat")

    unit = IMPORTER["scene_scale"]
    view = bpy.context.view_layer
    active, selected = view.objects.active, list(bpy.context.selected_objects)
    collection = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(collection)
    try:
        imported = import_ldraw_model(
            CHARACTER_MODEL, collection_name=name, instance_type="LinkedDuplicates",
            add_gap_between_parts=False, reuse=False,
        )
        view.update()
        root, = [obj for obj in imported if obj.type == "EMPTY"]
        parts = {}
        for obj in imported:
            if obj.type != "MESH":
                continue
            code = obj.name.split(".dat")[0]
            slot = code
            if code == "3820":
                slot += ".R" if obj.matrix_world.translation.x < 0 else ".L"
            parts[slot] = obj
        if set(parts) != {*_PARTS, "3820.R", "3820.L"} or len(imported) != 11:
            raise RuntimeError(f"Expected ten LDraw body pieces; found {sorted(parts)}.")
        rig = bpy.data.objects.new(name, bpy.data.armatures.new(name))
        collection.objects.link(rig)
        _make_bones(rig, unit)
        for slot, obj in parts.items():
            bone = f"Hand.{slot[-1]}" if slot.startswith("3820.") else _PARTS[slot]
            obj.name = f"{name}.{'Hair' if slot == '99930' else bone}"
            obj["ldraw_part"] = slot.split(".")[0] + ".dat"
            # These pieces no longer form a reusable, unmodified import batch.
            del obj["lego_asset_key"]
            _bind(obj, rig, bone)
        bpy.data.objects.remove(root, do_unlink=True)
        face = _make_face(rig, collection, unit)
        _bind(face, rig, "Head")
        rig["studio_face"] = face
        rig["ldraw_unit"] = unit
        rig.location = location
        view.update()
        return rig
    except Exception:
        # Only touch objects placed in the new, private collection.
        for obj in list(collection.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.collections.remove(collection)
        raise
    finally:
        for obj in bpy.context.selected_objects:
            obj.select_set(False)
        for obj in selected:
            obj.select_set(True)
        view.objects.active = active


def get_character(name):
    rig = get_object(name)
    if rig.type != "ARMATURE" or not rig.get("ldraw_unit") or not rig.get("studio_face"):
        raise TypeError(f"'{name}' is not a studio character.")
    return rig
