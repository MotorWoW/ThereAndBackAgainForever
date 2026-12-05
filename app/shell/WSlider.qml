import QtQuick
import "theme.js" as T

// A labelled slider: drag the gold knob, or click the track.
Item {
    id: sl
    property string text: ""
    property real from: 0
    property real to: 1
    property real step: 0.05
    property real value: 0
    property string suffix: ""
    property bool percent: false
    property string fontFamily: ""
    signal moved(real v)

    implicitHeight: 38
    readonly property real t: (value - from) / Math.max(1e-9, to - from)

    Text {
        anchors.left: parent.left
        anchors.top: parent.top
        text: sl.text
        color: T.text
        font.pixelSize: 12
        font.family: sl.fontFamily !== "" ? sl.fontFamily : Qt.application.font.family
    }
    Text {
        anchors.right: parent.right
        anchors.top: parent.top
        text: sl.percent ? Math.round(sl.value * 100) + "%" : (Math.round(sl.value / sl.step) * sl.step).toFixed(sl.step < 1 ? 2 : 0) + sl.suffix
        color: T.gold
        font.pixelSize: 12
    }
    Rectangle {
        id: track
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 6
        height: 4
        radius: 2
        color: "#0e0905"
        border.color: "#3a2c16"
        Rectangle { width: sl.t * parent.width; height: parent.height; radius: 2; color: T.border }
        Rectangle {
            x: sl.t * (track.width) - width / 2
            anchors.verticalCenter: parent.verticalCenter
            width: 12
            height: 12
            radius: 6
            color: ma.pressed ? T.gold : T.borderHi
            border.color: "#1a1208"
        }
    }
    MouseArea {
        id: ma
        anchors.fill: track
        anchors.margins: -8
        cursorShape: Qt.PointingHandCursor
        function set(mx) {
            var t = Math.max(0, Math.min(1, (mx - 8) / track.width))
            var v = sl.from + t * (sl.to - sl.from)
            v = Math.round(v / sl.step) * sl.step
            sl.moved(Math.max(sl.from, Math.min(sl.to, v)))
        }
        onPressed: (e) => set(e.x)
        onPositionChanged: (e) => { if (pressed) set(e.x) }
    }
}
