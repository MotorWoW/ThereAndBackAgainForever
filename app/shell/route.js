.pragma library
// Route planning: the shortest walk we can find through a set of stops (a travelling-salesman
// path, open at the end): nearest neighbour to start, then 2-opt and or-opt moves until nothing
// improves or the time budget runs out. Distances are in yards, straight lines on each continent
// (the map knows nothing of cliffs: the in-game arrow takes care of the last few yards).

var BUDGET_MS = 600

function yardsBetween(a, b, k) {
    var dx = (a.u - b.u) * k[0], dy = (a.v - b.v) * k[1]
    return Math.sqrt(dx * dx + dy * dy)
}

// order `pts` into a short open path; `start` fixes where it begins (null: anywhere)
function tour(start, pts, k) {
    var n = pts.length
    if (n === 0) return []
    if (n === 1) return pts.slice()
    var all = [start].concat(pts)
    var N = all.length
    var D = new Float64Array(N * N)
    for (var i = 0; i < N; i++) {
        for (var j = i + 1; j < N; j++) {
            var d = (i === 0 && !start) ? 0 : yardsBetween(all[i], all[j], k)
            D[i * N + j] = d
            D[j * N + i] = d
        }
    }
    if (n <= 8) return exact(all, D, N)
    // nearest neighbour from the start
    var order = [0]
    var used = new Uint8Array(N)
    used[0] = 1
    for (var s = 1; s < N; s++) {
        var last = order[order.length - 1], best = -1, bd = Infinity
        for (var c = 1; c < N; c++) {
            if (!used[c] && D[last * N + c] < bd) { bd = D[last * N + c]; best = c }
        }
        order.push(best)
        used[best] = 1
    }
    var t0 = Date.now()
    function length(ord) {
        var y = 0
        for (var q = 1; q < ord.length; q++) y += D[ord[q - 1] * N + ord[q]]
        return y
    }
    localSearch(order, D, N, t0)
    // iterated local search: kick the best tour (a "double bridge": three cuts, middle pieces
    // swapped), settle it again, keep it when shorter; for what's left of the budget
    var best = order.slice(), bestLen = length(best)
    var seed = 12345
    function rnd(m) { seed = (seed * 16807) % 2147483647; return 1 + (seed % m) }
    while (N > 8 && Date.now() - t0 < BUDGET_MS) {
        var cand = best.slice()
        var cuts = [rnd(N - 1), rnd(N - 1), rnd(N - 1)].sort(function (x, y) { return x - y })
        if (cuts[0] === cuts[1] || cuts[1] === cuts[2]) continue
        cand = cand.slice(0, cuts[0]).concat(cand.slice(cuts[1], cuts[2]), cand.slice(cuts[0], cuts[1]), cand.slice(cuts[2]))
        localSearch(cand, D, N, t0)
        var len = length(cand)
        if (len < bestLen - 1e-6) { best = cand; bestLen = len }
    }
    order = best
    var out = []
    for (var o = 1; o < N; o++) out.push(all[order[o]])
    return out
}

// 2-opt and or-opt until nothing improves (order[0] stays put)
function localSearch(order, D, N, t0) {
    var improved = true
    while (improved && Date.now() - t0 < BUDGET_MS) {
        improved = false
        for (var a = 1; a < N - 1; a++) {
            for (var b = a + 1; b < N; b++) {
                var p = order[a - 1], q = order[a], r = order[b], nx = b + 1 < N ? order[b + 1] : -1
                var delta = D[p * N + r] - D[p * N + q]
                if (nx >= 0) delta += D[q * N + nx] - D[r * N + nx]
                if (delta < -1e-7) {
                    reverse(order, a, b)
                    improved = true
                }
            }
        }
        for (var len = 1; len <= 3; len++) {
            for (var i0 = 1; i0 + len - 1 < N; i0++) {
                var i1 = i0 + len - 1
                var before = order[i0 - 1], first = order[i0], lastS = order[i1]
                var after = i1 + 1 < N ? order[i1 + 1] : -1
                var removeGain = D[before * N + first] + (after >= 0 ? D[lastS * N + after] - D[before * N + after] : 0)
                for (var j0 = 0; j0 < N; j0++) {
                    if (j0 >= i0 - 1 && j0 <= i1) continue
                    var u = order[j0], v = j0 + 1 < N ? order[j0 + 1] : -1
                    var base = v >= 0 ? D[u * N + v] : 0
                    var fwd = D[u * N + first] + (v >= 0 ? D[lastS * N + v] : 0) - base
                    var rev = D[u * N + lastS] + (v >= 0 ? D[first * N + v] : 0) - base
                    var add = Math.min(fwd, rev)
                    if (add - removeGain < -1e-7) {
                        var seg = order.splice(i0, len)
                        if (rev < fwd) seg.reverse()
                        var at = j0 < i0 ? j0 + 1 : j0 + 1 - len
                        Array.prototype.splice.apply(order, [at, 0].concat(seg))
                        improved = true
                        break
                    }
                }
            }
        }
    }
}

