import QtQuick

// A marker fixed on the world but a fixed size on screen: it sits at (u, v) in world units and
// undoes the map's zoom (k = 1 / px per world unit). Its content is centred on that point.
Item {
    id: pin
    property real u: 0
    property real v: 0
    property real k: 1
    property string tip: ""
    property var view: null       // the MapView (for tooltips)
    default property alias content: holder.data

    x: u
    y: v
    width: 0
    height: 0

    Item {
        id: holder
        width: 0
        height: 0
        scale: pin.k
        transformOrigin: Item.Center
    }

    // hover for its tooltip (clicks go through to the map)
    MouseArea {
        visible: pin.tip !== ""
        x: -9 * pin.k
        y: -9 * pin.k
        width: 18 * pin.k
        height: 18 * pin.k
        hoverEnabled: true
        acceptedButtons: Qt.NoButton
        onEntered: if (pin.view) pin.view.showTip(pin.tip, pin)
        onExited: if (pin.view) pin.view.hideTip(pin)
    }
}
