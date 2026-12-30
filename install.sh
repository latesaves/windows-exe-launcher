#!/bin/sh
# Adds Trainer Launcher to the application menu (runs from this folder).
set -e
dir=$(cd "$(dirname "$0")" && pwd)
apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$apps"
cat > "$apps/trainer-launcher.desktop" <<END
[Desktop Entry]
Type=Application
Name=Trainer Launcher
Comment=Start a trainer together with a Steam game
Exec=/usr/bin/python3 "$dir/trainer_launcher.py"
Icon=applications-games
Categories=Game;
END
echo "Installed: $apps/trainer-launcher.desktop"
