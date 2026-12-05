"""Runs the ThereAndBackAgainForever addon in a stubbed WoW (Lua 5.1 via lupa): its dump of the map, its verdict on
what's explored, following a pasted route (TomTom's arrow moving on as each place is explored or reached),
then writes its SavedVariables as the game does and checks `tabaf sync` reads them back."""

import json
import os
import sys
import tempfile

import lupa

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "app"))

from tabaf import build, luadata, sync  # noqa: E402

OPENMAP = os.environ.get("OPENMAP", "/home/claude/ref/openmap-world_openmap/OpenMap")
ADDON = os.path.join(ROOT, "app", "addon", "ThereAndBackAgainForever")


LUA = lupa


def runtime():
    global LUA
    for name in ("lua51", "luajit21", "luajit20"):
        try:
            mod = __import__("lupa." + name, fromlist=["LuaRuntime"])
            LUA = mod
            return mod.LuaRuntime(unpack_returned_tuples=True), name
        except ImportError:
            continue
    return lupa.LuaRuntime(unpack_returned_tuples=True), "default"


def to_py(v):
    if LUA.lua_type(v) == "table":
        d = {}
        for k, x in v.items():
            d[k] = to_py(x)
        return d
    return v


def sv_text(name, value):
    """WoW's way of writing a saved table"""
    out = []

    def val(v, indent):
        if isinstance(v, bool):
            return "true" if v else "false"
        if isinstance(v, (int, float)):
            return repr(v) if isinstance(v, float) else str(v)
        if isinstance(v, str):
            return '"' + v.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
        if isinstance(v, dict):
            lines = ["{"]
            n = 1
            for k in list(v.keys()):
                if k == n:
                    lines.append("\t" * (indent + 1) + val(v[k], indent + 1) + ", -- [%d]" % n)
                    n += 1
            for k, x in v.items():
                if isinstance(k, int) and 1 <= k < n:
                    continue
                key = '["%s"]' % k if isinstance(k, str) else "[%s]" % k
                lines.append("\t" * (indent + 1) + key + " = " + val(x, indent + 1) + ",")
            lines.append("\t" * indent + "}")
            return "\n".join(lines)
        raise TypeError(type(v))

    out.append(name + " = " + val(value, 0))
    return "\n".join(out) + "\n"


def to_py_keys(t):
    return list(t.keys())


