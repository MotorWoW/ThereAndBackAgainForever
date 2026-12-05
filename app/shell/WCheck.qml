import QtQuick
import "theme.js" as T

// A tick box with its label.
Item {
    id: c
    property bool checked: false
    property string text: ""
    property color textColor: T.text
    property string fontFamily: ""
    signal toggled(bool on)

    implicitHeight: 20
    implicitWidth: box.width + 7 + label.implicitWidth

    Rectangle {
        id: box
        width: 14
        height: 14
        anchors.verticalCenter: parent.verticalCenter
        radius: 2
        color: "#120c06"
        border.color: ma.containsMouse ? T.borderHi : T.border
        Rectangle {
            anchors.centerIn: parent
            width: 8
            height: 8
            radius: 1
            color: T.gold
            visible: c.checked
        }
    }
    Text {
        id: label
        anchors.left: box.right
        anchors.leftMargin: 7
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        text: c.text
        color: c.textColor
        font.pixelSize: 12
        font.family: c.fontFamily !== "" ? c.fontFamily : Qt.application.font.family
        elide: Text.ElideRight
    }
    MouseArea {
        id: ma
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: c.toggled(!c.checked)
    }
}
