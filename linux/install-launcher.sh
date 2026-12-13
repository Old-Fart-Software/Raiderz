#!/bin/sh
# Install the Raiderz menu launcher (and a desktop icon) for the current user.
# Re-run it if you move the Raiderz folder.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
DIR=$(dirname "$HERE")
APPS="$HOME/.local/share/applications"
ICONS="$HOME/.local/share/icons/hicolor/256x256/apps"
mkdir -p "$APPS" "$ICONS"
cp "$HERE/raiderz.png" "$ICONS/raiderz.png"
sed "s|@DIR@|$DIR|g" "$HERE/raiderz.desktop" > "$APPS/raiderz.desktop"
chmod +x "$APPS/raiderz.desktop"
DESK=$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")
if [ -d "$DESK" ]; then
    cp "$APPS/raiderz.desktop" "$DESK/raiderz.desktop"
    chmod +x "$DESK/raiderz.desktop"
    gio set "$DESK/raiderz.desktop" metadata::trusted true 2>/dev/null || true
fi
update-desktop-database "$APPS" 2>/dev/null || true
gtk-update-icon-cache -q "$HOME/.local/share/icons/hicolor" 2>/dev/null || true
echo "Raiderz launcher installed (menu: Games${DESK:+, desktop: $DESK})."
