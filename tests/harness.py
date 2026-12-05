"""Renders the There and Back Again Forever app (AtlasApp.qml: everything but Quickshell's window types) offscreen with
PySide6 and saves screenshots of a few views, to check the map and panel look right."""
import json, os, sys, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QSG_RHI_BACKEND", "software")
from PySide6.QtCore import QUrl, QTimer, QMetaObject, Qt, Q_ARG, QCoreApplication
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

DATA = os.environ.get("TABAF_DATA", "/tmp/wf-data")
OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/look"
HERE = os.path.dirname(os.path.abspath(__file__))

app = QGuiApplication(sys.argv)
eng = QQmlApplicationEngine()
msgs = []
eng.warnings.connect(lambda ws: [msgs.append(w.toString()) for w in ws])
ctx = eng.rootContext()
ctx.setContextProperty("worldData", json.load(open(os.path.join(DATA, "world.json"))))
ctx.setContextProperty("stateData", json.load(open(os.path.join(DATA, "state.json"))))
ctx.setContextProperty("dataUrlCtx", "file://" + DATA + "/")
_mm = os.path.join(DATA, "minimap.json")
ctx.setContextProperty("minimapData", json.load(open(_mm)) if os.path.exists(_mm) else None)
LATE = os.environ.get("LATE_WORLD") == "1"     # world.json arriving after the window, as Quickshell's FileView does
ctx.setContextProperty("lateWorld", LATE)
eng.load(QUrl.fromLocalFile(os.path.join(HERE, "harness.qml")))
if not eng.rootObjects():
    print("\n".join(msgs)); sys.exit(1)
win = eng.rootObjects()[0]
atlas = win.findChild(object, "app")

def pump(sec):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        time.sleep(0.02)

def shot(name, wait=2.5):
    pump(wait)
    p = os.path.join(OUT, name + ".png")
    QMetaObject.invokeMethod(win, "snap", Q_ARG("QVariant", p))
    pump(1.0)
    print("saved", p, os.path.exists(p))

def js(code):
    """run JS against the app (via a tiny helper component)"""
    from PySide6.QtQml import QQmlExpression
    e = QQmlExpression(eng.contextForObject(atlas), atlas, code)
    v, err = e.evaluate(), e.hasError()
    if err:
        print("JS error:", e.error().toString())
    return v

pump(1.5)
if LATE:
    QMetaObject.invokeMethod(win, "loadWorldLate")
