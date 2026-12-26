"""Write portable binary model assets from the park's fixed LDraw part lists.

Standard library only. No bpy, renderer, network, user preferences or application
startup. This handles the subset of LDraw used by this cast, not general imports.
"""

import argparse
import json
import math
import struct
from collections import defaultdict
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "assets" / "park"
SOURCE = ROOT / "ldraw"
ORIGIN = (0, 0, 0)
# In LDraw units, +Y down. Each GLB node can turn at the physical joint.
JOINTS = {
    "Hips": (None, (0, -28, 0)),
    "Torso": ("Hips", (0, -40, 0)),
    "Head": ("Torso", (0, -72, 0)),
    "Leg.R": ("Hips", (-10, -28, 0)),
    "Leg.L": ("Hips", (10, -28, 0)),
    "Arm.R": ("Torso", (-15.552, -63, 0)),
    "Arm.L": ("Torso", (15.552, -63, 0)),
    "Hand.R": ("Arm.R", (-23.69, -45.226, -9.898)),
    "Hand.L": ("Arm.L", (23.69, -45.226, -9.898)),
}


def relative(v, base):
    """LDraw to glTF right-handed Y-up, front facing +Z."""
    return ((v[0] - base[0]) / 100, (base[1] - v[1]) / 100, (base[2] - v[2]) / 100)


def place(transform, point):
    x, y, z, a, b, c, d, e, f, g, h, i = transform
    u, v, w = point
    return (x + a*u + b*v + c*w, y + d*u + e*v + f*w, z + g*u + h*v + i*w)


def mirror(transform):
    a, b, c, d, e, f, g, h, i = transform[3:]
    return a*(e*i - f*h) - b*(d*i - f*g) + c*(d*h - e*g) < 0


class Library:
    def __init__(self, path):
        self.path = path
        self.credits = {}
        self.palette = {}
        for line in (path / "LDConfig.ldr").read_text(encoding="utf-8-sig").splitlines():
            row = line.split()
            if row[:2] == ["0", "!COLOUR"]:
                self.palette[row[4]] = (row[2], row[6][1:], "METAL" in row)

    @cache
    def triangles(self, filename):
        """Retain inherited colour 16 until instancing, including mirrored pieces."""
        name = filename.replace("\\", "/").lower()
        if not name.endswith(".dat") or ".." in name or name.startswith("/"):
            raise ValueError(filename)
        source = self.path / "parts" / name
        if not source.is_file():
            source = self.path / "p" / name
        lines = source.read_text(encoding="utf-8-sig").splitlines()
        author = next(line[10:] for line in lines if line.startswith("0 Author: "))
        license_line = next(line[11:] for line in lines if line.startswith("0 !LICENSE "))
        self.credits[source.relative_to(self.path).as_posix()] = (author, license_line)
        result = []
        cw = invert = False
        for line in lines:
            fields = line.split()
            if not fields:
                continue
            if fields[:2] == ["0", "BFC"]:
                if "INVERTNEXT" in fields:
                    invert = True
                if fields[-1] in {"CW", "CCW"}:
                    cw = fields[-1] == "CW"
            elif fields[0] == "1":
                result.extend(self.instance(fields, invert))
                invert = False
            elif fields[0] in {"3", "4"}:
                points = tuple(tuple(map(float, fields[i:i+3])) for i in range(2, 2 + int(fields[0])*3, 3))
                for i in range(1, len(points) - 1):
                    tri = (points[0], points[i], points[i + 1])
                    result.append((fields[1], tri[::-1] if cw else tri))
        return result

    def instance(self, fields, invert=False):
        transform = tuple(map(float, fields[2:14]))
        reverse = mirror(transform) ^ invert
        for color, points in self.triangles(fields[14]):
            yield fields[1] if color == "16" else color, tuple(
                place(transform, p) for p in (points[::-1] if reverse else points)
            )


def sections(filename):
    """An @ comment groups one or more official pieces into a movable object."""
    groups = {}
    for line in (SOURCE / filename).read_text(encoding="utf-8").splitlines():
        if line.startswith("0 // @ "):
            _, _, _, bone, label = line.split()
            group = groups.setdefault((bone, label), [])
        elif line.startswith("1 "):
            group.append(line.split())
    return groups


