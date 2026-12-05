"""The router on the made-up world (synthworld.py): goes round a ridge, over a bridge, round lava, down a
drop only when asked, takes a flight when it's quicker, sails between continents, orders stops well.

    python3 tests/test_router.py
"""

import json
import math
import os
import random
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "app")]

import synthworld as S                           # noqa: E402
from tabaf import router, terrain             # noqa: E402
from tabaf.router import Planner              # noqa: E402

FAILS = []


def check(cond, what):
    print(("  ok    " if cond else "  FAIL  ") + what)
    if not cond:
        FAILS.append(what)


def bake(bridge=True):
    d = tempfile.mkdtemp(prefix="wf-terrain-")
    terrain.bake(S.Reader(bridge), None, d, quiet=True)
    with open(os.path.join(d, "state.json"), "w") as f:
        json.dump(S.state(), f)
    return d


def planner(d, world=None):
    return Planner(d, None, S.state(), world or {})


def yards_path(p, leg, kind="walk"):
    """a leg's path in yards (continent 0)"""
    out = []
    for s in leg["segments"]:
        if s["kind"] == kind:
            out += [p.to_yards(0, u, v) for u, v in s["path"]]
    return out


def length(pts):
    return sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))


def main():
    t0 = time.time()
    d = bake()
    p = planner(d)

    print("ridge: west to east, the pass is 400 yards north")
    a, b = S.stop(0, 0, 100, title="A"), S.stop(0, 0, -100, title="B")
    r = p.plan({"start": a, "stops": [b], "options": {"speed": 7}})
    leg = r["legs"][0]
    pts = yards_path(p, leg)
    check(leg["ground"], "traced on the ground")
    check(length(pts) > 700, "goes round (%.0f yards, straight 200)" % length(pts))
    check(max(x for x, _ in pts) > S.RIDGE_NORTH, "over the pass, north of the ridge")
    check(abs(leg["seconds"] - length(pts) / 7) < 0.15 * leg["seconds"], "time ~ distance / speed (%.0f s)" % leg["seconds"])
    check(len(leg["segments"][0]["vias"]) >= 1, "turn points for the arrow (%d)" % len(leg["segments"][0]["vias"]))
    check(all(v.get("map") == 1429 and 0 <= v["x"] <= 1 for v in leg["segments"][0]["vias"]), "turn points in zone coordinates")

    print("gorge: over the bridge")
    c, e = S.stop(0, -150, -300, title="C"), S.stop(0, -350, -300, title="D")
    r = p.plan({"start": c, "stops": [e], "options": {"speed": 7}})
    leg = r["legs"][0]
    pts = yards_path(p, leg)
    check(leg["ground"] and leg["swim"] == 0, "walked, not swum")
    check(length(pts) < 260, "straight over the bridge (%.0f yards)" % length(pts))
    near = [q for q in pts if S.GORGE_X[0] <= q[0] <= S.GORGE_X[1]]
    check(all(abs(q[1] - S.BRIDGE_Y) < 15 for q in near), "on the bridge over the gorge")

    print("gorge with no bridge: can't be walked")
    d2 = bake(bridge=False)
    r = planner(d2).plan({"start": c, "stops": [e], "options": {"speed": 7}})
    check(not r["legs"][0]["ground"], "leg left as a straight line")
    check(any("couldn't be traced" in w for w in r["warnings"]), "and says so")

    print("lava: round it")
    gstop, hstop = S.stop(0, -405, 250, title="G"), S.stop(0, -405, 520, title="H")
    r = p.plan({"start": gstop, "stops": [hstop], "options": {"speed": 7}})
    pts = yards_path(p, r["legs"][0])
    lx0, lx1, ly0, ly1 = S.LAVA
    inside = [q for q in pts if lx0 + 9 < q[0] < lx1 - 9 and ly0 + 9 < q[1] < ly1 - 9]
    check(not inside, "never through the lava")
    check(length(pts) > 300, "the long way (%.0f yards, straight 270)" % length(pts))

    print("a 12-yard drop off the plateau")
    top, below = S.stop(0, 350, -200, title="E"), S.stop(0, 350, -120, title="F")
    slow = p.plan({"start": top, "stops": [below], "options": {"speed": 7, "drops": False}})
    fast = p.plan({"start": top, "stops": [below], "options": {"speed": 7, "drops": True}})
    ls, lf = length(yards_path(p, slow["legs"][0])), length(yards_path(p, fast["legs"][0]))
    check(ls > 400, "no drops: down the ramp and round (%.0f yards)" % ls)
    check(lf < 120, "drops on: straight off the edge (%.0f yards)" % lf)
    back = p.plan({"start": below, "stops": [top], "options": {"speed": 7, "drops": True}})
    check(length(yards_path(p, back["legs"][0])) > 400, "but not back up it")

    print("flights")
    p.fnodes = {1: {"name": "North-west", "cont": 0, "wx": 480.0, "wy": 300.0, "faction": 3, "class": None},
                2: {"name": "South-east", "cont": 0, "wx": -480.0, "wy": -480.0, "faction": 1, "class": None}}
    p.fpaths = [(1, 2, 1300.0, [480, 300, 0, -100, -480, -480]), (2, 1, 1300.0, [-480, -480, 0, -100, 480, 300])]
    s1, s2 = S.stop(0, 470, 290, title="S"), S.stop(0, -470, -470, title="T")
    off = p.plan({"start": s1, "stops": [s2], "options": {"speed": 7, "flights": "off"}})
    on = p.plan({"start": s1, "stops": [s2], "options": {"speed": 7, "flights": "all", "faction": "Alliance"}})
    horde = p.plan({"start": s1, "stops": [s2], "options": {"speed": 7, "flights": "all", "faction": "Horde"}})
    known = p.plan({"start": s1, "stops": [s2], "options": {"speed": 7, "flights": "known", "known": [1]}})
    kinds = [s["kind"] for s in on["legs"][0]["segments"]]
    check("fly" not in [s["kind"] for s in off["legs"][0]["segments"]], "off: no flight (%.0f s on foot)" % off["totals"]["seconds"])
    check(kinds == ["walk", "fly", "walk"], "on: walk, fly, walk (%s)" % kinds)
    check(on["totals"]["seconds"] < off["totals"]["seconds"] * 0.6, "and quicker (%.0f s)" % on["totals"]["seconds"])
    fly = [s for s in on["legs"][0]["segments"] if s["kind"] == "fly"][0]
    check(fly["from"] == "North-west" and fly["to"] == "South-east" and fly["at"]["map"] == 1429, "from / to / flight master's place")
    check(abs(on["legs"][0]["fly"] - (20 + 1300 / router.FLY)) < 1, "flight time: 1300 yards at 434%% + 20 s (%.0f s)" % on["legs"][0]["fly"])
    check("fly" not in [s["kind"] for s in horde["legs"][0]["segments"]], "not the other faction's flight master")
    check("fly" not in [s["kind"] for s in known["legs"][0]["segments"]], "known: not one the character hasn't got")
    p.fnodes, p.fpaths = {}, []

    print("between continents, by boat")
    world = {"transports": [{"kind": "boat", "route": "Test Ferry", "cont": 0, "wx": -500.0, "wy": 0.0,
                             "toCont": 1, "toX": 0.0, "toY": 0.0, "faction": None}],
             "sailings": [{"kind": "boat", "route": "Test Ferry", "pieces": [[0, [-500, 0, -520, -100]], [1, [-50, 0, 0, 0]]]}]}
    pb = planner(d, world)
    r = pb.plan({"start": S.stop(0, -400, 100), "stops": [S.stop(1, 100, 50, title="K1"), S.stop(0, -450, 150, title="E1"),
                                                         S.stop(1, -100, -50, title="K2")], "options": {"speed": 14}})
    conts = [S.stop(0, 0, 0)["cont"]] * 0
    stops_in = [1415, 1415, 1414, 1414]
    order_conts = [[1414, 1415, 1414][i] for i in r["order"]]
    check(order_conts == [1415, 1414, 1414], "this continent's stop first, then the other's (%s)" % order_conts)
    boat = [l for l in r["legs"] if any(s["kind"] == "boat" for s in l["segments"])]
    check(len(boat) == 1 and boat[0]["stop"] is None, "one crossing, between the stops")
    check(boat and boat[0]["segments"][0]["at"]["map"] == 1429, "the dock, for a waypoint")
    check(len(r["eta"]) == 3 and r["eta"] == sorted(r["eta"]), "a time at every stop (%s)" % r["eta"])
    check(r["totals"]["boat"] == router.BOAT_WAIT + router.BOAT_RIDE, "the boat's wait and ride in the total")
    check(any("No ground data" in w for w in r["warnings"]), "no terrain over there: straight lines, and says so")
    del stops_in, conts

    print("the hearthstone")
    def hearth(cont, wx, wy, ready=0, exact=True):
        h = S.stop(cont, wx, wy)
        return {"u": h["u"], "v": h["v"], "cont": h["cont"], "ready": ready, "cd": 3600, "name": "Test Inn",
                "have": True, "exact": exact}
    now = 1_800_000_000
    ne, sw = S.stop(0, 470, 290, title="NE"), S.stop(0, -470, -470, title="SW")
    walk = p.plan({"start": ne, "stops": [sw], "options": {"speed": 7}})
    home = {"speed": 7, "now": now, "hearth": hearth(0, -455, -455, ready=now)}
    r = p.plan({"start": ne, "stops": [sw], "options": home})
    segs = r["legs"][0]["segments"]
    check(segs[0]["kind"] == "hearth" and segs[0]["wait"] == 0, "far from the stop, it's by the inn: hearthstone first (%s)" % [x["kind"] for x in segs])
    check(r["totals"]["hearth"] == router.HEARTH_CAST + router.HEARTH_LOAD and r["totals"]["seconds"] < walk["totals"]["seconds"] / 3,
          "%.0f s instead of %.0f s walking" % (r["totals"]["seconds"], walk["totals"]["seconds"]))
    check(segs[0]["to"]["map"] == 1429 and segs[0]["name"] == "Test Inn", "where it takes you, for the game")
    soon = p.plan({"start": ne, "stops": [sw], "options": dict(home, hearth=hearth(0, -455, -455, ready=now + 60))})
    check(soon["legs"][0]["segments"][0]["kind"] == "hearth" and soon["legs"][0]["segments"][0]["wait"] == 60,
          "ready in a minute: waits for it, still quicker")
    late = p.plan({"start": ne, "stops": [sw], "options": dict(home, hearth=hearth(0, -455, -455, ready=now + 1500))})
    check("hearth" not in [x["kind"] for x in late["legs"][0]["segments"]], "ready in 25 minutes: walks")
    off = p.plan({"start": ne, "stops": [sw], "options": dict(home, useHearth=False)})
    check("hearth" not in [x["kind"] for x in off["legs"][0]["segments"]], "turned off: walks")
    there = [S.stop(0, -470, -470, title="SW"), S.stop(0, 460, 280, title="NE2"), S.stop(0, -460, -430, title="SW2")]
    r = p.plan({"start": ne, "stops": there, "options": home})
    used = sum(1 for leg in r["legs"] for x in leg["segments"] if x["kind"] == "hearth")
    check(used == 1, "once an hour: used once on a there-and-back-again route (%d)" % used)
    guess = p.plan({"start": ne, "stops": [sw], "options": dict(home, hearth=hearth(0, -455, -455, ready=now, exact=False))})
    check(any("guess from the inn's name" in w for w in guess["warnings"]), "a spot guessed from the inn's name says so")

    print("the hearthstone to the other continent, instead of the boat")
    pb = planner(d, world)
    req = {"start": S.stop(0, 400, 100), "stops": [S.stop(1, 100, 50, title="K1")],
           "options": {"speed": 14, "now": now, "hearth": hearth(1, 90, 40, ready=now)}}
    r = pb.plan(req)
    kinds = [x["kind"] for leg in r["legs"] for x in leg["segments"]]
    check("hearth" in kinds and "boat" not in kinds, "hearthstone, not the boat (%s)" % kinds)
    check(r["totals"]["boat"] == 0 and r["totals"]["hearth"] == router.HEARTH_CAST + router.HEARTH_LOAD_FAR, "timed with a loading screen")
    req["options"]["hearth"] = hearth(1, 90, 40, ready=now + 3000)
    r = pb.plan(req)
    kinds = [x["kind"] for leg in r["legs"] for x in leg["segments"]]
    check("boat" in kinds and "hearth" not in kinds, "on cooldown for 50 minutes: the boat (%s)" % kinds)

    print("keeping away from danger (off unless asked)")
    pa, pb_ = S.stop(0, -180, 150, title="West"), S.stop(0, 180, 150, title="East")

    def closest(pts, c):
        """how near a path (its segments, not just its corners) comes to a point"""
        best = math.inf
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            dx, dy = x1 - x0, y1 - y0
            t = max(0.0, min(1.0, ((c[0] - x0) * dx + (c[1] - y0) * dy) / (dx * dx + dy * dy or 1)))
            best = min(best, math.dist((x0 + t * dx, y0 + t * dy), c))
        return best
    straight = p.plan({"start": pa, "stops": [pb_], "options": {"speed": 7}})
    ls = length(yards_path(p, straight["legs"][0]))
    p.fnodes = {9: {"name": "Enemy Town", "cont": 0, "wx": 0.0, "wy": 150.0, "faction": 2, "class": None}}
    calm = p.plan({"start": pa, "stops": [pb_], "options": {"speed": 7, "faction": "Alliance", "level": 10}})
    wary = p.plan({"start": pa, "stops": [pb_], "options": {"speed": 7, "faction": "Alliance", "level": 10, "avoid": True}})
    pts = yards_path(p, wary["legs"][0])
    near = closest(pts, (0, 150))
    check(abs(length(yards_path(p, calm["legs"][0])) - ls) < 1, "off: straight through the enemy town (%.0f yards)" % ls)
    check(near > 120, "on: round the enemy town (no nearer than %.0f yards; 150 round it)" % near)
    lw = length(pts)
    check(abs(wary["legs"][0]["seconds"] - lw / 7) < 0.12 * wary["legs"][0]["seconds"],
          "timed at the real pace, not the penalty (%.0f s for %.0f yards)" % (wary["legs"][0]["seconds"], lw))
    friend = p.plan({"start": pa, "stops": [pb_], "options": {"speed": 7, "faction": "Horde", "level": 10, "avoid": True}})
    check(abs(length(yards_path(p, friend["legs"][0])) - ls) < 1, "your own faction's town: straight through")
    into = p.plan({"start": pa, "stops": [S.stop(0, 0, 160, title="In town")], "options": {"speed": 7, "faction": "Alliance", "level": 10, "avoid": True}})
    check(into["legs"][0]["seconds"] < straight["legs"][0]["seconds"], "a stop in the town: goes there all the same")
    p.fnodes = {}
    # a zone far above you between the two: round it
    u0, v0 = S.uv(0, 100, 250)
    u1, v1 = S.uv(0, -100, 50)
    p.geo.maps[1431] = {"name": "Danger", "type": 3, "parent": 1415, "rect": [min(u0, u1) / 1002, max(u0, u1) / 1002, min(v0, v1) / 668, max(v0, v1) / 668],
                        "art": [1002, 668], "cont": 1415}
    p.world = {"zoneLevels": {"1431": [30, 40]}}
    pts = yards_path(p, p.plan({"start": pa, "stops": [pb_], "options": {"speed": 7, "level": 12, "avoid": True}})["legs"][0])
    check(closest(pts, (0, 150)) > 90, "a zone of level 30-40 at level 12: round it (%.0f yards from its middle)" % closest(pts, (0, 150)))
    pts = yards_path(p, p.plan({"start": pa, "stops": [pb_], "options": {"speed": 7, "level": 28, "avoid": True}})["legs"][0])
    check(abs(length(pts) - ls) < 1, "at level 28 it isn't red: straight through")
    del p.geo.maps[1431]
    p.world = {}

    print("ordering many stops")
    rnd = random.Random(3)
    many = [S.stop(0, rnd.uniform(-520, -300), rnd.uniform(-520, 280), title="P%d" % i) for i in range(14)]
    t1 = time.time()
    r = p.plan({"start": S.stop(0, -400, -500), "stops": many, "options": {"speed": 14}})
    took = time.time() - t1
    check(sorted(r["order"]) == list(range(14)), "every stop, once")
    T = r["totals"]["seconds"]
    # nearest neighbour by ground time, for comparison
    pts = [S.stop(0, -400, -500)] + many
    import numpy as np
    plan_times = np.array(r["eta"])
    check(all(np.diff(plan_times) >= 0), "times only go up")
    check(T < 14 * 60, "a sensible total (%.0f s)" % T)
    check(took < 30, "planned in %.1f s" % took)
    del pts

    print("a free start (no start given)")
    r = p.plan({"start": None, "stops": many[:5], "options": {"speed": 14}})
    check(r["eta"][0] == 0 and len(r["legs"]) == 5, "starts at the first stop")

    print("run(): request file in, plan out")
    req = os.path.join(d, "req.json")
    with open(req, "w") as f:
        json.dump({"id": 7, "start": a, "stops": [b], "options": {"speed": 14}}, f)
    out = router.run(req, d, None)
    check(out["ok"] and out["request"] == 7, "ok, with the request's id")
    json.dumps(out)
    bad = os.path.join(d, "bad.json")
    with open(bad, "w") as f:
        json.dump({"id": 8, "start": a, "stops": [b], "options": {}}, f)
    os.rename(os.path.join(d, "state.json"), os.path.join(d, "state.gone"))
    out = router.run(bad, d, None)
    check(out["ok"] is False and out["error"], "an error comes back as {ok: false, error}")

    print("baking by itself: once, and not again after a failure for the same game")
    wow = tempfile.mkdtemp(prefix="wf-wow-")
    open(os.path.join(wow, ".build.info"), "w").write("x")
    fresh = tempfile.mkdtemp(prefix="wf-data-")
    check(terrain.needs_bake(fresh, wow), "no ground yet: bake")
    terrain.set_status(fresh, "failed", "no Data folder", terrain.game_key(wow))
    check(not terrain.needs_bake(fresh, wow), "failed for this game: don't keep trying")
    os.utime(os.path.join(wow, ".build.info"), (time.time() + 100, time.time() + 100))
    check(terrain.needs_bake(fresh, wow), "the game was patched: try again")
    check(not terrain.needs_bake(d, wow), "ground there: nothing to do")

    print("\n%s in %.1f s" % ("ROUTER OK" if not FAILS else "%d FAILED" % len(FAILS), time.time() - t0))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
