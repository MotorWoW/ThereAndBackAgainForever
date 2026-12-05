"""Where things are: the WoW Forever install (inside a Wine / Proton prefix on Linux, where Battle.net
put it on Windows), its AddOns and SavedVariables, OpenMap, and There and Back Again Forever's own
data and config folders."""

import glob
import json
import os
import re
import string
import subprocess

# (TABAF_PLATFORM=windows makes Linux act like Windows here, for the tests)
WINDOWS = os.name == "nt" or os.environ.get("TABAF_PLATFORM") == "windows"

HOME = os.path.expanduser("~")
if WINDOWS:
    # %LOCALAPPDATA%\tabaf for the map and the app, %APPDATA%\tabaf for the settings
    LOCAL = os.environ.get("LOCALAPPDATA") or os.path.join(HOME, "AppData", "Local")
    ROAMING = os.environ.get("APPDATA") or os.path.join(HOME, "AppData", "Roaming")
    _DATA_BASE, _CONFIG_BASE = LOCAL, ROAMING
else:
    _DATA_BASE = os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local", "share")
    _CONFIG_BASE = os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config")
XDG_DATA, XDG_CONFIG = _DATA_BASE, _CONFIG_BASE         # (the names older code uses)

DATA_DIR = os.environ.get("TABAF_DATA") or os.path.join(_DATA_BASE, "tabaf")
CONFIG_FILE = os.environ.get("TABAF_CONFIG") or os.path.join(_CONFIG_BASE, "tabaf", "config.json")
INSTALLER = "Install.cmd" if WINDOWS else "install.sh"
APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # .../app
ADDON_SRC = os.path.join(APP_DIR, "addon", "ThereAndBackAgainForever")

ADDON_NAME = "ThereAndBackAgainForever"
SV_NAME = ADDON_NAME + ".lua"
SV_GLOBAL = "TabafDB"

# before 1.4 this was Wayfarer: its addon and saved data, carried across by `tabaf setup`
OLD_ADDON_NAME = "WayfarerSync"
OLD_SV_GLOBAL = "WayfarerSyncDB"

# Where Battle.net installs usually end up on Linux, newest launchers first. Faugus is first:
# that's what the setup this was written for uses (~/Faugus/<prefix>/drive_c/...).
PREFIX_GLOBS = [
    "~/Faugus/*",
    "~/Games/*",
    "~/Games/*/*",
    "~/.local/share/bottles/bottles/*",
    "~/.var/app/com.usebottles.bottles/data/bottles/bottles/*",
    "~/.local/share/lutris/prefixes/*",
    "~/.local/share/Steam/steamapps/compatdata/*/pfx",
    "~/.steam/steam/steamapps/compatdata/*/pfx",
    "~/.wine",
    "~/.local/share/wineprefixes/*",
]
WOW_SUBPATHS = [
    "drive_c/Program Files (x86)/World of Warcraft",
    "drive_c/Program Files/World of Warcraft",
    "drive_c/World of Warcraft",
    "drive_c/Games/World of Warcraft",
]


# Where Battle.net puts it on Windows: the registry says (when it does), else these folders on
# every drive.
WIN_WOW_SUBPATHS = [
    "Program Files (x86)\\World of Warcraft",
    "Program Files\\World of Warcraft",
    "World of Warcraft",
    "Games\\World of Warcraft",
    "Battle.net\\World of Warcraft",
    "Blizzard\\World of Warcraft",
    "Program Files (x86)\\Battle.net\\World of Warcraft",
]


def no_window():
    """subprocess keyword arguments that keep a console window from flashing up on Windows"""
    return {"creationflags": 0x08000000} if os.name == "nt" else {}    # (CREATE_NO_WINDOW)


def _wow_root(path):
    """a path somewhere in an install (…\\World of Warcraft\\_retail_\\, Wow.exe ...) to the install's root"""
    if not path:
        return None
    path = path.rstrip("\\/")
    if os.path.isfile(path):
        path = os.path.dirname(path)
    if re.fullmatch(r"_[a-z0-9_]+_", os.path.basename(path)):
        path = os.path.dirname(path)
    return path if os.path.isdir(path) else None


def registry_wow_dirs():
    """what the Windows registry says about where WoW is"""
    if os.name != "nt":
        return []
    import winreg
    out = []
    keys = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Blizzard Entertainment\World of Warcraft", "InstallPath"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Blizzard Entertainment\World of Warcraft", "InstallPath"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\World of Warcraft", "InstallLocation"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\World of Warcraft", "InstallLocation"),
    ]
    for hive, key, value in keys:
        try:
            with winreg.OpenKey(hive, key) as k:
                v, _ = winreg.QueryValueEx(k, value)
        except OSError:
            continue
        r = _wow_root(v)
        if r and r not in out:
            out.append(r)
    return out


def battlenet_default_dir():
    """Battle.net's own "install games here" folder (%APPDATA%\\Battle.net\\Battle.net.config)"""
    try:
        with open(os.path.join(ROAMING, "Battle.net", "Battle.net.config"), encoding="utf-8") as f:
            cfg = json.load(f)
        d = cfg.get("Client", {}).get("Install", {}).get("DefaultInstallPath")
        return d if d and os.path.isdir(d) else None
    except (OSError, ValueError, AttributeError, NameError):
        return None


def drives():
    """the drive roots there are (C:\\, D:\\ ...)"""
    if os.name == "nt":
        return ["%s:\\" % c for c in string.ascii_uppercase if os.path.isdir("%s:\\" % c)]
    root = os.environ.get("TABAF_DRIVES")          # (tests: folders standing in for drives)
    return [d for d in (root.split(os.pathsep) if root else []) if os.path.isdir(d)]


