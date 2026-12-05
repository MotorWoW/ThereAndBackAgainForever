"""A small made-up world in the game's own file formats (WDT, root and object ADTs, WMO root and group
files), for testing terrain.py and router.py without the game: a stand-in for the game's storage.

Continent 0 is 2 x 2 tiles (tx, ty 31..32: X and Y from +533 to -533 yards). On it:
  * a ridge (100 yards high, sheer) running north-south at Y = 0 from the gorge to X = 400 (a pass
    north of it)
  * a gorge running east-west at X = -250, water at its bottom, sheer walls, and a building
    (a bridge, 12 yards wide) across it at Y = -300
  * a plateau (12 yards up, sheer all round but a ramp on its east side) in the north-east
  * a lava lake in the south-west
"""

import math
import struct

TILE = 1600 / 3
CHUNK = TILE / 16
O = 32 * TILE
WDT_FID = {0: 775971, 1: 782779}
TILES = [(31, 31), (32, 31), (31, 32), (32, 32)]
BRIDGE_ROOT, BRIDGE_GROUP = 9001, 9002
BRIDGE_Y = -300.0
GORGE_X = (-280.0, -220.0)              # the gorge's north and south rims (X), walls sheer
RIDGE_Y = (-8.0, 8.0)
RIDGE_NORTH = 400.0                     # the ridge's north end (the pass is north of it)
PLATEAU = (250.0, 450.0, -450.0, -150.0)    # X from, to, Y from, to (north-east: X high, Y low)
LAVA = (-480.0, -330.0, 300.0, 480.0)


def height(wx, wy):
    h = 0.0
    if RIDGE_Y[0] <= wy <= RIDGE_Y[1] and GORGE_X[1] < wx <= RIDGE_NORTH:
        h = 100.0
    if GORGE_X[0] <= wx <= GORGE_X[1]:
        h = -60.0
    x0, x1, y0, y1 = PLATEAU
    if x0 <= wx <= x1 and y0 <= wy <= y1:
        h = 12.0
        # a ramp down the east side (Y from y0 + 60 down to y0): walkable
        if wy < y0 + 60:
            h = 12.0 * (wy - y0) / 60.0
    lx0, lx1, ly0, ly1 = LAVA
    if lx0 <= wx <= lx1 and ly0 <= wy <= ly1:
        h = -3.0
    return h


def liquid(wx, wy):
    """(level, LiquidType) or None"""
    if GORGE_X[0] <= wx <= GORGE_X[1]:
        return -30.0, 1
    lx0, lx1, ly0, ly1 = LAVA
    if lx0 <= wx <= lx1 and ly0 <= wy <= ly1:
        return -0.5, 3
    return None


def chunk(tag, body):
    return tag[::-1].encode("latin1") + struct.pack("<I", len(body)) + body


def adt(tx, ty):
    mcnks = []
    mh2o_heads, mh2o_body = [], b""
    insts = []
    for iy in range(16):
        for ix in range(16):
            vals = []
            for r in range(17):
                outer = r % 2 == 0
                n = 9 if outer else 8
                for c in range(n):
                    rr = r / 2
                    cc = c if outer else c + 0.5
                    wx = (32 - ty) * TILE - (iy * CHUNK + rr * CHUNK / 8)
                    wy = (32 - tx) * TILE - (ix * CHUNK + cc * CHUNK / 8)
                    vals.append(height(wx, wy))
            head = bytearray(0x80)
            struct.pack_into("<3I", head, 0, 0, ix, iy)
            struct.pack_into("<3f", head, 0x68, (32 - ty) * TILE - iy * CHUNK, (32 - tx) * TILE - ix * CHUNK, 0.0)
            mcnks.append(chunk("MCNK", bytes(head) + chunk("MCVT", struct.pack("<145f", *vals))))
            # water over the chunk's quads
            bits, lvl, kind = 0, None, 0
            for qy in range(8):
                for qx in range(8):
                    wx = (32 - ty) * TILE - (iy * CHUNK + (qy + 0.5) * CHUNK / 8)
                    wy = (32 - tx) * TILE - (ix * CHUNK + (qx + 0.5) * CHUNK / 8)
                    l = liquid(wx, wy)
                    if l:
                        bits |= 1 << (qy * 8 + qx)
                        lvl, kind = l
            insts.append((bits, lvl, kind))
    # MH2O: 256 headers, then the instances and their bitmaps
    head_size = 256 * 12
    body = bytearray()
    heads = []
    for bits, lvl, kind in insts:
        if not bits:
            heads.append((0, 0, 0))
            continue
        inst_off = head_size + len(body)
        bm_off = inst_off + 24
        body += struct.pack("<HHffBBBBII", kind, 0, lvl, lvl, 0, 0, 8, 8, bm_off, 0)
        body += struct.pack("<Q", bits)
        heads.append((inst_off, 1, 0))
    mh2o = b"".join(struct.pack("<3I", *h) for h in heads) + bytes(body)
    return chunk("MVER", struct.pack("<I", 18)) + chunk("MH2O", mh2o) + b"".join(mcnks)


