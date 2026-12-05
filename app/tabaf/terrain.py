"""The ground, from the game's own terrain files: for route planning that goes round mountains instead
of through them. Each continent's world file (WDT) lists a terrain tile (ADT) per 533-yard square;
each tile holds 16 x 16 chunks of 33 1/3 yards, and each chunk its heights every 4 1/6 yards, its
water and its holes. This keeps, per continent, a grid of 8 1/3-yard cells: the ground's height at
each cell's middle, the water's level over it (and whether it's lava or slime) and where the ground has
a hole (a cave or a building's way in).

Bridges, city streets, caves and tunnels aren't terrain but buildings (WMOs), placed by each tile's
object file. Their floors (what you can stand on) are laid on the same grid: a floor at about the
ground's height takes its place (a street, a cave's mouth), and any other (a bridge over a gorge, a
cave under a hill, an upper storey) is kept as another level of that cell. Placed as OpenMap's own
tools place them (tools/map-caves/wmo.py, checked against the game's data there).

Written to terrain/<continent>.npz, with an overlay picture of what's walkable for the map. Read with
the same reader as the minimap (OpenMap's CASC reader)."""

import json
import os
import struct
import time

import numpy as np
from PIL import Image

from .openmap import OpenMap

TILE = 1600 / 3                 # yards a terrain tile
CHUNK = TILE / 16               # yards a chunk
PER_CHUNK = 4                   # cells a chunk, each way (8 1/3 yards a cell)
CELL = CHUNK / PER_CHUNK
PER_TILE = 16 * PER_CHUNK
WDT = {0: 775971, 1: 782779}    # world/maps/azeroth/azeroth.wdt, kalimdor/kalimdor.wdt
CONT_MAP = {0: 1415, 1: 1414}
WALK_TAN = 1.19                 # the steepest ground you can walk up (about 50 degrees)
HAZARD_LIQUIDS = {3, 4, 7, 8}   # LiquidType: magma, slime (and their slow kinds)
SWIM_DEPTH = 1.6                # yards of water over the ground: swimming, not wading
O = 32 * TILE                   # yards from a map's corner to its middle
FLOOR_NZ = 0.64                 # a building's surface you can stand on: no steeper than about 50 degrees
LEVEL_GAP = 3.0                 # yards between two floors of one cell for them to count as two levels
MERGE_UP, MERGE_DOWN = 2.5, 1.0 # a floor this near the ground (above / below) takes the ground's place
SAMPLE = CELL / 2               # yards between the points a floor is sampled at
FORMAT = 2


def log(msg):
    print(msg, flush=True)


def chunks(data, start=0, end=None):
    """a WoW chunked file's chunks: (tag, body) (tags are stored reversed)"""
    i, end = start, len(data) if end is None else end
    while i + 8 <= end:
        tag = data[i:i + 4][::-1].decode("latin1")
        size = struct.unpack_from("<I", data, i + 4)[0]
        yield tag, data[i + 8:i + 8 + size]
        i += 8 + size


def read_wdt(data):
    """{(tx, ty): root ADT file ID}, {(tx, ty): minimap texture file ID} and {(tx, ty): object file ID}
    from a WDT"""
    c = {}
    for tag, body in chunks(data):
        c.setdefault(tag, body)
    main, maid = c.get("MAIN"), c.get("MAID")
    if main is None or maid is None:
        raise ValueError("not a world file with file IDs (no MAIN / MAID)")
    roots, minimaps, objs = {}, {}, {}
    for n in range(4096):
        if not struct.unpack_from("<I", main, n * 8)[0] & 1:
            continue
        rec = struct.unpack_from("<8I", maid, n * 32)
        ty, tx = divmod(n, 64)
        if rec[0]:
            roots[(tx, ty)] = rec[0]
        if rec[7]:
            minimaps[(tx, ty)] = rec[7]
        if rec[1]:
            objs[(tx, ty)] = rec[1]
    return roots, minimaps, objs