def unit(vector):
    length = math.hypot(*vector)
    return tuple(c / length for c in vector) if length > 1e-14 else None


def vertices(triangles):
    """Split sharp edges while smoothing the curved plastic of hair, arms and heads."""
    corners = []
    adjacent = defaultdict(set)
    for a, b, c in triangles:
        x, y, z = (b[i] - a[i] for i in range(3))
        u, v, w = (c[i] - a[i] for i in range(3))
        normal = unit((y*w - z*v, z*u - x*w, x*v - y*u))
        if not normal:
            continue
        for point in (a, b, c):
            key = tuple(round(n, 7) for n in point)
            adjacent[key].add(normal)
            corners.append((key, normal))
    entries, indices, normals = {}, [], {}
    for point, face in corners:
        if (point, face) not in normals:
            close = [n for n in adjacent[point] if sum(n[i] * face[i] for i in range(3)) > 0.74]
            averaged = unit(tuple(math.fsum(axis) for axis in zip(*close)))
            normals[point, face] = tuple(round(c, 6) for c in averaged)
        key = (point, normals[point, face])
        indices.append(entries.setdefault(key, len(entries)))
    return entries, indices


class Model:
    def __init__(self, library):
        self.library = library
        self.data = bytearray()
        self.mat_ids = {}
        self.doc = {
            "asset": {
                "version": "2.0", "generator": "Park / LDraw 2026-11",
                "copyright": "LDraw.org contributors, CC BY 4.0 and CC BY 2.0/4.0; see KAYNAKLAR.txt",
            },
            "scene": 0, "scenes": [{"nodes": []}], "nodes": [], "meshes": [],
            "materials": [], "accessors": [], "bufferViews": [],
        }

    def node(self, parent, name, translation, **kwargs):
        nodes = self.doc["nodes"]
        index = len(nodes)
        nodes.append({"name": name, "translation": translation, **kwargs})
        if parent is None:
            self.doc["scenes"][0]["nodes"].append(index)
        else:
            nodes[parent].setdefault("children", []).append(index)
        return index

    def material(self, color):
        if color in self.mat_ids:
            return self.mat_ids[color]
        if color.lower().startswith("0x2"):
            label, rgb, metal = color, color[-6:], False
        else:
            label, rgb, metal = self.library.palette[color]
        values = [n / 255 for n in bytes.fromhex(rgb)]
        linear = [n / 12.92 if n <= 0.04045 else ((n + 0.055) / 1.055)**2.4 for n in values]
        alpha = {"47": 0.18, "43": 0.67}.get(color, 1.0)
        result = len(self.mat_ids)
        self.mat_ids[color] = result
        self.doc["materials"].append({
            "name": f"{color} {label}", "doubleSided": True,
            "alphaMode": "BLEND" if alpha < 1 else "OPAQUE",
            "pbrMetallicRoughness": {"baseColorFactor": [*linear, alpha],
                                    "metallicFactor": 0.55 if metal else 0, "roughnessFactor": 0.34},
        })
        return result

    def accessor(self, values, *, indices=False, bounds=False):
        start = len(self.data)
        if indices:
            self.data.extend(struct.pack(f"<{len(values)}I", *values))
        else:
            for value in values:
                self.data.extend(struct.pack("<3f", *value))
        views, accessors = self.doc["bufferViews"], self.doc["accessors"]
        views.append({"buffer": 0, "byteOffset": start, "byteLength": len(self.data) - start,
                      "target": 34963 if indices else 34962})
        item = {"bufferView": len(views) - 1, "count": len(values),
                "type": "SCALAR" if indices else "VEC3", "componentType": 5125 if indices else 5126}
        if bounds:
            item["min"] = [min(axis) for axis in zip(*values)]
            item["max"] = [max(axis) for axis in zip(*values)]
        accessors.append(item)
        return len(accessors) - 1

    def piece(self, rows, parent, owner, bone, label, pivot, translation=ORIGIN):
        colors = defaultdict(list)
        for row in rows:
            for color, triangle in self.library.instance(row):
                colors[color].append(tuple(relative(p, pivot) for p in triangle))
        primitives = []
        for color, triangles in colors.items():
            points, indices = vertices(triangles)
            if not indices:
                continue
            positions, normals = zip(*points)
            primitives.append({
                "attributes": {"POSITION": self.accessor(positions, bounds=True),
                               "NORMAL": self.accessor(normals)},
                "indices": self.accessor(indices, indices=True), "material": self.material(color),
            })
        name = f"{owner}.{label}"
        mesh = len(self.doc["meshes"])
        self.doc["meshes"].append({"name": name, "primitives": primitives})
        self.node(parent, name, translation, mesh=mesh, extras={
            "park_bone": bone, "park_slot": label, "park_source": ",".join(r[-1] for r in rows),
        })

    def character(self, filename, offset=ORIGIN):
        owner = Path(filename).stem
        root = self.node(None, owner, relative(offset, ORIGIN))
        groups = sections(filename)
        parents = {None: root}
        for bone, (parent, origin) in JOINTS.items():
            if filename == "Bas.ldr":
                break
            delta = relative(origin, JOINTS[parent][1] if parent else ORIGIN)
            parents[bone] = self.node(parents[parent], f"{owner}.Pivot.{bone}", delta)
        for (bone, label), rows in groups.items():
            origin = JOINTS[bone][1] if bone in parents else ORIGIN
            self.piece(rows, parents.get(bone, root), owner, bone, label, origin)

    def write(self, path):
        self.doc["buffers"] = [{"byteLength": len(self.data)}]
        meta = json.dumps(self.doc, separators=(",", ":"), allow_nan=False).encode()
        meta += b" " * (-len(meta) % 4)
        with path.open("wb") as output:
            output.write(struct.pack("<4sII", b"glTF", 2, 28 + len(meta) + len(self.data)))
            output.write(struct.pack("<I4s", len(meta), b"JSON"))
            output.write(meta)
            output.write(struct.pack("<I4s", len(self.data), b"BIN\0"))
            output.write(self.data)


