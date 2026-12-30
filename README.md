# Windows EXE Launcher

**A Linux desktop app that starts a second Windows `.exe` together with a Steam game.**

Pick a game, pick an `.exe`, press Apply. From then on, launching the game from Steam also starts your
program inside the same Proton environment, and Proton closes it when the game exits. It works with trainers, mod tools, trackers and other
Windows programs.

> **This app runs on Linux only.** "Windows" in the name refers to the programs it launches: Windows
> `.exe` files, which Steam runs on Linux through Proton. It does not run on Windows or macOS.

Made for the [Late Saves](https://www.youtube.com/@latesaves) YouTube channel.

![Windows EXE Launcher window](docs/screenshot.png)

## Requirements

| What | Details |
|---|---|
| **Linux** | With a graphical desktop. Developed and tested on Fedora with KDE Plasma (Wayland). |
| **Steam for Linux** | The native package, installed in `~/.local/share/Steam`. **Flatpak Steam is not supported.** Log in at least once first. |
| **Proton** | The game must run through Proton. Native Linux games can't load a Windows program this way. Proton Experimental, Proton-GE and Proton-CachyOS all have the feature this app uses. |
| **Python 3** | Already present on most distributions. |
| **PySide6** | Including its QtWebSockets module. See below. |

Installing PySide6:

| Distribution | Command |
|---|---|
| Fedora | `sudo dnf install python3-pyside6` |
| Arch and derivatives | `sudo pacman -S pyside6 qt6-websockets` |
| Debian / Ubuntu (recent releases) | `sudo apt install python3-pyside6.qtwidgets python3-pyside6.qtwebsockets` |

Only the Fedora command has been tested. Package names can differ on other distributions.

## Install

```sh
git clone https://github.com/latesaves/windows-exe-launcher.git
cd windows-exe-launcher
./install.sh
```

This adds **Windows EXE Launcher** to your application menu. The app runs from the cloned folder, so
keep it; if you move it, run `./install.sh` again.

To run it without installing: `python3 windows_exe_launcher.py`

**Update:** `git pull` in the folder.

**Uninstall:** use *Remove program* on your games first, then delete the folder and
`~/.local/share/applications/windows-exe-launcher.desktop`.

## Use

1. Choose an installed game. If it already has a program set, it is shown.
2. Click **Choose…** and select the `.exe`.
3. Click **Apply**, then start the game from Steam as usual.

- **Remove program** undoes it.
- **Copy** copies the launch options, to paste yourself in Steam under *Properties → Launch Options*.

Any other launch options the game has, such as `gamescope` or `mangohud`, are kept.
Don't move or rename the `.exe` afterwards: the launch options point to its exact location.

## Saving without restarting Steam

| Steam is… | What happens on Apply |
|---|---|
| Closed | Saved straight to Steam's config file. |
| Running, debugging port on | Saved immediately, no restart. |
| Running, debugging port off | The app asks to restart Steam, and saves in between. |

[Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader) already turns the port on. To do it
yourself, run this and restart Steam:

```sh
touch ~/.local/share/Steam/.cef-enable-remote-debugging
```

This is optional. The port (`127.0.0.1:8080`) is only reachable from your own computer, but any program
running on it can use the port to control Steam. Delete the file and restart Steam to turn it off.

## Troubleshooting

- **The program doesn't start:** it may need .NET or the Visual C++ runtime. Install them into the game's
  prefix with [protontricks](https://github.com/Matoking/protontricks).
- **It starts but you can't see or click it:** set the game to windowed or borderless mode, or try without
  `gamescope`.
- **A game is missing from the list:** only installed Steam games are listed, not non-Steam shortcuts.
- **Something went wrong with the config:** when it edits the file, the app first copies it to
  `localconfig.vdf.windows-exe-launcher.bak`, in `~/.local/share/Steam/userdata/<id>/config/`. Close Steam
  before restoring it. Saves made through the debugging port don't create a backup.

## Safety

- Only launch programs you trust. Proton is not a sandbox: they can access your files.
- Don't use trainers or similar tools in online games. Anti-cheat systems may ban your account.

## How it works

The app adds two variables to the game's launch options:

```
PROTON_REMOTE_DEBUG_CMD="'/path/to/program.exe'" PRESSURE_VESSEL_FILESYSTEMS_RW="/path/to" %command%
```

The first tells Proton to start the program next to the game. The second makes its folder available inside
Steam's container. [CheatDeck](https://github.com/SheffeyG/CheatDeck) uses the same method and is a good
choice if you want this in Game Mode, as a Decky plugin.

Saving without a restart relies on an undocumented Steam interface, so a Steam update could break it. The
app then falls back to restarting Steam.

## Development

| File | Purpose |
|---|---|
| `windows_exe_launcher.py` | The window |
| `steam.py` | Finds games, builds launch options, edits the config file |
| `live.py` | Talks to a running Steam |

Run the tests with `python3 -m unittest`.

## License

[MIT](LICENSE). Not affiliated with Valve or Steam.
