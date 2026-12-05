//@ pragma AppId tabaf
// There and Back Again Forever: a desktop map for WoW Forever in OpenMap's style. Start it with `qs -c tabaf`
// (or `tabaf open`); `tabaf toggle` shows and hides it from a key.
import Quickshell
import Quickshell.Io
import QtQuick

ShellRoot {
    id: root

    readonly property string home: Quickshell.env("HOME") || ""
    // written by install.sh: where the `tabaf` command and the map data are
    FileView {
        id: installFile
        path: Quickshell.shellDir + "/install.json"
        blockLoading: true
        printErrors: false
    }
    readonly property var install: parse(installFile.text()) || ({})
    readonly property string dataDir: install.data || ((Quickshell.env("XDG_DATA_HOME") || (home + "/.local/share")) + "/tabaf")
    readonly property string cli: install.cli || (home + "/.local/bin/tabaf")

    function parse(t) {
        if (!t) return null
        try { return JSON.parse(t) } catch (e) { return null }
    }

    FileView {
        id: worldFile
        path: root.dataDir + "/world.json"
        watchChanges: true
        onFileChanged: reload()
        printErrors: false
    }
    FileView {
        id: stateFile
        path: root.dataDir + "/state.json"
        printErrors: false
    }
    FileView {
        id: minimapFile
        path: root.dataDir + "/minimap.json"
        printErrors: false
    }
    FileView {
        id: prefsFile
        path: root.dataDir + "/prefs.json"
        blockLoading: true
        printErrors: false
        atomicWrites: true
    }
    readonly property var world: parse(worldFile.text())
    readonly property var gameState: parse(stateFile.text())
    readonly property var minimapIndex: parse(minimapFile.text())
    property var prefs: null
    Component.onCompleted: prefs = parse(prefsFile.text()) || ({})

    // keeps state.json in step with the game's SavedVariables: `tabaf sync --watch` re-reads them
    // after every /reload or logout and says "updated"
    property string syncError: ""
    property string rebuilding: ""      // (OpenMap updated: the map's being made again from it, by itself)
    Process {
        id: watcher
        command: [root.cli, "sync", "--watch"]
        running: true
        stdout: SplitParser {
            onRead: (line) => {
                if (line.indexOf("rebuilding ") === 0) root.rebuilding = line.substring(11)
                else if (line.indexOf("rebuilt") === 0) { root.rebuilding = ""; worldFile.reload(); stateFile.reload() }
                if (line.indexOf("updated") === 0) {
                    root.syncError = ""
                    if (line.indexOf(" world") > 0) worldFile.reload()
                    if (line.indexOf(" minimap") > 0) minimapFile.reload()
                    stateFile.reload()
                }
            }
        }
        stderr: SplitParser { onRead: (line) => root.syncError = line.replace(/^tabaf:\s*/, "") }
        onExited: (code) => {
            if (code !== 0 && root.syncError === "") root.syncError = "the sync helper stopped (is `tabaf` installed? " + root.cli + ")"
            restart.start()
        }
    }
    Timer { id: restart; interval: 5000; onTriggered: watcher.running = true }
    Process {
        id: syncOnce
        command: [root.cli, "sync", "--quiet"]
        onExited: stateFile.reload()
    }

    // plans a route over the ground: `tabaf route <request>` (reading the game's terrain takes a few
    // seconds, so it runs here, outside the map, and keeps going if the window is hidden)
    property var routeJob: null
    property var queuedReq: null
    FileView {
        id: routeReqFile
        path: root.dataDir + "/route-request.json"
        blockWrites: true
        atomicWrites: true
        printErrors: false
    }
    Process {
        id: router
        command: [root.cli, "route", root.dataDir + "/route-request.json"]
        stdout: StdioCollector {
            onStreamFinished: root.routeDone(text)
        }
        stderr: SplitParser {
            onRead: (line) => {
                if (root.routeJob && root.routeJob.running)
                    root.routeJob = Object.assign({}, root.routeJob, { progress: line.replace(/^tabaf:\s*/, "") })
            }
        }
        onExited: (code) => {
            if (root.queuedReq) {
                var req = root.queuedReq
                root.queuedReq = null
                root.startRoute(req)
            } else {
                routeCheck.code = code
                routeCheck.restart()
            }
        }
    }
    Timer {
        // (its answer can come just after it exits: give it a moment, then say it stopped without one)
        id: routeCheck
        property int code: 0
        interval: 500
        onTriggered: {
            if (root.routeJob && root.routeJob.running && !router.running)
                root.routeJob = Object.assign({}, root.routeJob, { running: false, error: "the route planner stopped (exit " + code + "; is `tabaf` installed?)" })
        }
    }
    function planRoute(req) {
        if (router.running) {
            // (a newer plan: stop the old one, start this when it's gone)
            root.queuedReq = req
            root.routeJob = { req: req, running: true, progress: "", result: null, error: "" }
            router.running = false
            return
        }
        startRoute(req)
    }
    function startRoute(req) {
        routeReqFile.setText(JSON.stringify(req))
        root.routeJob = { req: req, running: true, progress: "", result: null, error: "" }
        router.running = true
    }
    function routeDone(text) {
        var job = root.routeJob
        if (!job || !job.running || root.queuedReq || !(text || "").trim()) return
        var r = parse(text.trim())
        if (!r || r.request !== job.req.id) return
        root.routeJob = Object.assign({}, job, { running: false, result: r, error: r.ok ? "" : (r.error || "") })
    }

    // the jobs the map does for you (no terminal): set up, rebuild, check, the minimap detail or the
    // ground again, niri's keys. One at a time; what it prints comes back line by line.
    property var job: null              // { kind, running, lines, code }
    property var keysInfo: null         // `tabaf keys`: niri, its version, our keys if they're set up
    Process {
        id: jobProc
        environment: ({ "PYTHONUNBUFFERED": "1" })
        stdout: SplitParser { onRead: (line) => root.jobLine(line) }
        stderr: SplitParser { onRead: (line) => root.jobLine(line) }
        onExited: (code) => root.jobDone(code)
    }
    function runJob(kind, args) {
        if (jobProc.running) return false
        root.job = { kind: kind, running: true, lines: [], code: null }
        jobProc.command = [root.cli].concat(args)
        jobProc.running = true
        return true
    }
    function jobLine(line) {
        if (!root.job) return
        var lines = root.job.lines.concat([line.replace(/^tabaf:\s*/, "")])
        if (lines.length > 400) lines = lines.slice(lines.length - 400)
        root.job = Object.assign({}, root.job, { lines: lines })
    }
    function jobDone(code) {
        if (!root.job) return
        var kind = root.job.kind
        root.job = Object.assign({}, root.job, { running: false, code: code })
        worldFile.reload()
        stateFile.reload()
        minimapFile.reload()
        syncOnce.running = true
        if (kind === "setup" && !watcher.running) watcher.running = true
        if (kind === "keys") checkKeys()
    }
    Process {
        id: keysProc
        command: [root.cli, "keys"]
        stdout: StdioCollector { onStreamFinished: root.keysInfo = root.parse(text.trim()) }
    }
    function checkKeys() { if (!keysProc.running) keysProc.running = true }

    // live position, only if it's turned on (the Map tab, and /there live on in game): `tabaf
    // live` reads the strip of coloured squares the addon draws, off the screen, while the map is up
    readonly property bool liveOn: !!(root.prefs && root.prefs.live === true)
    property var livePos: null          // { map, x, y, facing, seq, at }
    property var liveStatus: null       // { s, msg }
    FileView {
        id: screensFile
        path: root.dataDir + "/screens.json"
        atomicWrites: true
        printErrors: false
    }
    function writeScreens() {
        // (where each screen sits and its scale, for reading a patch of it)
        var out = []
        var list = Quickshell.screens
        for (var i = 0; i < list.length; i++) {
            var sc = list[i]
            out.push({ name: sc.name, x: sc.x, y: sc.y, width: sc.width, height: sc.height, scale: sc.devicePixelRatio || 1 })
        }
        screensFile.setText(JSON.stringify(out))
    }
    Connections {
        target: Quickshell
        function onScreensChanged() { if (root.liveOn) root.writeScreens() }
    }
    function updateLive() {
        var want = root.liveOn && root.shown
        if (want && !liveProc.running) { root.writeScreens(); liveProc.running = true }
        else if (!want && liveProc.running) liveProc.running = false
        if (!root.liveOn) { root.livePos = null; root.liveStatus = null }
    }
    onLiveOnChanged: updateLive()
    onShownChanged: updateLive()
    Process {
        id: liveProc
        command: [root.cli, "live"]
        stdout: SplitParser {
            onRead: (line) => {
                var o = root.parse(line)
                if (!o) return
                if (o.t === "pos") root.livePos = Object.assign({}, o, { at: Date.now() })
                else if (o.t === "status") root.liveStatus = o
            }
        }
        onExited: liveRestart.restart()
    }
    Timer { id: liveRestart; interval: 10000; onTriggered: root.updateLive() }

    property bool shown: true

    IpcHandler {
        target: "tabaf"
        function toggle(): void { root.shown = !root.shown }
        function show(): void { root.shown = true }
        function hide(): void { root.shown = false }
        // (1.8's over-the-game key: the map's own window now)
        function overlay(): void { root.shown = !root.shown }
        function window(): void { root.shown = true }
        function sync(): void { syncOnce.running = true }
    }

    Component {
        id: appComponent
        AtlasApp {
            world: root.world
            minimap: root.minimapIndex
            gameState: root.gameState
            dataUrl: "file://" + root.dataDir + "/"
            prefs: root.prefs || ({})
            syncError: root.syncError
            onCopyRequested: (text) => Quickshell.clipboardText = text
            onSyncRequested: syncOnce.running = true
            onSavePrefs: (p) => { root.prefs = p; prefsFile.setText(JSON.stringify(p)) }
            routeJob: root.routeJob
            onRouteRequested: (req) => root.planRoute(req)
            livePos: root.livePos
            liveStatus: root.liveStatus
            onCloseRequested: root.shown = false
            job: root.job
            keysInfo: root.keysInfo
            rebuilding: root.rebuilding
            cliPath: root.cli
            onJobRequested: (kind, args) => root.runJob(kind, args)
            onKeysCheckRequested: root.checkKeys()
        }
    }

    FloatingWindow {
        id: win
        visible: root.shown
        title: "There and Back Again Forever"
        implicitWidth: 1500
        implicitHeight: 940
        minimumSize: Qt.size(900, 560)
        color: "#1a130b"
        onClosed: Qt.quit()
        Loader {
            anchors.fill: parent
            active: win.visible
            sourceComponent: appComponent
            focus: true
        }
    }
}