// few stops: try every order (branch and bound)
function exact(all, D, N) {
    var best = null, bestLen = Infinity
    var path = [0], used = new Uint8Array(N)
    used[0] = 1
    function go(len) {
        if (len >= bestLen) return
        if (path.length === N) { best = path.slice(); bestLen = len; return }
        var last = path[path.length - 1]
        for (var c = 1; c < N; c++) {
            if (used[c]) continue
            used[c] = 1
            path.push(c)
            go(len + D[last * N + c])
            path.pop()
            used[c] = 0
        }
    }
    go(0)
    var out = []
    for (var o = 1; o < N; o++) out.push(all[best[o]])
    return out
}

function reverse(arr, i, j) {
    while (i < j) {
        var t = arr[i]; arr[i] = arr[j]; arr[j] = t
        i++; j--
    }
}

function pathYards(start, stops, k) {
    var y = 0
    var prev = start
    for (var i = 0; i < stops.length; i++) {
        if (prev) y += yardsBetween(prev, stops[i], k)
        prev = stops[i]
    }
    return y
}

// plan through stops on any continents: { stops, legs: [{cont, count, yards}], yards }
// stops: [{u, v, cont, ...}]; start: {u, v, cont} or null; kOf(cont) -> [yards per unit across, down]
function plan(start, stops, kOf) {
    var groups = {}, conts = []
    for (var i = 0; i < stops.length; i++) {
        var c = String(stops[i].cont || 0)
        if (!groups[c]) { groups[c] = []; conts.push(c) }
        groups[c].push(stops[i])
    }
    var startCont = start ? String(start.cont || 0) : null
    conts.sort(function (a, b) {
        if (a === startCont) return -1
        if (b === startCont) return 1
        return groups[b].length - groups[a].length
    })
    var out = [], legs = [], total = 0
    for (var g = 0; g < conts.length; g++) {
        var c2 = conts[g]
        var k = kOf(c2)
        var from = (start && c2 === startCont && g === 0) ? start : null
        var ordered = tour(from, groups[c2], k)
        var y = pathYards(from, ordered, k)
        legs.push({ cont: +c2, count: ordered.length, yards: y })
        total += y
        out = out.concat(ordered)
    }
    return { stops: out, legs: legs, yards: total }
}

// /way lines for the game: TomTom's paste window and /there both take them
function wayLines(stops) {
    var lines = []
    for (var i = 0; i < stops.length; i++) {
        var s = stops[i]
        var title = (s.title || "Waypoint").replace(/[\r\n|]/g, " ")
        lines.push("/way #" + s.map + " " + (s.x * 100).toFixed(2) + " " + (s.y * 100).toFixed(2) + " " + title)
    }
    return lines.join("\n")
}

