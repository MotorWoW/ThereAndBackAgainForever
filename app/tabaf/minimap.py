"""The close-up detail: the game's own minimap tiles (tree cover, rocks, buildings), read from the
game's files (its CASC storage, with OpenMap's reader) and made ready for the map as OpenMap's
Close.lua draws them: softened (desaturated a little), warmed toward the parchment with a hint of
the zone's own colour, and cut to the land (OpenMap's MapMiniLand masks) so the minimap's flat sea
never covers the painted one. Needs where the continents sit, which the addon records in game, so
this runs once the first /reload has been read (`tabaf minimap`, or by itself from the map)."""

import io
import json
import os
import shutil
import sys
import time

from PIL import Image, ImageChops

from . import luadata
from .openmap import OpenMap
from .sync import Geometry

TILE = 1600 / 3                 # yards a minimap tile
MINI_DESAT = 0.35               # Close.lua's
PAPER = (1.0, 0.93, 0.80)
TONE_SHARE = 0.25
DEFAULT_TONE = (0.56, 0.45, 0.17)
CONT_MAP = {0: 1415, 1: 1414}
CITIES = {1453, 1454, 1455, 1456, 1457, 1458}   # (a city counts only in its rectangle's middle, as OpenMap's ChainAt has it)
FORMAT = 2                      # (2: with smaller copies, for the minimap's detail from further out)


def log(msg):
    print(msg, flush=True)


def tint(tone):
    top = max(tone[0], tone[1], tone[2], 1e-3)
    r, g, b = tone[0] / top, tone[1] / top, tone[2] / top
    return (PAPER[0] + (r - PAPER[0]) * TONE_SHARE, PAPER[1] + (g - PAPER[1]) * TONE_SHARE,
            PAPER[2] + (b - PAPER[2]) * TONE_SHARE)


def zone_at(geo, u, v):
    best, area = None, None
    for map_id, m in geo.maps.items():
        r = m.get("rect")
        if m.get("type") != 3 or not r:
            continue
        l, rr, t, b = r[0] * geo.w, r[1] * geo.w, r[2] * geo.h, r[3] * geo.h
        if not (l <= u <= rr and t <= v <= b):
            continue
        if map_id in CITIES:
            cx, cy = (u - l) / (rr - l), (v - t) / (b - t)
            if min(cx, 1 - cx) < 0.25 or min(cy, 1 - cy) < 0.25:
                continue
        a = (rr - l) * (b - t)
        if area is None or a < area:
            best, area = map_id, a
    return best


def look(img, rgb):
    """Close.lua's look: SetDesaturation(MINI_DESAT), then SetVertexColor(tint)"""
    r, g, b, a = img.split()
    lum = Image.merge("RGB", (r, g, b)).convert("L")
    out = []
    for ch, k in zip((r, g, b), rgb):
        mixed = Image.blend(ch, lum, MINI_DESAT)
        out.append(mixed.point(lambda x, k=k: min(255, int(x * k + 0.5))))
    return Image.merge("RGBA", out + [a])


def geometry_key(geo):
    """what the bake depends on: the continents' corners and rectangles"""
    parts = []
    for cont in sorted(geo.corners):
        c = geo.corners[cont]
        r = geo.maps.get(c["map"], {}).get("rect")
        parts.append("%d:%s:%s" % (cont, ",".join("%.3f" % v for v in c["c"]), ",".join("%.5f" % v for v in (r or []))))
    return "|".join(parts) + ("|swap" if geo.swap else "")


def open_casc(wow_dir, flavor_dir):
    from . import casc   # (numpy: only needed here)
    product = None
    try:
        with open(os.path.join(flavor_dir, ".flavor.info"), encoding="utf-8", errors="replace") as f:
            lines = [l.strip() for l in f if l.strip()]
        product = lines[-1] if len(lines) >= 2 else None
    except OSError:
        pass
    if not os.path.exists(os.path.join(wow_dir, ".build.info")) or not os.path.isdir(os.path.join(wow_dir, "Data", "data")):
        raise RuntimeError("no game data in %s (expected .build.info and Data/data: is this the World of Warcraft folder?)" % wow_dir)
    errors = []
    for p in [x for x in (product, "wowf", "wow_classic_beta") if x]:
        try:
            return casc.Casc(wow_dir, p)
        except KeyError as e:
            errors.append(str(e))
    raise RuntimeError("couldn't open the game's data (%s)" % "; ".join(errors))


