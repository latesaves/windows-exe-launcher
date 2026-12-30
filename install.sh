#!/bin/sh
# Adds Windows EXE Launcher to the application menu (runs from this folder).
set -e
dir=$(cd "$(dirname "$0")" && pwd)
apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$apps"
cat > "$apps/windows-exe-launcher.desktop" <<END
[Desktop Entry]
Type=Application
Name=Windows EXE Launcher
Comment=Start a Windows program together with a Steam game
Exec=/usr/bin/python3 "$dir/windows_exe_launcher.py"
Icon=applications-games
Categories=Game;
END
echo "Installed: $apps/windows-exe-launcher.desktop"
