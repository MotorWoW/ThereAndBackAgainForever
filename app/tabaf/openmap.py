"""OpenMap's data tables (MIT, github.com/openmap-world/openmap), read from the copy installed in the
game's AddOns folder, so the map data always matches the textures beside it."""

import os
import re

from . import luadata
from .paths import toc_version

B64 = {c: i for i, c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/")}
NEAR = 8   # px a piece's corner may sit from its place in a zone's other art (OpenMap's Explore.lua)


class OpenMap:
    def __init__(self, root):
        """root: the OpenMap addon folder (…/Interface/AddOns/OpenMap)"""
        self.root = root
        self.data = os.path.join(root, "Data", "Forever")
        self.tex = os.path.join(root, "Media", "Textures", "Forever")
        if not os.path.isdir(self.data) or not os.path.isdir(self.tex):
            raise FileNotFoundError("not an OpenMap for WoW Forever (no Data/Forever or Media/Textures/Forever): " + root)
        self._cache = {}

    @property
    def version(self):
        v = toc_version(os.path.join(self.root, "OpenMap.toc")) or "?"
        return "dev" if v.startswith("@") else v

    def ns(self, name):
        if name not in self._cache:
            path = os.path.join(self.data, name + ".lua")
            self._cache[name] = luadata.load_namespace(path) if os.path.exists(path) else {}
        return self._cache[name]

    def table(self, file, key):
        return self.ns(file).get(key)

    def texture(self, *parts):
        """a texture path in OpenMap's folder, with whichever extension is there (.blp / .tga)"""
        base = os.path.join(self.tex, *parts)
        for ext in (".blp", ".tga", ".BLP", ".TGA"):
            if os.path.exists(base + ext):
                return base + ext
        return None

    def source_mtime(self):
        newest = 0
        for f in ("Explore", "Fog", "ZoneArt", "Reveal", "Places"):
            p = os.path.join(self.data, f + ".lua")
            if os.path.exists(p):
                newest = max(newest, os.path.getmtime(p))
        return newest

    # ------------------------------------------------------------------ explore
    def comment_names(self, file):
        """names OpenMap writes as comments: Explore.lua's ["w:h:x:y"] = {...},  -- Goldshire and
        [ach] = { map, art },  -- Explore Elwynn Forest"""
        path = os.path.join(self.data, file + ".lua")
        pieces, achs = {}, {}
        art = None
        if not os.path.exists(path):
            return pieces, achs
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                m = re.match(r"\s*\[(\d+)\]\s*=\s*\{\s*$", line)
                if m:
                    art = int(m.group(1))
                    continue
                m = re.match(r'\s*\["([\d:]+)"\]\s*=\s*\{.*\},?\s*--\s*(.+?)\s*$', line)
                if m and art is not None:
                    pieces[(art, m.group(1))] = m.group(2)
                    continue
                m = re.match(r"\s*\[(\d+)\]\s*=\s*\{\s*(\d+)\s*,\s*(\d+)\s*\},?\s*--\s*(.+?)\s*$", line)
                if m:
                    name = m.group(4)
                    achs[int(m.group(2))] = re.sub(r"^Explore\s+", "", name)
        return pieces, achs

    def explore(self):
        """{ uiMapID: { ach, art, name, pieces: [ {key, ach, areas, x, y, outline, indoor, name} ] } }"""
        ex = self.table("Explore", "MapExplore") or {}
        names, zone_names = self.comment_names("Explore")
        out = {}
        for ach, a in (ex.get("achievements") or {}).items():
            a = luadata.as_list(a)
            if len(a) < 2:
                continue
            map_id, art = int(a[0]), int(a[1])
            pieces = []
            for key, p in sorted(((ex.get("pieces") or {}).get(art) or {}).items()):
                if isinstance(p, dict):
                    indoor = bool(p.get("indoor"))
                    p = luadata.as_list(p)
                else:
                    indoor = False
                    p = luadata.as_list(p)
                pieces.append({
                    "key": key,
                    "ach": p[0] if len(p) > 0 else ach,
                    "areas": [int(v) for v in luadata.as_list(p[1])] if len(p) > 1 and p[1] else [],
                    "x": float(p[2]) if len(p) > 2 and p[2] is not None else None,
                    "y": float(p[3]) if len(p) > 3 and p[3] is not None else None,
                    "outline": decode_outline(p[4]) if len(p) > 4 and isinstance(p[4], str) else [],
                    "indoor": indoor,
                    "name": names.get((art, key)),
                })
            out[map_id] = {"ach": int(ach), "art": art, "name": zone_names.get(map_id), "pieces": pieces}
        return out

    def fog(self):
        """{ uiMapID: { "w:h:x:y": (n, px across, px down, file w, file h) } }"""
        fog = self.table("Fog", "MapFog") or {}
        out = {}
        for map_id, pieces in fog.items():
            out[int(map_id)] = {k: tuple(luadata.as_list(v)) for k, v in pieces.items()}
        return out

    def zone_art(self):
        return self.table("ZoneArt", "MapZoneArt") or {}

    def labels(self):
        return luadata.as_list(self.table("Labels", "MapLabels"))

    def places(self):
        return self.table("Places", "MapPlaces") or {}

    def flights(self):
        return self.table("FlightData", "MapFlights") or {}

    def levels(self):
        """zone level ranges ({uiMapID: [min, max]}), as OpenMap's Levels.lua has them (from the Warcraft Wiki)"""
        out = {}
        for k, v in (self.table("Levels", "MapLevels") or {}).items():
            v = luadata.as_list(v)
            try:
                lo, hi = int(v[0]), int(v[1])
            except (IndexError, TypeError, ValueError):
                continue
            if 0 < lo <= hi:
                out[int(k)] = [lo, hi]
        return out


def decode_outline(s):
    """explore.py's outlines: loops split by spaces; each point two base-64 pairs (x then y), each
    n / 4095 * 1.25 - 0.125 on the zone's map (0..1). Returns [[x, y, x, y, ...], ...]."""
    loops = []
    for loop in s.split():
        pts = []
        for i in range(0, len(loop) - 3, 4):
            for j in (i, i + 2):
                n = B64.get(loop[j], 0) * 64 + B64.get(loop[j + 1], 0)
                pts.append(round(n / 4095 * 1.25 - 0.125, 4))
        if len(pts) >= 6:
            loops.append(pts)
    return loops


def key_offset(key):
    w, h, x, y = (int(v) for v in key.split(":"))
    return w, h, x, y


def near_key(key, keys, near=NEAR):
    """the key in `keys` for the same place (its corner within `near` px), or None"""
    if key in keys:
        return key
    _, _, x, y = key_offset(key)
    best, bd = None, None
    for k in keys:
        _, _, kx, ky = key_offset(k)
        d = max(abs(kx - x), abs(ky - y))
        if d <= near and (bd is None or d < bd):
            best, bd = k, d
    return best
