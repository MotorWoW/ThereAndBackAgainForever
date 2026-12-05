import QtQuick
import "theme.js" as T

// A button in Blizzard's style: red and gold for the main action, dark leather otherwise.
Rectangle {
    id: b
    property string text: ""
    property bool primary: false
    property bool checked: false
    property string fontFamily: ""
    property int fontSize: 12
    signal clicked()

    readonly property bool hover: ma.containsMouse
    implicitWidth: label.implicitWidth + 22
    implicitHeight: 26
    radius: 3
    opacity: enabled ? 1 : 0.4
    border.width: 1
    border.color: (checked || hover) && enabled ? T.borderHi : T.border
    gradient: Gradient {
        GradientStop { position: 0; color: b.primary ? (b.hover ? "#ad2c19" : T.red1) : (b.checked ? "#4a3618" : (b.hover ? "#382a19" : "#2a1f13")) }
        GradientStop { position: 1; color: b.primary ? T.red2 : (b.checked ? "#2e2210" : "#17110a") }
    }

    Text {
        id: label
        anchors.centerIn: parent
        text: b.text
        color: b.primary || b.checked ? T.gold : T.text
        font.pixelSize: b.fontSize
        font.family: b.fontFamily !== "" ? b.fontFamily : Qt.application.font.family
    }
    MouseArea {
        id: ma
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: b.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
        onClicked: if (b.enabled) b.clicked()
    }
}
