# Windows EXE Launcher

Starts a second Windows `.exe` together with a Steam (Proton) game, by setting the game's launch options.
It works with any program: trainers, mod tools, overlays, trackers and so on.

    ./install.sh                     # add to the application menu
    python3 windows_exe_launcher.py  # or run directly

Needs `python3-pyside6` and the native (non-Flatpak) Steam. Pick a game, choose the program, press
Apply. Other launch options are kept.

How it saves:

- **Steam running:** through Steam's local debugging port (127.0.0.1:8080), with no restart. Steam opens
  it only if `~/.local/share/Steam/.cef-enable-remote-debugging` exists, which Decky Loader creates.
  Any program on this PC can use that port while it is open. The interface is undocumented.
- **Steam running, port unavailable:** the app offers to restart Steam and edits the config in between.
- **Steam closed:** edits `localconfig.vdf`, after copying it to `localconfig.vdf.windows-exe-launcher.bak`.

Tests: `python3 -m unittest`

License: [MIT](LICENSE)
