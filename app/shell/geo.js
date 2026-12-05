.pragma library
// Geometry for the stitched world: "world units" are the art pixels of Azeroth's map (947), as
// OpenMap's Stitch.lua has them; every zone sits in it by its rectangle (C_Map.GetMapRectOnMap).

function smooth(a, b, x) {
    if (b === a) return x >= b ? 1 : 0
    var t = Math.max(0, Math.min(1, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)
}

// a map's rectangle in world units: [left, right, top, bottom], or null
function rect(st, mapID) {
    if (!st || !st.maps) return null
    var m = st.maps[String(mapID)]
    if (!m || !m.rect) return null
    var W = st.world.w, H = st.world.h
    return [m.rect[0] * W, m.rect[1] * W, m.rect[2] * H, m.rect[3] * H]
}

function toWorld(st, mapID, x, y) {
    var r = rect(st, mapID)
    if (!r) return null
    return { u: r[0] + x * (r[1] - r[0]), v: r[2] + y * (r[3] - r[2]) }
}

// a piece "w:h:x:y" (a zone art's px) as a world rectangle {x, y, w, h}
function pieceRect(st, mapID, key) {
    var r = rect(st, mapID)
    if (!r) return null
    var m = st.maps[String(mapID)]
    var aw = (m.art && m.art[0]) || 1002, ah = (m.art && m.art[1]) || 668
    var p = key.split(":")
    var w = +p[0], h = +p[1], x = +p[2], y = +p[3]
    var kx = (r[1] - r[0]) / aw, ky = (r[3] - r[2]) / ah
    return { x: r[0] + x * kx, y: r[2] + y * ky, w: w * kx, h: h * ky }
}

// the zone (or city) under a world point: the smallest whose rectangle holds it
function zoneAt(st, u, v) {
    if (!st || !st.maps) return null
    var best = null, bestArea = 1e30
    for (var id in st.maps) {
        var m = st.maps[id]
        if (m.type !== 3 || !m.rect) continue
        var r = rect(st, id)
        if (u < r[0] || u > r[1] || v < r[2] || v > r[3]) continue
        var a = (r[1] - r[0]) * (r[3] - r[2])
        // (a city counts only well inside its rectangle, as OpenMap's ChainAt does)
        if (m.name && isCity(m.name)) {
            var cx = (u - r[0]) / (r[1] - r[0]), cy = (v - r[2]) / (r[3] - r[2])
            if (Math.min(cx, 1 - cx) < 0.25 || Math.min(cy, 1 - cy) < 0.25) continue
        }
        if (a < bestArea) { best = id; bestArea = a }
    }
    if (best === null) return null
    var rr = rect(st, best)
    return { map: +best, name: st.maps[best].name, x: (u - rr[0]) / (rr[1] - rr[0]), y: (v - rr[2]) / (rr[3] - rr[2]), cont: st.maps[best].cont }
}

var CITIES = ["Stormwind City", "Ironforge", "Darnassus", "Orgrimmar", "Thunder Bluff", "Undercity", "Dalaran"]
function isCity(name) { return CITIES.indexOf(name) >= 0 }

// which continent map a world point is on (by its zone), for distances
function contAt(st, u, v) {
    var z = zoneAt(st, u, v)
    if (z && z.cont) return z.cont
    for (var id in st.maps) {
        var m = st.maps[id]
        if (m.type !== 2 || !m.rect) continue
        var r = rect(st, id)
        if (u >= r[0] && u <= r[1] && v >= r[2] && v <= r[3]) return +id
    }
    return null
}

function fmtCoord(x) { return (x * 100).toFixed(1) }

// how a zone's levels (lo..hi) look to a character of `level`, as the game colours quests (OpenMap's
// LevelColor): "red" (5+ above), "orange" (3-4 above), "yellow" (about your level), "green", "grey"
function greenRange(level) {
    if (level <= 5) return 5
    if (level <= 39) return Math.floor(level / 10) + 5
    if (level <= 59) return Math.floor(level / 5) + 1
    return 12
}
function dangerOf(lo, hi, level) {
    if (!lo || !hi || !level) return ""
    var diff = level < lo ? lo - level : level > hi ? hi - 2 - level : 0
    if (diff >= 5) return "red"
    if (diff >= 3) return "orange"
    if (diff >= -2) return "yellow"
    if (diff >= -greenRange(level)) return "green"
    return "grey"
}
// each faction's cities (the other's are danger)
var CAPITALS = { Alliance: [1453, 1455, 1457], Horde: [1454, 1456, 1458] }
