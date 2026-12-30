"""Steam side: find games, read/write launch options, build the program string."""
import os
import re
import shlex
import shutil
import tempfile
from pathlib import Path

ROOT = Path.home() / ".local/share/Steam"
PROGRAM_VAR = "PROTON_REMOTE_DEBUG_CMD"
FS_VAR = "PRESSURE_VESSEL_FILESYSTEMS_RW"
APPS = ("userlocalconfigstore", "software", "valve", "steam", "apps")
NOT_GAMES = re.compile(r"^(Proton\b|Steam Linux Runtime|Steamworks Common)")


class SteamError(Exception):
    pass


# ---------- launch option string ----------

def _var_re(name):
    # NAME=value, where value is one shell word (any mix of quoted/unquoted parts)
    return re.compile(rf"""(?<!\S){name}=((?:"(?:\\.|[^"\\])*"|'[^']*'|\\.|[^\s"'\\])*)\s*""")


def _get_var(options, name):
    match = _var_re(name).search(options)
    if not match:
        return ""
    try:
        return "".join(shlex.split(match[1]))
    except ValueError:
        return ""


def get_program(options):
    """Path of the program in a launch option string, or ''."""
    try:
        parts = shlex.split(_get_var(options, PROGRAM_VAR))
    except ValueError:
        return ""
    return parts[0] if parts else ""


def set_program(options, program):
    """Return options with the program set (or removed if ''), keeping everything else."""
    old = get_program(options)
    folders = [f for f in _get_var(options, FS_VAR).split(":") if f]
    if old:
        folders = [f for f in folders if f != os.path.dirname(old)]
    rest = _var_re(PROGRAM_VAR).sub("", options)
    rest = _var_re(FS_VAR).sub("", rest).strip()

    if program:
        folder = os.path.dirname(program)
        if ":" in folder:
            raise SteamError("The program's folder can't have ':' in its name.")
        if folder not in folders:
            folders.append(folder)

    prefix = []
    if program:
        # Unquoted twice: by the shell Steam uses, then by Proton's shlex.split.
        if re.search(r"""['"\\$`]""", program):
            prefix.append(f"{PROGRAM_VAR}={shlex.quote(shlex.quote(program))}")
        else:
            prefix.append(f"{PROGRAM_VAR}=\"'{program}'\"")
    if folders:
        value = ":".join(folders)
        quoted = shlex.quote(value) if re.search(r'["\\$`]', value) else f'"{value}"'
        prefix.append(f"{FS_VAR}={quoted}")

    if not prefix:
        return "" if rest == "%command%" else rest
    if "%command%" not in rest:  # plain game arguments such as "-dx11"
        rest = f"%command% {rest}".strip()
    return " ".join(prefix + [rest])


# ---------- VDF ----------

_TOKEN = re.compile(r'"((?:\\.|[^"\\])*)"|([{}])', re.S)


def _unescape(s):
    return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t"}.get(m[1], m[1]), s, flags=re.S)


def _escape(s):
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


def walk(text):
    """Yield (lowercase key path, value, start, end).

    For a block, value is None and start/end is the position just after its '{'.
    """
    path, key = [], None
    for m in _TOKEN.finditer(text):
        if m[2] == "{":
            if key is None:
                raise SteamError("Unexpected format in a Steam config file.")
            path.append(key.lower())
            key = None
            yield tuple(path), None, m.end(), m.end()
        elif m[2] == "}":
            if not path or key is not None:
                raise SteamError("Unexpected format in a Steam config file.")
            path.pop()
        elif key is None:
            key = _unescape(m[1])
        else:
            yield (*path, key.lower()), _unescape(m[1]), m.start(1), m.end(1)
            key = None
    if path or key is not None:
        raise SteamError("A Steam config file looks truncated.")


def read(path):
    with open(path, encoding="utf-8", errors="surrogateescape", newline="") as f:
        return f.read()


def options_in(text, appid):
    target = (*APPS, appid, "launchoptions")
    return next((v for p, v, *_ in walk(text) if p == target and v is not None), "")


def replace_options(text, appid, options):
    """Edit only the LaunchOptions value; every other byte stays as it was."""
    app = (*APPS, appid)
    app_at = apps_at = None
    for path, value, start, end in walk(text):
        if path == (*app, "launchoptions") and value is not None:
            return text[:start] + _escape(options) + text[end:]
        if value is None and path == app:
            app_at = start
        elif value is None and path == APPS:
            apps_at = start
    line = f'\n\t\t\t\t\t\t"LaunchOptions"\t\t"{_escape(options)}"'
    if app_at is not None:
        return text[:app_at] + line + text[app_at:]
    if apps_at is not None:
        block = f'\n\t\t\t\t\t"{appid}"\n\t\t\t\t\t{{{line}\n\t\t\t\t\t}}'
        return text[:apps_at] + block + text[apps_at:]
    raise SteamError("No games section in Steam's config. Start Steam once first.")


# ---------- Steam install ----------

def config_file():
    """localconfig.vdf of the account that logged in last."""
    files = {f.parts[-3]: f for f in ROOT.glob("userdata/[1-9]*/config/localconfig.vdf")}
    if not files:
        raise SteamError(f"No Steam account found in {ROOT}.")
    logins = ROOT / "config/loginusers.vdf"
    if logins.exists():
        for path, value, *_ in walk(read(logins)):
            if path[-1] == "mostrecent" and value == "1":
                account = str(int(path[-2]) & 0xFFFFFFFF)
                if account in files:
                    return files[account]
    return max(files.values(), key=lambda f: f.stat().st_mtime)


def games():
    """Installed games as [(name, appid)], sorted by name."""
    libraries = {ROOT}
    index = ROOT / "steamapps/libraryfolders.vdf"
    if index.exists():
        libraries |= {Path(v) for p, v, *_ in walk(read(index)) if p[-1] == "path" and v}
    found = {}
    for library in libraries:
        for manifest in library.glob("steamapps/appmanifest_*.acf"):
            try:
                info = {p[-1]: v for p, v, *_ in walk(read(manifest)) if len(p) == 2}
            except (SteamError, OSError):
                continue
            name, appid = info.get("name"), info.get("appid")
            if name and appid and not NOT_GAMES.match(name):
                found[appid] = name
    return sorted(((n, a) for a, n in found.items()), key=lambda g: g[0].casefold())


def get_options(appid):
    return options_in(read(config_file()), appid)


def save_options(appid, options):
    """Write launch options. Steam must be closed, or it overwrites the file on exit."""
    if steam_running():
        raise SteamError("Steam is running.")
    path = config_file()
    text = replace_options(read(path), appid, options)
    if options_in(text, appid) != options:
        raise SteamError("Could not update Steam's config safely; nothing was changed.")
    shutil.copy2(path, path.with_name("localconfig.vdf.windows-exe-launcher.bak"))
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".localconfig-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        shutil.copymode(path, tmp)
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


def _any_process(file, test):
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            if test((proc / file).read_bytes()):
                return True
        except OSError:
            pass
    return False


def steam_running():
    # State Z is an exited process not yet reaped, e.g. our own "steam -shutdown".
    return _any_process("stat", lambda s: re.search(rb"\(steam\) [^ZX]", s))


def game_running():
    return _any_process("cmdline", lambda c: b"\0SteamLaunch\0" in c)
