"""A stand-in game folder for previews: ThereAndBackAgainForever's SavedVariables as the game would write them,
with continent rectangles estimated from the art and Durotar / Elwynn placed by eye (the addon records
the real ones in game), then `tabaf sync` turns it into state.json."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "app"))
sys.path.insert(0, HERE)
from tabaf import openmap, sync  # noqa: E402
from test_addon import sv_text  # noqa: E402

DATA = os.environ.get("TABAF_DATA", "/tmp/wf-data")
FLAVOR = "/tmp/wf-wow/World of Warcraft/_forever_"
W, H = 1002, 668


def norm(l, r, t, b):
    return {1: l / W, 2: r / W, 3: t / H, 4: b / H}


world = json.load(open(os.path.join(DATA, "world.json")))
maps = {
    947: {"n": "Azeroth", "t": 1, "r": norm(0, W, 0, H), "a": {1: 1002, 2: 668}},
    1414: {"n": "Kalimdor", "t": 2, "p": 947, "r": norm(-255.5, -255.5 + 967.0, -38.1, -38.1 + 644.6), "a": {1: 1002, 2: 668}},
    1415: {"n": "Eastern Kingdoms", "t": 2, "p": 947, "r": norm(360.9, 360.9 + 807.6, 47.9, 47.9 + 538.4), "a": {1: 1002, 2: 668}},
    1411: {"n": "Durotar", "t": 3, "p": 1414, "r": norm(244.5, 352.5, 294.5, 366.5), "a": {1: 1002, 2: 668}},
    1429: {"n": "Elwynn Forest", "t": 3, "p": 1415, "r": norm(705.25, 768.25, 406.4, 448.4), "a": {1: 1002, 2: 668}},
}
geometry = {
    "time": 1764630000, "version": "1.60.1", "interface": 16001,
    "world": {"w": 1002, "h": 668},
    "maps": maps,
    "continents": {0: {"map": 1415, "c": {1: 11341.0, 2: 20056.0, 3: -18259.0, 4: -23944.0}},
                   1: {"map": 1414, "c": {1: 20007.0, 2: 25746.0, 3: -14993.0, 4: -27254.0}}},
}

# a level 22 hunter in Goldshire who has seen half of Elwynn and a few corners of Durotar
elwynn = world["zones"]["1429"]["pieces"]
durotar = world["zones"]["1411"]["pieces"]
done_e = [p["key"] for p in elwynn[::2]]
done_d = [p["key"] for p in durotar[:3]]
fog_e = [f["key"] for f in world["fog"]["1429"]]
fog_d = [f["key"] for f in world["fog"]["1411"]]
explored_e = [k for k in fog_e if openmap.near_key(k, done_e)]
explored_d = [k for k in fog_d if openmap.near_key(k, done_d)]
char = {
    "name": "Motor", "realm": "Forever", "level": 22, "class": "HUNTER", "faction": "Alliance", "time": int(__import__("time").time()) - 240,
    "pos": {"m": 1429, "x": 0.4231, "y": 0.6512, "f": 0.9},
    "explored": {1429: ";".join(explored_e), 1411: ";".join(explored_d)},
    "done": {1429: ";".join(done_e), 1411: ";".join(done_d)},
    "targets": "test",
    # (1.6: the mount's speed, the hearthstone, and two flight paths had)
    "speed": {"mount": 11.2, "at": 1764630000},
    "hearth": {"name": "Goldshire", "have": True, "ready": 0, "cd": 3600, "pos": {"m": 1429, "x": 0.4381, "y": 0.6598}},
    "flights": {2: True, 4: True},
}
db = {"version": 1, "geometry": geometry, "chars": {"Motor - Forever": char}}

sv = os.path.join(FLAVOR, "WTF", "Account", "MOTOR", "SavedVariables")
os.makedirs(sv, exist_ok=True)
with open(os.path.join(sv, "ThereAndBackAgainForever.lua"), "w") as f:
    f.write(sv_text("TabafDB", db))
with open(os.path.join(sv, "TomTom.lua"), "w") as f:
    f.write(sv_text("TomTomWaypointsMF", {"profiles": {"Motor - Forever": {1429: {
        "1429:0.31:0.49:Trainer": {1: 1429, 2: 0.3124, 3: 0.4925, "title": "Hunter trainer"}}}}}))
st = sync.sync_once(FLAVOR, DATA)
c = st["chars"]["Motor - Forever"]
print("state.json: %d maps, %s explored in Elwynn, player at (%.1f, %.1f), %d flight masters placed" % (
    len(st["maps"]), len(c["done"]["1429"]), c["pos"]["u"], c["pos"]["v"], len(st["places"]["flights"])))
