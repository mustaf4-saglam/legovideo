#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ -x "/Applications/Blender.app/Contents/MacOS/Blender" ]; then
    app="/Applications/Blender.app/Contents/MacOS/Blender"
elif [ -x "./blender" ]; then
    app="./blender"
elif command -v blender >/dev/null 2>&1; then
    app=blender
else
    echo "Blender 5 bulunamadı. Modeller için BASLA.html dosyasını açabilirsiniz."
    exit 1
fi
if [ ! -f "Hazir/Kadro.blend" ]; then
    "$app" --background --factory-startup --python-exit-code 1 --python "$PWD/park_blender.py"
fi
exec "$app" "$PWD/Hazir/Kadro.blend"
