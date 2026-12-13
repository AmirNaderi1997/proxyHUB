#!/bin/bash
# Run in a clean Debian 12 amd64 build environment with PyInstaller and the locked dependencies.
set -euo pipefail
cd "$(dirname "$0")/.."
out="$PWD/.private/linux"
mkdir -p "$out"
root=$(mktemp -d "$out/pkg.XXXXXX")
mkdir -p "$root"/{DEBIAN,opt,usr/bin,usr/share/applications,usr/share/icons/hicolor/scalable/apps}
PYTHONPATH="$PWD" python -m PyInstaller --clean --onedir --name relaydesk --specpath "$out" --distpath "$root/opt" --workpath "$out/work" --add-data "$PWD/tunnel_app/static:tunnel_app/static" --add-data "$PWD/tunnel_app/templates:tunnel_app/templates" --add-data "$PWD/tunnel_app/*.py:tunnel_app" --add-data "$PWD/rotate_vless.py:." --hidden-import qrcode.image.svg linux/launcher.py
ln -s ../../opt/relaydesk/relaydesk "$root/usr/bin/relaydesk"
cp tunnel_app/static/mark.svg "$root/usr/share/icons/hicolor/scalable/apps/relaydesk.svg"
cat > "$root/usr/share/applications/relaydesk.desktop" <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=Relaydesk Hub
Comment=Manage your own tunnel deployments
Exec=relaydesk
Icon=relaydesk
Terminal=true
Categories=Network;
DESKTOP
cat > "$root/DEBIAN/control" <<'CONTROL'
Package: relaydesk
Version: 2.0
Architecture: amd64
Maintainer: Relaydesk <83851066+AmirNaderi1997@users.noreply.github.com>
Depends: libc6 (>= 2.36), libgcc-s1, zlib1g, libstdc++6
Description: Relaydesk local tunnel management workspace
 Runs a desktop browser interface on loopback for the current user.
CONTROL
chmod 755 "$root" "$root/DEBIAN"
dpkg-deb --root-owner-group -Zgzip -z5 --build "$root" "$out/relaydesk_2.0_amd64.deb"
