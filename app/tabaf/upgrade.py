"""Carries a Wayfarer install (before 1.4) across to There and Back Again Forever, in the game.

The old addon (Interface/AddOns/WayfarerSync) is removed, and its saved data in every account
(WTF/Account/<ACCOUNT>/SavedVariables/WayfarerSync.lua: the explored areas, the flight paths each
character knows, a route in progress) is copied to the new addon's file under the new name, so it
loads at the next login. The old file stays where it is, as a backup.

This needs the game closed: the game rewrites the old file when you log out, so a copy made while
it runs would miss what you did after it. `tabaf setup` checks (game_running) and stops if so.
The desktop side (data and config folders, the command, Quickshell config) is moved by install.sh.
"""

import os
import re
import shutil

from . import paths

# the game's executables, as they show in a Wine / Proton process's command line (Wow.exe,
# WowClassic.exe ...), whatever the folder: Battle.net and its helpers don't match
EXE = re.compile(r"^wow[\w.-]*\.exe$", re.I)


def _game_running_windows():
    """WoW's process in Windows' task list"""
    import subprocess
    from .paths import no_window
    try:
        out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=10, **no_window()).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    for line in out.splitlines():
        name = line.split(",")[0].strip('"')
        if EXE.match(name):
            return True
    return False


def game_running():
    """whether WoW (any flavor) is running (under Wine / Proton on Linux)"""
    forced = os.environ.get("TABAF_GAME_RUNNING")     # (tests)
    if forced in ("0", "1"):
        return forced == "1"
    if os.name == "nt":
        return _game_running_windows()
    try:
        pids = [p for p in os.listdir("/proc") if p.isdigit()]
    except OSError:
        return False
    for pid in pids:
        try:
            with open("/proc/%s/cmdline" % pid, "rb") as f:
                args = f.read().split(b"\0")[:3]      # (wine's preloader puts the .exe second)
        except OSError:
            continue
        for a in args:
            name = re.split(r"[\\/]", a.decode("utf-8", "replace"))[-1]
            if EXE.match(name):
                return True
    return False


def old_addon_dir(flavor):
    """the old addon's folder in the game, if it's there"""
    d = os.path.join(paths.addons_dir(flavor), paths.OLD_ADDON_NAME)
    return d if os.path.isfile(os.path.join(d, paths.OLD_ADDON_NAME + ".toc")) else None


def saved_to_copy(flavor):
    """[(old file, new file)]: accounts with the old addon's saved data and none for the new one yet"""
    out = []
    for d in paths.account_sv_dirs(flavor):
        old = os.path.join(d, paths.OLD_ADDON_NAME + ".lua")
        new = os.path.join(d, paths.SV_NAME)
        if os.path.isfile(old) and not os.path.exists(new):
            out.append((old, new))
    return out


def pending(flavor):
    """whether there's anything of the old addon to carry across"""
    return bool(old_addon_dir(flavor) or saved_to_copy(flavor))


def carry_over(flavor):
    """copies the old saved data to the new name and removes the old addon: (accounts copied,
    whether the old addon was removed). Run it with the game closed."""
    copied = 0
    for old, new in saved_to_copy(flavor):
        with open(old, "r", encoding="utf-8", errors="surrogateescape") as f:
            text = f.read()
        # the game writes each saved variable as `Name = { ... }` at the start of a line
        text, n = re.subn(r"^%s(?=\s*=)" % re.escape(paths.OLD_SV_GLOBAL), paths.SV_GLOBAL, text, flags=re.M)
        if not n:
            continue
        tmp = new + ".tmp"
        with open(tmp, "w", encoding="utf-8", errors="surrogateescape") as f:
            f.write(text)
        os.replace(tmp, new)
        copied += 1
    d = old_addon_dir(flavor)
    if d:
        shutil.rmtree(d)
    return copied, bool(d)