def obj(tx, ty, with_bridge):
    """an object file: the bridge's placement (in every tile, as the game lists a building in each tile it's in)"""
    body = b""
    if with_bridge:
        # placed so local (x, y) = world (X, Y) - (O - pos[2], O - pos[0]) with yaw 180: R(360) = identity
        pos = (O - BRIDGE_Y, 0.0, O - (sum(GORGE_X) / 2))      # (pos[0] -> Y, pos[1] -> Z, pos[2] -> X)
        e = bytearray(64)
        struct.pack_into("<II", e, 0, BRIDGE_ROOT, 77)
        struct.pack_into("<3f", e, 8, *pos)
        struct.pack_into("<3f", e, 20, 0.0, 180.0, 0.0)
        struct.pack_into("<4H", e, 56, 8, 0, 0, 1024)
        body = bytes(e)
    return chunk("MVER", struct.pack("<I", 18)) + chunk("MODF", body)


def wmo_root():
    mohd = bytearray(64)
    struct.pack_into("<II", mohd, 0, 0, 1)
    return chunk("MVER", struct.pack("<I", 17)) + chunk("MOHD", bytes(mohd)) + chunk("GFID", struct.pack("<I", BRIDGE_GROUP))


def wmo_group():
    """the bridge: a deck 100 yards long (local x, across the gorge), 12 wide, at height 0; two triangles,
    plus a railing (a wall, not a floor) and a roof-like slab 6 yards up over its middle"""
    L, Wd = 50.0, 6.0
    verts = [(-L, -Wd, 0), (L, -Wd, 0), (L, Wd, 0), (-L, Wd, 0),        # deck
             (-L, Wd, 0), (L, Wd, 0), (L, Wd, 2), (-L, Wd, 2),          # railing (vertical)
             (-10, -Wd, 6), (10, -Wd, 6), (10, Wd, 6), (-10, Wd, 6)]    # an arch's top
    tris = [(0, 1, 2), (0, 2, 3), (4, 5, 6), (4, 6, 7), (8, 9, 10), (8, 10, 11)]
    normals = [(0, 0, 1)] * 4 + [(0, 1, 0)] * 4 + [(0, 0, 1)] * 4
    mopy = b"".join(struct.pack("<BB", 0x20, 0) for _ in tris)
    movi = b"".join(struct.pack("<3H", *t) for t in tris)
    movt = b"".join(struct.pack("<3f", *v) for v in verts)
    monr = b"".join(struct.pack("<3f", *n) for n in normals)
    mogp = bytes(0x44) + chunk("MOPY", mopy) + chunk("MOVI", movi) + chunk("MOVT", movt) + chunk("MONR", monr)
    return chunk("MVER", struct.pack("<I", 17)) + chunk("MOGP", mogp)


def wdt(fids):
    main = bytearray(4096 * 8)
    maid = bytearray(4096 * 32)
    for (tx, ty), (root, objf) in fids.items():
        n = ty * 64 + tx
        struct.pack_into("<I", main, n * 8, 1)
        struct.pack_into("<8I", maid, n * 32, root, objf, 0, 0, 0, 0, 0, 0)
    return chunk("MVER", struct.pack("<I", 18)) + chunk("MPHD", bytes(32)) + chunk("MAIN", bytes(main)) + chunk("MAID", bytes(maid))


class Reader:
    """the made-up world's files, by file ID"""

    def __init__(self, bridge=True):
        self.files = {}
        fids = {}
        for i, (tx, ty) in enumerate(TILES):
            root, objf = 1000 + i, 3000 + i
            fids[(tx, ty)] = (root, objf)
            self.files[root] = adt(tx, ty)
            self.files[objf] = obj(tx, ty, bridge)
        self.files[WDT_FID[0]] = wdt(fids)
        self.files[BRIDGE_ROOT] = wmo_root()
        self.files[BRIDGE_GROUP] = wmo_group()

    def read(self, fid):
        return self.files[fid]


def state():
    """a state.json for the made-up world: continent 0 (map 1415) laid over the left half of the world
    map (X, Y +-533 yards), one zone over it (1429), continent 1 (1414) over the right half"""
    half = TILE * 1
    maps = {
        "947": {"name": "Azeroth", "type": 1, "parent": None, "rect": [0, 1, 0, 1], "art": [1002, 668], "cont": None},
        "1415": {"name": "Eastern Kingdoms", "type": 2, "parent": 947, "rect": [0, 0.5, 0, 1], "art": [1002, 668], "cont": 1415},
        "1429": {"name": "Elwynn Forest", "type": 3, "parent": 1415, "rect": [0, 0.5, 0, 1], "art": [1002, 668], "cont": 1415},
        "1414": {"name": "Kalimdor", "type": 2, "parent": 947, "rect": [0.5, 1, 0, 1], "art": [1002, 668], "cont": 1414},
        "1411": {"name": "Durotar", "type": 3, "parent": 1414, "rect": [0.5, 1, 0, 1], "art": [1002, 668], "cont": 1414},
    }
    return {"world": {"w": 1002, "h": 668}, "maps": maps, "swap": False,
            "continents": {"0": {"map": 1415, "c": [half, half, -half, -half]},
                           "1": {"map": 1414, "c": [half, half, -half, -half]}},
            "yardsPerUnit": {}}


def uv(cont, wx, wy):
    """world units of a point (yards) on the made-up map, as Geometry.from_yards puts it"""
    half = TILE
    mx, my = (wy - half) / (-2 * half), (wx - half) / (-2 * half)
    r = [0, 0.5, 0, 1] if cont == 0 else [0.5, 1, 0, 1]
    return (r[0] + mx * (r[1] - r[0])) * 1002, (r[2] + my * (r[3] - r[2])) * 668


def stop(cont, wx, wy, **kw):
    u, v = uv(cont, wx, wy)
    return dict(u=u, v=v, cont={0: 1415, 1: 1414}[cont], **kw)


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])
