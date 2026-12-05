import QtQuick

// OpenMap's baked zone art as a tile pyramid (built by `tabaf build`): level 0 is OpenMap's own
// tiles at 16 px a world unit, each level up half that. Shows the level that matches the screen,
// only the tiles near the view, over the coarsest level (always loaded) so nothing is ever blank.
Item {
    id: tl

    property var tiles: null          // world.json's tiles
    property string base: ""          // file URL of the tiles folder, ending in /
    property real s: 1                // screen px per world unit
    property real vl: 0
    property real vt: 0
    property real vr: 0
    property real vb: 0
    property real dpr: 1              // the screen's device pixel ratio

    readonly property var levels: tiles ? tiles.levels : []
    readonly property int maxLevel: levels.length - 1
    readonly property real px: tiles ? tiles.px : 16
    property int level: 0
    // level -> { "i_j": true }, worked out from `tiles` itself (not from `levels`: when the map data
    // arrives after the window, a change handler could still see the old, empty levels and never
    // load a detailed tile, leaving only the coarsest one, stretched)
    readonly property var have: {
        var h = {}
        var ls = tiles && tiles.levels ? tiles.levels : []
        for (var i = 0; i < ls.length; i++) {
            var set = {}
            for (var j = 0; j < ls[i].tiles.length; j++) set[ls[i].tiles[j]] = true
            h[ls[i].level] = set
        }
        return h
    }
    onHaveChanged: {
        tileModel.clear()
        refresh.restart()
    }
    onSChanged: refresh.restart()
    onBaseChanged: refresh.restart()
    onDprChanged: refresh.restart()
    onVlChanged: refresh.restart()
    onVtChanged: refresh.restart()
    onVrChanged: refresh.restart()
    onVbChanged: refresh.restart()

    Timer {
        id: refresh
        interval: 16
        onTriggered: tl.update()
    }

    // the level whose tiles are at least as sharp as the screen (in physical px: HiDPI too)
    function chooseLevel(top) {
        if (top < 0 || !(s > 0)) return Math.max(0, top)
        var screenPx = s * Math.max(1, dpr)
        var L = Math.floor(Math.log(px / screenPx) / Math.LN2)
        return Math.max(0, Math.min(top, L))
    }

    function update() {
        var ls = tiles && tiles.levels ? tiles.levels : []
        var top = ls.length - 1
        if (top < 0 || base === "" || !isFinite(vl + vr + vt + vb)) return
        var L = chooseLevel(top)
        level = L
        var unit = ls[L].unit
        var margin = unit * 0.5
        var i0 = Math.floor((vl - margin) / unit), i1 = Math.floor((vr + margin) / unit)
        var j0 = Math.floor((vt - margin) / unit), j1 = Math.floor((vb + margin) / unit)
        var want = {}
        var set = have[L] || {}
        if (L < top) {
            for (var i = i0; i <= i1; i++) {
                for (var j = j0; j <= j1; j++) {
                    var name = i + "_" + j
                    if (set[name]) want[L + "/" + name] = { L: L, i: i, j: j, unit: unit }
                }
            }
        }
        // drop what's no longer wanted, add what's new (kept delegates keep their loaded image)
        for (var k = tileModel.count - 1; k >= 0; k--) {
            var key = tileModel.get(k).key
            if (!want[key]) tileModel.remove(k)
            else delete want[key]
        }
        for (var nk in want) {
            var t = want[nk]
            tileModel.append({ key: nk, src: base + t.L + "/" + t.i + "_" + t.j + ".png", tx: t.i * t.unit, ty: t.j * t.unit, tw: t.unit })
        }
    }

    // the whole world at the coarsest level, always there underneath
    Repeater {
        model: tl.base !== "" && tl.maxLevel >= 0 ? tl.levels[tl.maxLevel].tiles : []
        delegate: Image {
            required property var modelData
            readonly property var ij: modelData.split("_")
            readonly property real unit: tl.levels[tl.maxLevel].unit
            x: +ij[0] * unit
            y: +ij[1] * unit
            width: unit
            height: unit
            source: tl.base + tl.maxLevel + "/" + modelData + ".png"
            smooth: true
            mipmap: true
            asynchronous: true
            cache: true
        }
    }

    ListModel { id: tileModel }

    Repeater {
        model: tileModel
        delegate: Image {
            required property string src
            required property real tx
            required property real ty
            required property real tw
            x: tx
            y: ty
            width: tw
            height: tw
            source: src
            smooth: true
            mipmap: true
            asynchronous: true
            cache: true
            opacity: status === Image.Ready ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 120 } }
        }
    }
}
