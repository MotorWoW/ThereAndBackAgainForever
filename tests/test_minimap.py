"""The minimap bake without a game: a stand-in for the game's storage hands each minimap tile a crop
of OpenMap's own baked world at the place the tile should cover (plus a grid line on its edges), so the
baked layer must land exactly on the art under it: a wrong placement shows as doubled coastlines.
Needs the preview state (make_preview_state.py) and a built map (TABAF_DATA)."""
import io
import json
import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "app"))
from tabaf import minimap, openmap  # noqa: E402
from tabaf.sync import Geometry  # noqa: E402

DATA = os.environ.get("TABAF_DATA", "/tmp/wf-data")
OM = os.environ.get("OPENMAP", "/home/claude/ref/openmap-world_openmap/OpenMap")

state = json.load(open(os.path.join(DATA, "state.json")))
world = json.load(open(os.path.join(DATA, "world.json")))
geo = Geometry.from_state(state)
assert geo.corners, "make_preview_state.py first (it records the continents' corners)"
om = openmap.OpenMap(OM)
where = {}
for cont, tiles in om.table("Minimap", "MapMinimap").items():
    for key, fid in tiles.items():
        where[int(fid)] = (int(cont), int(key) // 64, int(key) % 64)

lvl = world["tiles"]["levels"][0]
unit = lvl["unit"]
have = set(lvl["tiles"])
cache = {}


def baked(i, j):
    if (i, j) not in cache:
        name = "%d_%d" % (i, j)
        cache[(i, j)] = Image.open(os.path.join(DATA, "tiles", "0", name + ".png")).convert("RGBA") if name in have else None
    return cache[(i, j)]


class FakeCasc:
    reads = 0

    def read(self, fid):
        FakeCasc.reads += 1
        cont, tx, ty = where[fid]
        a = geo.from_yards(cont, (32 - ty) * minimap.TILE, (32 - tx) * minimap.TILE)
        b = geo.from_yards(cont, (31 - ty) * minimap.TILE, (31 - tx) * minimap.TILE)
        u0, u1 = min(a[0], b[0]), max(a[0], b[0])
        v0, v1 = min(a[1], b[1]), max(a[1], b[1])
        # the baked world under it, at 16 px a unit
        px = 16
        w, h = max(1, int(round((u1 - u0) * px))), max(1, int(round((v1 - v0) * px)))
        canvas = Image.new("RGBA", (w, h), (40, 60, 90, 255))
        for i in range(int(u0 // unit), int(u1 // unit) + 1):
            for j in range(int(v0 // unit), int(v1 // unit) + 1):
                t = baked(i, j)
                if t:
                    canvas.alpha_composite(t, (int(round((i * unit - u0) * px)), int(round((j * unit - v0) * px)))) \
                        if i * unit >= u0 and j * unit >= v0 else canvas.paste(t, (int(round((i * unit - u0) * px)), int(round((j * unit - v0) * px))), t)
        tile = canvas.resize((256, 256), Image.LANCZOS)
        ImageDraw.Draw(tile).rectangle((0, 0, 255, 255), outline=(255, 255, 255, 255), width=1)
        buf = io.BytesIO()
        tile.save(buf, "PNG")
        return buf.getvalue()


idx = minimap.bake(None, None, OM, DATA, state, reader=FakeCasc())
n = {k: len(v["tiles"]) for k, v in idx["continents"].items()}
print("baked:", n, "reads:", FakeCasc.reads)
assert n.get("1415", 0) > 100 and n.get("1414", 0) > 100
jpg = sum(1 for c in idx["continents"].values() for t in c["tiles"] if t[0].endswith(".jpg"))
print("opaque (jpg): %d, coast (png): %d" % (jpg, sum(n.values()) - jpg))
assert not minimap.needs_bake(DATA, state), "a fresh bake for this geometry isn't needed again"
# a tile is placed where its yards say: Elwynn's Goldshire inn (yards about -9460, 60) falls in one of them
e = idx["continents"]["1415"]["tiles"]
g = geo.from_yards(0, -9460, 60)
hit = [t for t in e if t[1] <= g[0] <= t[3] and t[2] <= g[1] <= t[4]]
assert len(hit) == 1, hit
print("Goldshire's tile:", hit[0][0], "MINIMAP OK")
