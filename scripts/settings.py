"""Shared paths and defaults for the host launcher and Blender's Python."""

import json
import os
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
CONFIG = PROJECT / "config" / "settings.json"
SETTINGS = json.loads(CONFIG.read_text(encoding="utf-8"))
RUNTIME = (PROJECT / Path(os.environ.get("LEGO_STUDIO_RUNTIME") or SETTINGS["runtime_root"]).expanduser()).resolve()
BLENDER = RUNTIME / SETTINGS["blender"]["binary"]
LEOCAD = RUNTIME / SETTINGS["leocad"]["binary"]
LIBRARY = RUNTIME / SETTINGS["ldraw"]["library_path"]
IMPORTER = SETTINGS["importer"]
ADDONS = RUNTIME / IMPORTER["addon_root"]
RENDER = SETTINGS["render"]
SPEECH = SETTINGS["speech"]
CHARACTER_MODEL = (CONFIG.parent / SETTINGS["paths"]["character"]).resolve()
TEST_MODEL = (CONFIG.parent / SETTINGS["paths"]["test_model"]).resolve()
OUTPUT = (CONFIG.parent / SETTINGS["paths"]["output"]).resolve()
