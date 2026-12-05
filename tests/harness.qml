import QtQuick
import QtQuick.Window
import "../app/shell"

Window {
    width: 1600
    height: 950
    visible: true
    color: "black"
    function loadWorldLate() { app.world = worldData }
    property string lastReqJson: ""
    function finishRoute(job) { app.routeJob = job }
    function snap(path) { contentItem.grabToImage(function (r) { r.saveToFile(path) }) }
    AtlasApp {
        id: app
        objectName: "app"
        anchors.fill: parent
        world: lateWorld ? null : worldData
        gameState: stateData
        dataUrl: dataUrlCtx
        minimap: minimapData
        prefs: ({})
        onCopyRequested: (t) => console.log("COPY>>\n" + t + "\n<<COPY")
        onSavePrefs: (p) => console.log("PREFS saved: " + Object.keys(p).length + " keys")
        onRouteRequested: (req) => lastReqJson = JSON.stringify(req)
        onJobRequested: (kind, args) => console.log("JOB> " + kind + " " + JSON.stringify(args))
        onKeysCheckRequested: console.log("KEYS?")
    }
}
