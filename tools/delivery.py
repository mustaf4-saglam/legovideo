"""Assemble the offline HTML and a curated ZIP, without executing any scene code."""

import base64
import json
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "assets/park/models"
DEST = ROOT / "teslim"
FILES = (
    "ONCE-OKU.txt", "BLENDER.txt", "Blender-Windows.cmd", "Blender-Mac-Linux.command",
    "park_blender.py", "config/settings.json",
)
MODULES = (
    "__init__", "ai_scene_api", "animation_controller", "asset_manager", "camera_controller",
    "character_controller", "character_rig", "lighting_controller", "motion_controller",
    "park_cast", "render_manager", "scene_manager", "settings", "speech", "_espeak",
)


def main():
    DEST.mkdir(exist_ok=True)
    names = ("Cansu", "Ayca", "Zeynep", "Defne", "Melisa", "Kadro", "Aksesuarlar", "Bas")
    models = [*(MODELS / f"{name}.glb" for name in names), MODELS / "KAYNAKLAR.txt"]
    embedded = {p.name: base64.b64encode(p.read_bytes()).decode("ascii") for p in models if p.stem != "Bas"}
    template = (ROOT / "tools/viewer.html").read_text(encoding="utf-8")
    page = template.replace("/*EMBEDDED_FILES*/{}", json.dumps(embedded), 1)
    with tempfile.TemporaryDirectory(dir=DEST) as temp:
        viewer = Path(temp) / "BASLA.html"
        viewer.write_text(page, encoding="utf-8")
        package = Path(temp) / "Park-Karakterleri.zip"
        with zipfile.ZipFile(package, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=3) as archive:
            archive.write(viewer, "Park/BASLA.html")
            for name in FILES:
                if name.endswith(".cmd"):
                    text = (ROOT / name).read_text(encoding="ascii")
                    archive.writestr(f"Park/{name}", text.replace("\n", "\r\n"))
                else:
                    archive.write(ROOT / name, f"Park/{name}")
            for path in [*models, *(ROOT / "assets/park/ldraw" / f"{name}.ldr" for name in names),
                         *(ROOT / "scripts" / f"{name}.py" for name in MODULES)]:
                archive.write(path, "Park/" + path.relative_to(ROOT).as_posix())
        for path in (viewer, package):
            path.replace(DEST / path.name)


if __name__ == "__main__":
    main()
