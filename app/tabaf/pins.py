"""The desktop map's pins, for the game: Pins.lua in the addon's folder.

The addon shows them as TomTom waypoints once "Desktop pins" is on in game (after its disclaimer).
This file only holds pins while "Pins in game" is on in the map's Map tab (prefs.json: pinsInGame,
off by default); otherwise it holds none. Writing into an addon's folder is how the TSM and Raider.IO
apps update theirs, but Blizzard has never said it's allowed: a grey area, so off unless you turn it on.
The game reads the file when you log in or /reload.
"""

import json
import os
import re

from . import paths

HEADER = ("-- Pins from the desktop map: `tabaf` rewrites this file while \"Pins in game\" is on there (Map tab).\n"
          "-- They show here as TomTom waypoints once \"Desktop pins\" is on in /there's options.\n")
MAX_PINS = 500


def _lua_str(s):
    s = re.sub(r"[\x00-\x1f\x7f]", " ", str(s))[:80]
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def lua(pins):
    """Pins.lua's text for these pins ([{map, x, y, title}], x and y 0..1 on the map)"""
    lines = [HEADER.rstrip("\n"), "local _, ns = ...", "ns.pins = {"]
    for p in (pins or [])[:MAX_PINS]:
        try:
            m, x, y = int(p["map"]), float(p["x"]), float(p["y"])
        except (KeyError, TypeError, ValueError):
            continue
        if m <= 0 or not (0 <= x <= 1 and 0 <= y <= 1):
            continue
        lines.append("\t{ m = %d, x = %.4f, y = %.4f, t = %s }," % (m, x, y, _lua_str(p.get("title") or "")))
    lines.append("}")
    return "\n".join(lines) + "\n"


def prefs(data_dir):
    try:
        with open(os.path.join(data_dir, "prefs.json"), encoding="utf-8") as f:
            p = json.load(f)
        return p if isinstance(p, dict) else {}
    except (OSError, ValueError):
        return {}


def wanted(data_dir):
    """what Pins.lua should say now: the pins if "Pins in game" is on, else none"""
    p = prefs(data_dir)
    pins = p.get("pins") if p.get("pinsInGame") is True else []
    return lua(pins if isinstance(pins, list) else [])


def write(flavor_dir, data_dir):
    """brings the addon's Pins.lua in line with the map's pins: True if it changed, False if it was
    already so, None if the addon isn't installed"""
    dest = os.path.join(paths.addons_dir(flavor_dir), paths.ADDON_NAME)
    if not os.path.isdir(dest):
        return None
    path = os.path.join(dest, "Pins.lua")
    text = wanted(data_dir)
    try:
        with open(path, encoding="utf-8") as f:
            if f.read() == text:
                return False
    except OSError:
        pass
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)
    return True


def summary(data_dir):
    """for `tabaf doctor`: whether pins go to the game, and how many there are"""
    p = prefs(data_dir)
    n = len(p.get("pins") or []) if isinstance(p.get("pins"), list) else 0
    return p.get("pinsInGame") is True, n