pump(1.5)
js("map.animate = false")
steps = sys.argv[2].split(",") if len(sys.argv) > 2 else ["world", "elwynn", "route", "durotar"]
for step in steps:
    if step == "world":
        shot("ui_world", 4)
    elif step == "cont":
        js("map.flyTo(700, 330, map.fitScale * 2.0)")
        shot("ui_cont", 3)
    elif step == "elwynn":
        js("map.fitZone(1429)")
        shot("ui_elwynn", 4)
    elif step == "route":
        js("setSelected(1429, true); setSelected(1411, true); startMode = 'me'; addManual(1429, 0.30, 0.55, 'Herbs'); planRoute()")
        js("map.fitZone(1429)")
        shot("ui_route", 4)
        print("summary:", js("routeSummary"))
        js("copyRoute()")
    elif step == "routetab":
        js("panel.tab = 1")
        shot("ui_routetab", 2)
    elif step == "maptab":
        js("panel.tab = 2")
        shot("ui_maptab", 2)
    elif step == "durotar":
        js("map.fitZone(1411); map.showFlights = true; map.showDungeons = true")
        shot("ui_durotar", 4)
    elif step == "dunmorogh":
        js("map.flyTo(745, 330, map.fitScale * 3.2)")
        shot("ui_dunmorogh", 4)
    elif step == "deep":
        js("map.flyTo(731, 434, map.fitScale * 26)")
        shot("ui_deep26", 4)
        js("map.flyTo(731, 434, map.fitScale * 48)")
        shot("ui_deep48", 4)
        print("mix at 48x:", js("map.miniMix"), "zoom", js("map.zoom"))
    elif step == "lod":
        js("map.miniFrom = 1; map.miniStrength = 0.9")
        js("map.fit()")
        shot("ui_lod_world", 4)
        js("map.flyTo(700, 330, map.fitScale * 2.0)")
        shot("ui_lod_cont", 4)
        js("map.fitZone(1429)")
        shot("ui_lod_zone", 4)
        js("map.miniFrom = 20; map.miniStrength = 0.45")
    elif step == "maptab2":
        js("panel.tab = 2")
        shot("ui_maptab", 2)
    elif step == "groundroute":
        # a route over the made-up ground under Elwynn, planned by the real planner, as shell.qml does it
        import subprocess
        subprocess.run([sys.executable, os.path.join(HERE, "make_preview_terrain.py")], check=True)
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), "app"))
        from tabaf import sync as _sync, router as _router
        st = json.load(open(os.path.join(DATA, "state.json")))
        st["terrain"] = _sync.terrain_state(_sync.Geometry.from_state(st), DATA)
        ctx.setContextProperty("stateData", st)
        pump(0.5)
        print("ground ready:", js("groundReady"))
        js("selectNone(); setSelected(1429, true); startMode = 'me'; useGround = true; flights = 'off'; planRoute()")
        pump(0.3)
        req = json.loads(win.property("lastReqJson"))
        print("request: %d stops, options %s" % (len(req["stops"]), req["options"]))
        QMetaObject.invokeMethod(win, "finishRoute", Q_ARG("QVariant", {"req": req, "running": True, "progress": "measuring: 20 / 31"}))
        js("panel.tab = 1")
        shot("ui_planning", 1.5)
        res = _router.Planner(DATA, None, st, json.load(open(os.path.join(DATA, "world.json")))).plan(req)
        res["request"] = req["id"]
        print("planned: %s, %d legs, %s" % (res["totals"], len(res["legs"]), res["warnings"]))
        QMetaObject.invokeMethod(win, "finishRoute", Q_ARG("QVariant", {"req": req, "running": False, "result": res}))
        pump(0.5)
        js("map.fitZone(1429)")
        shot("ui_groundroute", 4)
        print("summary:", js("routeSummary"), "|", js("routeBreakdown"))
        print("game waypoints:", js("gameStops.length"), "rows:", js("routeRows.length"))
        js("copyRoute()")
        js("map.showGround = true")
        shot("ui_groundlayer", 4)
        js("map.showGround = false")
    elif step == "hearthroute":
        # from the far east of Elwynn to a stop by Goldshire's inn: the planner takes the hearthstone
        js("startMode = 'pick'; pickedStart = withWorld({ map: 1429, x: 0.86, y: 0.72 }); pickedStart.cont = 1415; selectNone(); manual = []; addManual(1429, 0.40, 0.68, 'By the inn'); useHearth = true; flights = 'off'; collectFlights = false; planRoute()")
        pump(0.3)
        req = json.loads(win.property("lastReqJson"))
        print("hearth in the request:", req["options"].get("hearth", {}).get("name"), "| speed", req["options"]["speed"])
        st = json.load(open(os.path.join(DATA, "state.json")))
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), "app"))
        from tabaf import sync as _sync, router as _router
        st["terrain"] = _sync.terrain_state(_sync.Geometry.from_state(st), DATA)
        res = _router.Planner(DATA, None, st, json.load(open(os.path.join(DATA, "world.json")))).plan(req)
        res["request"] = req["id"]
        print("planned:", [x["kind"] for leg in res["legs"] for x in leg["segments"]], res["totals"])
        QMetaObject.invokeMethod(win, "finishRoute", Q_ARG("QVariant", {"req": req, "running": False, "result": res}))
        pump(0.5)
        js("panel.tab = 1; map.fitZone(1429)")
        shot("ui_hearthroute", 3)
        print("summary:", js("routeSummary"), "|", js("routeBreakdown"))
        print("game stops:", js("gameStops.map(function (g) { return g.title }).join(' | ')"))
    elif step == "pace":
        # learning, on a ground route's first plain leg (no flight, boat or hearthstone): reached 1.4 times its
        # estimate after the stop before it, by live position, the way it happens in play
        i = js("var k = -1; for (var j = 0; j < route.legs.length && k < 0; j++) { var l = route.legs[j]; if (l.stop > 0 && !l.fly && !l.boat && !l.hearth && l.walk + l.swim >= 20) k = l.stop } k")
        i = int(i[0] if isinstance(i, tuple) else i)
        est = js("var e = 0; for (var j = 0; j < route.legs.length; j++) if (route.legs[j].stop === %d) e = route.legs[j].walk + route.legs[j].swim; e" % i)
        est = float(est[0] if isinstance(est, tuple) else est)
        js("learned = { f: 1, n: 0 }; liveOn = true; runTrack = { id: route.id, next: %d, at: Date.now() - %d, last: Date.now(), gap: false }" % (i, est * 1400))
        js("var s = route.stops[%d]; livePos = { t: 'pos', map: s.map, x: s.x, y: s.y, facing: 0, seq: 1, at: Date.now() }" % i)
        pump(0.3)
        print("leg to stop %d, estimated %.0f s, took 1.4x:" % (i + 1, est), js("JSON.stringify(learned)"), "| next", js("runTrack.next"))
        print("after one:", js("paceText"))
        js("learned = { f: 1.4, n: 3 }")
        print("after three:", js("paceText"), "| total", js("timing.seconds"), "vs estimated", js("route.totals.seconds"))
        js("liveOn = false")
        shot("ui_pace", 1.5)
        js("learned = { f: 1, n: 0 }")
    elif step == "collect":
        print("missing flight paths:", js("missingFlights.length"), "|", js("collectText"))
        js("collectFlights = true")
        print("plannable with them:", js("plannable"))
        js("collectFlights = false")
    elif step == "danger":
        # danger by level, for a level 12: Elwynn (1-10) grey/green, Westfall (10-20) yellow, Duskwood (18-30) red...
        js("map.showDanger = true; map.fit()")
        print("danger zones:", js("JSON.stringify({ red: map.dangerPaths.red.length, orange: map.dangerPaths.orange.length, yellow: map.dangerPaths.yellow.length, green: map.dangerPaths.green.length, grey: map.dangerPaths.grey.length })"),
              "| enemy towns:", js("map.enemyTowns.length"), "| cities:", js("map.enemyCities.length"))
        js("var w = withWorld({ map: 1429, x: 0.5, y: 0.5 }); map.flyToZoom(w.u, w.v, 2.2)")
        js("panel.tab = 2")
        shot("ui_danger", 3)
        js("map.showDanger = false; panel.tab = 0")
    elif step == "progress":
        js("zoneOrder = 'close'; panel.tab = 0")
        print("first zones:", js("contGroups.map(function (g) { return g.name + ': ' + g.zonesDone + '/' + g.zones.length + ' zones, ' + g.zones.slice(0, 3).map(function (z) { return z.name + ' ' + (z.total - z.done) + ' left' }).join(', ') }).join(' | ')"))
        shot("ui_progress", 1.5)
        js("zoneOrder = 'name'")
    elif step == "live":
        # the live position as `tabaf live` hands it over: the arrow moves there, following
        js("liveOn = true; livePos = { t: 'pos', map: 1429, x: 0.47, y: 0.58, facing: 2.2, seq: 1, at: Date.now() }; follow = true")
        pump(0.5)
        print("live:", js("liveText"), "| me live:", js("!!(me && me.live)"))
        js("livePos = { t: 'pos', map: 1429, x: 0.52, y: 0.60, facing: 2.6, seq: 2, at: Date.now() }")
        shot("ui_live", 2.5)
        js("panel.tab = 2")
        js("panel.children[0]")
        shot("ui_live_maptab", 1.5)
        js("follow = false; liveOn = false")
    elif step == "search":
        # typing in the search box: zones, places, flight masters; Enter goes to the first
        js("searchText = 'gold'")
        pump(0.3)
        print("search 'gold':", js("searchResults.map(function (r) { return r.name + ' (' + r.kind + ')' }).join(', ')"))
        shot("ui_search", 1.5)
        js("goTo(searchResults[0])")
        shot("ui_search_went", 1.2)
    elif step == "pins":
        # pins: two notes on the map, listed in the Map tab with the switch for the game (off)
        js("addPin(1429, 0.42, 0.66, 'Rare: Mother Fang'); addPin(1429, 0.30, 0.55, 'Copper veins')")
        js("map.flyToZoom(map.worldW * 0.69, map.worldH * 0.64, 6)")
        print("pins:", js("pinsPlaced.length"), "| in game:", js("pinsInGame"))
        js("panel.tab = 2")
        shot("ui_pins", 2)
        js("panel.tab = 0")
    elif step == "menu":
        # the right-click menu, with "Pin a note here" and "Plan a route for this zone"
        js("var w = withWorld({ map: 1429, x: 0.45, y: 0.62 }); map.flyToZoom(w.u, w.v, 6)")
        pump(0.5)
        js("var w = withWorld({ map: 1429, x: 0.45, y: 0.62 }); var c = map.worldToScreen(w.u, w.v); map.contextRequested(w.u, w.v, c.x, c.y)")
        shot("ui_menu", 1.2)
        js("map.clickedAt(0, 0, 0)")
    elif step == "setup":
        # the Setup tab: a check that's run, niri's keys not set up yet
        js("panel.tab = 3")
        js("keysInfo = { niri: true, version: '25.11', includes: true, setUp: false, keys: null, defaults: { toggle: 'Mod+Alt+M' } }")
        js("job = { kind: 'doctor', running: false, code: 0, lines: ['Config: /home/motor/.config/tabaf/config.json', 'WoW folders found:', '  /home/motor/Faugus/battlenet/drive_c/Program Files (x86)/World of Warcraft', 'OpenMap: 3.4.1  (812/812 baked tiles, 52 zones to explore)', 'Addon: installed', 'Live position: off (Map tab), grim /usr/bin/grim'] }")
        shot("ui_setup", 1.5)
        js("job = { kind: 'keys', running: false, code: 0, lines: ['Mod+Alt+M shows or hides the map. Your old config is saved as config.kdl.tabaf-backup-20261205-0912.'] }")
        js("keysInfo = Object.assign({}, keysInfo, { setUp: true, keys: { toggle: 'Mod+Alt+M' } })")
        shot("ui_setup_keys", 1.2)
        js("job = { kind: 'setup', running: false, code: 2, lines: ['Couldn\\'t find WoW Forever.', 'Looked in Faugus, Lutris, Bottles, Steam and ~/.wine prefixes.'] }")
        shot("ui_setup_folder", 1.2)
        js("job = null; panel.tab = 0")
    elif step == "nomap":
        # no map yet: the Set up button on the map
        js("world = null")
        shot("ui_nomap", 1.5)
        QMetaObject.invokeMethod(win, "loadWorldLate")
        pump(1.0)
    elif step == "livehint":
        # live position on in game but not here: the Map tab says so
        js("gameState = Object.assign({}, gameState, { liveInGame: true }); liveOn = false; panel.tab = 2")
        js("panel.children[0]")
        shot("ui_livehint", 1.5)
        js("panel.tab = 0")
    elif step == "rail":
        js("panelOpen = false")
        shot("ui_rail", 2)
        js("panelOpen = true")
    elif step == "close":
        js("map.flyTo(724, 432, map.fitScale * 40)")
        shot("ui_close", 4)
pump(0.3)
errs = [m for m in msgs if "Warning" in m or "Error" in m or "error" in m or "Unable" in m]
print("QML warnings (%d):" % len(msgs))
for m in msgs[:40]:
    print("  ", m)