def read_adt(data):
    """a root ADT's grids for its tile, PER_TILE x PER_TILE each: ground height, water level (NaN: none),
    liquid kind (0 none, else the LiquidType ID), hole, and the heights of the vertices between each cell's
    middle and its neighbours' (east, south, south-east, south-west: 4 x PER_TILE x PER_TILE)"""
    mids = np.full((4, PER_TILE, PER_TILE), np.nan, np.float32)
    h = np.full((PER_TILE, PER_TILE), np.nan, np.float32)
    wl = np.full((PER_TILE, PER_TILE), np.nan, np.float32)
    lt = np.zeros((PER_TILE, PER_TILE), np.uint8)
    hole = np.zeros((PER_TILE, PER_TILE), bool)
    mh2o = None
    mcnks = []
    for tag, body in chunks(data):
        if tag == "MCNK":
            mcnks.append(body)
        elif tag == "MH2O":
            mh2o = body
    for n, d in enumerate(mcnks):
        if len(d) < 0x80:
            continue
        flags, ix, iy = struct.unpack_from("<3I", d, 0)
        if ix > 15 or iy > 15:
            ix, iy = n % 16, n // 16
        base = struct.unpack_from("<3f", d, 0x68)[2]
        heights = None
        mclq = None
        for tag, body in chunks(d, 0x80):
            if tag == "MCVT" and len(body) >= 145 * 4:
                heights = np.frombuffer(body, "<f4", 145)
            elif tag == "MCLQ":
                mclq = body
        if heights is None:
            continue
        outer = np.stack([heights[r * 17:r * 17 + 9] for r in range(9)]) + base   # 9 x 9, every 4 1/6 yards
        r0, c0 = iy * PER_CHUNK, ix * PER_CHUNK
        # a cell's height: the vertex in its middle (cells are 2 x 2 of the 8 x 8 quads)
        h[r0:r0 + PER_CHUNK, c0:c0 + PER_CHUNK] = outer[1::2, 1::2][:PER_CHUNK, :PER_CHUNK]
        # (and the vertices half way to the next cells: east, south, south-east, south-west)
        mids[0, r0:r0 + PER_CHUNK, c0:c0 + PER_CHUNK] = outer[1::2, 2::2][:PER_CHUNK, :PER_CHUNK]
        mids[1, r0:r0 + PER_CHUNK, c0:c0 + PER_CHUNK] = outer[2::2, 1::2][:PER_CHUNK, :PER_CHUNK]
        mids[2, r0:r0 + PER_CHUNK, c0:c0 + PER_CHUNK] = outer[2::2, 2::2][:PER_CHUNK, :PER_CHUNK]
        mids[3, r0:r0 + PER_CHUNK, c0:c0 + PER_CHUNK] = outer[2::2, 0:8:2][:PER_CHUNK, :PER_CHUNK]
        # holes (a cave's or building's way in): high-res 8 x 8 bits, else low-res 4 x 4
        if flags & 0x10000:
            bits = struct.unpack_from("<Q", d, 0x14)[0]
            q = np.array([[(bits >> (r * 8 + c)) & 1 for c in range(8)] for r in range(8)], bool)
            hole[r0:r0 + PER_CHUNK, c0:c0 + PER_CHUNK] = q.reshape(4, 2, 4, 2).any(axis=(1, 3))
        else:
            bits = struct.unpack_from("<H", d, 0x3C)[0]
            if bits:
                q = np.array([[(bits >> (r * 4 + c)) & 1 for c in range(4)] for r in range(4)], bool)
                hole[r0:r0 + PER_CHUNK, c0:c0 + PER_CHUNK] = q
        # old-style liquid (MCLQ): one level over the chunk
        if mclq is not None and mh2o is None and len(mclq) >= 8:
            lvl = struct.unpack_from("<f", mclq, 4)[0]
            kind = 4 if flags & 0x20 else 3 if flags & 0x10 else 2 if flags & 0x8 else 1
            wl[r0:r0 + PER_CHUNK, c0:c0 + PER_CHUNK] = lvl
            lt[r0:r0 + PER_CHUNK, c0:c0 + PER_CHUNK] = kind
    if mh2o is not None:
        read_mh2o(mh2o, wl, lt)
    return h, wl, lt, hole, mids