def pack(library, target):
    target.mkdir(parents=True, exist_ok=True)
    kadro = Model(library)
    for line in (SOURCE / "Kadro.ldr").read_text().splitlines():
        if line.startswith("1 "):
            row = line.split()
            kadro.character(row[-1], tuple(map(float, row[2:5])))
    kadro.write(target / "Kadro.glb")
    for path in sorted(SOURCE.glob("*.ldr")):
        if path.stem == "Kadro":
            continue
        model = Model(library)
        if path.stem == "Aksesuarlar":
            for (owner, name), rows in sections(path.name).items():
                pivot = tuple(map(float, rows[0][2:5]))
                model.piece(rows, None, owner, owner, name, pivot, relative(pivot, ORIGIN))
        else:
            model.character(path.name)
        model.write(target / path.with_suffix(".glb").name)
    notes = [
        "80 Binde Devr-i Âlem Parkı | LDraw Parts Library 2026-11 | https://library.ldraw.org/",
        "Parçalar birleştirildi, renklendirildi, ölçeklendi ve üçgenlere dönüştürüldü.",
        "Aksesuarların bazıları birkaç parçadan oluşur. Yüz animasyonu ve iskelet Blender sürümüne aittir.",
        "Geometriyi paylaşırken bu atıfları koruyun. LEGO® ve LDraw™ ilgili sahiplerinin markalarıdır.",
        "CC BY 2.0: https://creativecommons.org/licenses/by/2.0/",
        "CC BY 4.0: https://creativecommons.org/licenses/by/4.0/",
        "https://www.ldraw.org/legal-info | https://library.ldraw.org/library/updates/complete.zip", "",
    ]
    for name, (author, terms) in sorted(library.credits.items()):
        notes.append(f"{name} | {author} | {terms} | https://library.ldraw.org/library/official/{name}")
    (target / "KAYNAKLAR.txt").write_text("\n".join(notes) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="LDraw → GLB dosya paketleyici")
    parser.add_argument("library", type=Path)
    parser.add_argument("--target", type=Path, default=ROOT / "models")
    args = parser.parse_args()
    pack(Library(args.library), args.target)
