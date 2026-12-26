"""Run isolated Blender checks with reliable process exit codes."""

import argparse
import os
import subprocess
import sys

from scripts.settings import BLENDER, PROJECT, RUNTIME

TESTS = {
    "control": "control_api_test.py",
    "formats": "import_formats_test.py",
    "leocad": "leocad_test.py",
    "render": "render_output_test.py",
    "smoke": "technical_smoke_test.py",
    "gpu": "gpu_render_probe.py",
    "character": "character_test.py",
    "demo": "character_demo.py",
}


def main() -> int:
    parser = argparse.ArgumentParser(description="Blender teknik doğrulama testleri")
    parser.add_argument("tests", choices=TESTS, nargs="+", help="Çalıştırılacak testler")
    args = parser.parse_args()
    if not BLENDER.is_file() or not os.access(BLENDER, os.X_OK):
        parser.error(
            f"Blender çalıştırılamıyor: {BLENDER}. Veri bölümünün bağlı olduğunu kontrol edin "
            "veya LEGO_STUDIO_RUNTIME ile araçların bulunduğu dizini belirtin."
        )
    for name in args.tests:
        test = PROJECT / "tests" / TESTS[name]
        print(f"→ {test.name}", flush=True)
        result = subprocess.run(
            [BLENDER, "--background", "--factory-startup", "--python-exit-code", "1", "--python", test],
            cwd=PROJECT,
            check=False,
            env={**os.environ, "LEGO_STUDIO_RUNTIME": str(RUNTIME)},
        )
        if result.returncode:
            print(f"{test.name} başarısız (Blender: {result.returncode}).", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
