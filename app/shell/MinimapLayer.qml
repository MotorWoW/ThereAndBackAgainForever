import QtQuick

// The game's own minimap up close (tabaf minimap: tinted and cut to the land as OpenMap's
// Close.lua draws it), over the painted map at `mix`: only the tiles near the view are loaded.
Item {
    id: ml

    property var index: null          // minimap.json
    property string base: ""          // file URL of the minimap folder, ending in /
    property real mix: 0
    property real vl: 0
    property real vt: 0
    property real vr: 0
    property real vb: 0
    property real s: 1                // screen px per world unit (which copy: the game's tiles, or smaller ones)
    property int most: 160            // pieces at a time

    visible: mix > 0.004
    opacity: mix

    // each continent: its copies, finest first ([ file, u0, v0, u1, v1 ] each; the game's own tiles are
    // in the continent's folder) and how wide one of its tiles is
    readonly property var all: {
        var out = []
        var cs = index && index.continents ? index.continents : {}
        for (var k in cs) {
            var c = cs[k]
            var levels = c.levels && c.levels.length ? c.levels : [c.tiles]
            if (!levels[0].length) continue
            out.push({ cont: c.cont, levels: levels, unit: levels[0][0][3] - levels[0][0][1] })
        }
        return out
    }
    onAllChanged: { tileModel.clear(); refresh.restart() }
    onSChanged: refresh.restart()
    onVisibleChanged: refresh.restart()
    onVlChanged: refresh.restart()
    onVtChanged: refresh.restart()
    onVrChanged: refresh.restart()
    onVbChanged: refresh.restart()

    Timer {
        id: refresh
        interval: 16
        onTriggered: ml.update()
    }

    function update() {
        if (!visible || base === "") return
        var m = (vr - vl) * 0.15
        var want = {}, n = 0
        for (var c = 0; c < all.length; c++) {
            var cont = all[c]
            // the copy whose pieces are about as sharp as the screen (each 256 px)
            var L = Math.floor(Math.log(256 / Math.max(0.01, cont.unit * s)) / Math.LN2)
            L = Math.max(0, Math.min(cont.levels.length - 1, L))
            var lst = cont.levels[L]
            for (var i = 0; i < lst.length && n < most; i++) {
                var t = lst[i]
                if (t[3] < vl - m || t[1] > vr + m || t[4] < vt - m || t[2] > vb + m) continue
                var file = L === 0 ? cont.cont + "/" + t[0] : t[0]
                want[file] = t
                n++
            }
        }
        for (var k = tileModel.count - 1; k >= 0; k--) {
            var key = tileModel.get(k).key
            if (!want[key]) tileModel.remove(k)
            else delete want[key]
        }
        for (var nk in want) {
            var w = want[nk]
            tileModel.append({ key: nk, src: base + nk, tx: w[1], ty: w[2], tw: w[3] - w[1], th: w[4] - w[2] })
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
            required property real th
            x: tx
            y: ty
            width: tw
            height: th
            source: src
            smooth: true
            asynchronous: true
            cache: true
            opacity: status === Image.Ready ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 150 } }
        }
    }
}
