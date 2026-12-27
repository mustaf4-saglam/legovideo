"""Optional one-frame Cycles GPU probe using a real official LDraw part."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.render_manager import render_scene
from scripts.settings import OUTPUT
from tests.technical_smoke_test import create_stage


def main() -> None:
    import bpy

    scene, *_ = create_stage()
    output = OUTPUT / "previews/gpu_probe.png"
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".render-") as work:
        candidate = render_scene(Path(work) / output.name, use_gpu=True)
        if scene.render.engine != "CYCLES" or scene.cycles.device != "GPU":
            raise RuntimeError("The preview rendered using fallback. A GPU render was not confirmed.")
        candidate.replace(output)
    prefs = bpy.context.preferences.addons["cycles"].preferences
    result = {
        "detected_backend": prefs.compute_device_type,
        "render_device": scene.cycles.device,
        "devices": [d.name for d in prefs.devices if d.use and d.type == prefs.compute_device_type],
        "render": "passed",
    }
    result["output"] = str(output)
    result["output_bytes"] = output.stat().st_size
    print("LEGO_STUDIO_GPU_PROBE_RESULT=" + json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
