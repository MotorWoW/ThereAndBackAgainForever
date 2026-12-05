import QtQuick
import "theme.js" as T

// A one-line text field.
Rectangle {
    id: f
    property alias text: input.text
    property string placeholder: ""
    property string fontFamily: ""
    signal accepted()
    signal escaped()
    function focusInput() { input.forceActiveFocus() }

    implicitHeight: 26
    radius: 3
    color: "#100b06"
    border.color: input.activeFocus ? T.borderHi : T.border

    TextInput {
        id: input
        anchors.fill: parent
        anchors.leftMargin: 8
        anchors.rightMargin: 8
        verticalAlignment: TextInput.AlignVCenter
        color: T.text
        selectionColor: "#7a5a20"
        font.pixelSize: 12
        clip: true
        selectByMouse: true
        onAccepted: f.accepted()
        Keys.onEscapePressed: { focus = false; f.escaped() }
    }
    Text {
        anchors.fill: input
        verticalAlignment: Text.AlignVCenter
        text: f.placeholder
        color: T.faint
        font.pixelSize: 12
        elide: Text.ElideRight
        visible: input.text === "" && !input.activeFocus
    }
}
