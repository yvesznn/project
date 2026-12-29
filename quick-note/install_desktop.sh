#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
AUTOSTART_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
mkdir -p "$APPS_DIR"

DESKTOP_CONTENT="[Desktop Entry]
Type=Application
Name=Quick Note
GenericName=Catatan Cepat
Comment=Aplikasi desktop catatan cepat dengan pop-up di sisi layar dan tanggal/jam otomatis
Exec=$SCRIPT_DIR/run.sh
Icon=$SCRIPT_DIR/assets/icon.svg
Terminal=false
Categories=Utility;Office;
Keywords=note;catatan;todo;checklist;reminder;quick;
StartupNotify=false
"

printf "%s" "$DESKTOP_CONTENT" > "$APPS_DIR/quick-note.desktop"
echo "Launcher terpasang di: $APPS_DIR/quick-note.desktop"

if [[ "${1:-}" == "--autostart" ]]; then
  mkdir -p "$AUTOSTART_DIR"
  printf "%s\nX-GNOME-Autostart-enabled=true\n" "${DESKTOP_CONTENT/Exec=$SCRIPT_DIR\/run.sh/Exec=$SCRIPT_DIR\/run.sh --minimized}" > "$AUTOSTART_DIR/quick-note.desktop"
  echo "Autostart aktif di: $AUTOSTART_DIR/quick-note.desktop"
fi