def bake(wow_dir, flavor_dir, openmap_root, data_dir, state=None, reader=None, quiet=False):
    """extract, tint and mask every minimap tile; writes minimap/ and minimap.json. `reader`: a
    stand-in for the game's storage (tests): an object with read(file ID) -> bytes"""
    t0 = time.time()
    if state is None:
        with open(os.path.join(data_dir, "state.json"), encoding="utf-8") as f:
            state = json.load(f)
    geo = Geometry.from_state(state)
    if not geo.corners:
        raise RuntimeError("the map doesn't know where the continents sit yet: log in with the addon on and /reload first")
    om = OpenMap(openmap_root)
    tiles_by_cont = (om.table("Minimap", "MapMinimap") or {})
    tones = om.table("Tones", "MapTones") or {}
    if reader is None:
        if not quiet:
            log("Opening the game's data in %s ..." % wow_dir)
        reader = open_casc(wow_dir, flavor_dir)

    out_root = os.path.join(data_dir, "minimap")
    tmp_root = out_root + ".new"
    shutil.rmtree(tmp_root, ignore_errors=True)
    os.makedirs(tmp_root)
    index = {"format": FORMAT, "geometry": geometry_key(geo), "builtAt": None, "continents": {}}
    total = sum(len(v) for c, v in tiles_by_cont.items() if int(c) in CONT_MAP)
    done = made = skipped = failed = 0
    for cont, tiles in sorted(tiles_by_cont.items()):
        cont = int(cont)
        cmap = CONT_MAP.get(cont)
        if cmap is None or cont not in geo.corners:
            continue
        r = geo.maps.get(cmap, {}).get("rect")
        mask_path = om.texture("MapMiniLand", str(cmap))
        if not r or not mask_path:
            log("  ! no rectangle or land mask for continent %d, skipped" % cont)
            continue
        L, R, T, B = r[0] * geo.w, r[1] * geo.w, r[2] * geo.h, r[3] * geo.h
        mask = Image.open(mask_path).getchannel("A")
        mw, mh = mask.size
        os.makedirs(os.path.join(tmp_root, str(cont)), exist_ok=True)
        entries = []
        grid = {}
        for key, fid in sorted(tiles.items()):
            done += 1
            tx, ty = int(key) // 64, int(key) % 64
            a = geo.from_yards(cont, (32 - ty) * TILE, (32 - tx) * TILE)
            b = geo.from_yards(cont, (31 - ty) * TILE, (31 - tx) * TILE)
            if not a or not b:
                continue
            u0, u1 = min(a[0], b[0]), max(a[0], b[0])
            v0, v1 = min(a[1], b[1]), max(a[1], b[1])
            # the land under it (MapMiniLand over the continent's art rectangle)
            box = ((u0 - L) / (R - L) * mw, (v0 - T) / (B - T) * mh, (u1 - L) / (R - L) * mw, (v1 - T) / (B - T) * mh)
            if box[2] <= 0 or box[3] <= 0 or box[0] >= mw or box[1] >= mh:
                skipped += 1
                continue
            land = mask.transform((64, 64), Image.EXTENT, box, Image.BILINEAR)
            if land.getextrema()[1] < 4:
                skipped += 1
                continue
            try:
                img = Image.open(io.BytesIO(reader.read(int(fid))))
                img.load()
                img = img.convert("RGBA")
            except Exception as e:     # (missing, encrypted or unreadable: left out)
                failed += 1
                if failed <= 3 and not quiet:
                    log("  ! tile %d,%d (file %s): %s" % (tx, ty, fid, e))
                continue
            zone = zone_at(geo, (u0 + u1) / 2, (v0 + v1) / 2)
            tone = luadata.as_list(tones.get(zone)) if zone in tones else DEFAULT_TONE
            img = look(img, tint(tone))
            alpha = ImageChops.multiply(img.getchannel("A"), land.resize(img.size, Image.BILINEAR))
            img.putalpha(alpha)
            name = "%d_%d" % (tx, ty)
            if alpha.getextrema()[0] >= 250:
                img.convert("RGB").save(os.path.join(tmp_root, str(cont), name + ".jpg"), "JPEG", quality=88)
                ext = "jpg"
            else:
                img.save(os.path.join(tmp_root, str(cont), name + ".png"), "PNG", compress_level=4)
                ext = "png"
            entries.append([name + "." + ext, round(u0, 4), round(v0, 4), round(u1, 4), round(v1, 4)])
            grid[(tx, ty)] = (os.path.join(tmp_root, str(cont), name + "." + ext))
            made += 1
            if not quiet and (done % 100 == 0 or done == total):
                log("  minimap %d / %d" % (done, total))
        levels = [entries] + smaller_copies(geo, cont, grid, tmp_root, quiet)
        index["continents"][str(cmap)] = {"cont": cont, "tiles": entries, "levels": levels}
    index["builtAt"] = int(time.time())
    shutil.rmtree(out_root, ignore_errors=True)
    os.replace(tmp_root, out_root)
    tmp = os.path.join(data_dir, "minimap.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(index, f, separators=(",", ":"))
    os.replace(tmp, os.path.join(data_dir, "minimap.json"))
    if not quiet:
        log("Minimap detail: %d tiles (%d over sea left out, %d unreadable) in %.0f s" % (made, skipped, failed, time.time() - t0))
    return index


def smaller_copies(geo, cont, grid, root, quiet):
    """the minimap's tiles shrunk and laid side by side (2 x 2, 4 x 4 ... a piece, 256 px each), for its
    detail from further out (OpenMap's MapMiniLOD does the same): [[file, u0, v0, u1, v1], ...] a level"""
    levels = []
    files = {k: v for k, v in grid.items()}
    level = 0
    while len(files) > 1 and level < 6:
        level += 1
        n = 2 ** level
        parents = {}
        for (tx, ty), f in files.items():
            parents.setdefault((tx // 2, ty // 2), []).append((tx, ty, f))
        out, entries = {}, []
        d = os.path.join(root, "%d_L%d" % (cont, level))
        os.makedirs(d, exist_ok=True)
        for (px, py), kids in sorted(parents.items()):
            canvas = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
            for tx, ty, f in kids:
                im = Image.open(f).convert("RGBA")
                if im.size != (256, 256):
                    im = im.resize((256, 256), Image.LANCZOS)
                canvas.paste(im, ((tx - px * 2) * 256, (ty - py * 2) * 256))
            piece = canvas.resize((256, 256), Image.LANCZOS)
            name = "%d_%d.png" % (px, py)
            path = os.path.join(d, name)
            piece.save(path, "PNG", compress_level=4)
            out[(px, py)] = path
            a = geo.from_yards(cont, (32 - py * n) * TILE, (32 - px * n) * TILE)
            b = geo.from_yards(cont, (32 - (py + 1) * n) * TILE, (32 - (px + 1) * n) * TILE)
            if a and b:
                entries.append(["%d_L%d/%s" % (cont, level, name), round(min(a[0], b[0]), 4), round(min(a[1], b[1]), 4),
                                round(max(a[0], b[0]), 4), round(max(a[1], b[1]), 4)])
        levels.append(entries)
        files = out
        if not quiet:
            log("  smaller copies, level %d: %d pieces" % (level, len(entries)))
    return levels


def set_status(data_dir, status, message="", key=None):
    with open(os.path.join(data_dir, "minimap-status.json"), "w", encoding="utf-8") as f:
        json.dump({"status": status, "message": message, "geometry": key, "time": int(time.time())}, f)


def gave_up(data_dir, state):
    """an automatic bake already failed for this geometry (don't keep retrying: `tabaf minimap` does)"""
    try:
        with open(os.path.join(data_dir, "minimap-status.json"), encoding="utf-8") as f:
            st = json.load(f)
    except (OSError, ValueError):
        return False
    return st.get("status") == "failed" and st.get("geometry") == geometry_key(Geometry.from_state(state))


def needs_bake(data_dir, state):
    """whether the minimap should be (re)made: there's geometry, and no bake for it yet"""
    if not state or not state.get("continents"):
        return False
    geo = Geometry.from_state(state)
    try:
        with open(os.path.join(data_dir, "minimap.json"), encoding="utf-8") as f:
            idx = json.load(f)
    except (OSError, ValueError):
        return True
    return idx.get("format") != FORMAT or idx.get("geometry") != geometry_key(geo)


if __name__ == "__main__":
    print("use: tabaf minimap", file=sys.stderr)
