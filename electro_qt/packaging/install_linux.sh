#!/usr/bin/env bash
# Installs Electro_qt with its menu entry and icon.   ./install_linux.sh           (for you only: ~/.local)
#                                                     sudo ./install_linux.sh --system   (everyone: /opt, /usr/share)
# Remove with:  ./install_linux.sh --uninstall   (add --system if installed that way)
# Your settings and block library (~/.config, ~/.local/share/Electro_qt) are never touched.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
SYSTEM=0; REMOVE=0
for a in "$@"; do [ "$a" = "--system" ] && SYSTEM=1; [ "$a" = "--uninstall" ] && REMOVE=1; done
if [ $SYSTEM = 1 ]; then
  APP=/opt/Electro_qt; SHARE=/usr/share
else
  APP="$HOME/.local/opt/Electro_qt"; SHARE="$HOME/.local/share"
fi
DESK="$SHARE/applications/electro_qt.desktop"
ICON="$SHARE/icons/hicolor/256x256/apps/electro_qt.png"
if [ $REMOVE = 1 ]; then
  rm -rf "$APP" "$DESK" "$ICON"
  command -v update-desktop-database >/dev/null && update-desktop-database "$SHARE/applications" || true
  echo "Electro_qt removed."; exit 0
fi
PNG="$(find "$HERE" -name icon.png -path '*resources*' | head -n1)"
mkdir -p "$APP" "$SHARE/applications" "$(dirname "$ICON")"
cp -a "$HERE"/. "$APP"/
cp "$PNG" "$ICON"
sed "s|@APP@|$APP|" "$HERE/electro_qt.desktop" > "$DESK"
chmod +x "$DESK" "$APP/Electro_qt"
command -v update-desktop-database >/dev/null && update-desktop-database "$SHARE/applications" || true
command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q "$SHARE/icons/hicolor" 2>/dev/null || true
echo "Installed to $APP. Find Electro_qt in your applications menu."
echo "If it does not start:  sudo apt install libxcb-cursor0"
