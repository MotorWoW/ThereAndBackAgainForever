"""Builds There and Back Again Forever's map from the OpenMap installed in the game: its art and baked zone tiles turned
into PNGs the desktop map can load (a tile pyramid for smooth zooming), its fog shades, and its data
(places to explore, labels, dungeons, flight masters) as world.json."""

import json
import os
import shutil
import time

from PIL import Image, ImageChops

from . import luadata
from .openmap import OpenMap, near_key

ART_W, ART_H = 1002, 668        # a map's art in its own pixels (Blizzard's map layout)
SHADE_RGB = (13, 15, 20)        # OpenMap's undiscovered shade (0.05, 0.06, 0.08), alpha baked into MapFog
WORLD = 947
CONTINENTS = (1414, 1415)
FORMAT = 2                      # world.json's layout; the app checks it


def log(msg):
    print(msg, flush=True)


def _open(path):
    im = Image.open(path)
    im.load()
    return im.convert("RGBA")


def _save(im, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im.save(path, "PNG", compress_level=4)


def map_art(om, map_id):
    """a world / continent map's whole art (12 hand-cleaned 256-px tiles in MapArt), 1002 x 668"""
    img = Image.new("RGBA", (1024, 768), (0, 0, 0, 0))
    found = 0
    for i in range(12):
        p = om.texture("MapArt", "%d_%d" % (map_id, i + 1))
        if not p:
            continue
        img.paste(_open(p), ((i % 4) * 256, (i // 4) * 256))
        found += 1
    return img.crop((0, 0, ART_W, ART_H)) if found else None


def mask_alpha(om, size, *parts):
    """an OpenMap mask (alpha channel) stretched over a whole map art, as Stitch.lua's Feather does"""
    p = om.texture(*parts)
    if not p:
        return None
    return _open(p).getchannel("A").resize(size, Image.BILINEAR)


def _multiply(a, b):
    if a is None:
        return b
    if b is None:
        return a
    return ImageChops.multiply(a, b)


def with_alpha(img, *alphas):
    out = img.copy()
    a = out.getchannel("A")
    for m in alphas:
        if m is not None:
            a = _multiply(a, m)
    out.putalpha(a)
    return out


def build_art(om, out_dir):
    """the world and continent art, split as OpenMap draws it: its land, its sea (gone sooner as
    OpenMap's own sea takes over) and, for the world, its coastal hatching; each through the wide
    feather that hides the art's frame; and each map's sea colour field"""
    art = {}
    size = (ART_W, ART_H)
    feather = mask_alpha(om, size, "MapFeatherWide")
    for map_id in (WORLD,) + CONTINENTS:
        img = map_art(om, map_id)
        if img is None:
            log("  ! no art for map %d in OpenMap's MapArt" % map_id)
            continue
        entry = {}
        _save(img, os.path.join(out_dir, "art", "%d.png" % map_id))
        entry["full"] = "art/%d.png" % map_id
        land = mask_alpha(om, size, "MapBackLand", str(map_id))
        if map_id == WORLD:
            sea = mask_alpha(om, size, "MapSeaOpen", str(map_id))
            coast = mask_alpha(om, size, "MapSeaCoast", str(map_id))
        else:
            sea = mask_alpha(om, size, "MapSeaMask", str(map_id))
            coast = None
        parts = {"land": land, "sea": sea, "coast": coast}
        for name, m in parts.items():
            if m is None:
                continue
            _save(with_alpha(img, feather, m), os.path.join(out_dir, "art", "%d_%s.png" % (map_id, name)))
            entry[name] = "art/%d_%s.png" % (map_id, name)
        field = om.texture("MapSeaField", str(map_id))
        if field:
            f = _open(field).resize(size, Image.BILINEAR)
            _save(with_alpha(f, feather), os.path.join(out_dir, "art", "%d_field.png" % map_id))
            entry["field"] = "art/%d_field.png" % map_id
        art[str(map_id)] = entry
    for name in ("MapSeaDark", "MapSeaLight", "MapPaper", "MapGrain"):
        p = om.texture(name)
        if p:
            _save(_open(p), os.path.join(out_dir, "art", name + ".png"))
            art[name] = "art/%s.png" % name
    return art


def build_tiles(om, out_dir):
    """OpenMap's baked zones (MapZones/<i>_<j>, 512-px DXT5 tiles at 16 px a world unit, a px of
    overlap each side) as a pyramid: level 0 the tiles themselves (510 px, cropped to what they
    cover), each level above half the resolution, until one tile holds the world"""
    za = om.zone_art()
    px, size, step = za.get("px", 16), za.get("size", 512), za.get("step", 510)
    keys = [int(k) for k in luadata.as_list(za.get("tiles"))]
    inset = (size - step) // 2
    tiles_dir = os.path.join(out_dir, "tiles")
    shutil.rmtree(tiles_dir, ignore_errors=True)
    level = {}
    missing = 0
    for key in keys:
        i, j = key // 256, key % 256
        p = om.texture("MapZones", "%d_%d" % (i, j))
        if not p:
            missing += 1
            continue
        im = _open(p)
        if im.size != (size, size):
            im = im.resize((size, size), Image.BILINEAR)
        im = im.crop((inset, inset, inset + step, inset + step))
        _save(im, os.path.join(tiles_dir, "0", "%d_%d.png" % (i, j)))
        level[(i, j)] = True
    if missing:
        log("  ! %d baked zone tiles listed in ZoneArt.lua are missing from MapZones" % missing)
    levels = [{"level": 0, "unit": step / px, "tiles": sorted("%d_%d" % k for k in level)}]
    L = 0
    while len(level) > 1 and L < 8:
        L += 1
        parents = {}
        for (i, j) in level:
            parents.setdefault((i // 2, j // 2), []).append((i, j))
        nxt = {}
        for (pi, pj), kids in parents.items():
            canvas = Image.new("RGBA", (step * 2, step * 2), (0, 0, 0, 0))
            for (i, j) in kids:
                child = Image.open(os.path.join(tiles_dir, str(L - 1), "%d_%d.png" % (i, j)))
                canvas.paste(child, ((i - pi * 2) * step, (j - pj * 2) * step))
            canvas = canvas.resize((step, step), Image.LANCZOS)
            _save(canvas, os.path.join(tiles_dir, str(L), "%d_%d.png" % (pi, pj)))
            nxt[(pi, pj)] = True
        level = nxt
        levels.append({"level": L, "unit": step / px * (2 ** L), "tiles": sorted("%d_%d" % k for k in level)})
    return {"px": px, "step": step, "levels": levels}


def build_fog(om, out_dir):
    """each unexplored piece's share of its zone's shade (MapFog), cropped to what it covers and
    coloured as OpenMap's undiscovered shade; returns { mapID: [ {key, file} ] }"""
    fog_dir = os.path.join(out_dir, "fog")
    shutil.rmtree(fog_dir, ignore_errors=True)
    out = {}
    for map_id, pieces in sorted(om.fog().items()):
        lst = []
        for key, v in sorted(pieces.items()):
            n, used_w, used_h = int(v[0]), int(v[1]), int(v[2])
            p = om.texture("MapFog", "%d_%d" % (map_id, n))
            if not p:
                continue
            im = _open(p)
            fw, fh = (int(v[3]), int(v[4])) if len(v) >= 5 else im.size
            if im.size != (fw, fh):
                im = im.resize((fw, fh), Image.BILINEAR)
            a = im.getchannel("A").crop((0, 0, max(1, used_w), max(1, used_h)))
            shade = Image.new("RGBA", a.size, SHADE_RGB + (255,))
            shade.putalpha(a)
            rel = "fog/%d_%d.png" % (map_id, n)
            _save(shade, os.path.join(out_dir, rel))
            lst.append({"key": key, "file": rel})
        out[str(map_id)] = lst
    return out


def build_data(om, fog_index):
    explore = om.explore()
    zones = {}
    for map_id, z in sorted(explore.items()):
        fog_keys = [f["key"] for f in fog_index.get(str(map_id), [])]
        pieces = []
        for p in z["pieces"]:
            q = dict(p)
            q["fogKey"] = near_key(p["key"], fog_keys)
            pieces.append(q)
        zones[str(map_id)] = {"ach": z["ach"], "art": z["art"], "name": z["name"], "pieces": pieces}

    labels = []
    for lab in om.labels():
        if not isinstance(lab, dict):
            continue
        name = lab.get("name") or {}
        labels.append({
            "map": lab.get("map"),
            "text": name.get("text") if isinstance(name, dict) else str(name),
            "nameMap": name.get("map") if isinstance(name, dict) else None,
            "fade": lab.get("fade"),
            "ink": luadata.as_list(lab.get("ink")),
            "glow": luadata.as_list(lab.get("glow")),
            "glowA": lab.get("glowA"),
            "lines": [luadata.as_list(l) for l in luadata.as_list(lab.get("lines"))],
        })

    places = om.places()
    instances = []
    for inst in luadata.as_list(places.get("instances")):
        if inst is None:
            continue
        on_map = inst.get("map") if isinstance(inst, dict) else None
        v = luadata.as_list(inst)
        dungeons = []
        for d in luadata.as_list(v[3] if len(v) > 3 else None):
            d = luadata.as_list(d)
            if len(d) >= 5:
                dungeons.append({"map": d[0], "name": d[1], "raid": bool(d[2]), "min": d[3], "max": d[4]})
        entry = {"dungeons": dungeons}
        if on_map:
            entry.update({"zone": on_map, "x": v[1], "y": v[2]})
        elif len(v) >= 3 and v[0] is not None:
            entry.update({"cont": v[0], "wx": v[1], "wy": v[2]})
        else:
            continue
        instances.append(entry)
    transports = []
    for t in luadata.as_list(places.get("transports")):
        faction = t.get("faction") if isinstance(t, dict) else None
        t = luadata.as_list(t)
        if len(t) >= 8:
            transports.append({"kind": t[0], "route": t[1], "cont": t[2], "wx": t[3], "wy": t[4],
                               "toCont": t[5], "toX": t[6], "toY": t[7], "faction": faction})
    sailings = []
    for s in luadata.as_list(places.get("sailings")):
        s = luadata.as_list(s)
        if len(s) >= 3:
            pieces = []
            for piece in luadata.as_list(s[2]):
                piece = luadata.as_list(piece)
                if len(piece) >= 2:
                    pieces.append([piece[0], [float(v) for v in luadata.as_list(piece[1])]])
            sailings.append({"kind": s[0], "route": s[1], "pieces": pieces})
    flights = []
    for node_id, n in sorted((om.flights().get("nodes") or {}).items()):
        n = luadata.as_list(n)
        if len(n) >= 5 and n[1] in (0, 1):
            flights.append({"id": node_id, "name": n[0], "cont": n[1], "wx": n[2], "wy": n[3], "faction": n[4],
                            "class": n[5] if len(n) > 5 and n[5] else None})
    return zones, labels, instances, transports, flights, sailings


def find_font(om_root, flavor_dir):
    """Friz Quadrata, if one is around (a font addon or the system); else None"""
    import glob
    import subprocess
    cands = []
    if flavor_dir:
        cands += glob.glob(os.path.join(flavor_dir, "Fonts", "*.[tT][tT][fF]"))
        cands += glob.glob(os.path.join(flavor_dir, "Interface", "AddOns", "*", "**", "*.[tT][tT][fF]"), recursive=True)
    for c in cands:
        if "friz" in os.path.basename(c).lower():
            return c
    try:
        r = subprocess.run(["fc-match", "-f", "%{file}", "Friz Quadrata"], capture_output=True, text=True, timeout=5)
        if r.returncode == 0 and "friz" in r.stdout.lower():
            return r.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def build(openmap_root, out_dir, app_dir, flavor_dir=None):
    t0 = time.time()
    om = OpenMap(openmap_root)
    os.makedirs(out_dir, exist_ok=True)
    log("Reading OpenMap %s from %s" % (om.version, openmap_root))
    log("  world and continent art ...")
    art = build_art(om, out_dir)
    log("  baked zone tiles (this takes a minute) ...")
    tiles = build_tiles(om, out_dir)
    log("  %d tiles over %d zoom levels" % (sum(len(l["tiles"]) for l in tiles["levels"]), len(tiles["levels"])))
    log("  unexplored-area shades ...")
    fog = build_fog(om, out_dir)
    zones, labels, instances, transports, flights, sailings = build_data(om, fog)
    log("  %d zones, %d places to explore" % (len(zones), sum(len(z["pieces"]) for z in zones.values())))

    fonts = {}
    os.makedirs(os.path.join(out_dir, "fonts"), exist_ok=True)
    friz = find_font(openmap_root, flavor_dir)
    bundled = os.path.join(app_dir, "fonts", "Marcellus-Regular.ttf")
    if friz:
        shutil.copyfile(friz, os.path.join(out_dir, "fonts", "map.ttf"))
        fonts["map"] = "fonts/map.ttf"
        log("  font: %s" % friz)
    elif os.path.exists(bundled):
        shutil.copyfile(bundled, os.path.join(out_dir, "fonts", "map.ttf"))
        fonts["map"] = "fonts/map.ttf"

    world = {
        "format": FORMAT,
        "builtAt": int(time.time()),
        "openmap": {"version": om.version, "dir": openmap_root, "mtime": om.source_mtime()},
        "artSize": [ART_W, ART_H],
        "art": art,
        "tiles": tiles,
        "fog": fog,
        "zones": zones,
        "labels": labels,
        "instances": instances,
        "transports": transports,
        "sailings": sailings,
        "flights": flights,
        "fonts": fonts,
        # zone level ranges (OpenMap's Levels.lua), for the danger shading
        "zoneLevels": {str(k): v for k, v in sorted(om.levels().items())},
    }
    tmp = os.path.join(out_dir, "world.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(world, f, separators=(",", ":"))
    os.replace(tmp, os.path.join(out_dir, "world.json"))
    log("Map built in %.0f s: %s" % (time.time() - t0, out_dir))
    return world


def targets_lua(om_root, openmap_version=None):
    """the companion addon's Targets.lua: each place to explore, as OpenMap's Explore.lua has it, so the
    addon can tell what's explored exactly as OpenMap's map does (and follow routes through them)"""
    om = OpenMap(om_root)
    explore = om.explore()
    lines = [
        "-- Places to explore, from OpenMap's Explore.lua (MIT, github.com/openmap-world/openmap).",
        "-- Written by the desktop map from your OpenMap (again by itself when OpenMap updates). Don't edit.",
        "-- [uiMapID] = { { \"w:h:x:y\", x, y, { areaID, ... } }, ... }",
        "",
        "local _, ns = ...",
        "",
        "ns.openmapVersion = %s" % json.dumps(openmap_version or om.version),
        "ns.targets = {",
    ]
    for map_id, z in sorted(explore.items()):
        parts = []
        for p in z["pieces"]:
            if p["x"] is None:
                continue
            parts.append('{ "%s", %.4f, %.4f, { %s } }' % (p["key"], p["x"], p["y"], ", ".join(str(a) for a in p["areas"])))
        lines.append("\t[%d] = {   -- %s" % (map_id, z["name"] or ""))
        for i in range(0, len(parts), 3):
            lines.append("\t\t" + ", ".join(parts[i:i + 3]) + ",")
        lines.append("\t},")
    lines.append("}")
    # flight masters' names (for the game's older flight-map calls, which give names, not IDs)
    lines += ["", "-- flight masters: [TaxiNodes ID] = name (OpenMap's FlightData.lua)", "ns.flightNames = {"]
    for nid, n in sorted((om.flights().get("nodes") or {}).items()):
        n = luadata.as_list(n)
        if n and isinstance(n[0], str):
            lines.append("\t[%d] = %s," % (int(nid), json.dumps(n[0])))
    lines.append("}")
    return "\n".join(lines) + "\n"


def unit_check(om_root):
    """a quick look at what's there (tabaf doctor)"""
    om = OpenMap(om_root)
    za = om.zone_art()
    keys = luadata.as_list(za.get("tiles"))
    have = sum(1 for k in keys if om.texture("MapZones", "%d_%d" % (int(k) // 256, int(k) % 256)))
    return {"version": om.version, "tiles": len(keys), "tilesPresent": have,
            "zones": len(om.explore()), "fogZones": len(om.fog())}
