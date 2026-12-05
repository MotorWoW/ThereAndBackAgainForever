import QtQuick
import "theme.js" as T
import "geo.js" as G
import "route.js" as R

// The whole app inside its window: the map, the explorer's panel, and the logic between them.
// Plain QtQuick (Quickshell's own types stay in shell.qml), so it also runs in a test harness.
Item {
    id: app

    property var world: null          // world.json (tabaf build)
    property var minimap: null        // minimap.json (tabaf minimap)
    property var gameState: null      // state.json (tabaf sync)
    property string dataUrl: ""       // file:///…/tabaf/
    property var prefs: ({})          // saved choices (prefs.json)
    property string syncError: ""

    // the jobs the map runs for you (shell.qml): set up, rebuild, check, bakes, niri's keys
    property var job: null
    property var keysInfo: null
    property string rebuilding: ""
    property string cliPath: ""
    signal jobRequested(string kind, var args)
    signal keysCheckRequested()
    readonly property bool jobRunning: !!(job && job.running)
    readonly property var jobTitles: ({ setup: "Setting up", build: "Rebuilding the map", doctor: "Checking the setup",
                                        minimap: "Making the minimap detail", terrain: "Reading the ground", keys: "niri's keys" })
    function runSetup(wow) {
        panelOpen = true
        sidebar.tab = 3
        jobRequested("setup", wow ? ["setup", "--wow", wow] : ["setup"])
    }
    function runJob(kind) {
        var args = { build: ["build"], doctor: ["doctor"], minimap: ["minimap"], terrain: ["terrain"] }[kind]
        if (args) jobRequested(kind, args)
    }
    function addKeys(toggleKey) {
        jobRequested("keys", ["keys", "--add", "--toggle", toggleKey].concat(cliPath ? ["--cli", cliPath] : []))
    }
    function removeKeys() { jobRequested("keys", ["keys", "--remove"]) }
    // (setup couldn't find the game: it asks for the folder)
    readonly property bool needGameFolder: !!(job && job.kind === "setup" && !job.running && job.code === 2)

    signal copyRequested(string text)
    signal syncRequested()
    signal savePrefs(var prefs)
    signal closeRequested()

    property alias map: mapView
    property alias panel: sidebar
    readonly property string fontFamily: mapFont.status === FontLoader.Ready ? mapFont.name : "serif"

    FontLoader {
        id: mapFont
        // (no map yet: the app's own Marcellus, as the map uses when Friz Quadrata isn't around)
        source: app.world && app.world.fonts && app.world.fonts.map ? app.dataUrl + app.world.fonts.map : Qt.resolvedUrl("../fonts/Marcellus-Regular.ttf")
    }

    // ------------------------------------------------------------------ characters
    readonly property var chars: {
        var out = []
        var cs = gameState && gameState.chars ? gameState.chars : {}
        for (var key in cs) out.push({ key: key, name: cs[key].name, time: cs[key].time || 0 })
        out.sort(function (a, b) { return b.time - a.time })
        return out
    }
    property string chosenChar: prefs && prefs.char ? prefs.char : ""
    readonly property string charKey: {
        if (chosenChar && gameState && gameState.chars && gameState.chars[chosenChar]) return chosenChar
        return chars.length ? chars[0].key : ""
    }
    readonly property var charData: charKey && gameState && gameState.chars ? gameState.chars[charKey] : null
    readonly property bool hasGeometry: mapView.hasGeometry
    // where you are: live (if that's on and reading), else where the game last saw you (/reload)
    property var livePos: null              // from `tabaf live`: { map, x, y, facing, seq, at }
    property var liveStatus: null           // { s, msg }
    property bool liveOn: prefs && prefs.live === true
    // (the game's own switch, as it last saved it: on a /reload or logout)
    readonly property bool liveInGame: !!(gameState && gameState.liveInGame === true)
    readonly property bool liveOffInGame: !!(gameState && gameState.liveInGame === false)
    onLiveOnChanged: storePrefs()
    property real liveClock: Date.now()
    Timer { interval: 1000; running: app.liveOn; repeat: true; onTriggered: app.liveClock = Date.now() }
    readonly property var liveWhere: {
        var p = livePos
        if (!liveOn || !p || !p.map || liveClock - p.at > 10000 || !gameState || !gameState.maps) return null
        var w = G.toWorld(gameState, p.map, p.x, p.y)
        if (!w) return null
        var m = gameState.maps[String(p.map)]
        return { u: w.u, v: w.v, facing: p.facing, cont: m ? m.cont : null, map: p.map, x: p.x, y: p.y, live: true }
    }
    readonly property var me: {
        if (liveWhere) return liveWhere
        var p = charData && charData.pos
        return p && p.u !== null && p.u !== undefined ? p : null
    }
    readonly property bool hasPos: !!me
    readonly property string liveText: {
        if (!liveOn) return ""
        if (liveWhere) {
            var m = gameState.maps[String(liveWhere.map)]
            return "Reading: " + (m ? m.name : "map " + liveWhere.map) + " " + (liveWhere.x * 100).toFixed(1) + ", " + (liveWhere.y * 100).toFixed(1)
        }
        if (livePos && livePos.map === 0 && liveClock - livePos.at < 10000) return "Reading, but the game isn't giving a position here (an instance?)."
        if (livePos && livePos.map && liveClock - livePos.at < 10000) return "Reading map " + livePos.map + ", which this map doesn't know yet (/reload in game)."
        if (liveStatus && liveStatus.s === "searching" && liveOffInGame)
            return "Looking for the strip. In game, live position was off when it last saved: turn it on there too (/there, Options)."
        return liveStatus ? liveStatus.msg : "Starting…"
    }
    // keep the map on you as you move (live only)
    property bool follow: false
    onMeChanged: {
        if (follow && me && me.live) mapView.centerOn(me.u, me.v)
        trackRun()
    }
    function setChar(key) { chosenChar = key; storePrefs() }
    function className(c) { return c ? c.charAt(0) + c.slice(1).toLowerCase() : "" }

    property real now: Date.now() / 1000
    Timer { interval: 30000; running: true; repeat: true; onTriggered: app.now = Date.now() / 1000 }
    function ago(t) {
        if (!t) return "never"
        var d = Math.max(0, now - t)
        if (d < 90) return "just now"
        if (d < 3600) return Math.round(d / 60) + " min ago"
        if (d < 86400 * 2) return Math.round(d / 3600) + " h ago"
        return Math.round(d / 86400) + " days ago"
    }
    readonly property string minimapText: {
        var m = gameState && gameState.minimap ? gameState.minimap : null
        if (minimap && minimap.continents) {
            var n = 0
            for (var k in minimap.continents) n += minimap.continents[k].tiles.length
            return "Minimap detail ready (" + n + " tiles)."
        }
        if (m && m.status === "working") return "Making the minimap detail from the game's files… (a minute or two)"
        if (m && m.status === "failed") return "Minimap detail unavailable: " + m.message + "  (Setup tab: Try again)"
        if (!hasGeometry) return "Minimap detail comes after your first /reload with the addon on."
        return "Minimap detail not made yet: it starts by itself (or Setup tab: Make it now)."
    }
    readonly property string syncText: {
        if (syncError) return "Sync: " + syncError
        if (!gameState) return "Waiting for the first sync…"
        if (!charData) return "No character data yet: log in with the addon on and /reload."
        return "Saved by the game " + ago(charData.time) + " · /reload in game to update"
    }

    // ------------------------------------------------------------------ explorer progress
    readonly property var zoneStats: {
        var out = []
        if (!world || !world.zones) return out
        var done = charData && charData.done ? charData.done : {}
        for (var id in world.zones) {
            var z = world.zones[id]
            var m = gameState && gameState.maps ? gameState.maps[id] : null
            out.push({ map: +id, name: (m && m.name) || z.name || ("Zone " + id), cont: m ? m.cont : null,
                       done: (done[id] || []).length, total: z.pieces.length })
        }
        out.sort(function (a, b) { return a.name < b.name ? -1 : a.name > b.name ? 1 : 0 })
        return out
    }
    readonly property var totals: {
        var d = 0, t = 0
        for (var i = 0; i < zoneStats.length; i++) { d += zoneStats[i].done; t += zoneStats[i].total }
        return { done: d, total: t }
    }
    function contName(c) {
        if (c === 1415) return "Eastern Kingdoms"
        if (c === 1414) return "Kalimdor"
        if (c && gameState && gameState.maps && gameState.maps[c]) return gameState.maps[c].name
        return "Zones"
    }
    // the zones by continent: A-Z, or (zoneOrder "close") the nearest to done first: each zone is an
    // Explorer achievement, each continent's one wants every zone on it
    property string zoneOrder: prefs && prefs.zoneOrder ? prefs.zoneOrder : "name"
    onZoneOrderChanged: storePrefs()
    readonly property var contGroups: {
        var groups = {}, order = []
        for (var i = 0; i < zoneStats.length; i++) {
            var z = zoneStats[i]
            var k = String(z.cont)
            if (!groups[k]) { groups[k] = { cont: z.cont, name: contName(z.cont), zones: [], done: 0, total: 0, zonesDone: 0 }; order.push(k) }
            groups[k].zones.push(z)
            groups[k].done += z.done
            groups[k].total += z.total
            if (z.total && z.done >= z.total) groups[k].zonesDone++
        }
        if (zoneOrder === "close") {
            for (var g in groups) groups[g].zones.sort(function (a, b) {
                var fa = a.done >= a.total, fb = b.done >= b.total
                if (fa !== fb) return fa ? 1 : -1
                var la = a.total - a.done, lb = b.total - b.done
                if (la !== lb) return la - lb
                var ra = a.total ? a.done / a.total : 0, rb = b.total ? b.done / b.total : 0
                if (ra !== rb) return rb - ra
                return a.name < b.name ? -1 : 1
            })
        }
        order.sort(function (a, b) { return groups[a].name < groups[b].name ? -1 : 1 })
        return order.map(function (k) { return groups[k] })
    }
    property bool showFinished: prefs && prefs.showFinished !== undefined ? prefs.showFinished : false
    onShowFinishedChanged: storePrefs()

    // zones ticked for the route
    property var selected: prefs && prefs.selected ? prefs.selected : ({})
    function setSelected(id, on) {
        var s = Object.assign({}, selected)
        if (on) s[id] = true; else delete s[id]
        selected = s
        storePrefs()
    }
    function selectUnfinished() {
        var s = {}
        for (var i = 0; i < zoneStats.length; i++) if (zoneStats[i].done < zoneStats[i].total) s[zoneStats[i].map] = true
        selected = s
        storePrefs()
    }
    function selectInView() {
        var s = {}
        for (var i = 0; i < zoneStats.length; i++) {
            var r = G.rect(gameState, zoneStats[i].map)
            if (!r || zoneStats[i].done >= zoneStats[i].total) continue
            var cu = (r[0] + r[1]) / 2, cv = (r[2] + r[3]) / 2
            if (cu > mapView.vl && cu < mapView.vr && cv > mapView.vt && cv < mapView.vb) s[zoneStats[i].map] = true
        }
        selected = s
        storePrefs()
    }
    function selectNone() { selected = ({}); storePrefs() }
    function flyToZone(id) { mapView.fitZone(id) }

    // ------------------------------------------------------------------ my own waypoints
    property var manual: prefs && prefs.manual ? prefs.manual : []
    function withWorld(p) {
        var w = G.toWorld(gameState, p.map, p.x, p.y)
        var m = gameState && gameState.maps ? gameState.maps[p.map] : null
        return { map: p.map, x: p.x, y: p.y, title: p.title || "", u: w ? w.u : null, v: w ? w.v : null,
                 zone: m ? m.name : ("map " + p.map), cont: m ? m.cont : null }
    }
    readonly property var manualPlaced: {
        var out = []
        for (var i = 0; i < manual.length; i++) {
            var p = withWorld(manual[i])
            if (p.u !== null) out.push(p)
        }
        return out
    }
    function addManual(mapID, x, y, title) {
        manual = manual.concat([{ map: mapID, x: x, y: y, title: title || "" }])
        storePrefs()
    }
    function addWayText(text) {
        if (!gameState || !gameState.maps) return "The map doesn't know the zones yet (log in with the addon on and /reload)."
        var p = R.parseWay(text, gameState.maps)
        if (p.error) return p.error
        addManual(p.map, p.x, p.y, p.title)
        var w = G.toWorld(gameState, p.map, p.x, p.y)
        if (w) mapView.flyToZoom(w.u, w.v, 5)
        return ""
    }
    function removeManual(i) {
        var m = manual.slice()
        m.splice(i, 1)
        manual = m
        storePrefs()
    }

    // ------------------------------------------------------------------ pins: notes on the map
    // (only notes: not route stops. With "Pins in game" on, the sync helper writes them into the
    // addon's folder and the addon shows them as TomTom waypoints, once that's on in game too)
    property var pins: prefs && prefs.pins ? prefs.pins : []
    property bool pinsInGame: prefs && prefs.pinsInGame === true
    onPinsInGameChanged: storePrefs()
    readonly property var pinsPlaced: {
        var out = []
        for (var i = 0; i < pins.length; i++) {
            var p = withWorld(pins[i])
            p.index = i
            if (p.u !== null) out.push(p)
        }
        return out
    }
    function addPin(mapID, x, y, title) {
        pins = pins.concat([{ map: mapID, x: x, y: y, title: (title || "").trim() || "Pin" }])
        storePrefs()
    }
    function removePin(i) {
        var p = pins.slice()
        p.splice(i, 1)
        pins = p
        storePrefs()
    }

    // a route for one zone: every place in it you haven't explored
    function canPlanZone(z) {
        if (!z || !world || !world.zones || !world.zones[z.map]) return false
        for (var i = 0; i < zoneStats.length; i++) if (zoneStats[i].map === z.map) return zoneStats[i].done < zoneStats[i].total
        return false
    }
    function planZone(id) {
        var s = {}
        s[id] = true
        selected = s
        storePrefs()
        sidebar.tab = 1
        Qt.callLater(planRoute)
    }

    // ------------------------------------------------------------------ search: zones, places, flights, dungeons, pins
    property string searchText: ""
    readonly property var searchResults: {
        var q = searchText.trim().toLowerCase()
        if (q.length < 2 || !gameState || !gameState.maps) return []
        var out = []
        function score(name) {
            var n = (name || "").toLowerCase()
            if (n.indexOf(q) === 0) return 0
            if (n.indexOf(" " + q) >= 0 || n.indexOf("(" + q) >= 0) return 1
            if (n.indexOf(q) > 0) return 2
            return -1
        }
        function add(name, kind, u, v, extra) {
            var sc = score(name)
            if (sc < 0) return
            out.push(Object.assign({ name: name, kind: kind, u: u, v: v, score: sc }, extra || {}))
        }
        for (var id in gameState.maps) {
            var m = gameState.maps[id]
            if (!m || !m.name || (m.type !== 3 && m.type !== 2)) continue
            var r = G.rect(gameState, id)
            if (r) add(m.name, m.type === 2 ? "Continent" : "Zone", (r[0] + r[1]) / 2, (r[2] + r[3]) / 2, { map: +id })
        }
        if (world && world.zones) {
            for (var zid in world.zones) {
                var z = world.zones[zid]
                var zr = G.rect(gameState, zid)
                var zm = gameState.maps[zid]
                if (!zr || !zm) continue
                for (var j = 0; j < z.pieces.length; j++) {
                    var pc = z.pieces[j]
                    if (!pc.name || pc.x === null) continue
                    add(pc.name, zm.name, zr[0] + pc.x * (zr[1] - zr[0]), zr[2] + pc.y * (zr[3] - zr[2]))
                }
            }
        }
        var pl = gameState.places || {}
        for (var f = 0; f < (pl.flights || []).length; f++) add(pl.flights[f].name, "Flight master", pl.flights[f].u, pl.flights[f].v)
        for (var d = 0; d < (pl.instances || []).length; d++) {
            var ins = pl.instances[d]
            for (var e = 0; e < (ins.dungeons || []).length; e++) add(ins.dungeons[e].name, ins.dungeons[e].raid ? "Raid" : "Dungeon", ins.u, ins.v)
        }
        for (var k = 0; k < pinsPlaced.length; k++) add(pinsPlaced[k].title, "Pin", pinsPlaced[k].u, pinsPlaced[k].v)
        out.sort(function (a, b) { return a.score - b.score || a.name.length - b.name.length || (a.name < b.name ? -1 : 1) })
        var seen = {}, top = []
        for (var i = 0; i < out.length && top.length < 8; i++) {
            var key = out[i].name + "|" + out[i].kind
            if (seen[key]) continue
            seen[key] = true
            top.push(out[i])
        }
        return top
    }
    function goTo(res) {
        if (!res) return
        if (res.map && (res.kind === "Zone" || res.kind === "Continent")) mapView.fitZone(res.map)
        else mapView.flyToZoom(res.u, res.v, 6)
        mapView.flash = { u: res.u, v: res.v, at: Date.now() }
        searchText = ""
        searchField.text = ""
    }

    // ------------------------------------------------------------------ the route
    property string startMode: prefs && prefs.startMode ? prefs.startMode : "me"
    onStartModeChanged: { if (startMode !== "pick") mapView.picking = false; storePrefs() }
    property var pickedStart: prefs && prefs.pickedStart ? prefs.pickedStart : null
    property int speed: prefs && prefs.speed !== undefined ? prefs.speed : 2
    onSpeedChanged: storePrefs()
    property var route: prefs && prefs.route ? prefs.route : null
    property bool copied: false
    readonly property bool mapPicking: mapView.picking

    // how a route may go: over the ground (read from the game's files by `tabaf terrain`), with
    // flight paths (off / the character's own / all of the faction's), boats, and safe drops
    readonly property var ground: gameState && gameState.terrain ? gameState.terrain : null
    readonly property bool groundReady: !!(ground && ground.ready)
    property bool useGround: prefs && prefs.useGround !== undefined ? prefs.useGround : true
    property string flights: prefs && prefs.flights ? prefs.flights : "known"
    property bool boats: prefs && prefs.boats !== undefined ? prefs.boats : true
    property bool drops: prefs && prefs.drops !== undefined ? prefs.drops : false
    onUseGroundChanged: storePrefs()
    onFlightsChanged: storePrefs()
    onBoatsChanged: storePrefs()
    onDropsChanged: storePrefs()
    readonly property var knownFlights: charData && charData.flights ? charData.flights : []

    // speed: your mount's, as the game reported it while you rode, or one you pick
    property bool autoSpeed: prefs && prefs.autoSpeed !== undefined ? prefs.autoSpeed : true
    onAutoSpeedChanged: storePrefs()
    readonly property real mountSpeed: charData && charData.speed && charData.speed.mount ? charData.speed.mount : 0
    readonly property bool usingGameSpeed: autoSpeed && mountSpeed > 0
    readonly property real yps: usingGameSpeed ? mountSpeed : (T.speeds[speed] || T.speeds[2]).yps
    function pctOf(yd) { return Math.round((yd / 7 - 1) * 100) }
    readonly property string speedName: usingGameSpeed ? "your mount (" + pctOf(mountSpeed) + "%)"
                                        : speed === 0 ? "foot" : "a " + (T.speeds[speed] || T.speeds[2]).name
    readonly property string speedText: mountSpeed > 0
        ? "Your mount: " + mountSpeed.toFixed(1) + " yards a second (" + pctOf(mountSpeed) + "% faster than running), read in game while you rode."
        : "Ride a mount in game, then /reload, and routes use its speed."

    // keeping away from danger (off by default): zones far above your level, the other faction's towns
    property bool avoidDanger: prefs && prefs.avoidDanger === true
    onAvoidDangerChanged: storePrefs()

    // the hearthstone: where it takes you and when it's ready (from the addon), used where it's quicker
    property bool useHearth: prefs && prefs.useHearth !== undefined ? prefs.useHearth : true
    onUseHearthChanged: storePrefs()
    readonly property var hearth: charData && charData.hearth ? charData.hearth : null
    readonly property string hearthText: {
        var h = hearth
        if (!h) return "No hearthstone noted for " + (charData ? charData.name : "this character") + " yet: /reload in game."
        if (h.have === false) return "No hearthstone in your bags."
        if (h.u === null || h.u === undefined)
            return "It goes to " + h.name + ", which the map can't place yet: bind there or use it once with the addon on, then /reload."
        var left = (h.ready || 0) - now
        return "It goes to " + h.name + (h.exact ? "" : " (a guess from the name until you bind or use it with the addon on)") +
               (left > 60 ? ", ready in " + R.fmtShort(left) : ", ready") + "."
    }

    // the flight paths this character hasn't got: stops of their own, if you want to pick them up
    property bool collectFlights: prefs && prefs.collectFlights === true
    onCollectFlightsChanged: storePrefs()
    readonly property var missingFlights: {
        var out = []
        var fl = gameState && gameState.places && gameState.places.flights ? gameState.places.flights : []
        var fac = charData ? ({ Alliance: 1, Horde: 2 })[charData.faction] : null
        if (!fac || !hasGeometry || !knownFlights.length) return out
        var known = {}
        for (var i = 0; i < knownFlights.length; i++) known[knownFlights[i]] = true
        var cls = charData ? charData["class"] : null
        for (var j = 0; j < fl.length; j++) {
            var f = fl[j]
            if (known[f.id] || (f.faction !== fac && f.faction !== 3 && f.faction !== 0)) continue
            if (f["class"] && f["class"] !== cls) continue
            var z = G.zoneAt(gameState, f.u, f.v)
            if (!z) continue
            var m = gameState.maps[z.map]
            out.push({ kind: "flightpath", id: f.id, map: z.map, x: Math.round(z.x * 10000) / 10000, y: Math.round(z.y * 10000) / 10000,
                       u: f.u, v: f.v, cont: m ? m.cont : null, title: "Flight path: " + f.name })
        }
        return out
    }
    readonly property string collectText: {
        if (!charData) return ""
        if (!knownFlights.length) return "Open any flight master's map in game and /reload first, so the map knows which you have."
        if (!missingFlights.length) return "You have every flight path your faction can take."
        return missingFlights.length + " to pick up: each is a stop of its own, and the route still only flies the ones you have."
    }

    // times learned from your runs: with live position on, each leg you travel is timed and set against
    // its estimate (on the ground only: flights, boats and hearthstones run to a timetable)
    property var learned: prefs && prefs.learned ? prefs.learned : ({ f: 1, n: 0 })
    readonly property real pace: learned.n >= 3 ? learned.f : 1
    function resetPace() { learned = { f: 1, n: 0 }; storePrefs() }
    readonly property string paceText: {
        var n = learned.n || 0
        if (!n) return "With live position on, the map times each leg you travel and tunes these times to your pace."
        var pct = Math.round((learned.f - 1) * 100)
        var how = pct === 0 ? "as estimated" : Math.abs(pct) + "% " + (pct > 0 ? "slower" : "quicker") + " than estimated"
        if (n < 3) return "Timing your runs: " + n + " of 3 legs so far (you're " + how + ")."
        return "Times tuned to your pace: on the ground you're " + how + " (" + n + " legs timed)."
    }
    property var runTrack: null           // { id: route, next: stop expected, at: ms the last one was reached, last: ms of the last fix, gap }
    function trackRun() {
        if (!route || !route.stops || !route.stops.length || !me || !me.live) return
        var nowMs = Date.now()
        var t = runTrack && runTrack.id === route.id ? Object.assign({}, runTrack) : { id: route.id, next: 0, at: 0, last: nowMs, gap: false }
        if (nowMs - t.last > 60000) t.gap = true          // (no live position for a minute: this leg doesn't count)
        t.last = nowMs
        var k = kOf(me.cont)
        for (var i = t.next; i < Math.min(route.stops.length, t.next + 4); i++) {
            var s = route.stops[i]
            if (s.cont !== me.cont) continue
            var dx = (s.u - me.u) * k[0], dy = (s.v - me.v) * k[1]
            var reach = s.kind === "explore" ? 60 : 20
            if (dx * dx + dy * dy <= reach * reach) {
                if (i === t.next && t.at && !t.gap) learnLeg(i, (nowMs - t.at) / 1000)
                t = { id: t.id, next: i + 1, at: nowMs, last: nowMs, gap: false }
                break
            }
        }
        runTrack = t
    }
    function learnLeg(i, secs) {
        if (!route || !route.legs) return            // (straight lines: no ground times to set it against)
        var leg = null
        for (var j = 0; j < route.legs.length; j++) if (route.legs[j].stop === i) { leg = route.legs[j]; break }
        if (!leg) return
        var ground = (leg.walk || 0) + (leg.swim || 0)
        if ((leg.fly || 0) + (leg.boat || 0) + (leg.hearth || 0) > 0 || ground < 20) return
        var r = secs / ground
        if (r < 0.5 || r > 2.5) return               // (a stop on the way, a fight, the wrong way: not a pace)
        var n = learned.n || 0
        var f = n ? learned.f + (r - learned.f) * 0.25 : r
        learned = { f: Math.round(f * 1000) / 1000, n: n + 1 }
        storePrefs()
    }
    // the route's times with your pace in them: { eta: { stop: seconds }, seconds, totals }
    readonly property var timing: {
        var out = { eta: ({}), seconds: 0, totals: route ? route.totals : null }
        if (!route || !route.stops) return out
        var f = pace
        if (route.ground && route.legs) {
            var t = 0, walk = 0, swim = 0
            for (var i = 0; i < route.legs.length; i++) {
                var leg = route.legs[i]
                walk += (leg.walk || 0) * f
                swim += (leg.swim || 0) * f
                t += ((leg.walk || 0) + (leg.swim || 0)) * f + (leg.fly || 0) + (leg.boat || 0) + (leg.hearth || 0)
                if (leg.stop !== null && leg.stop !== undefined) out.eta[leg.stop] = Math.round(t)
            }
            out.seconds = Math.round(t)
            out.totals = Object.assign({}, route.totals, { seconds: out.seconds, walk: Math.round(walk), swim: Math.round(swim) })
            return out
        }
        var times = R.straightTimes(route.start, route.stops, kOf, (route.yps || yps) / f)
        for (var k = 0; k < route.stops.length; k++) out.eta[k] = times.eta[k]
        out.seconds = times.seconds
        out.totals = times
        return out
    }
    readonly property string groundText: {
        var st = ground && ground.status ? ground.status : {}
        if (groundReady) return ""
        if (st.status === "working") return "Reading the ground from the game's files (a few minutes, once). Until then routes are straight lines."
        if (st.status === "failed") return "Couldn't read the ground: " + (st.message || "?") + ". Routes are straight lines; the Setup tab tries again."
        return "The ground isn't read yet: it starts by itself (or Setup tab: Read it now). Until then routes are straight lines."
    }
    readonly property string flightsText: {
        if (flights === "known" && !knownFlights.length)
            return "No flight paths noted for " + (charData ? charData.name : "this character") + " yet: open any flight master's map in game, then /reload."
        if (flights === "known") return knownFlights.length + " flight paths known."
        return ""
    }

    // the planner runs outside (shell.qml: `tabaf route`); its job comes back here
    signal routeRequested(var req)
    property var routeJob: null           // { req, running, progress, result, error }
    property real appliedJob: prefs && prefs.appliedJob ? prefs.appliedJob : 0
    property string planNote: ""          // why the last plan fell back to straight lines
    readonly property bool planning: !!(routeJob && routeJob.running)
    onRouteJobChanged: applyJob()

    function beginPickStart() { startMode = "pick"; mapView.picking = true }
    function startPoint() {
        if (startMode === "pick" && pickedStart) return pickedStart
        if (startMode === "me" && hasPos) return { u: me.u, v: me.v, cont: me.cont || G.contAt(gameState, me.u, me.v) }
        return null
    }
    function kOf(cont) {
        var k = gameState && gameState.yardsPerUnit ? gameState.yardsPerUnit[String(cont)] : null
        return k || [36, 36]
    }
    readonly property var candidates: {
        var out = []
        if (!world || !world.zones || !hasGeometry) return out
        var done = charData && charData.done ? charData.done : {}
        for (var id in selected) {
            var z = world.zones[id]
            if (!z) continue
            var m = gameState.maps[id]
            var r = G.rect(gameState, id)
            if (!r || !m) continue
            var d = {}
            var dl = done[id] || []
            for (var i = 0; i < dl.length; i++) d[dl[i]] = true
            for (var j = 0; j < z.pieces.length; j++) {
                var p = z.pieces[j]
                if (d[p.key] || p.x === null) continue
                out.push({ kind: "explore", key: p.key, map: +id, x: p.x, y: p.y,
                           u: r[0] + p.x * (r[1] - r[0]), v: r[2] + p.y * (r[3] - r[2]), cont: m.cont,
                           title: (p.name || "Unexplored") + " (" + m.name + ")" })
            }
        }
        return out
    }
    readonly property int plannable: candidates.length + manualPlaced.length + (collectFlights ? missingFlights.length : 0)
    function routeStops() {
        var stops = candidates.slice()
        if (collectFlights) stops = stops.concat(missingFlights)
        for (var i = 0; i < manualPlaced.length; i++) {
            var m = manualPlaced[i]
            stops.push({ kind: "manual", map: m.map, x: m.x, y: m.y, u: m.u, v: m.v, cont: m.cont,
                         title: (m.title || "Waypoint") + " (" + m.zone + ")" })
        }
        return stops
    }
    function planRoute() { planStops(routeStops(), startPoint()) }
    function planStops(stops, start) {
        if (!stops.length) return
        planNote = ""
        if (useGround && groundReady) {
            routeRequested({
                id: Date.now(), start: start, stops: stops,
                options: { speed: yps, flights: flights, known: knownFlights, boats: boats, drops: drops,
                           faction: charData ? charData.faction : null, "class": charData ? charData["class"] : null,
                           useHearth: useHearth, hearth: hearth, now: Date.now() / 1000,
                           avoid: avoidDanger, level: charData ? charData.level : null },
            })
            return
        }
        setRoute(straightRoute(start, stops, 0))
    }
    function straightRoute(start, stops, id) {
        var plan = R.plan(start, stops, kOf)
        var times = R.straightTimes(start, plan.stops, kOf, yps)
        var out = []
        for (var i = 0; i < plan.stops.length; i++) out.push(Object.assign({}, plan.stops[i], { eta: times.eta[i] }))
        return { id: id || Date.now(), ground: false, start: start, stops: out, legs: null, speed: speed,
                 yps: yps, speedName: speedName, totals: times, warnings: [] }
    }
    function applyJob() {
        var j = routeJob
        if (!j || j.running || !j.req || j.req.id === appliedJob) return
        appliedJob = j.req.id
        var r = j.result
        if (r && r.ok) {
            var stops = []
            for (var i = 0; i < r.order.length; i++) stops.push(Object.assign({}, j.req.stops[r.order[i]], { eta: r.eta[i] }))
            setRoute({ id: j.req.id, ground: true, start: j.req.start, stops: stops, legs: r.legs, totals: r.totals,
                       warnings: r.warnings || [], speed: speed, yps: j.req.options.speed, speedName: speedName, options: j.req.options })
        } else {
            planNote = "Couldn't plan over the ground (" + ((r && r.error) || j.error || "the planner stopped") + "): straight lines instead."
            setRoute(straightRoute(j.req.start, j.req.stops, j.req.id))
        }
    }
    function setRoute(rt) {
        route = rt
        copied = false
        storePrefs()
        var start = rt.start, first = rt.stops[0]
        if (start && first) {
            mapView.fitRect([Math.min(start.u, first.u) - 10, Math.max(start.u, first.u) + 10,
                             Math.min(start.v, first.v) - 10, Math.max(start.v, first.v) + 10], 1.6)
        }
    }
    function clearRoute() { route = null; copied = false; planNote = ""; storePrefs() }
    function removeStop(i) {
        if (!route) return
        var stops = route.stops.slice()
        stops.splice(i, 1)
        if (!stops.length) { clearRoute(); return }
        if (route.ground) { planStops(stops, route.start); return }     // (planned again: its paths ran through it)
        route = straightRoute(route.start, stops, route.id)
        storePrefs()
    }
    function flyToStop(i) {
        var p = route && route.stops[i]
        if (p) mapView.flyTo(p.u, p.v, Math.max(mapView.s, mapView.fitScale * 7))
    }
    // the stop list: each stop with its arrival time, and the flights and boats on the way to it
    readonly property var routeRows: {
        var out = []
        if (!route || !route.stops) return out
        if (route.ground && route.legs) {
            for (var i = 0; i < route.legs.length; i++) {
                var leg = route.legs[i]
                var segs = leg.segments || []
                for (var j = 0; j < segs.length; j++) {
                    var sg = segs[j]
                    if (sg.kind === "fly") out.push({ type: "fly", text: "Fly: " + (sg.from || "?") + " → " + (sg.to || "?"), secs: sg.seconds, at: sg.at })
                    else if (sg.kind === "boat") out.push({ type: "boat", text: (sg.vehicle === "zeppelin" ? "Zeppelin: " : "Boat: ") + (sg.route || ""), secs: sg.seconds, at: sg.at })
                    else if (sg.kind === "hearth") out.push({ type: "hearth", text: "Hearthstone to " + (sg.name || "your inn") + (sg.wait >= 60 ? " (wait " + R.fmtShort(sg.wait) + " for it)" : ""), secs: sg.seconds, at: sg.to })
                    else if (sg.kind === "gap") out.push({ type: "boat", text: "Over to the other continent (not timed)", secs: 0 })
                }
                if (leg.stop !== null && leg.stop !== undefined && route.stops[leg.stop])
                    out.push({ type: "stop", index: leg.stop, stop: route.stops[leg.stop], ground: leg.ground, eta: timing.eta[leg.stop] })
            }
            return out
        }
        for (var k = 0; k < route.stops.length; k++) {
            if (k > 0 && route.stops[k].cont !== route.stops[k - 1].cont)
                out.push({ type: "boat", text: "Boat or zeppelin to " + contName(route.stops[k].cont), secs: R.BOAT_SECONDS })
            out.push({ type: "stop", index: k, stop: route.stops[k], ground: false, eta: timing.eta[k] })
        }
        return out
    }
    readonly property string routeSummary: {
        if (!route) return ""
        var n = route.stops.length
        var how = route.ground ? "" : " (as the crow flies)"
        var name = route.speedName || ((route.speed !== undefined ? route.speed : speed) === 0 ? "foot" : "a " + (T.speeds[route.speed !== undefined ? route.speed : speed] || T.speeds[2]).name)
        var t = timing.seconds || 0
        return n + (n === 1 ? " stop" : " stops") + " · " + (t < 60 ? "under a minute" : "about " + R.fmtTime(t)) + " on " + name + how
    }
    readonly property string routeBreakdown: route ? R.breakdown(timing.totals, route.speedName ? (route.speedName === "foot" ? 0 : 1) : (route.speed !== undefined ? route.speed : speed)) : ""
    readonly property var gameStops: R.gameStops(route)
    readonly property string routeTimeShort: route && route.totals ? R.fmtShort(timing.seconds) : ""
    function copyRoute() {
        if (!route) return
        copyRequested(R.wayLines(gameStops))
        copied = true
    }

    // ------------------------------------------------------------------ remembering choices
    property bool loadingPrefs: true
    Component.onCompleted: {
        loadingPrefs = false
        if (prefs && prefs.view && prefs.view.s) {
            mapView.fitted = true
            Qt.callLater(function () { mapView.cx = prefs.view.cx; mapView.cy = prefs.view.cy; mapView.s = prefs.view.s })
        }
        if (prefs && prefs.layers) {
            var l = prefs.layers
            for (var k in l) if (mapView[k] !== undefined) mapView[k] = l[k]
        }
        applyJob()          // (a plan that finished while the window was hidden)
    }
    Component.onDestruction: writePrefs()
    function storePrefs() { if (!loadingPrefs) prefTimer.restart() }
    Timer { id: prefTimer; interval: 700; onTriggered: app.writePrefs() }
    function writePrefs() {
        savePrefs({
            char: chosenChar, selected: selected, manual: manual, pins: pins, pinsInGame: pinsInGame, startMode: startMode, pickedStart: pickedStart,
            speed: speed, autoSpeed: autoSpeed, useHearth: useHearth, collectFlights: collectFlights, learned: learned,
            avoidDanger: avoidDanger, zoneOrder: zoneOrder,
            route: route, showFinished: showFinished, appliedJob: appliedJob, live: liveOn,
            useGround: useGround, flights: flights, boats: boats, drops: drops, panelOpen: panelOpen,
            view: { cx: mapView.cx, cy: mapView.cy, s: mapView.s },
            layers: { showShade: mapView.showShade, showExplore: mapView.showExplore, showDungeons: mapView.showDungeons,
                      showFlights: mapView.showFlights, showBoats: mapView.showBoats, showTomTom: mapView.showTomTom,
                      showLabels: mapView.showLabels, showMinimap: mapView.showMinimap, showGround: mapView.showGround,
                      showDanger: mapView.showDanger,
                      miniStrength: mapView.miniStrength, miniFrom: mapView.miniFrom, miniMost: mapView.miniMost },
        })
    }

    Keys.onEscapePressed: {
        if (app.searchText !== "") { app.searchText = ""; searchField.text = "" }
        else if (menu.visible) menu.visible = false
        else if (mapView.picking) mapView.picking = false
    }

    // ------------------------------------------------------------------ layout
    Rectangle { anchors.fill: parent; color: T.panelSolid }

    MapView {
        id: mapView
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.right: sidebar.left
        world: app.world
        minimap: app.minimap
        st: app.gameState
        dataUrl: app.dataUrl
        charData: app.charData
        charKey: app.charKey
        route: app.route
        gameStops: app.gameStops
        ground: app.ground
        manualStops: app.manualPlaced
        pins: app.pinsPlaced
        startPoint: app.startMode === "pick" ? app.pickedStart : (app.startMode === "me" && app.hasPos ? { u: app.me.u, v: app.me.v } : null)
        me: app.me
        fontFamily: app.fontFamily
        onCxChanged: app.storePrefs()
        onSChanged: app.storePrefs()
        onShowShadeChanged: app.storePrefs()
        onShowExploreChanged: app.storePrefs()
        onShowDungeonsChanged: app.storePrefs()
        onShowFlightsChanged: app.storePrefs()
        onShowBoatsChanged: app.storePrefs()
        onShowTomTomChanged: app.storePrefs()
        onShowLabelsChanged: app.storePrefs()
        onShowMinimapChanged: app.storePrefs()
        onShowGroundChanged: app.storePrefs()
        onShowDangerChanged: app.storePrefs()
        onPanelKey: app.panelOpen = !app.panelOpen
        onMiniStrengthChanged: app.storePrefs()
        onMiniFromChanged: app.storePrefs()
        onMiniMostChanged: app.storePrefs()
        onHovered: (info) => app.hover = info
        onTipRequested: (text, sx, sy) => { tip.text = text; tip.ax = sx; tip.ay = sy; tip.visible = true }
        onTipHidden: tip.visible = false
        onClickedAt: (u, v, mods) => {
            menu.visible = false
            if (picking) {
                picking = false
                app.pickedStart = { u: u, v: v, cont: G.contAt(app.gameState, u, v) }
                app.storePrefs()
            } else if (mods & Qt.ShiftModifier) {
                app.addHere(u, v)
            }
        }
        onContextRequested: (u, v, sx, sy) => {
            menu.u = u; menu.v = v
            menu.zone = G.zoneAt(app.gameState, u, v)
            menu.x = Math.min(sx + 4, mapView.width - menu.width - 4)
            menu.y = Math.min(sy + 4, mapView.height - menu.height - 4)
            menu.visible = true
        }
    }
    property var hover: null
    function addHere(u, v) {
        var z = G.zoneAt(gameState, u, v)
        if (!z) return
        addManual(z.map, Math.round(z.x * 10000) / 10000, Math.round(z.y * 10000) / 10000, "")
    }

    // the panel, open or folded to a slim rail (P)
    property bool panelOpen: prefs && prefs.panelOpen !== undefined ? prefs.panelOpen : true
    onPanelOpenChanged: storePrefs()

    // map buttons
    Row {
        anchors.left: mapView.left
        anchors.top: mapView.top
        anchors.margins: 12
        spacing: 6
        WButton { text: "World"; fontFamily: app.fontFamily; onClicked: mapView.fit() }
        WButton { text: "Find me"; fontFamily: app.fontFamily; enabled: app.hasPos; onClicked: mapView.findMe() }
        WField {
            id: searchField
            width: 240
            implicitHeight: 28
            fontFamily: app.fontFamily
            placeholder: "Search: zone, place, flight master…"
            onTextChanged: app.searchText = text
            onAccepted: if (app.searchResults.length) app.goTo(app.searchResults[0])
            onEscaped: { text = ""; app.searchText = "" }
        }
        WButton {
            visible: app.liveOn
            text: app.follow ? "Following" : "Follow"
            checked: app.follow
            enabled: !!app.liveWhere
            fontFamily: app.fontFamily
            onClicked: { app.follow = !app.follow; if (app.follow && app.me) mapView.flyTo(app.me.u, app.me.v, Math.max(mapView.s, mapView.fitScale * 8)) }
        }
        WButton { text: "+"; implicitWidth: 28; onClicked: mapView.zoomAt(1.6, mapView.width / 2, mapView.height / 2, true) }
        WButton { text: "−"; implicitWidth: 28; onClicked: mapView.zoomAt(1 / 1.6, mapView.width / 2, mapView.height / 2, true) }
    }

    // a note when there's nothing to go on yet
    Rectangle {
        anchors.horizontalCenter: mapView.horizontalCenter
        anchors.top: mapView.top
        anchors.topMargin: 54
        width: Math.min(mapView.width - 40, noteText.implicitWidth + 30)
        height: noteText.implicitHeight + 18 + (setupNow.visible ? setupNow.height + 10 : 0)
        radius: 5
        color: "#e81a120a"
        border.color: T.borderHi
        visible: noteText.text !== ""
        WButton {
            id: setupNow
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 10
            visible: !app.world && !app.jobRunning
            primary: true
            text: "Set up"
            fontFamily: app.fontFamily
            onClicked: app.runSetup("")
        }
        Text {
            id: noteText
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: parent.top
            anchors.topMargin: 9
            width: Math.min(implicitWidth, mapView.width - 70)
            wrapMode: Text.WordWrap
            horizontalAlignment: Text.AlignHCenter
            color: T.text
            font.pixelSize: 13
            font.family: app.fontFamily
            text: {
                if (!app.world && app.jobRunning && app.job.kind === "setup") return "Setting up… (the Setup tab shows how it's going)"
                if (!app.world) return "No map yet. Press Set up: it finds the game and OpenMap and builds the map (a few minutes the first time)."
                if (app.rebuilding) return "OpenMap was updated: making the map again from OpenMap " + app.rebuilding + "…"
                if (!app.hasGeometry) return "Showing OpenMap's world. Start the game with the There and Back Again Forever addon enabled and type /reload once:\nthen your explored areas, the places left to explore and your position appear here."
                if (mapView.picking) return "Click where the route should start (Esc to cancel)."
                return ""
            }
        }
    }

    // where the cursor is, as TomTom would write it
    Rectangle {
        anchors.left: mapView.left
        anchors.bottom: mapView.bottom
        anchors.margins: 12
        height: 26
        width: statusText.implicitWidth + 20
        radius: 4
        color: "#d0140e08"
        border.color: T.border
        visible: statusText.text !== ""
        Text {
            id: statusText
            anchors.centerIn: parent
            color: T.text
            font.pixelSize: 12
            font.family: app.fontFamily
            text: {
                var h = app.hover
                if (!h || !h.zone) return ""
                return h.zone.name + "   " + G.fmtCoord(h.zone.x) + ", " + G.fmtCoord(h.zone.y)
            }
        }
    }
    Text {
        anchors.right: mapView.right
        anchors.bottom: mapView.bottom
        anchors.margins: 14
        text: "Drag to pan · scroll to zoom · right-click to add a waypoint · Shift+click adds one too · P: panel"
        color: "#c8f1e4c3"
        style: Text.Outline
        styleColor: "#a0000000"
        font.pixelSize: 11
    }

    Sidebar {
        id: sidebar
        app: app
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        open: app.panelOpen
        width: open ? 372 : 46
        Behavior on width { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
    }

    // search results, under the search box
    Rectangle {
        id: results
        visible: app.searchText.trim().length >= 2
        x: searchField.mapToItem(app, 0, 0).x
        y: searchField.mapToItem(app, 0, 0).y + searchField.height + 4
        width: 300
        height: resCol.implicitHeight + 8
        radius: 4
        color: T.panelSolid
        border.color: T.borderHi
        z: 12
        Column {
            id: resCol
            x: 4; y: 4
            width: parent.width - 8
            Text {
                visible: app.searchResults.length === 0
                width: parent.width
                leftPadding: 6
                topPadding: 3
                bottomPadding: 3
                text: "Nothing called that."
                color: T.faint
                font.pixelSize: 12
            }
            Repeater {
                model: app.searchResults
                delegate: Rectangle {
                    required property var modelData
                    width: resCol.width
                    height: 26
                    radius: 3
                    color: rma.containsMouse ? "#3a2a16" : "transparent"
                    Text {
                        x: 6
                        width: parent.width - kindText.implicitWidth - 18
                        anchors.verticalCenter: parent.verticalCenter
                        text: parent.modelData.name
                        color: T.text
                        font.pixelSize: 12
                        font.family: app.fontFamily
                        elide: Text.ElideRight
                    }
                    Text {
                        id: kindText
                        anchors.right: parent.right
                        anchors.rightMargin: 6
                        anchors.verticalCenter: parent.verticalCenter
                        text: parent.modelData.kind
                        color: T.muted
                        font.pixelSize: 11
                    }
                    MouseArea { id: rma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: app.goTo(parent.modelData) }
                }
            }
        }
    }

    // the right-click menu
    Rectangle {
        id: menu
        property real u: 0
        property real v: 0
        property var zone: null
        property bool pinning: false        // typing a pin's note
        onVisibleChanged: if (!visible) pinning = false
        visible: false
        width: 240
        height: menuCol.implicitHeight + 12
        radius: 4
        color: T.panelSolid
        border.color: T.borderHi
        z: 10
        Column {
            id: menuCol
            x: 6; y: 6
            width: parent.width - 12
            Text {
                width: parent.width
                text: menu.zone ? menu.zone.name + "  " + G.fmtCoord(menu.zone.x) + ", " + G.fmtCoord(menu.zone.y) : "Open sea"
                color: T.gold
                font.pixelSize: 12
                font.family: app.fontFamily
                elide: Text.ElideRight
                bottomPadding: 4
            }
            Repeater {
                model: [
                    { label: "Add a waypoint here", act: "add", need: true },
                    { label: "Pin a note here", act: "pin", need: true },
                    { label: "Plan a route for this zone", act: "plan", need: true },
                    { label: "Start the route here", act: "start", need: false },
                    { label: "Copy /way for this spot", act: "copy", need: true },
                    { label: "Zoom to this zone", act: "zone", need: true },
                ]
                delegate: Rectangle {
                    required property var modelData
                    width: menuCol.width
                    height: 24
                    radius: 3
                    enabled: (!modelData.need || !!menu.zone) && (modelData.act !== "plan" || app.canPlanZone(menu.zone))
                    visible: !menu.pinning
                    opacity: enabled ? 1 : 0.4
                    color: ima.containsMouse ? "#3a2a16" : "transparent"
                    Text { x: 8; anchors.verticalCenter: parent.verticalCenter; text: parent.modelData.label; color: T.text; font.pixelSize: 12 }
                    MouseArea {
                        id: ima
                        anchors.fill: parent
                        hoverEnabled: true
                        onClicked: {
                            var z = menu.zone
                            var act = parent.modelData.act
                            if (act === "pin") {
                                menu.pinning = true
                                pinNote.text = ""
                                pinNote.focusInput()
                                return
                            }
                            menu.visible = false
                            if (act === "plan" && z) app.planZone(z.map)
                            else if (act === "add" && z) app.addManual(z.map, Math.round(z.x * 10000) / 10000, Math.round(z.y * 10000) / 10000, "")
                            else if (act === "start") { app.pickedStart = { u: menu.u, v: menu.v, cont: G.contAt(app.gameState, menu.u, menu.v) }; app.startMode = "pick" }
                            else if (act === "copy" && z) app.copyRequested("/way #" + z.map + " " + (z.x * 100).toFixed(2) + " " + (z.y * 100).toFixed(2) + " " + z.name)
                            else if (act === "zone" && z) mapView.fitZone(z.map)
                        }
                    }
                }
            }
            WField {
                id: pinNote
                visible: menu.pinning
                width: menuCol.width
                placeholder: "The note (Enter to pin it)"
                onAccepted: {
                    var z = menu.zone
                    if (z) app.addPin(z.map, Math.round(z.x * 10000) / 10000, Math.round(z.y * 10000) / 10000, text)
                    menu.visible = false
                }
                onEscaped: menu.visible = false
            }
        }
    }

    // tooltips for the map's pins
    Rectangle {
        id: tip
        property string text: ""
        property real ax: 0
        property real ay: 0
        visible: false
        z: 11
        x: Math.min(mapView.x + ax + 14, mapView.x + mapView.width - width - 6)
        y: Math.max(6, mapView.y + ay - height - 10)
        width: tipText.implicitWidth + 16
        height: tipText.implicitHeight + 10
        radius: 4
        color: "#f0100b06"
        border.color: T.borderHi
        Text { id: tipText; anchors.centerIn: parent; text: tip.text; color: T.text; font.pixelSize: 12; font.family: app.fontFamily; lineHeight: 1.1 }
    }
}
