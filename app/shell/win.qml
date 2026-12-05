// There and Back Again Forever on Windows: the same map (AtlasApp) as on Linux, in a plain Qt window.
// `host` (tabaf/winapp.py) does what shell.qml does with Quickshell there: the map's files, the
// helper jobs, the key.
import QtQuick
import QtQuick.Window

QtObject {
    id: root

    function parse(t) {
        if (!t) return null
        try { return JSON.parse(t) } catch (e) { return null }
    }
    readonly property var world: parse(host.worldText)
    readonly property var gameState: parse(host.stateText)
    readonly property var minimapIndex: parse(host.minimapText)
    property var prefs: parse(host.prefsText) || ({})

    property Component appComponent: Component {
        AtlasApp {
            objectName: "app"
            world: root.world
            minimap: root.minimapIndex
            gameState: root.gameState
            dataUrl: host.dataUrl
            prefs: root.prefs || ({})
            syncError: host.syncError
            onCopyRequested: (text) => host.copy(text)
            onSyncRequested: host.syncNow()
            onSavePrefs: (p) => { root.prefs = p; host.savePrefs(JSON.stringify(p)) }
            routeJob: host.routeJob
            onRouteRequested: (req) => host.planRoute(req)
            livePos: host.livePos
            liveStatus: host.liveStatus
            onCloseRequested: host.setShown(false)
            job: host.job
            keysInfo: host.keysInfo
            rebuilding: host.rebuilding
            cliPath: host.cliPath
            onJobRequested: (kind, args) => host.runJob(kind, args)
            onKeysCheckRequested: host.checkKeys()
        }
    }

    property Window main: Window {
        id: win
        objectName: "mainWindow"
        visible: host.shown
        title: "There and Back Again Forever"
        width: 1500
        height: 940
        minimumWidth: 900
        minimumHeight: 560
        color: "#1a130b"
        // (closing it hides it to the tray, where the keys still bring it back; with no tray, it quits)
        onClosing: (close) => { if (hasTray) { close.accepted = false; host.setShown(false) } else host.quit() }
        onVisibleChanged: if (visible) { raise(); requestActivate() }
        function snap(path) { contentItem.grabToImage(function (r) { r.saveToFile(path) }) }      // (tests)
        Loader {
            anchors.fill: parent
            active: win.visible
            sourceComponent: root.appComponent
            focus: true
        }
    }
}
