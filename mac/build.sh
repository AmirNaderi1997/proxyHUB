#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
work="$PWD/.private/hub-build"
app="$work/Relaydesk Hub.app"
mkdir -p "$work" "$app/Contents/MacOS" "$app/Contents/Resources"
if ! test -d "$work/tools/PyInstaller"; then uv pip install --target "$work/tools" pyinstaller; fi
PYTHONPATH="$work/tools:$PWD" .venv-web/bin/python -m PyInstaller --noconfirm --clean --onedir --name hubserver --specpath "$work" --distpath "$app/Contents/Resources" --workpath "$work/work" --add-data "$PWD/tunnel_app:tunnel_app" --add-data "$PWD/rotate_vless.py:." --hidden-import qrcode.image.svg mac/helper.py >"$work/build.log" 2>&1 || { tail -30 "$work/build.log"; exit 1; }
mkdir -p "$work/Relaydesk.iconset"
sips -s format png -z 1024 1024 tunnel_app/static/mark.svg --out "$work/mark.png" >/dev/null
for n in 16 32 128 256 512; do
    sips -z "$n" "$n" "$work/mark.png" --out "$work/Relaydesk.iconset/icon_${n}x${n}.png" >/dev/null
    sips -z "$((2*n))" "$((2*n))" "$work/mark.png" --out "$work/Relaydesk.iconset/icon_${n}x${n}@2x.png" >/dev/null
done
iconutil -c icns "$work/Relaydesk.iconset" -o "$app/Contents/Resources/Relaydesk.icns"
cp mac/Info.plist "$app/Contents/"
swiftc -target arm64-apple-macosx14.0 mac/Main.swift -framework WebKit -framework Cocoa -o "$app/Contents/MacOS/Relaydesk"
codesign --force --deep --sign - "$app"
codesign --verify --deep --strict "$app"