def windows_wow_dirs():
    found = []

    def add(d):
        if d and os.path.isdir(d) and d not in found:
            found.append(d)
    for d in registry_wow_dirs():
        add(d)
    b = battlenet_default_dir()
    if b:
        add(os.path.join(b, "World of Warcraft"))
    for drive in drives():
        for sub in WIN_WOW_SUBPATHS:
            add(os.path.join(drive, *sub.split("\\")))
    return found


def load_config():
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_config(cfg):
    os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
    tmp = CONFIG_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
    os.replace(tmp, CONFIG_FILE)


def find_wow_dirs():
    """Every 'World of Warcraft' folder: where Battle.net put it on Windows, in the usual Wine / Proton
    prefixes on Linux."""
    if WINDOWS:
        return windows_wow_dirs()
    found = []
    for pat in PREFIX_GLOBS:
        for prefix in glob.glob(os.path.expanduser(pat)):
            for sub in WOW_SUBPATHS:
                d = os.path.join(prefix, sub)
                if os.path.isdir(d) and d not in found:
                    found.append(d)
    return found


def flavor_dirs(wow_dir):
    """The game folders in an install (_retail_, _classic_era_, _forever_, _classic_beta_ ...)."""
    out = []
    try:
        names = sorted(os.listdir(wow_dir))
    except OSError:
        return out
    for name in names:
        d = os.path.join(wow_dir, name)
        if re.fullmatch(r"_[a-z0-9_]+_", name) and os.path.isdir(d):
            out.append(d)
    return out


def flavor_product(flavor_dir):
    """The product code in a flavor folder's .flavor.info (e.g. 'wow_classic_era'), if any."""
    try:
        with open(os.path.join(flavor_dir, ".flavor.info"), "r", encoding="utf-8", errors="replace") as f:
            lines = [l.strip() for l in f if l.strip()]
        return lines[-1] if len(lines) >= 2 else None
    except OSError:
        return None


def toc_interface(toc_path):
    try:
        with open(toc_path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                m = re.match(r"##\s*Interface\s*:\s*(.+)", line)
                if m:
                    return m.group(1).strip()
    except OSError:
        pass
    return None


def toc_version(toc_path):
    try:
        with open(toc_path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                m = re.match(r"##\s*Version\s*:\s*(.+)", line)
                if m:
                    return m.group(1).strip()
    except OSError:
        pass
    return None


def score_flavor(flavor_dir):
    """How likely a flavor folder is WoW Forever (higher is likelier)."""
    name = os.path.basename(flavor_dir)
    score = 0
    if "forever" in name:
        score += 50
    product = (flavor_product(flavor_dir) or "").lower()
    if "forever" in product:
        score += 40
    om = os.path.join(flavor_dir, "Interface", "AddOns", "OpenMap", "OpenMap.toc")
    if os.path.exists(om):
        score += 30
        iface = toc_interface(om) or ""
        if iface.startswith("16"):
            score += 20
    if name == "_classic_beta_":
        score += 5
    if os.path.isdir(os.path.join(flavor_dir, "WTF")):
        score += 3
    return score


def find_flavor(wow_dir=None, flavor=None):
    """(wow_dir, flavor_dir) for WoW Forever, or (None, None)."""
    if wow_dir and flavor:
        d = os.path.join(wow_dir, flavor) if not os.path.isabs(flavor) else flavor
        return (wow_dir, d) if os.path.isdir(d) else (None, None)
    candidates = []
    for w in ([wow_dir] if wow_dir else find_wow_dirs()):
        for d in flavor_dirs(w):
            candidates.append((score_flavor(d), w, d))
    candidates.sort(key=lambda c: -c[0])
    if candidates and candidates[0][0] > 0:
        return candidates[0][1], candidates[0][2]
    return None, None


def openmap_dir(flavor_dir):
    d = os.path.join(flavor_dir, "Interface", "AddOns", "OpenMap")
    return d if os.path.isdir(d) else None


def addons_dir(flavor_dir):
    return os.path.join(flavor_dir, "Interface", "AddOns")


def account_sv_dirs(flavor_dir):
    """WTF/Account/<ACCOUNT>/SavedVariables for every account in the flavor."""
    return sorted(glob.glob(os.path.join(flavor_dir, "WTF", "Account", "*", "SavedVariables")))


def sv_files(flavor_dir, name):
    """<name>.lua in every account's SavedVariables (the account-wide ones)."""
    out = []
    for d in account_sv_dirs(flavor_dir):
        p = os.path.join(d, name)
        if os.path.exists(p):
            out.append(p)
    return out


def char_sv_files(flavor_dir, name):
    """<name>.lua in every character's SavedVariables (WTF/Account/A/Realm/Char/SavedVariables)."""
    return sorted(glob.glob(os.path.join(flavor_dir, "WTF", "Account", "*", "*", "*", "SavedVariables", name)))


def resolved(cfg=None):
    """The configured install, or one found now: dict with wow, flavor, openmap (paths or None)."""
    cfg = cfg if cfg is not None else load_config()
    wow, flavor = cfg.get("wow"), cfg.get("flavor")
    if not (wow and flavor and os.path.isdir(flavor)):
        wow, flavor = find_flavor()
    return {"wow": wow, "flavor": flavor, "openmap": openmap_dir(flavor) if flavor else None}
