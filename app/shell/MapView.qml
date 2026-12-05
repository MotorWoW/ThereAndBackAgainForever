import QtQuick
import QtQuick.Shapes
import "theme.js" as T
import "geo.js" as G

// The stitched world map, layered as OpenMap's Stitch.lua draws it (simplified): the sea, the world
// and continent art crossfading as you zoom, OpenMap's baked zones, the shade over what you haven't
// explored, then places to explore, dungeons, flight masters, TomTom, your route and you.
// Coordinates are world units (Azeroth's map art px); (cx, cy) is the view's centre, s its scale.
Item {
    id: map
    clip: true
    focus: true

    property var world: null          // world.json
    property var minimap: null        // minimap.json (tabaf minimap)
    property var st: null             // state.json
    property string dataUrl: ""       // file URL of the data folder, ending in /
    property var charData: null       // the chosen character in state.json
    property string charKey: ""
    property var route: null          // { stops: [...], start: {...}, legs, ground } as planned
    property var me: null             // where you are: { u, v, facing, live } (live, or your last /reload)
    property var gameStops: []        // the route's waypoints for the game (turn points, flights, boats, stops)
    property var ground: null         // state.json's terrain: where each continent's walkable-ground picture sits
    property var manualStops: []      // waypoints added by hand, not yet in a route
    property var pins: []             // pins: notes on the map ({ u, v, title, zone, x, y })
    property var flash: null          // a spot to point out for a moment (search): { u, v, at }
    onFlashChanged: if (flash) flashTimer.restart()
    Timer { id: flashTimer; interval: 2800; onTriggered: map.flash = null }
    property var startPoint: null     // a picked start {u, v}
    property string fontFamily: ""
    property bool picking: false      // picking a start on the map
    property bool animate: true       // smooth flights (off: jump)

    property bool showShade: true
    property bool showExplore: true
    property bool showDungeons: true
    property bool showFlights: false
    property bool showBoats: false
    property bool showTomTom: true
    property bool showLabels: true
    property bool showMinimap: true
    property bool showGround: false   // what routes can walk on, tinted
    property bool showDanger: false   // zones tinted by their levels against the character's (off by default)
    signal panelKey()
    property real miniStrength: 0.45  // OpenMap's "Minimap strength"
    property real miniFrom: 20        // ... "Minimap detail from zoom" (1: from the whole world)
    property real miniMost: 0.85      // ... "Minimap detail, most opacity"

    readonly property real worldW: st && st.world ? st.world.w : 1002
    readonly property real worldH: st && st.world ? st.world.h : 668
    property real cx: worldW / 2
    property real cy: worldH / 2
    property real s: 1
    readonly property real fitScale: Math.max(0.01, Math.min(width / worldW, height / worldH))
    readonly property real zoom: s / fitScale
    readonly property real k: 1 / s
    readonly property real vl: cx - width / 2 / s
    readonly property real vr: cx + width / 2 / s
    readonly property real vt: cy - height / 2 / s
    readonly property real vb: cy + height / 2 / s
    readonly property bool hasGeometry: !!(st && st.maps && Object.keys(st.maps).length > 2)

    signal hovered(var info)                       // {u, v, zone} or null
    signal contextRequested(real u, real v, real sx, real sy)
    signal clickedAt(real u, real v, int modifiers)
    signal tipRequested(string text, real sx, real sy)
    signal tipHidden()

    // ------------------------------------------------------------------ view
    property bool fitted: false
    onWidthChanged: if (!fitted && width > 0 && height > 0) { fit(); fitted = true }
    onHeightChanged: if (!fitted && width > 0 && height > 0) { fit(); fitted = true }

    // as deep as OpenMap's deepest zoom (48x the whole world), where the game's minimap carries the detail
    readonly property real dpr: Math.max(1, Screen.devicePixelRatio || 1)
    readonly property real maxZoom: 48
    function clampS(v) { return Math.max(fitScale * 0.85, Math.min(fitScale * maxZoom, v)) }
    function clampView() {
        cx = Math.max(-0.05 * worldW, Math.min(1.05 * worldW, cx))
        cy = Math.max(-0.05 * worldH, Math.min(1.05 * worldH, cy))
    }
    function fit() { anim.stop(); s = fitScale; cx = worldW / 2; cy = worldH / 2 }
    function screenToWorld(px, py) { return { u: cx + (px - width / 2) / s, v: cy + (py - height / 2) / s } }
    function worldToScreen(u, v) { return { x: (u - cx) * s + width / 2, y: (v - cy) * s + height / 2 } }
    function zoomAt(factor, px, py, animate) {
        var w = screenToWorld(px, py)
        var ns = clampS(s * factor)
        var ncx = w.u - (px - width / 2) / ns, ncy = w.v - (py - height / 2) / ns
        if (animate) flyTo(ncx, ncy, ns)
        else { anim.stop(); s = ns; cx = ncx; cy = ncy; clampView() }
    }
    function flyTo(u, v, scale) {
        anim.stop()
        if (!animate) {
            s = clampS(scale === undefined ? s : scale); cx = u; cy = v; clampView()
            return
        }
        animCx.to = u; animCy.to = v; animS.to = clampS(scale === undefined ? s : scale)
        anim.start()
    }
    function flyToZoom(u, v, z) { flyTo(u, v, Math.max(s, fitScale * z)) }
    function fitRect(r, pad) {
        if (!r) return
        var p = pad || 1.15
        var sc = Math.min(width / ((r[1] - r[0]) * p), height / ((r[3] - r[2]) * p))
        flyTo((r[0] + r[1]) / 2, (r[2] + r[3]) / 2, sc)
    }
    function fitZone(mapID) { fitRect(G.rect(st, mapID)) }
    function findMe() {
        var p = me
        if (p && p.u !== null && p.u !== undefined) flyTo(p.u, p.v, Math.max(s, fitScale * 6))
    }
    // keep a point in the middle, gliding (following you live)
    function centerOn(u, v) {
        if (mouse.pressed) return
        flyTo(u, v)
    }
    function showTip(text, item) {
        var p = item.mapToItem(map, 0, 0)
        tipRequested(text, p.x, p.y)
    }
    function hideTip(item) { tipHidden() }

    ParallelAnimation {
        id: anim
        NumberAnimation { id: animCx; target: map; property: "cx"; duration: 420; easing.type: Easing.InOutCubic }
        NumberAnimation { id: animCy; target: map; property: "cy"; duration: 420; easing.type: Easing.InOutCubic }
        NumberAnimation { id: animS; target: map; property: "s"; duration: 420; easing.type: Easing.InOutCubic }
    }

    Keys.onPressed: (e) => {
        var step = 80 / s
        if (e.key === Qt.Key_Plus || e.key === Qt.Key_Equal) zoomAt(1.5, width / 2, height / 2, true)
        else if (e.key === Qt.Key_Minus) zoomAt(1 / 1.5, width / 2, height / 2, true)
        else if (e.key === Qt.Key_Left) flyTo(cx - step, cy)
        else if (e.key === Qt.Key_Right) flyTo(cx + step, cy)
        else if (e.key === Qt.Key_Up) flyTo(cx, cy - step)
        else if (e.key === Qt.Key_Down) flyTo(cx, cy + step)
        else if (e.key === Qt.Key_Home) { fit() }
        else if (e.key === Qt.Key_F) findMe()
        else if (e.key === Qt.Key_P) panelKey()
        else return
        e.accepted = true
    }

    // ------------------------------------------------------------------ fades (OpenMap's zooms)
    readonly property real contIn: G.smooth(1.3, 1.7, zoom)
    readonly property real worldLand: 1 - G.smooth(1.7, 2.2, zoom)
    readonly property real worldSea: 1 - G.smooth(4, 7, zoom)
    readonly property real worldCoast: 1 - G.smooth(3, 5, zoom)
    readonly property real contLand: contIn * (1 - 0.92 * G.smooth(4, 7, zoom))
    readonly property real contSea: contIn * (1 - G.smooth(3, 5, zoom))
    readonly property real detail: {
        var hint = 0.3 * G.smooth(1.8, 3, zoom)
        var d = hint + (1 - hint) * G.smooth(3, 4.5, zoom)
        return 1 - (1 - d) * (1 - d)
    }
    readonly property real landLabels: 1 - G.smooth(3, 4, zoom)
    readonly property real seaLabels: 1 - G.smooth(3.5, 5, zoom)
    // the minimap up close (OpenMap's Close.lua: 45% from 20x, toward 85% by 48x; at most half over a
    // city's own map, none over Ironforge and Undercity, where the minimap is the surface above them)
    readonly property real miniMix: {
        if (!showMinimap || !minimap) return 0
        var k = miniFrom / 20
        var mix = Math.min(miniStrength, miniMost) * (miniFrom <= 1 ? 1 : G.smooth(20 * k, 34 * k, zoom))
        if (miniStrength > 0) mix = mix + (miniMost - mix) * G.smooth(30 * Math.max(1, k), 48 * Math.max(1, k), zoom)
        if (mix < 0.004) return 0
        var z = G.zoneAt(st, cx, cy)
        if (z && (z.map === 1455 || z.map === 1458)) return 0
        if (z && G.isCity(z.name)) mix = Math.min(mix, 0.5)
        return mix
    }
    readonly property real closeIn: G.smooth(2.4, 3, zoom)      // pins for each place to explore
    readonly property real farOut: 1 - closeIn                   // ... and the zones' counts before that

    // ------------------------------------------------------------------ data for the layers
    function art(id, part) {
        var a = world && world.art && world.art[String(id)]
        return a && a[part] ? dataUrl + a[part] : ""
    }

    // the shade over each piece you haven't explored (OpenMap's MapFog shares)
    readonly property var fogItems: {
        var out = []
        if (!world || !world.fog || !hasGeometry) return out
        var explored = (charData && charData.fogExplored) || {}
        for (var id in world.fog) {
            var seen = {}
            var lst = explored[id] || []
            for (var i = 0; i < lst.length; i++) seen[lst[i]] = true
            var pieces = world.fog[id]
            for (var j = 0; j < pieces.length; j++) {
                if (seen[pieces[j].key]) continue
                var r = G.pieceRect(st, id, pieces[j].key)
                if (r) out.push({ src: dataUrl + pieces[j].file, x: r.x, y: r.y, w: r.w, h: r.h })
            }
        }
        return out
    }

    // places still to explore, per zone: outlines, pins, counts
    readonly property var exploreZones: {
        var out = []
        if (!world || !world.zones || !hasGeometry) return out
        var done = (charData && charData.done) || {}
        for (var id in world.zones) {
            var z = world.zones[id]
            var r = G.rect(st, id)
            if (!r) continue
            var doneSet = {}
            var d = done[id] || []
            for (var i = 0; i < d.length; i++) doneSet[d[i]] = true
            var loops = [], spots = [], left = 0
            for (var j = 0; j < z.pieces.length; j++) {
                var p = z.pieces[j]
                if (doneSet[p.key]) continue
                left++
                for (var l = 0; l < p.outline.length; l++) {
                    var pts = [], o = p.outline[l]
                    for (var q = 0; q + 1 < o.length; q += 2) pts.push(Qt.point(r[0] + o[q] * (r[1] - r[0]), r[2] + o[q + 1] * (r[3] - r[2])))
                    if (pts.length) pts.push(pts[0])
                    loops.push(pts)
                }
                if (p.x !== null) spots.push({ u: r[0] + p.x * (r[1] - r[0]), v: r[2] + p.y * (r[3] - r[2]), name: p.name || "?", zone: z.name, indoor: p.indoor })
            }
            var nm = (st.maps[id] && st.maps[id].name) || z.name || id
            out.push({ map: +id, name: nm, r: r, left: left, total: z.pieces.length, loops: loops, spots: spots,
                       cu: (r[0] + r[1]) / 2, cv: (r[2] + r[3]) / 2 })
        }
        return out
    }
    // danger: each zone's places tinted by how its levels look to this character, the other faction's
    // towns ringed (its flight masters) and its cities shaded
    readonly property int level: charData && charData.level ? charData.level : 0
    function zoneLevels(id) {
        var lv = world && world.zoneLevels ? world.zoneLevels[String(id)] : null
        if (lv) return lv
        var m = st && st.maps ? st.maps[String(id)] : null
        return m && m.levels ? m.levels : null
    }
    readonly property var dangerPaths: {
        var out = { red: [], orange: [], yellow: [], green: [], grey: [] }
        if (!showDanger || !level || !world || !world.zones || !hasGeometry) return out
        for (var id in world.zones) {
            var lv = zoneLevels(id)
            var cls = lv ? G.dangerOf(lv[0], lv[1], level) : ""
            var r = G.rect(st, id)
            if (!cls || !r) continue
            var pieces = world.zones[id].pieces
            for (var j = 0; j < pieces.length; j++) {
                var p = pieces[j]
                for (var l = 0; l < p.outline.length; l++) {
                    var pts = [], o = p.outline[l]
                    for (var q = 0; q + 1 < o.length; q += 2) pts.push(Qt.point(r[0] + o[q] * (r[1] - r[0]), r[2] + o[q + 1] * (r[3] - r[2])))
                    if (pts.length > 2) { pts.push(pts[0]); out[cls].push(pts) }
                }
            }
        }
        return out
    }
    readonly property var enemyTowns: {
        var out = []
        var other = charData ? ({ Alliance: 2, Horde: 1 })[charData.faction] : null
        var fl = st && st.places && st.places.flights ? st.places.flights : []
        if (!showDanger || !other) return out
        for (var i = 0; i < fl.length; i++) {
            var f = fl[i]
            if (f.faction !== other || f["class"]) continue
            var c = G.contAt(st, f.u, f.v)
            var k = st.yardsPerUnit && c ? st.yardsPerUnit[String(c)] : null
            k = k || [36, 36]
            out.push({ u: f.u, v: f.v, rx: 150 / k[0], ry: 150 / k[1], name: f.name })
        }
        return out
    }
    readonly property var enemyCities: {
        var out = []
        var other = charData ? ({ Alliance: "Horde", Horde: "Alliance" })[charData.faction] : null
        if (!showDanger || !other) return out
        var ids = G.CAPITALS[other]
        for (var i = 0; i < ids.length; i++) {
            var r = G.rect(st, ids[i])
            if (!r) continue
            var w = r[1] - r[0], h = r[3] - r[2]
            out.push({ x: r[0] + w / 4, y: r[2] + h / 4, w: w / 2, h: h / 2 })
        }
        return out
    }

    readonly property var allSpots: {
        var out = []
        for (var i = 0; i < exploreZones.length; i++) out = out.concat(exploreZones[i].spots)
        return out
    }

    readonly property var tomtomPins: {
        var out = []
        var lst = (st && st.tomtom) || []
        for (var i = 0; i < lst.length; i++) {
            var w = lst[i]
            if (w.u === null || w.u === undefined) continue
            if (w.char && charKey && w.char !== charKey) continue
            out.push(w)
        }
        return out
    }

    // the route's lines: a planned route's paths over the ground, its flights and its boats; a straight
    // route's lines, one per continent (the sea crossing between them isn't drawn)
    readonly property var routePaths: {
        var walk = [], fly = [], sail = [], rough = [], hearth = []
        if (!route || !route.stops || !route.stops.length) return { walk: walk, fly: fly, sail: sail, rough: rough, hearth: hearth }
        function line(path) {
            var out = []
            for (var i = 0; i < (path || []).length; i++) out.push(Qt.point(path[i][0], path[i][1]))
            return out
        }
        if (route.ground && route.legs) {
            for (var i = 0; i < route.legs.length; i++) {
                var segs = route.legs[i].segments || []
                for (var j = 0; j < segs.length; j++) {
                    var sg = segs[j]
                    var pts = line(sg.path)
                    if (pts.length < 2) continue
                    if (sg.kind === "fly") fly.push(pts)
                    else if (sg.kind === "boat") sail.push(pts)
                    else if (sg.kind === "hearth") hearth.push(pts)
                    else if (sg.ground === false) rough.push(pts)
                    else walk.push(pts)
                }
            }
            return { walk: walk, fly: fly, sail: sail, rough: rough, hearth: hearth }
        }
        var cur = [], cont = null
        if (route.start) { cur.push(Qt.point(route.start.u, route.start.v)); cont = route.start.cont }
        for (var k = 0; k < route.stops.length; k++) {
            var p = route.stops[k]
            if (cont !== null && p.cont !== cont) { if (cur.length > 1) rough.push(cur); cur = [] }
            cur.push(Qt.point(p.u, p.v))
            cont = p.cont
        }
        if (cur.length > 1) rough.push(cur)
        return { walk: walk, fly: fly, sail: sail, rough: rough, hearth: hearth }
    }
    readonly property var rideStops: {
        var out = []
        for (var i = 0; i < gameStops.length; i++) if (gameStops[i].kind && gameStops[i].kind !== "explore" && gameStops[i].kind !== "manual" && gameStops[i].kind !== "flightpath") out.push(gameStops[i])
        return out
    }
    readonly property var groundPics: {
        var out = []
        var c = ground && ground.ready && ground.continents ? ground.continents : {}
        for (var k in c) {
            var g = c[k]
            out.push({ x: Math.min(g.u0, g.u1), y: Math.min(g.v0, g.v1), w: Math.abs(g.u1 - g.u0), h: Math.abs(g.v1 - g.v0),
                       src: dataUrl + g.src + "?" + (ground.builtAt || 0) })
        }
        return out
    }

    readonly property var boatLines: {
        var out = []
        var lst = (st && st.places && st.places.transports) || []
        for (var i = 0; i < lst.length; i++) {
            var t = lst[i]
            if (t.toU !== null && t.toU !== undefined) out.push([Qt.point(t.u, t.v), Qt.point(t.toU, t.toV)])
        }
        return out
    }

    function inView(u, v, pad) {
        var m = (pad || 30) / s
        return u > vl - m && u < vr + m && v > vt - m && v < vb + m
    }

    // ------------------------------------------------------------------ input
    MouseArea {
        id: mouse
        anchors.fill: parent
        acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
        hoverEnabled: true
        cursorShape: map.picking ? Qt.CrossCursor : (dragging ? Qt.ClosedHandCursor : Qt.ArrowCursor)
        property real px: 0
        property real py: 0
        property bool dragging: false
        onPressed: (e) => {
            map.forceActiveFocus()
            px = e.x; py = e.y; dragging = false
            anim.stop()
        }
        onPositionChanged: (e) => {
            if (pressedButtons & (Qt.LeftButton | Qt.MiddleButton)) {
                var dx = e.x - px, dy = e.y - py
                if (!dragging && Math.abs(dx) + Math.abs(dy) > 4) dragging = true
                if (dragging) {
                    map.cx -= dx / map.s
                    map.cy -= dy / map.s
                    map.clampView()
                    px = e.x; py = e.y
                }
            }
            var w = map.screenToWorld(e.x, e.y)
            map.hovered({ u: w.u, v: w.v, zone: G.zoneAt(map.st, w.u, w.v) })
        }
        onReleased: (e) => {
            if (dragging) { dragging = false; return }
            var w = map.screenToWorld(e.x, e.y)
            if (e.button === Qt.RightButton) map.contextRequested(w.u, w.v, e.x, e.y)
            else if (e.button === Qt.MiddleButton) map.findMe()
            else map.clickedAt(w.u, w.v, e.modifiers)
        }
        onDoubleClicked: (e) => { if (e.button === Qt.LeftButton && !map.picking) map.zoomAt(2, e.x, e.y, true) }
        onWheel: (e) => {
            var d = e.angleDelta.y !== 0 ? e.angleDelta.y : e.pixelDelta.y * 2
            map.zoomAt(Math.pow(1.0018, d), e.x, e.y, false)
        }
        onExited: map.hovered(null)
    }

    // ------------------------------------------------------------------ the world
    Rectangle { anchors.fill: parent; color: T.sea }

    Item {
        id: worldItem
        x: map.width / 2 - map.cx * map.s
        y: map.height / 2 - map.cy * map.s
        transform: Scale { xScale: map.s; yScale: map.s }

        // the sea's mottled paper, tiled at the continent art's scale (OpenMap's MapSeaDark / Light)
        Item {
            id: sea
            readonly property real tileUnits: 52
            readonly property real f: 512 / tileUnits
            x: -1.5 * map.worldW
            y: -1.5 * map.worldH
            Repeater {
                model: ["MapSeaDark", "MapSeaLight"]
                delegate: Image {
                    required property string modelData
                    required property int index
                    source: map.world && map.world.art && map.world.art[modelData] ? map.dataUrl + map.world.art[modelData] : ""
                    fillMode: Image.Tile
                    width: 4 * map.worldW * sea.f
                    height: 4 * map.worldH * sea.f
                    scale: 1 / sea.f
                    transformOrigin: Item.TopLeft
                    x: index * 0.37 * sea.tileUnits
                    opacity: 0.55
                    smooth: true
                    asynchronous: true
                }
            }
        }

        // the sea's colour as the maps paint it, then the world and continent art
        Image { x: 0; y: 0; width: map.worldW; height: map.worldH; source: map.art(947, "field"); smooth: true; asynchronous: true }
        Repeater {
            model: [1414, 1415]
            delegate: Image {
                required property int modelData
                readonly property var r: G.rect(map.st, modelData)
                visible: !!r && map.contIn > 0
                x: r ? r[0] : 0; y: r ? r[2] : 0
                width: r ? r[1] - r[0] : 0; height: r ? r[3] - r[2] : 0
                source: r ? map.art(modelData, "field") : ""
                opacity: map.contIn
                smooth: true; asynchronous: true
            }
        }
        Image {
            x: 0; y: 0; width: map.worldW; height: map.worldH
            source: map.art(947, "sea"); opacity: map.worldSea; visible: opacity > 0
            smooth: true; mipmap: true; asynchronous: true
        }
        Image {
            x: 0; y: 0; width: map.worldW; height: map.worldH
            source: map.art(947, "coast"); opacity: map.worldCoast; visible: opacity > 0
            smooth: true; mipmap: true; asynchronous: true
        }
        Image {
            // (the whole world art until the continents can take over: without them, it stays)
            x: 0; y: 0; width: map.worldW; height: map.worldH
            source: map.art(947, "land")
            opacity: map.hasGeometry ? map.worldLand : 1
            visible: opacity > 0
            smooth: true; mipmap: true; asynchronous: true
        }
        Repeater {
            model: [1414, 1415]
            delegate: Item {
                required property int modelData
                readonly property var r: G.rect(map.st, modelData)
                visible: !!r
                x: r ? r[0] : 0; y: r ? r[2] : 0
                width: r ? r[1] - r[0] : 0; height: r ? r[3] - r[2] : 0
                Image { anchors.fill: parent; source: parent.r ? map.art(parent.modelData, "sea") : ""; opacity: map.contSea; visible: opacity > 0; smooth: true; mipmap: true; asynchronous: true }
                Image { anchors.fill: parent; source: parent.r ? map.art(parent.modelData, "land") : ""; opacity: map.contLand; visible: opacity > 0; smooth: true; mipmap: true; asynchronous: true }
            }
        }

        // OpenMap's zones, baked
        TileLayer {
            tiles: map.world ? map.world.tiles : null
            base: map.dataUrl + "tiles/"
            s: map.s
            vl: map.vl; vr: map.vr; vt: map.vt; vb: map.vb
            dpr: map.dpr
            opacity: map.detail
            visible: opacity > 0.002
        }

        // the game's minimap, up close
        MinimapLayer {
            index: map.minimap
            base: map.dataUrl + "minimap/"
            mix: map.miniMix
            s: map.s * map.dpr
            vl: map.vl; vr: map.vr; vt: map.vt; vb: map.vb
        }

        // what you haven't explored, shaded
        Item {
            visible: map.showShade
            Repeater {
                model: map.showShade ? map.fogItems : []
                delegate: Image {
                    required property var modelData
                    x: modelData.x; y: modelData.y; width: modelData.w; height: modelData.h
                    source: modelData.src
                    smooth: true
                    asynchronous: true
                }
            }
        }

        // danger by level (off by default)
        Shape {
            visible: map.showDanger
            preferredRendererType: Shape.CurveRenderer
            ShapePath { fillColor: T.dangerFill.grey; strokeColor: "transparent"; PathMultiline { paths: map.dangerPaths.grey } }
            ShapePath { fillColor: T.dangerFill.green; strokeColor: "transparent"; PathMultiline { paths: map.dangerPaths.green } }
            ShapePath { fillColor: T.dangerFill.yellow; strokeColor: "transparent"; PathMultiline { paths: map.dangerPaths.yellow } }
            ShapePath { fillColor: T.dangerFill.orange; strokeColor: "transparent"; PathMultiline { paths: map.dangerPaths.orange } }
            ShapePath { fillColor: T.dangerFill.red; strokeColor: "transparent"; PathMultiline { paths: map.dangerPaths.red } }
        }
        Repeater {
            model: map.showDanger ? map.enemyCities : []
            delegate: Rectangle {
                required property var modelData
                x: modelData.x; y: modelData.y; width: modelData.w; height: modelData.h
                radius: Math.min(width, height) / 3
                color: T.dangerCity
                border.color: T.dangerEdge
                border.width: 1.5 * map.k
            }
        }
        Repeater {
            model: map.showDanger ? map.enemyTowns : []
            delegate: Rectangle {
                required property var modelData
                x: modelData.u - modelData.rx; y: modelData.v - modelData.ry
                width: 2 * modelData.rx; height: 2 * modelData.ry
                radius: width / 2
                color: T.dangerTown
                border.color: T.dangerEdge
                border.width: 1.5 * map.k
            }
        }

        // the continents' and seas' names (OpenMap's Labels.lua, lettered in the map font)
        Repeater {
            model: map.showLabels && map.world ? map.world.labels : []
            delegate: Item {
                id: label
                required property var modelData
                readonly property var r: modelData.map === 947 ? [0, map.worldW, 0, map.worldH] : G.rect(map.st, modelData.map)
                readonly property real kx: r ? (r[1] - r[0]) / 1002 : 1
                readonly property real ky: r ? (r[3] - r[2]) / 668 : 1
                readonly property var words: (modelData.text || "").split(" ")
                readonly property real a: modelData.fade === "sea" ? map.seaLabels : map.landLabels
                visible: !!r && a > 0.01
                opacity: a
                Repeater {
                    model: label.modelData.lines
                    delegate: Text {
                        required property var modelData
                        required property int index
                        readonly property var ln: modelData
                        readonly property bool last: index === label.modelData.lines.length - 1
                        text: {
                            var w = label.words
                            var t = last ? w.slice(index).join(" ") : (w[index] || "")
                            return ln[4] ? t.toUpperCase() : t
                        }
                        font.family: map.fontFamily
                        font.pixelSize: Math.max(4, Math.round(ln[3] * label.ky / (ln[4] ? 0.78 : 0.7)))
                        color: Qt.rgba(label.modelData.ink[0] / 255, label.modelData.ink[1] / 255, label.modelData.ink[2] / 255, 1)
                        style: Text.Outline
                        styleColor: Qt.rgba(label.modelData.glow[0] / 255, label.modelData.glow[1] / 255, label.modelData.glow[2] / 255, label.modelData.glowA || 0.5)
                        horizontalAlignment: Text.AlignHCenter
                        x: label.r ? label.r[0] + ln[0] * label.kx : 0
                        width: (ln[1] - ln[0]) * label.kx
                        y: label.r ? label.r[2] + ln[2] * label.ky - baselineOffset : 0
                        renderType: Text.QtRendering
                    }
                }
            }
        }

        // where routes can go: walkable ground green, too steep red, swimming blue, lava orange, bridges and
        // floors yellow (the ground read from the game's files)
        Repeater {
            model: map.showGround ? map.groundPics : []
            delegate: Image {
                required property var modelData
                x: modelData.x; y: modelData.y; width: modelData.w; height: modelData.h
                source: modelData.src
                smooth: false
                asynchronous: true
                opacity: 0.55
            }
        }

        // boats and zeppelins: their routes, dashed
        Shape {
            visible: map.showBoats && map.boatLines.length > 0
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                strokeColor: "#a0302a1a"
                strokeWidth: 1.6 * map.k
                strokeStyle: ShapePath.DashLine
                dashPattern: [4, 3]
                fillColor: "transparent"
                PathMultiline { paths: map.boatLines }
            }
        }

        // places to explore: each one's ground, outlined in gold (zones near the view only)
        Repeater {
            model: map.showExplore ? map.exploreZones : []
            delegate: Shape {
                required property var modelData
                readonly property bool near: modelData.r[1] > map.vl && modelData.r[0] < map.vr && modelData.r[3] > map.vt && modelData.r[2] < map.vb
                visible: map.closeIn > 0.01 && near && modelData.loops.length > 0
                opacity: map.closeIn
                preferredRendererType: Shape.CurveRenderer
                ShapePath {
                    strokeColor: Qt.rgba(1, 0.82, 0.25, 0.6)
                    strokeWidth: 2 * map.k
                    fillColor: Qt.rgba(1, 0.82, 0.25, 0.06)
                    joinStyle: ShapePath.RoundJoin
                    capStyle: ShapePath.RoundCap
                    PathMultiline { paths: modelData.loops }
                }
            }
        }

        // the route: over the ground (solid), straight where it couldn't be traced (dashed), flights (blue)
        // and boats (sea green)
        Shape {
            visible: map.routePaths.walk.length + map.routePaths.rough.length + map.routePaths.fly.length + map.routePaths.sail.length + map.routePaths.hearth.length > 0
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                strokeColor: "#b03a1405"
                strokeWidth: 6 * map.k
                fillColor: "transparent"
                joinStyle: ShapePath.RoundJoin
                capStyle: ShapePath.RoundCap
                PathMultiline { paths: map.routePaths.walk.concat(map.routePaths.rough) }
            }
            ShapePath {
                strokeColor: T.route
                strokeWidth: 3 * map.k
                fillColor: "transparent"
                joinStyle: ShapePath.RoundJoin
                capStyle: ShapePath.RoundCap
                PathMultiline { paths: map.routePaths.walk }
            }
            ShapePath {
                strokeColor: T.route
                strokeWidth: 3 * map.k
                fillColor: "transparent"
                joinStyle: ShapePath.RoundJoin
                capStyle: ShapePath.RoundCap
                strokeStyle: ShapePath.DashLine
                dashPattern: [3, 1.6]
                PathMultiline { paths: map.routePaths.rough }
            }
            ShapePath {
                strokeColor: "#c0081a33"
                strokeWidth: 5 * map.k
                fillColor: "transparent"
                joinStyle: ShapePath.RoundJoin
                capStyle: ShapePath.RoundCap
                PathMultiline { paths: map.routePaths.fly }
            }
            ShapePath {
                strokeColor: T.flight
                strokeWidth: 2.4 * map.k
                fillColor: "transparent"
                joinStyle: ShapePath.RoundJoin
                capStyle: ShapePath.RoundCap
                strokeStyle: ShapePath.DashLine
                dashPattern: [4, 2]
                PathMultiline { paths: map.routePaths.fly }
            }
            ShapePath {
                strokeColor: T.hearth
                strokeWidth: 2.2 * map.k
                fillColor: "transparent"
                capStyle: ShapePath.RoundCap
                strokeStyle: ShapePath.DashLine
                dashPattern: [1, 3]
                PathMultiline { paths: map.routePaths.hearth }
            }
            ShapePath {
                strokeColor: T.sail
                strokeWidth: 2.6 * map.k
                fillColor: "transparent"
                joinStyle: ShapePath.RoundJoin
                capStyle: ShapePath.RoundCap
                strokeStyle: ShapePath.DashLine
                dashPattern: [2, 2]
                PathMultiline { paths: map.routePaths.sail }
            }
        }

        // ---------------------------------------------------------------- pins (fixed size on screen)
        Repeater {
            model: map.showExplore ? map.allSpots : []
            delegate: Pin {
                required property var modelData
                u: modelData.u; v: modelData.v; k: map.k; view: map
                visible: map.closeIn > 0.01 && map.inView(u, v)
                opacity: map.closeIn
                tip: modelData.name + "\n" + modelData.zone + (modelData.indoor ? " (indoors)" : "")
                Rectangle {
                    x: -6; y: -6; width: 12; height: 12; radius: 6
                    color: Qt.rgba(1, 0.82, 0.25, 0.95)
                    border.color: "#5a3a0a"; border.width: 1.5
                }
            }
        }
        Repeater {
            model: map.showExplore ? map.exploreZones : []
            delegate: Pin {
                id: countPin
                required property var modelData
                u: modelData.cu; v: modelData.cv; k: map.k; view: map
                visible: modelData.left > 0 && map.farOut > 0.01 && map.zoom >= 1.15 && map.inView(u, v)
                opacity: map.farOut
                tip: modelData.name + ": " + (modelData.total - modelData.left) + " of " + modelData.total + " explored"
                Rectangle {
                    x: -11; y: -11; width: 22; height: 22; radius: 11
                    color: "#d91f1709"; border.color: T.explore; border.width: 1.2
                    Text { anchors.centerIn: parent; text: countPin.modelData.left; color: T.explore; font.pixelSize: 11; font.bold: true; font.family: map.fontFamily }
                }
            }
        }
        Repeater {
            model: map.showDungeons && map.st && map.st.places ? map.st.places.instances : []
            delegate: Pin {
                id: dungeonPin
                required property var modelData
                readonly property bool raid: modelData.dungeons.length > 0 && modelData.dungeons[0].raid
                u: modelData.u; v: modelData.v; k: map.k; view: map
                visible: map.zoom >= 2.2 && map.inView(u, v)
                tip: modelData.dungeons.map(function (d) { return d.name + "  " + d.min + "–" + d.max + (d.raid ? " (raid)" : "") }).join("\n")
                Rectangle {
                    x: -8; y: -8; width: 16; height: 16; radius: 8
                    color: "#e01a0f22"
                    border.color: dungeonPin.raid ? "#e0603a" : "#c9a0ff"; border.width: 2
                    Rectangle { anchors.centerIn: parent; width: 6; height: 6; radius: 3; color: parent.border.color }
                }
            }
        }
        Repeater {
            model: map.showFlights && map.st && map.st.places ? map.st.places.flights : []
            delegate: Pin {
                id: flightPin
                required property var modelData
                u: modelData.u; v: modelData.v; k: map.k; view: map
                visible: map.zoom >= 2 && map.inView(u, v)
                tip: modelData.name + (modelData.faction === 1 ? " (Alliance)" : modelData.faction === 2 ? " (Horde)" : "")
                Rectangle {
                    x: -6; y: -6; width: 12; height: 12; rotation: 45
                    color: flightPin.modelData.faction === 1 ? T.alliance : flightPin.modelData.faction === 2 ? T.horde : T.neutral
                    border.color: "#1a1208"; border.width: 1.5
                }
            }
        }
        Repeater {
            model: map.showBoats && map.st && map.st.places ? map.st.places.transports : []
            delegate: Pin {
                id: boatPin
                required property var modelData
                u: modelData.u; v: modelData.v; k: map.k; view: map
                visible: map.zoom >= 1.4 && map.inView(u, v)
                tip: modelData.route + " (" + modelData.kind + ")"
                Rectangle {
                    x: -7; y: -7; width: 14; height: 14; radius: 3
                    color: "#e0f1e4c3"; border.color: "#3a2a14"; border.width: 1.5
                    Text { anchors.centerIn: parent; text: boatPin.modelData.kind === "boat" ? "⛵" : "✈"; font.pixelSize: 9; color: "#3a2a14" }
                }
            }
        }
        Repeater {
            model: map.showTomTom ? map.tomtomPins : []
            delegate: Pin {
                required property var modelData
                u: modelData.u; v: modelData.v; k: map.k; view: map
                visible: map.inView(u, v)
                tip: "TomTom: " + (modelData.title || "waypoint")
                Rectangle {
                    x: -5; y: -14; width: 10; height: 10; radius: 5
                    color: T.tomtom; border.color: "white"; border.width: 1.5
                }
                Rectangle { x: -1; y: -5; width: 2; height: 6; color: "white" }
            }
        }
        Repeater {
            model: map.pins
            delegate: Pin {
                required property var modelData
                u: modelData.u; v: modelData.v; k: map.k; view: map
                visible: map.inView(u, v)
                tip: (modelData.title || "Pin") + "\n" + modelData.zone + " " + G.fmtCoord(modelData.x) + ", " + G.fmtCoord(modelData.y)
                Rectangle { x: -1; y: -10; width: 2; height: 10; color: "#2a1a0c" }
                Rectangle { x: -6; y: -20; width: 12; height: 12; radius: 6; color: T.pin; border.color: "white"; border.width: 1.5 }
            }
        }
        Repeater {
            model: map.flash ? [map.flash] : []
            delegate: Pin {
                required property var modelData
                u: modelData.u; v: modelData.v; k: map.k; view: map
                Rectangle {
                    id: ring
                    x: -22; y: -22; width: 44; height: 44; radius: 22
                    color: "transparent"; border.color: T.gold; border.width: 3
                    SequentialAnimation on scale {
                        loops: 3
                        NumberAnimation { from: 0.4; to: 1.25; duration: 800; easing.type: Easing.OutCubic }
                    }
                    SequentialAnimation on opacity {
                        loops: 3
                        NumberAnimation { from: 1; to: 0.15; duration: 800 }
                    }
                }
            }
        }
        Repeater {
            model: map.manualStops
            delegate: Pin {
                required property var modelData
                u: modelData.u; v: modelData.v; k: map.k; view: map
                visible: map.inView(u, v)
                tip: (modelData.title || "Waypoint") + "\n" + modelData.zone + " " + G.fmtCoord(modelData.x) + ", " + G.fmtCoord(modelData.y)
                Rectangle { x: -6; y: -6; width: 12; height: 12; radius: 2; rotation: 45; color: T.manual; border.color: "white"; border.width: 1.5 }
            }
        }
        Repeater {
            model: map.route && map.route.stops ? map.route.stops : []
            delegate: Pin {
                id: stopPin
                required property var modelData
                required property int index
                u: modelData.u; v: modelData.v; k: map.k; view: map
                visible: map.inView(u, v) && (map.zoom >= 1.6 || index < 9)
                tip: (index + 1) + ". " + (modelData.title || "")
                Rectangle {
                    x: -9; y: -9; width: 18; height: 18; radius: 9
                    color: stopPin.modelData.kind === "manual" ? T.manual : T.route
                    border.color: "#fff2d8"; border.width: 1.5
                    Text {
                        anchors.centerIn: parent
                        text: stopPin.index + 1
                        color: "white"; font.pixelSize: stopPin.index >= 99 ? 7.5 : 9; font.bold: true
                    }
                }
            }
        }
        Repeater {
            model: map.rideStops
            delegate: Pin {
                id: ride
                required property var modelData
                u: modelData.u; v: modelData.v; k: map.k; view: map
                readonly property bool turn: modelData.kind === "via"
                visible: map.inView(u, v) && (!turn || map.zoom >= 2.4)
                tip: modelData.title
                Rectangle {
                    visible: ride.turn
                    x: -4; y: -4; width: 8; height: 8; radius: 4
                    color: "#fff2d8"; border.color: T.route; border.width: 2
                }
                Rectangle {
                    visible: !ride.turn
                    x: -9; y: -9; width: 18; height: 18; radius: 4
                    color: ride.modelData.kind === "fly" ? T.flight : ride.modelData.kind === "hearth" ? T.hearth : T.sail
                    border.color: "#fff2d8"; border.width: 1.5
                    Text {
                        anchors.centerIn: parent
                        text: ride.modelData.kind === "fly" ? "F" : ride.modelData.kind === "hearth" ? "H" : "B"
                        color: "white"; font.pixelSize: 10; font.bold: true
                    }
                }
            }
        }
        Pin {
            readonly property var p: map.route && map.route.start ? map.route.start : map.startPoint
            visible: !!p
            u: p ? p.u : 0; v: p ? p.v : 0; k: map.k; view: map
            tip: "Route start"
            Rectangle {
                x: -8; y: -8; width: 16; height: 16; radius: 8; color: T.start; border.color: "white"; border.width: 2
                Text { anchors.centerIn: parent; text: "S"; color: "white"; font.pixelSize: 9; font.bold: true }
            }
        }
        // you: live, or where the game last saw you
        Pin {
            id: mePin
            readonly property var p: map.me
            visible: !!p && p.u !== null && p.u !== undefined
            u: visible ? p.u : 0; v: visible ? p.v : 0; k: map.k; view: map
            tip: map.charData ? map.charData.name + (p && p.live ? " (live)" : " (last /reload)") : ""
            Rectangle {
                visible: !!mePin.p && !!mePin.p.live
                x: -15; y: -15; width: 30; height: 30; radius: 15
                color: "transparent"; border.color: "#ffe27a"; border.width: 1.5
                opacity: 0.7
                SequentialAnimation on scale {
                    running: !!mePin.p && !!mePin.p.live
                    loops: Animation.Infinite
                    NumberAnimation { from: 0.6; to: 1.25; duration: 1200 }
                    NumberAnimation { from: 1.25; to: 0.6; duration: 0 }
                }
            }
            Shape {
                rotation: mePin.p && mePin.p.facing !== null && mePin.p.facing !== undefined ? -mePin.p.facing * 180 / Math.PI : 0
                preferredRendererType: Shape.CurveRenderer
                ShapePath {
                    strokeColor: "#2a1a05"; strokeWidth: 1.8
                    fillColor: "#ffe27a"
                    joinStyle: ShapePath.RoundJoin
                    startX: 0; startY: -11
                    PathLine { x: 7.5; y: 8 }
                    PathLine { x: 0; y: 4 }
                    PathLine { x: -7.5; y: 8 }
                    PathLine { x: 0; y: -11 }
                }
            }
        }
    }
}