def read_mh2o(d, wl, lt):
    """MH2O: per chunk, liquid instances over its 8 x 8 quads (a level, a kind, which quads)"""
    if len(d) < 256 * 12:
        return
    for n in range(256):
        off, layers, _ = struct.unpack_from("<3I", d, n * 12)
        if not off or not layers:
            continue
        iy, ix = divmod(n, 16)
        for k in range(layers):
            p = off + k * 24
            if p + 24 > len(d):
                break
            ltype, _lvf, lo, hi, x0, y0, w, hh, bm_off, _vtx = struct.unpack_from("<HHffBBBBII", d, p)
            if w == 0 or hh == 0 or x0 + w > 8 or y0 + hh > 8:
                continue
            quads = np.zeros((8, 8), bool)
            if bm_off and bm_off < len(d):
                nbits = w * hh
                raw = d[bm_off:bm_off + (nbits + 7) // 8]
                bits = int.from_bytes(raw, "little")
                for b in range(nbits):
                    if (bits >> b) & 1:
                        quads[y0 + b // w, x0 + b % w] = True
            else:
                quads[y0:y0 + hh, x0:x0 + w] = True
            cells = quads.reshape(4, 2, 4, 2).any(axis=(1, 3))
            r0, c0 = iy * PER_CHUNK, ix * PER_CHUNK
            level = max(lo, hi) if np.isfinite(hi) else lo
            blk = wl[r0:r0 + PER_CHUNK, c0:c0 + PER_CHUNK]
            kinds = lt[r0:r0 + PER_CHUNK, c0:c0 + PER_CHUNK]
            take = cells & (np.isnan(blk) | (blk < level))
            blk[take] = level
            kinds[take] = min(255, ltype)


def bake_continent(reader, cont, minimap_ids=None, quiet=False):
    """the continent's grids: a dict of arrays + where they sit (the first tile's tx, ty)"""
    wdt = reader.read(WDT[cont])
    roots, minimaps, objs = read_wdt(wdt)
    if minimap_ids:
        # (the right world file lists the same minimap tiles OpenMap has for this continent)
        same = sum(1 for k, f in minimap_ids.items() if minimaps.get(k) == f)
        if same < 0.5 * len(minimap_ids):
            raise RuntimeError("continent %d's world file doesn't match OpenMap's minimap (%d of %d tiles)" % (cont, same, len(minimap_ids)))
    if not roots:
        raise RuntimeError("continent %d's world file lists no terrain" % cont)
    txs = [k[0] for k in roots]
    tys = [k[1] for k in roots]
    tx0, ty0 = min(txs), min(tys)
    W, H = (max(txs) - tx0 + 1) * PER_TILE, (max(tys) - ty0 + 1) * PER_TILE
    height = np.full((H, W), np.nan, np.float32)
    water = np.full((H, W), np.nan, np.float32)
    liquid = np.zeros((H, W), np.uint8)
    hole = np.zeros((H, W), bool)
    mids = np.full((4, H, W), np.nan, np.float32)
    failed = 0
    for i, ((tx, ty), fid) in enumerate(sorted(roots.items())):
        try:
            h, wl, lt, ho, md = read_adt(reader.read(fid))
        except Exception:
            failed += 1
            continue
        r, c = (ty - ty0) * PER_TILE, (tx - tx0) * PER_TILE
        height[r:r + PER_TILE, c:c + PER_TILE] = h
        mids[:, r:r + PER_TILE, c:c + PER_TILE] = md
        water[r:r + PER_TILE, c:c + PER_TILE] = wl
        liquid[r:r + PER_TILE, c:c + PER_TILE] = lt
        hole[r:r + PER_TILE, c:c + PER_TILE] = ho
        if not quiet and (i + 1) % 100 == 0:
            log("  terrain, continent %d: %d / %d tiles" % (cont, i + 1, len(roots)))
    g = {"height": height, "water": water, "liquid": liquid, "hole": hole, "tx0": tx0, "ty0": ty0, "failed": failed,
         "nw": ((32 - ty0) * TILE, (32 - tx0) * TILE)}
    g["steep"] = steepness(height, mids)
    del mids
    try:
        floors(reader, objs, g, quiet)
    except Exception as e:          # (the ground alone still plans routes)
        log("  buildings, continent %d: skipped (%s)" % (cont, e))
        g.update(lvl_cell=np.zeros(0, np.int64), lvl_z=np.zeros(0, np.float32), built=np.zeros(height.shape, bool),
                 wmos=0, wmo_failed=-1)
    # (where a building's floor took the ground's place, the ground's own steepness doesn't count)
    b = g["built"]
    for bit, (dr, dc) in zip(STEEP_BITS, STEEP_DIRS):
        a, bb = pairs(b.shape, dr, dc)
        touch = b[a] | b[bb]
        g["steep"][a] &= np.where(touch, 255 ^ bit, 255).astype(np.uint8)
    return g


STEEP_DIRS = ((0, 1), (1, 0), (1, 1), (1, -1))     # east, south, south-east, south-west
STEEP_BITS = (1, 2, 4, 8)


def steepness(h, mids):
    """per cell, a bit for each way (STEEP_DIRS) the ground between its middle and the next cell's is too
    steep to walk, at the game's own spacing (4 1/6 yards): a cliff between two cell middles counts"""
    out = np.zeros(h.shape, np.uint8)
    for k, (bit, (dr, dc)) in enumerate(zip(STEEP_BITS, STEEP_DIRS)):
        half = CELL / 2 * (2 ** 0.5 if dr and dc else 1)
        a, b = pairs(h.shape, dr, dc)
        m = mids[k][a]
        with np.errstate(invalid="ignore"):
            s = (np.abs(m - h[a]) > WALK_TAN * half) | (np.abs(h[b] - m) > WALK_TAN * half)
        out[a] |= np.where(s, bit, 0).astype(np.uint8)
    return out


# ---------------------------------------------------------------------------------------------- buildings
def read_modf(data):
    """an object file's building placements: {unique ID: {fid, pos, yaw, scale}} (those named by file ID)"""
    out = {}
    for tag, d in chunks(data):
        if tag != "MODF":
            continue
        for k in range(len(d) // 64):
            fid, uid = struct.unpack_from("<II", d, k * 64)
            flags, _, _, scale = struct.unpack_from("<4H", d, k * 64 + 56)
            if not flags & 8:
                continue
            out[uid] = {"fid": fid, "pos": struct.unpack_from("<3f", d, k * 64 + 8),
                        "yaw": struct.unpack_from("<3f", d, k * 64 + 20)[1], "scale": scale / 1024 if scale else 1.0}
    return out


def read_wmo_root(data):
    """a building's group file IDs (its full-detail groups)"""
    c = {}
    for tag, body in chunks(data):
        c.setdefault(tag, body)
    if "MOHD" not in c or "GFID" not in c:
        return []
    n = struct.unpack_from("<I", c["MOHD"], 4)[0]
    ids = struct.unpack_from("<%dI" % (len(c["GFID"]) // 4), c["GFID"])
    return [f for f in ids[:n] if f]


def read_wmo_group(data):
    """a building group's floors: three (M x 3) arrays, each triangle's corners in the building's own yards
    (only solid triangles no steeper than FLOOR_NZ), or None"""
    mogp = None
    for tag, body in chunks(data):
        if tag == "MOGP":
            mogp = body
            break
    if mogp is None or len(mogp) < 0x44:
        return None
    sub = {}
    for tag, body in chunks(mogp, 0x44):
        sub.setdefault(tag, body)
    if "MOVT" not in sub:
        return None
    v = np.frombuffer(sub["MOVT"], "<f4")
    v = v[:len(v) // 3 * 3].reshape(-1, 3).astype(np.float64)
    if "MOVX" in sub:
        t = np.frombuffer(sub["MOVX"], "<u4")
    elif "MOVI" in sub:
        t = np.frombuffer(sub["MOVI"], "<u2")
    else:
        return None
    t = t[:len(t) // 3 * 3].reshape(-1, 3).astype(np.int64)
    if not len(t) or not len(v):
        return None
    if "MPY2" in sub:
        f = np.frombuffer(sub["MPY2"], "<u2")[0::2] & 0xFF
    elif "MOPY" in sub:
        f = np.frombuffer(sub["MOPY"], np.uint8)[0::2]
    else:
        f = np.full(len(t), 0x08, np.uint8)
    if len(f) < len(t):
        f = np.concatenate([f, np.full(len(t) - len(f), 0x08, f.dtype)])
    f = f[:len(t)].astype(np.int64)
    # solid: F_COLLISION, or drawn and not detail (wowdev's MOPY)
    solid = ((f & 0x08) != 0) | (((f & 0x20) != 0) & ((f & 0x04) == 0))
    ok = solid & (t < len(v)).all(axis=1)
    t = t[ok]
    if not len(t):
        return None
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    if "MONR" in sub:
        nrm = np.frombuffer(sub["MONR"], "<f4")
        nrm = nrm[:len(nrm) // 3 * 3].reshape(-1, 3)
        if len(nrm) >= len(v):
            nz = (nrm[t[:, 0], 2] + nrm[t[:, 1], 2] + nrm[t[:, 2], 2]) / 3
        else:
            nrm = None
    else:
        nrm = None
    if nrm is None:
        n = np.cross(b - a, c - a)
        nz = np.abs(n[:, 2]) / np.maximum(np.linalg.norm(n, axis=1), 1e-9)
    up = nz >= FLOOR_NZ
    if not up.any():
        return None
    return a[up], b[up], c[up]


def place(p, pts):
    """a building's own yards (N x 3) in world yards (X, Y, Z), as OpenMap places them: origin + R(yaw + 180)"""
    ang = np.radians(p["yaw"] + 180)
    s = p["scale"]
    ca, sa = np.cos(ang), np.sin(ang)
    X = O - p["pos"][2] + (pts[:, 0] * ca - pts[:, 1] * sa) * s
    Y = O - p["pos"][0] + (pts[:, 0] * sa + pts[:, 1] * ca) * s
    Z = p["pos"][1] + pts[:, 2] * s
    return X, Y, Z


def sample(a, b, c):
    """points over each triangle (corners M x 3), SAMPLE yards apart or closer: (K x 3)"""
    L = np.maximum.reduce([np.linalg.norm(b - a, axis=1), np.linalg.norm(c - b, axis=1), np.linalg.norm(a - c, axis=1)])
    n = np.clip(np.ceil(L / SAMPLE), 1, 48).astype(int)
    out = []
    for k in np.unique(n):
        sel = n == k
        i, j = np.meshgrid(np.arange(k + 1), np.arange(k + 1))
        keep = (i + j) <= k
        wb, wc = (i[keep] / k), (j[keep] / k)
        wa = 1 - wb - wc
        A, B, C = a[sel], b[sel], c[sel]
        pts = A[:, None, :] * wa[None, :, None] + B[:, None, :] * wb[None, :, None] + C[:, None, :] * wc[None, :, None]
        out.append(pts.reshape(-1, 3))
    return np.concatenate(out) if out else np.zeros((0, 3))


def cluster(cell, z, gap=LEVEL_GAP):
    """floors per cell: (cell, z) of each run of heights no more than `gap` apart, at the run's top"""
    if not len(cell):
        return cell, z
    o = np.lexsort((z, cell))
    cell, z = cell[o], z[o]
    new = np.ones(len(cell), bool)
    new[1:] = (cell[1:] != cell[:-1]) | (z[1:] - z[:-1] > gap)
    last = np.r_[new[1:], True]
    return cell[last], z[last]


def floors(reader, objs, g, quiet=False):
    """the buildings' floors on the continent's grid: a floor near the ground's height takes its place
    (g["height"], g["built"]); the rest are kept as extra levels (g["lvl_cell"], g["lvl_z"])"""
    H, W = g["height"].shape
    nw = g["nw"]
    placed = {}
    for key, fid in sorted(objs.items()):
        try:
            placed.update(read_modf(reader.read(fid)))
        except Exception:
            continue
    groups, cells, zs = {}, [], []
    failed = 0
    for i, p in enumerate(placed.values()):
        if p["fid"] not in groups:
            tris = []
            try:
                for gid in read_wmo_root(reader.read(p["fid"])):
                    try:
                        fl = read_wmo_group(reader.read(gid))
                    except Exception:
                        fl = None
                    if fl is not None:
                        tris.append(fl)
            except Exception:
                failed += 1
            groups[p["fid"]] = (np.concatenate([t[0] for t in tris]), np.concatenate([t[1] for t in tris]),
                                np.concatenate([t[2] for t in tris])) if tris else None
        fl = groups[p["fid"]]
        if fl is None:
            continue
        pts = sample(*fl)
        X, Y, Z = place(p, pts)
        r = np.floor((nw[0] - X) / CELL).astype(np.int64)
        c = np.floor((nw[1] - Y) / CELL).astype(np.int64)
        inside = (r >= 0) & (r < H) & (c >= 0) & (c < W) & np.isfinite(Z)
        cl, zl = cluster(r[inside] * W + c[inside], Z[inside].astype(np.float32))
        cells.append(cl)
        zs.append(zl)
        if not quiet and (i + 1) % 500 == 0:
            log("  buildings: %d / %d" % (i + 1, len(placed)))
    cell, z = cluster(np.concatenate(cells) if cells else np.zeros(0, np.int64),
                      np.concatenate(zs) if zs else np.zeros(0, np.float32))
    flat = g["height"].reshape(-1)
    hole = g["hole"].reshape(-1)
    built = np.zeros(H * W, bool)
    t = flat[cell]
    with np.errstate(invalid="ignore"):
        near = np.isfinite(t) & (z >= t - MERGE_DOWN) & (z <= t + MERGE_UP)
    np.maximum.at(flat, cell[near], z[near])
    built[cell[near]] = True
    hole[cell[near]] = False
    g["built"] = built.reshape(H, W)
    g["lvl_cell"] = cell[~near].astype(np.int64)
    g["lvl_z"] = z[~near].astype(np.float32)
    g["wmos"] = len(placed)
    g["wmo_failed"] = failed
    if not quiet:
        log("  buildings: %d placed, %d floor cells at ground level, %d above or below it" %
            (len(placed), int(near.sum()), int((~near).sum())))


def pairs(shape, dr, dc):
    """index slices (a, b): a cell in a and its neighbour (dr, dc) away in b, over a grid of `shape`"""
    H, W = shape
    a = (slice(max(0, -dr), H - max(0, dr)), slice(max(0, -dc), W - max(0, dc)))
    b = (slice(max(0, dr), H - max(0, -dr)), slice(max(0, dc), W - max(0, -dc)))
    return a, b


def classify(g):
    """per cell, for the overlay: 0 nothing, 1 walkable, 2 too steep to walk up somewhere, 3 swimming,
    4 lava / slime, 5 a building's floor over what isn't walkable (a bridge, a cave under a hill)"""
    h = g["height"]
    have = np.isfinite(h) & ~g["hole"]
    out = np.zeros(h.shape, np.uint8)
    out[have] = 1
    steep = np.zeros(h.shape, bool)
    fine = g.get("steep")
    for k, (dr, dc) in enumerate(STEEP_DIRS):
        d = CELL * (2 ** 0.5 if dr and dc else 1)
        a, b = pairs(h.shape, dr, dc)
        with np.errstate(invalid="ignore"):
            s = np.abs(h[b] - h[a]) / d > WALK_TAN
        if fine is not None:
            s |= (fine[a] & STEEP_BITS[k]) != 0
        steep[a] |= s
        steep[b] |= s
    out[have & steep] = 2
    with np.errstate(invalid="ignore"):
        depth = g["water"] - h
        swim = np.isfinite(depth) & (depth > SWIM_DEPTH)
        hazard = np.isin(g["liquid"], list(HAZARD_LIQUIDS)) & np.isfinite(g["water"]) & (g["water"] > h)
    out[have & swim] = 3
    out[have & hazard] = 4
    lc = g.get("lvl_cell")
    if lc is not None and len(lc):
        flat = out.reshape(-1)
        over = lc[np.isin(flat[lc], (0, 2, 3))]
        flat[over] = 5
    return out


def overlay(cls):
    """the walkable-ground overlay: clear where walkable, red where too steep, blue water, orange lava"""
    pal = Image.new("P", (1, 1))
    colours = [0, 0, 0, 40, 160, 60, 210, 40, 30, 40, 110, 230, 255, 120, 0, 230, 200, 90]
    pal.putpalette(colours + [0] * (768 - len(colours)))
    im = Image.fromarray(cls, "P")
    im.putpalette(pal.getpalette())
    im.info["transparency"] = bytes([0, 70, 170, 110, 200, 190] + [0] * 250)
    return im


def bake(reader, openmap_root, data_dir, quiet=False):
    """both continents' grids (terrain/<continent>.npz and .png) and terrain.json"""
    t0 = time.time()
    mm = (OpenMap(openmap_root).table("Minimap", "MapMinimap") or {}) if openmap_root else {}
    out_dir = os.path.join(data_dir, "terrain")
    os.makedirs(out_dir, exist_ok=True)
    index = {"format": FORMAT, "cell": CELL, "tile": TILE, "continents": {}}
    errors = []
    for cont in (0, 1):
        ids = {(int(k) // 64, int(k) % 64): int(f) for k, f in (mm.get(cont) or {}).items()}
        if not quiet:
            log("Terrain, continent %d ..." % cont)
        try:
            g = bake_continent(reader, cont, ids, quiet)
        except Exception as e:
            why = "no such file %s in the game's data" % e if isinstance(e, KeyError) else str(e)
            errors.append("continent %d: %s" % (cont, why))
            log("  continent %d: skipped (%s)" % (cont, why))
            continue
        tmp = os.path.join(out_dir, "%d.tmp.npz" % cont)
        np.savez_compressed(tmp, height=g["height"], water=g["water"], liquid=g["liquid"], hole=g["hole"],
                            steep=g["steep"], built=g["built"], lvl_cell=g["lvl_cell"], lvl_z=g["lvl_z"])
        os.replace(tmp, os.path.join(out_dir, "%d.npz" % cont))
        overlay(classify(g)).save(os.path.join(out_dir, "%d.png" % cont), optimize=True)
        h, w = g["height"].shape
        index["continents"][str(cont)] = {
            "map": CONT_MAP[cont], "tx0": g["tx0"], "ty0": g["ty0"], "rows": h, "cols": w,
            # the grid's corners in yards: north-west (max X, max Y) and south-east
            "nw": [(32 - g["ty0"]) * TILE, (32 - g["tx0"]) * TILE],
            "se": [(32 - g["ty0"]) * TILE - h * CELL, (32 - g["tx0"]) * TILE - w * CELL],
            "overlay": "terrain/%d.png" % cont,
            "cells": int(np.isfinite(g["height"]).sum()), "failed": g["failed"],
            "buildings": g["wmos"], "buildingsFailed": g["wmo_failed"], "levels": int(len(g["lvl_cell"])),
        }
        if not quiet:
            log("  continent %d: %d x %d cells, %d tiles unreadable" % (cont, w, h, g["failed"]))
    if not index["continents"]:
        raise RuntimeError("; ".join(errors) or "no terrain read")
    index["builtAt"] = int(time.time())
    with open(os.path.join(data_dir, "terrain.json.tmp"), "w", encoding="utf-8") as f:
        json.dump(index, f)
    os.replace(os.path.join(data_dir, "terrain.json.tmp"), os.path.join(data_dir, "terrain.json"))
    if not quiet:
        log("Terrain ready in %.0f s" % (time.time() - t0))
    return index


def set_status(data_dir, status, message="", key=None):
    with open(os.path.join(data_dir, "terrain-status.json"), "w", encoding="utf-8") as f:
        json.dump({"status": status, "message": message, "game": key, "time": int(time.time())}, f)


def status(data_dir):
    try:
        with open(os.path.join(data_dir, "terrain-status.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"status": "none"}


def game_key(wow_dir):
    """which install of the game a bake was from (its .build.info changes with each patch)"""
    try:
        return int(os.path.getmtime(os.path.join(wow_dir, ".build.info")))
    except (OSError, TypeError):
        return None


def needs_bake(data_dir, wow_dir):
    """no ground data of this format yet, and no failed try for this install of the game"""
    if ready(data_dir):
        return False
    st = status(data_dir)
    if st.get("game") != game_key(wow_dir):
        return True
    if st.get("status") == "working":
        return time.time() - st.get("time", 0) > 3600      # (a bake that died part way)
    return st.get("status") != "failed"


def load(data_dir, cont):
    """a continent's grids (as bake wrote them) and its index entry"""
    with open(os.path.join(data_dir, "terrain.json"), encoding="utf-8") as f:
        idx = json.load(f)
    entry = idx["continents"].get(str(cont))
    if not entry:
        return None, None
    z = np.load(os.path.join(data_dir, "terrain", "%d.npz" % cont))
    g = {k: z[k] for k in ("height", "water", "liquid", "hole")}
    for k, empty in (("built", None), ("steep", 0), ("lvl_cell", np.zeros(0, np.int64)), ("lvl_z", np.zeros(0, np.float32))):
        if k in z.files:
            g[k] = z[k]
        elif empty is None:
            g[k] = np.zeros(g["height"].shape, bool)
        elif isinstance(empty, int):
            g[k] = np.zeros(g["height"].shape, np.uint8)
        else:
            g[k] = empty
    return g, entry


def ready(data_dir):
    """terrain.json, if a bake of this format is there"""
    try:
        with open(os.path.join(data_dir, "terrain.json"), encoding="utf-8") as f:
            idx = json.load(f)
    except (OSError, ValueError):
        return None
    return idx if idx.get("format") == FORMAT and idx.get("continents") else None