def main():
    lua, which = runtime()
    print("lua runtime:", which, lua.eval("_VERSION"))
    load = lua.eval("loadstring or load")
    with open(os.path.join(HERE, "wowstub.lua")) as f:
        load(f.read(), "@wowstub.lua")()
    W = lua.globals().W
    ns = lua.table()
    targets_src = build.targets_lua(OPENMAP, "test")
    chunk = load(targets_src, "@Targets.lua")
    chunk = chunk[0] if isinstance(chunk, tuple) else chunk
    assert chunk, "Targets.lua didn't compile"
    chunk("ThereAndBackAgainForever", ns)
    with open(os.path.join(ADDON, "ThereAndBackAgainForever.lua")) as f:
        res = load(f.read(), "@ThereAndBackAgainForever.lua")
    main_chunk = res[0] if isinstance(res, tuple) else res
    assert main_chunk, res
    main_chunk("ThereAndBackAgainForever", ns)

    # a world: Eastern Kingdoms, Elwynn (with Stormwind's flight master in it), Stormwind
    maps = lua.eval("""{
        [947]  = { name = "Azeroth", type = 1, rect = { 0, 1, 0, 1 } },
        [1415] = { name = "Eastern Kingdoms", type = 2, parent = 947, rect = { 0.55, 0.95, 0.05, 0.95 } },
        [1429] = { name = "Elwynn Forest", type = 3, parent = 1415, rect = { 0.66, 0.72, 0.60, 0.67 } },
        [1453] = { name = "Stormwind City", type = 3, parent = 1415, rect = { 0.675, 0.69, 0.60, 0.62 } },
        [1411] = { name = "Durotar", type = 3, parent = 1414, rect = { 0.30, 0.35, 0.40, 0.48 } },
        [1414] = { name = "Kalimdor", type = 2, parent = 947, rect = { 0.05, 0.45, 0.05, 0.95 } },
    }""")
    W.maps = maps
    W.levels = lua.eval("{ [1429] = { 1, 10 }, [1411] = { 1, 10 } }")
    W.world = lua.eval("{ [1415] = { 4500, 4000, -16000, -6000 }, [1414] = { 10000, 5000, -12000, -6000 } }")
    pieces = sorted(to_py(ns.targets[1429]).items())
    assert len(pieces) >= 6, "Elwynn should have places to explore"
    first = [p for _, p in pieces]
    keys = [p[1] for p in first]
    W.explored = lua.eval("{}")
    W.explored[1429] = lua.table_from([keys[0]])       # one place already explored
    W.player = lua.eval("{ m = 1429, x = 0.40, y = 0.60 }")

    W.Fire("ADDON_LOADED", "ThereAndBackAgainForever")
    W.Fire("PLAYER_LOGIN")
    W.RunTimers()
    db = to_py(lua.globals().TabafDB)
    geo = db["geometry"]
    assert geo["maps"][1429]["r"] == {1: 0.66, 2: 0.72, 3: 0.60, 4: 0.67}, geo["maps"][1429]
    assert geo["continents"][0]["map"] == 1415
    char = db["chars"]["Tester - Forever"]
    assert char["done"][1429] == keys[0], char["done"][1429]
    assert char["explored"][1429] == keys[0]
    assert char["pos"]["m"] == 1429 and abs(char["pos"]["x"] - 0.4) < 1e-9
    print("dump ok: %d maps, Elwynn %d places, 1 explored" % (len(geo["maps"]), len(keys)))

    # a route as the desktop map copies it: four places in Elwynn (the first already explored), a spot
    # of my own by zone name, and a line it can't read
    lines = []
    for p in first[:4]:
        lines.append("/way #1429 %.2f %.2f Place %s" % (p[2] * 100, p[3] * 100, p[1]))
    lines.append("/way Elwynn Forest 50.00 50.00 Herbs")
    lines.append("gibberish here")
    ok = ns.Follow("\n".join(lines))
    assert ok
    route = lua.globals().TabafDB.chars["Tester - Forever"].route
    assert route.stops[1].d, "an already explored place is ticked off at once"
    assert route.cur == 2, route.cur
    assert W.arrow and W.arrow.title.startswith("Place " + keys[1]), W.arrow and W.arrow.title
    assert W.CountTomTom() == 4, W.CountTomTom()
    print("route ok: 5 stops, first skipped, arrow on", W.arrow.title)

    # explore stop 2 (the game lists its piece): the arrow moves to stop 3
    W.explored[1429] = lua.table_from([keys[0], keys[1]])
    W.Fire("MAP_EXPLORATION_UPDATED")
    W.RunTimers()
    assert route.cur == 3, route.cur
    assert W.arrow.title.startswith("Place " + keys[2])
    # stop 3 found by its ground (a piece of the zone's other art): the area at its pin is explored
    area = list(first[2][4].values())[0] if first[2].get(4) else None
    assert area, "Elwynn's places carry their area IDs"
    W.groundExplored = lua.eval("{}")
    W.groundExplored[1429] = lua.table_from([area])
    W.Fire("ZONE_CHANGED")
    W.RunTimers()
    W.groundExplored[1429] = lua.table_from([])
    assert route.cur == 4, route.cur
    # skip stop 4 by hand; walk to my own spot: reached
    lua.globals().SlashCmdList.TABAF_THERE("next")
    assert route.cur == 5, route.cur
    assert W.arrow.title == "Herbs"
    W.player.x, W.player.y = 0.5012, 0.5004
    W.ticker()
    W.RunTimers()
    assert lua.globals().TabafDB.chars["Tester - Forever"].route is None, "the route ends when done"
    assert W.CountTomTom() == 0
    log = [W.log[i] for i in range(1, len(W.log) + 1)]
    assert any("Route done" in l for l in log), log[-3:]
    assert any("Skipped 1 line" in l for l in log)
    print("following ok:", " | ".join(l.split("|r: ", 1)[-1] for l in log[-4:]))

    # a route over the ground: a turn point, a stop, a flight, a stop. Walking straight to the stop ticks
    # off the turn point; taking off ticks off the flight
    W.player.x, W.player.y = 0.40, 0.60
    ok = ns.Follow("\n".join([
        "/way #1429 45.00 60.00 via Spot A",
        "/way #1429 55.00 60.00 Spot A",
        "/way #1429 30.00 50.00 Fly: Stormwind, Elwynn → Sentinel Hill, Westfall",
        "/way #1429 60.00 70.00 Spot B",
    ]))
    assert ok
    route = lua.globals().TabafDB.chars["Tester - Forever"].route
    kinds = [route.stops[i].w for i in range(1, 5)]
    assert kinds == ["v", None, "f", None], kinds
    assert route.cur == 1 and W.arrow.title == "via Spot A"
    W.ticker()
    W.RunTimers()
    assert route.cur == 1, "a turn point 150 yards off isn't reached"
    W.player.x, W.player.y = 0.55, 0.6
    W.ticker()
    W.RunTimers()
    assert route.stops[1].d and route.stops[2].d and route.cur == 3, (route.cur, route.stops[1].d)
    assert W.arrow.title.startswith("Fly: Stormwind")
    W.onTaxi = True
    W.ticker()
    W.RunTimers()
    W.onTaxi = False
    assert route.cur == 4 and W.arrow.title == "Spot B", route.cur
    log = [W.log[i] for i in range(1, len(W.log) + 1)]
    assert any("take the flight" in l for l in log), log[-4:]
    assert any("2 stops (0 to explore, 1 turn point, 1 flight or boat)" in l for l in log), [l for l in log if "Following" in l]
    lua.globals().SlashCmdList.TABAF_THERE("stop")
    print("turn points and flights ok")

    # flight paths this character has: from the flight master's map
    W.taxiMap = 1415
    W.taxi = lua.eval("{ [1415] = { { nodeID = 2, state = 0 }, { nodeID = 4, state = 1 }, { nodeID = 5, state = 2 } } }")
    W.Fire("TAXIMAP_OPENED")
    W.RunTimers()
    fl = to_py(lua.globals().TabafDB.chars["Tester - Forever"].flights)
    assert set(fl) == {2, 4}, fl
    W.legacyTaxi = lua.eval('{ { "Booty Bay, Stranglethorn", "REACHABLE" }, { "Darkshire, Duskwood", "NONE" } }')
    W.Fire("TAXIMAP_OPENED")
    W.RunTimers()
    fl = to_py(lua.globals().TabafDB.chars["Tester - Forever"].flights)
    assert set(fl) == {2, 4, 18, 19}, fl          # (Booty Bay is two nodes, one each faction's)
    W.legacyTaxi = None
    print("known flights ok:", sorted(fl))

    # the window builds without errors, and /there status talks
    there = lua.globals().SlashCmdList.TABAF_THERE
    there("")
    there("status")
    R, DB = ns.R, lua.globals().TabafDB
    assert R.frame.tab == "route" and R.frame.panes.route.shown and not R.frame.panes.options.shown

    # the options: /there options opens them; everything grey is off, the rest on
    there("options")
    o = R.frame.opts
    assert R.frame.tab == "options" and R.frame.panes.options.shown
    assert o.tomtom.checked and o.chat.checked and not o.live.checked and not o.pins.checked

    # live position asks first: closing the box leaves it off; ticking the box and Turn on turns it on
    W.Click(o.live)
    d = R.consent
    assert d.shown and "Live position" in d.title.text and not o.live.checked and not d.ok.enabled
    W.Click(d.ok)                                   # (greyed out: nothing happens)
    assert d.shown and not (DB.live and DB.live.on)
    W.Click(d.cancel)
    assert not d.shown and not (DB.live and DB.live.on) and not o.live.checked
    W.Click(o.live)
    W.Click(d.check)
    assert d.ok.enabled
    W.Click(d.ok)
    assert not d.shown and DB.live.on and DB.consent.live and o.live.checked
    # (it says the desktop map needs it ticked too: in the disclaimer, by the box, and in chat)
    assert "both places" in W.log[len(W.log)] and "Map tab" in o.liveBoth.text and "two" in d.body.text
    # the minimap button: shown, hidden by the options' box or /there minimap, and it opens the window
    lua.execute('Minimap = CreateFrame("Frame")')
    ns.MinimapButton()
    assert ns.mmb is not None and ns.mmb.shown is not False and o.minimap.checked, "the minimap button"
    W.Click(o.minimap)
    assert ns.mmb.shown is False and DB.options.minimapHide, "hidden by the options' box"
    there("minimap")
    assert ns.mmb.shown and not DB.options.minimapHide and o.minimap.checked, "and shown again by /there minimap"
    # once accepted, it doesn't ask again
    W.Click(o.live)
    assert not DB.live.on
    W.Click(o.live)
    assert DB.live.on and not d.shown
    W.Click(o.live)

    # desktop pins: the same, then they're TomTom waypoints
    load(open(os.path.join(ADDON, "Pins.lua")).read(), "@Pins.lua")("ThereAndBackAgainForever", ns)
    assert len(ns.pins) == 0
    ns.pins = lua.eval('{ { m = 1429, x = 0.40, y = 0.60, t = "Rare: Mother Fang" }, { m = 1429, x = 0.5, y = 0.5 }, { m = "bad" } }')
    before = W.CountTomTom()
    W.Click(o.pins)
    assert d.shown and "Desktop pins" in d.title.text
    W.Click(d.check)
    W.Click(d.ok)
    assert DB.pins.on and DB.consent.pins and W.CountTomTom() == before + 2, W.CountTomTom()
    assert "2 pins from the desktop map, shown" in o.pinsNote.text, o.pinsNote.text
    titles = sorted(str(u.title) for u in [k for k in to_py_keys(W.tomtom)])
    assert "Rare: Mother Fang" in titles and "Pin" in titles, titles
    W.Click(o.pins)
    assert not DB.pins.on and W.CountTomTom() == before
    there("pins on")                                # (accepted before: straight on)
    assert DB.pins.on and W.CountTomTom() == before + 2
    there("pins off")

    # a stop's news in chat can be turned off; without TomTom's arrow the game's own pin shows the way
    W.Click(o.chat)
    assert DB.options.chat == False
    n = len(W.log)
    ns.Follow("/way #1429 50.0 50.0 Somewhere\n/way #1429 60.0 60.0 Elsewhere")
    assert not any("Next:" in W.log[i] for i in range(n + 1, len(W.log) + 1)), [W.log[i] for i in range(n + 1, len(W.log) + 1)]
    W.Click(o.tomtom)
    assert DB.options.tomtom == False and W.blizzard and W.blizzard.x == 0.5
    W.Click(o.tomtom)
    W.Click(o.chat)
    there("stop")

    # the hearthstone: the inn's name, its spot once you bind there, when it's ready; the mount's speed
    W.bind = "Goldshire"
    W.player = lua.eval("{ m = 1429, x = 0.43, y = 0.65 }")
    ns.Hearth()
    h = lua.globals().TabafDB.chars["Tester - Forever"].hearth
    assert h.name == "Goldshire" and h.pos is None and h.have and h.ready == lua.eval("time()"), (h.name, h.pos, h.ready)
    W.Fire("HEARTHSTONE_BOUND")
    W.RunTimers()
    assert h.pos.m == 1429 and abs(h.pos.x - 0.43) < 1e-9
    W.hearthCD = lua.eval("{ 900, 3600 }")          # (used 100 s ago: GetTime() is 1000)
    ns.Hearth()
    assert h.ready == lua.eval("time()") + 3500 and h.cd == 3600, (h.ready, h.cd)
    W.player = None                                 # (on a loading screen: the spot stays)
    ns.Hearth(True)
    assert h.pos.m == 1429
    W.bind = "Razor Hill"
    ns.Hearth()
    assert h.name == "Razor Hill" and h.pos is None, "bound somewhere else: the old spot goes"
    W.mounted, W.runSpeed = True, 11.2
    ns.NoteSpeed()
    assert lua.globals().TabafDB.chars["Tester - Forever"].speed is None, "one reading isn't enough"
    ns.NoteSpeed()
    assert lua.globals().TabafDB.chars["Tester - Forever"].speed.mount == 11.2
    W.mounted = False
    # a hearthstone stop: done when you cast it
    W.player = lua.eval("{ m = 1429, x = 0.10, y = 0.10 }")
    ns.Follow("/way #1429 43.00 65.00 Hearth: Goldshire\n/way #1429 45.0 60.0 After")
    route = lua.globals().TabafDB.chars["Tester - Forever"].route
    assert route.stops[1].w == "h" and route.cur == 1
    W.Fire("UNIT_SPELLCAST_SUCCEEDED", "player", "cast-1", 8690)
    assert route.stops[1].d and route.cur == 2, route.cur
    there("stop")
    W.RunTimers()
    assert h.pos.m == 1429 and abs(h.pos.x - 0.10) < 1e-9, "where you land is where it takes you"
    h.pos = None                                    # (for the sync check below: found by the inn's name)
    print("hearthstone and mount ok: Goldshire, ready in 3500 s, 11.2 yd/s")

    # live position on from before the disclaimer existed: off at login until it's accepted
    DB.consent = None
    DB.live.on = True
    W.Fire("PLAYER_LOGIN")
    W.RunTimers()
    assert not DB.live.on and any("Live position is off until you accept" in W.log[i] for i in range(1, len(W.log) + 1))
    print("options ok: disclaimers ask once, pins as TomTom waypoints, chat and arrow switches")

    # logout writes; read it back the way `tabaf sync` does
    W.explored[1429] = lua.table_from(keys[:3])
    W.Fire("PLAYER_LOGOUT")
    db = to_py(lua.globals().TabafDB)
    with tempfile.TemporaryDirectory() as tmp:
        flavor = os.path.join(tmp, "_forever_")
        svdir = os.path.join(flavor, "WTF", "Account", "TESTER", "SavedVariables")
        os.makedirs(svdir)
        with open(os.path.join(svdir, "ThereAndBackAgainForever.lua"), "w") as f:
            f.write(sv_text("TabafDB", db))
        with open(os.path.join(svdir, "TomTom.lua"), "w") as f:
            f.write(sv_text("TomTomWaypointsMF", {"profiles": {"Tester - Forever": {1429: {
                "1429:0.42:0.65:Inn": {1: 1429, 2: 0.42, 3: 0.65, "title": "Inn"}}}}}))
        g, _ = luadata.parse_file(os.path.join(svdir, "ThereAndBackAgainForever.lua"))
        assert g["TabafDB"]["geometry"]["maps"][1429]["r"] == [0.66, 0.72, 0.6, 0.67]
        assert g["TabafDB"]["geometry"]["maps"][1429]["lv"] == [1, 10] and "lv" not in g["TabafDB"]["geometry"]["maps"][1453]
        world = json.load(open(os.environ.get("TABAF_DATA", "/tmp/wf-data") + "/world.json"))
        st = sync.build_state(flavor, world)
        c = st["chars"]["Tester - Forever"]
        assert c["source"] == "addon"
        assert sorted(c["done"]["1429"]) == sorted(keys[:3]), c["done"]["1429"]
        assert c["pos"]["u"] is not None
        assert c["flights"] == [2, 4, 18, 19], c["flights"]
        hs = c["hearth"]
        assert hs["name"] == "Razor Hill" and hs["map"] == 1411 and not hs["exact"] and hs["u"] is not None and hs["cont"] == 1414, hs
        assert c["speed"]["mount"] == 11.2, c["speed"]
        assert st["maps"]["1429"]["levels"] == [1, 10] and st["maps"]["1453"]["levels"] is None, "zone levels from the game"
        assert world.get("zoneLevels", {}).get("1429") == [1, 10], "zone levels from OpenMap, in world.json"
        assert st["liveInGame"] is False, "the game's live switch, as it saved it"
        db["live"] = {"on": True}
        with open(os.path.join(svdir, "ThereAndBackAgainForever.lua"), "w") as f:
            f.write(sv_text("TabafDB", db))
        assert sync.build_state(flavor, world)["liveInGame"] is True
        assert st["tomtom"] and st["tomtom"][0]["title"] == "Inn" and st["tomtom"][0]["char"] == "Tester - Forever"
        sw = st["places"]["flights"]
        assert any(f["name"].startswith("Stormwind") for f in sw)
        storm = next(f for f in sw if f["name"].startswith("Stormwind"))
        r = st["maps"]["1429"]["rect"]
        assert r[0] * 1002 <= storm["u"] <= r[1] * 1002 and r[2] * 668 <= storm["v"] <= r[3] * 668, storm
        print("sync ok: %d explored in Elwynn, TomTom waypoint read, Stormwind's flight master lands in Elwynn" % len(c["done"]["1429"]))
    print("ALL ADDON TESTS PASSED")


if __name__ == "__main__":
    main()