// "/way Elwynn Forest 42.1 65.3 Herbs", "/way #1429 42.1 65.3", "Elwynn Forest 42.1, 65.3":
// {map, x, y, title} or {error}
function parseWay(text, maps) {
    var line = String(text || "").trim().replace(/^\/[a-z]*way\s+/i, "")
    if (!line) return { error: "Type a zone and coordinates, e.g. Elwynn Forest 42.1 65.3" }
    var m = null, rest = null
    var byId = line.match(/^#(\d+)\s+(.*)$/)
    if (byId) {
        m = +byId[1]
        rest = byId[2]
    } else {
        var z = line.match(/^(.*?)\s*(\d+(?:\.\d+)?[,\s]+\d+(?:\.\d+)?.*)$/)
        if (!z || !z[1]) return { error: "Which zone? e.g. Elwynn Forest 42.1 65.3" }
        var name = z[1].replace(/[,\s]+$/, "").toLowerCase()
        for (var id in maps) {
            if (maps[id].name && maps[id].name.toLowerCase() === name && maps[id].rect) { m = +id; break }
        }
        if (m === null) {
            for (var id2 in maps) {
                if (maps[id2].name && maps[id2].rect && maps[id2].type === 3 && maps[id2].name.toLowerCase().indexOf(name) === 0) { m = +id2; break }
            }
        }
        if (m === null) return { error: "Don't know a zone called \"" + z[1] + "\"" }
        rest = z[2]
    }
    var xy = rest.match(/^(\d+(?:\.\d+)?)[,\s]+(\d+(?:\.\d+)?)\s*(.*)$/)
    if (!xy) return { error: "Coordinates look like 42.1 65.3" }
    var x = +xy[1], y = +xy[2]
    if (x > 100 || y > 100) return { error: "Coordinates go from 0 to 100" }
    return { map: m, x: x / 100, y: y / 100, title: xy[3] || "" }
}

function fmtYards(y) {
    if (y >= 10000) return (y / 1000).toFixed(1) + "k yd"
    return Math.round(y).toLocaleString() + " yd"
}

function fmtTime(sec) {
    var m = Math.round(sec / 60)
    if (m < 1) return "under a minute"
    if (m < 60) return m + " min"
    return Math.floor(m / 60) + " h " + (m % 60) + " min"
}

// ---------------------------------------------------------------------------- times
var BOAT_SECONDS = 270          // a boat or zeppelin between continents: the wait and the crossing (as router.py)

// times for a straight-line route (no ground data): { eta: [seconds at each stop], seconds, yards, walk, boat }
function straightTimes(start, stops, kOf, yps) {
    var t = 0, y = 0, boat = 0, eta = []
    var prev = start
    for (var i = 0; i < stops.length; i++) {
        var s = stops[i]
        if (prev && prev.cont === s.cont) {
            var d = yardsBetween(prev, s, kOf(s.cont))
            y += d
            t += d / yps
        } else if (prev) {
            t += BOAT_SECONDS
            boat += BOAT_SECONDS
        }
        eta.push(Math.round(t))
        prev = s
    }
    return { eta: eta, seconds: Math.round(t), yards: Math.round(y), walk: Math.round(t - boat), swim: 0, fly: 0, boat: boat }
}

// "1 h 05" / "12 min" / "45 s", short for the stop list
function fmtShort(sec) {
    sec = Math.round(sec || 0)
    if (sec < 60) return sec + " s"
    var m = Math.round(sec / 60)
    if (m < 60) return m + " min"
    var mm = m % 60
    return Math.floor(m / 60) + " h " + (mm < 10 ? "0" : "") + mm
}

// "Riding 32 min · swimming 2 min · flying 5 min · boats 4 min · hearthstone 16 s"
function breakdown(t, speedIndex) {
    if (!t) return ""
    var parts = []
    var walkName = speedIndex === 0 ? "on foot" : "riding"
    if (t.walk >= 30) parts.push(walkName + " " + fmtTime(t.walk))
    if (t.swim >= 30) parts.push("swimming " + fmtTime(t.swim))
    if (t.fly >= 30) parts.push("flying " + fmtTime(t.fly))
    if (t.boat >= 30) parts.push("boats " + fmtTime(t.boat))
    if (t.hearth >= 10) parts.push("hearthstone " + (t.hearth >= 60 ? fmtTime(t.hearth) : Math.round(t.hearth) + " s"))
    if (!parts.length) return ""
    var s = parts.join(" · ")
    return s.charAt(0).toUpperCase() + s.slice(1)
}

// ---------------------------------------------------------------------------- for the game
// every waypoint the game gets for a route: the stops, and before each, a planned route's turn points
// ("via …"), flight masters ("Fly: … → …") and docks ("Boat: …")
function gameStops(route) {
    if (!route || !route.stops) return []
    if (!route.ground || !route.legs) return route.stops.slice()
    var out = []
    var short = function (t) { return String(t || "Waypoint").replace(/\s*\([^)]*\)\s*$/, "") }
    for (var i = 0; i < route.legs.length; i++) {
        var leg = route.legs[i]
        var next = leg.stop !== null && leg.stop !== undefined ? route.stops[leg.stop] : null
        var nextName = next ? short(next.title) : null
        var segs = leg.segments || []
        for (var j = 0; j < segs.length; j++) {
            var sg = segs[j]
            if (sg.kind === "walk") {
                var vias = sg.vias || []
                // (the stretch's end: the next stop, or a flight master or dock after it)
                var to = nextName
                if (j + 1 < segs.length && segs[j + 1].kind === "fly") to = "flight master"
                if (j + 1 < segs.length && segs[j + 1].kind === "boat") to = "the " + (segs[j + 1].vehicle || "boat")
                for (var k = 0; k < vias.length; k++)
                    if (vias[k].map) out.push({ kind: "via", map: vias[k].map, x: vias[k].x, y: vias[k].y, u: vias[k].u, v: vias[k].v,
                                                title: "via " + (to || "the next stop") })
            } else if (sg.kind === "fly" && sg.at && sg.at.map) {
                out.push({ kind: "fly", map: sg.at.map, x: sg.at.x, y: sg.at.y, u: sg.at.u, v: sg.at.v,
                           title: "Fly: " + (sg.from || "here") + " → " + (sg.to || "?") })
            } else if (sg.kind === "hearth" && sg.to && sg.to.map) {
                // (where it takes you: the game ticks it off when you cast it, or land there)
                out.push({ kind: "hearth", map: sg.to.map, x: sg.to.x, y: sg.to.y, u: sg.to.u, v: sg.to.v,
                           title: "Hearth: " + (sg.name || "your inn") + (sg.wait >= 60 ? " (ready in " + fmtShort(sg.wait) + ")" : "") })
            } else if (sg.kind === "boat" && sg.at && sg.at.map) {
                var v = sg.vehicle === "zeppelin" ? "Zeppelin: " : "Boat: "
                out.push({ kind: "boat", map: sg.at.map, x: sg.at.x, y: sg.at.y, u: sg.at.u, v: sg.at.v, title: v + (sg.route || "") })
            }
        }
        if (next) out.push(next)
    }
    return out
}
