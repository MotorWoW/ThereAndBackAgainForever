import QtQuick
import "theme.js" as T
import "route.js" as R

// The explorer's panel, in three tabs: Zones (what's left to explore, zone by zone: tick them for a
// route), Route (how it may go, the stops in order with their times, copying it for the game, your
// own waypoints) and Map (layers). Folds to a slim rail (P). The logic lives in AtlasApp (`app`).
Rectangle {
    id: side
    property var app: null
    property int tab: 0
    property bool open: true
    property var collapsed: ({})
    readonly property string ff: app ? app.fontFamily : ""
    readonly property int fullWidth: 372
    color: T.panel
    border.color: T.border
    border.width: 1

    function show(t) { tab = t; app.panelOpen = true }

    component RailButton: Rectangle {
        id: rb
        property string text: ""
        property string tip: ""
        property bool on: false
        signal clicked()
        width: 34; height: 34; radius: 4
        color: rbMa.containsMouse ? "#3a2a16" : (on ? "#2c2114" : "transparent")
        border.color: on ? T.borderHi : T.border
        Text { anchors.centerIn: parent; text: rb.text; color: T.gold; font.pixelSize: 15; font.family: side.ff }
        MouseArea { id: rbMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: rb.clicked() }
        ToolTipText { visible: rbMa.containsMouse && rb.tip !== ""; text: rb.tip }
    }
    component ToolTipText: Rectangle {
        property string text: ""
        x: -width - 8
        y: 4
        z: 5
        width: ttt.implicitWidth + 12
        height: ttt.implicitHeight + 8
        radius: 3
        color: "#f0100b06"
        border.color: T.borderHi
        Text { id: ttt; anchors.centerIn: parent; text: parent.text; color: T.text; font.pixelSize: 11 }
    }

    component Heading: Item {
        property string text: ""
        width: parent ? parent.width : 0
        height: 30
        Text {
            anchors.left: parent.left
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 6
            text: parent.text
            color: T.gold
            font.pixelSize: 15
            font.family: side.ff
        }
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: 1
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: T.borderHi }
                GradientStop { position: 1; color: "transparent" }
            }
        }
    }

    component Bar: Rectangle {
        property real value: 0
        property color fill: T.gold
        height: 6
        radius: 3
        color: "#0e0905"
        border.color: "#3a2c16"
        Rectangle {
            width: Math.max(0, Math.min(1, parent.value)) * (parent.width - 2)
            height: parent.height - 2
            x: 1; y: 1
            radius: 2
            color: parent.fill
        }
    }

    component Small: Text {
        color: T.muted
        font.pixelSize: 11
        wrapMode: Text.WordWrap
        lineHeight: 1.1
    }

    component Scroller: Rectangle {
        property Flickable flick
        anchors.right: parent.right
        anchors.rightMargin: 3
        y: flick.y + flick.visibleArea.yPosition * flick.height
        width: 3
        height: flick.visibleArea.heightRatio * flick.height
        radius: 1.5
        color: T.border
        visible: flick.visible && flick.contentHeight > flick.height
    }

    // ---------------------------------------------------------------- the rail (folded)
    Column {
        id: rail
        visible: !side.open
        x: 6
        y: 12
        width: 34
        spacing: 8
        RailButton { text: "‹"; tip: "Open the panel (P)"; onClicked: side.app.panelOpen = true }
        Item { width: 1; height: 4 }
        RailButton { text: "Z"; tip: "Zones"; on: side.tab === 0; onClicked: side.show(0) }
        RailButton { text: "R"; tip: "Route"; on: side.tab === 1; onClicked: side.show(1) }
        RailButton { text: "M"; tip: "Map"; on: side.tab === 2; onClicked: side.show(2) }
        RailButton { text: "S"; tip: "Setup"; on: side.tab === 3; onClicked: side.show(3) }
        Item { width: 1; height: 6 }
        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            text: side.app && side.app.totals.total ? Math.floor(100 * side.app.totals.done / side.app.totals.total) + "%" : ""
            color: T.gold
            font.pixelSize: 11
            font.family: side.ff
        }
        Bar {
            x: 14
            width: 6
            height: 80
            value: 0
            Rectangle {
                anchors.bottom: parent.bottom
                anchors.bottomMargin: 1
                x: 1
                width: 4
                radius: 2
                height: (side.app && side.app.totals.total ? side.app.totals.done / side.app.totals.total : 0) * (parent.height - 2)
                color: T.gold
            }
        }
        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            visible: side.app && !!side.app.route
            text: side.app && side.app.route ? side.app.route.stops.length + "\nstops\n\n" + side.app.routeTimeShort : ""
            color: T.text
            font.pixelSize: 10
            lineHeight: 1.1
        }
        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            visible: side.app && side.app.planning
            text: "…"
            color: T.gold
            font.pixelSize: 16
        }
    }

    Item {
        id: full
        width: side.fullWidth
        height: side.height
        visible: side.open || side.width > 60
        opacity: side.open ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 120 } }

    // ---------------------------------------------------------------- title and character
    Column {
        id: head
        x: 16
        y: 12
        width: full.width - 32
        spacing: 8
        Item {
            width: parent.width
            height: title.height + sub.height + 2
            WButton {
                anchors.right: parent.right
                anchors.top: parent.top
                text: "›"
                implicitWidth: 28
                implicitHeight: 24
                fontFamily: side.ff
                onClicked: side.app.panelOpen = false
            }
            Text {
                id: title
                width: parent.width - 36
                text: "There and Back Again"
                color: T.gold
                font.pixelSize: 24
                fontSizeMode: Text.HorizontalFit
                minimumPixelSize: 18
                font.family: side.ff
                style: Text.Raised
                styleColor: "#000000"
            }
            Row {
                id: sub
                anchors.top: title.bottom
                anchors.topMargin: 2
                spacing: 8
                Text {
                    id: forever
                    text: "FOREVER"
                    color: T.gold
                    opacity: 0.85
                    font.pixelSize: 12
                    font.letterSpacing: 3
                    font.family: side.ff
                }
                Text {
                    anchors.baseline: forever.baseline
                    text: "·  an explorer's chart"
                    color: T.muted
                    font.pixelSize: 12
                    font.italic: true
                    font.family: side.ff
                }
            }
        }
        Rectangle {
            width: parent.width
            height: charCol.implicitHeight + 14
            color: T.panel2
            radius: 4
            border.color: T.border
            Column {
                id: charCol
                x: 10; y: 7
                width: parent.width - 20
                spacing: 4
                Row {
                    spacing: 8
                    Text {
                        id: charName
                        text: side.app && side.app.charData ? side.app.charData.name : "No character yet"
                        color: T.text
                        font.pixelSize: 15
                        font.family: side.ff
                    }
                    Text {
                        anchors.baseline: charName.baseline
                        text: side.app && side.app.charData ? ("level " + (side.app.charData.level || "?") + " " + side.app.className(side.app.charData["class"])) : ""
                        color: T.muted
                        font.pixelSize: 11
                    }
                }
                Small { width: parent.width; text: side.app ? side.app.syncText : "" }
                Item {
                    width: parent.width
                    height: 18
                    Text {
                        text: side.app ? (side.app.totals.done + " of " + side.app.totals.total + " places explored") : ""
                        color: T.text
                        font.pixelSize: 12
                        font.family: side.ff
                    }
                    Text {
                        anchors.right: parent.right
                        text: side.app && side.app.totals.total ? Math.floor(100 * side.app.totals.done / side.app.totals.total) + "%" : ""
                        color: T.gold
                        font.pixelSize: 12
                        font.family: side.ff
                    }
                }
                Bar { width: parent.width; value: side.app && side.app.totals.total ? side.app.totals.done / side.app.totals.total : 0 }
                Flow {
                    width: parent.width
                    spacing: 6
                    topPadding: 2
                    visible: side.app && side.app.chars.length > 1
                    Repeater {
                        model: side.app ? side.app.chars : []
                        delegate: WButton {
                            required property var modelData
                            text: modelData.name
                            checked: side.app.charKey === modelData.key
                            fontFamily: side.ff
                            fontSize: 11
                            implicitHeight: 22
                            onClicked: side.app.setChar(modelData.key)
                        }
                    }
                }
            }
        }
        Row {
            spacing: 6
            WButton { text: "Zones"; checked: side.tab === 0; fontFamily: side.ff; onClicked: side.tab = 0 }
            WButton { text: side.app && side.app.planning ? "Route (…)" : side.app && side.app.route ? "Route (" + side.app.route.stops.length + ")" : "Route"; checked: side.tab === 1; fontFamily: side.ff; onClicked: side.tab = 1 }
            WButton { text: "Map"; checked: side.tab === 2; fontFamily: side.ff; onClicked: side.tab = 2 }
            WButton { text: side.app && side.app.jobRunning ? "Setup (…)" : "Setup"; checked: side.tab === 3; fontFamily: side.ff; onClicked: side.tab = 3 }
        }
    }

    // ---------------------------------------------------------------- Zones
    Flickable {
        id: zonesFlick
        visible: side.tab === 0
        anchors.top: head.bottom
        anchors.topMargin: 8
        anchors.bottom: planBar.top
        anchors.left: parent.left
        anchors.right: parent.right
        contentHeight: zonesCol.implicitHeight + 16
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        Column {
            id: zonesCol
            x: 16
            width: zonesFlick.width - 32
            spacing: 6
            Small {
                width: parent.width
                visible: side.app && !side.app.hasGeometry
                color: "#e0a060"
                text: "Log in with the There and Back Again Forever addon enabled and type /reload once: the map then knows where every zone sits and what you've explored."
            }
            Small { width: parent.width; text: "Tick zones to put their unexplored places on a route. Click a name to fly there." }
            Flow {
                width: parent.width
                spacing: 6
                WButton { text: "All unfinished"; fontFamily: side.ff; fontSize: 11; implicitHeight: 22; onClicked: side.app.selectUnfinished() }
                WButton { text: "In view"; fontFamily: side.ff; fontSize: 11; implicitHeight: 22; onClicked: side.app.selectInView() }
                WButton { text: "None"; fontFamily: side.ff; fontSize: 11; implicitHeight: 22; onClicked: side.app.selectNone() }
                WCheck {
                    text: "show finished"
                    fontFamily: side.ff
                    textColor: T.muted
                    checked: side.app ? side.app.showFinished : false
                    onToggled: (on) => side.app.showFinished = on
                }
            }
            Row {
                spacing: 6
                Text { text: "Order"; color: T.muted; font.pixelSize: 12; anchors.verticalCenter: parent.verticalCenter; width: 44 }
                WButton { text: "A to Z"; checked: side.app && side.app.zoneOrder !== "close"; fontFamily: side.ff; fontSize: 11; implicitHeight: 22; onClicked: side.app.zoneOrder = "name" }
                WButton { text: "Nearest to done"; checked: side.app && side.app.zoneOrder === "close"; fontFamily: side.ff; fontSize: 11; implicitHeight: 22; onClicked: side.app.zoneOrder = "close" }
            }
            Repeater {
                model: side.app ? side.app.contGroups : []
                delegate: Column {
                    id: group
                    required property var modelData
                    readonly property bool shut: !!side.collapsed[modelData.name]
                    width: zonesCol.width
                    spacing: 2
                    Item {
                        width: parent.width
                        height: 28
                        Text {
                            anchors.bottom: parent.bottom
                            anchors.bottomMargin: 5
                            id: gname
                            text: (group.shut ? "▸ " : "▾ ") + group.modelData.name
                            color: T.gold
                            font.pixelSize: 14
                            font.family: side.ff
                        }
                        Text {
                            anchors.left: gname.right
                            anchors.leftMargin: 8
                            anchors.baseline: gname.baseline
                            text: group.modelData.zonesDone + " of " + group.modelData.zones.length + " zones"
                            color: T.faint
                            font.pixelSize: 11
                        }
                        Text {
                            anchors.right: gbar.left
                            anchors.rightMargin: 8
                            anchors.bottom: parent.bottom
                            anchors.bottomMargin: 6
                            text: group.modelData.done + " / " + group.modelData.total
                            color: T.muted
                            font.pixelSize: 11
                        }
                        Bar {
                            id: gbar
                            anchors.right: parent.right
                            anchors.rightMargin: 4
                            anchors.bottom: parent.bottom
                            anchors.bottomMargin: 9
                            width: 52
                            value: group.modelData.total ? group.modelData.done / group.modelData.total : 0
                        }
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                var c = Object.assign({}, side.collapsed)
                                c[group.modelData.name] = !group.shut
                                side.collapsed = c
                            }
                        }
                    }
                    Repeater {
                        model: group.shut ? [] : group.modelData.zones
                        delegate: Rectangle {
                            id: zrow
                            required property var modelData
                            readonly property bool finished: modelData.done >= modelData.total
                            visible: !finished || side.app.showFinished
                            width: group.width
                            height: visible ? 24 : 0
                            radius: 3
                            color: rowMa.containsMouse ? "#2c2114" : "transparent"
                            WCheck {
                                anchors.left: parent.left
                                anchors.leftMargin: 4
                                anchors.verticalCenter: parent.verticalCenter
                                width: 18
                                checked: !!side.app.selected[zrow.modelData.map]
                                visible: !zrow.finished
                                onToggled: (on) => side.app.setSelected(zrow.modelData.map, on)
                            }
                            Text {
                                anchors.left: parent.left
                                anchors.leftMargin: 28
                                anchors.right: count.left
                                anchors.rightMargin: 8
                                anchors.verticalCenter: parent.verticalCenter
                                text: zrow.modelData.name
                                color: zrow.finished ? T.green : T.text
                                font.pixelSize: 12
                                font.family: side.ff
                                elide: Text.ElideRight
                            }
                            Text {
                                id: count
                                anchors.right: bar.left
                                anchors.rightMargin: 8
                                anchors.verticalCenter: parent.verticalCenter
                                text: side.app.zoneOrder === "close" && !zrow.finished ? (zrow.modelData.total - zrow.modelData.done) + " left"
                                                                                     : zrow.modelData.done + "/" + zrow.modelData.total
                                color: zrow.finished ? T.green : T.muted
                                font.pixelSize: 11
                            }
                            Bar {
                                id: bar
                                anchors.right: parent.right
                                anchors.rightMargin: 4
                                anchors.verticalCenter: parent.verticalCenter
                                width: 52
                                fill: zrow.finished ? T.green : T.gold
                                value: zrow.modelData.total ? zrow.modelData.done / zrow.modelData.total : 0
                            }
                            MouseArea {
                                id: rowMa
                                anchors.fill: parent
                                anchors.leftMargin: 26
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: side.app.flyToZone(zrow.modelData.map)
                            }
                        }
                    }
                }
            }
        }
    }
    Scroller { flick: zonesFlick }
    Rectangle {
        id: planBar
        visible: side.tab === 0
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.margins: 1
        height: visible ? 50 : 0
        color: "#1f170d"
        Rectangle { width: parent.width; height: 1; color: T.border }
        Text {
            x: 16
            anchors.verticalCenter: parent.verticalCenter
            text: side.app ? side.app.plannable + (side.app.plannable === 1 ? " stop" : " stops") + " ticked" : ""
            color: T.muted
            font.pixelSize: 12
            font.family: side.ff
        }
        WButton {
            anchors.right: parent.right
            anchors.rightMargin: 16
            anchors.verticalCenter: parent.verticalCenter
            text: "Plan route"
            primary: true
            fontFamily: side.ff
            enabled: side.app && side.app.plannable > 0 && !side.app.planning
            onClicked: { side.app.planRoute(); side.tab = 1 }
        }
    }

    // ---------------------------------------------------------------- Route
    Flickable {
        id: routeFlick
        visible: side.tab === 1
        anchors.top: head.bottom
        anchors.topMargin: 8
        anchors.bottom: parent.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        contentHeight: routeCol.implicitHeight + 16
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        Column {
            id: routeCol
            x: 16
            width: routeFlick.width - 32
            spacing: 8
            Row {
                spacing: 6
                Text { text: "Start"; color: T.muted; font.pixelSize: 12; anchors.verticalCenter: parent.verticalCenter; width: 44 }
                WButton { text: "Where I am"; checked: side.app && side.app.startMode === "me"; enabled: side.app && side.app.hasPos; fontFamily: side.ff; fontSize: 11; implicitHeight: 22; onClicked: side.app.startMode = "me" }
                WButton { text: side.app && side.app.mapPicking ? "Click the map…" : "Pick on map"; checked: side.app && side.app.startMode === "pick"; fontFamily: side.ff; fontSize: 11; implicitHeight: 22; onClicked: side.app.beginPickStart() }
                WButton { text: "Anywhere"; checked: side.app && side.app.startMode === "free"; fontFamily: side.ff; fontSize: 11; implicitHeight: 22; onClicked: side.app.startMode = "free" }
            }
            Flow {
                width: parent.width
                spacing: 6
                Text { text: "Speed"; color: T.muted; font.pixelSize: 12; height: 22; verticalAlignment: Text.AlignVCenter; width: 44 }
                WButton {
                    text: side.app && side.app.mountSpeed > 0 ? "My mount (" + side.app.pctOf(side.app.mountSpeed) + "%)" : "My mount"
                    checked: side.app && side.app.usingGameSpeed
                    enabled: side.app && side.app.mountSpeed > 0
                    fontFamily: side.ff
                    fontSize: 11
                    implicitHeight: 22
                    onClicked: side.app.autoSpeed = true
                }
                Repeater {
                    model: T.speeds
                    delegate: WButton {
                        required property var modelData
                        required property int index
                        text: modelData.name
                        checked: side.app && !side.app.usingGameSpeed && side.app.speed === index
                        fontFamily: side.ff
                        fontSize: 11
                        implicitHeight: 22
                        onClicked: { side.app.autoSpeed = false; side.app.speed = index }
                    }
                }
            }
            Small { width: parent.width; color: T.faint; text: side.app ? side.app.speedText : "" }
            Row {
                spacing: 6
                Text { text: "Flights"; color: T.muted; font.pixelSize: 12; anchors.verticalCenter: parent.verticalCenter; width: 44 }
                Repeater {
                    model: [{ k: "off", n: "Off" }, { k: "known", n: "Ones I have" }, { k: "all", n: "All of my faction's" }]
                    delegate: WButton {
                        required property var modelData
                        text: modelData.n
                        checked: side.app && side.app.flights === modelData.k
                        enabled: side.app && side.app.useGround && side.app.groundReady
                        fontFamily: side.ff
                        fontSize: 11
                        implicitHeight: 22
                        onClicked: side.app.flights = modelData.k
                    }
                }
            }
            Column {
                width: parent.width
                spacing: 5
                WCheck {
                    width: parent.width
                    fontFamily: side.ff
                    text: "Follow the ground: round mountains, over bridges"
                    checked: side.app ? side.app.useGround : true
                    enabled: side.app && side.app.groundReady
                    onToggled: (on) => side.app.useGround = on
                }
                WCheck {
                    width: parent.width
                    fontFamily: side.ff
                    text: "Boats and zeppelins"
                    checked: side.app ? side.app.boats : true
                    onToggled: (on) => side.app.boats = on
                }
                WCheck {
                    width: parent.width
                    fontFamily: side.ff
                    text: "Jump down safe drops (to about 15 yards)"
                    checked: side.app ? side.app.drops : false
                    enabled: side.app && side.app.useGround && side.app.groundReady
                    onToggled: (on) => side.app.drops = on
                }
                Small {
                    width: parent.width
                    visible: text !== ""
                    color: "#e0a060"
                    text: side.app ? side.app.groundText : ""
                }
                Small {
                    width: parent.width
                    visible: text !== "" && side.app.flights !== "off" && side.app.groundReady && side.app.useGround
                    text: side.app ? side.app.flightsText : ""
                }
                WCheck {
                    width: parent.width
                    fontFamily: side.ff
                    text: "Use my hearthstone where it's quicker"
                    checked: side.app ? side.app.useHearth : true
                    enabled: side.app && side.app.useGround && side.app.groundReady
                    onToggled: (on) => side.app.useHearth = on
                }
                Small {
                    width: parent.width
                    visible: side.app && side.app.useHearth && side.app.groundReady && side.app.useGround
                    text: side.app ? side.app.hearthText + " The route waits for its cooldown only where waiting is still quicker." : ""
                }
                WCheck {
                    width: parent.width
                    fontFamily: side.ff
                    text: "Keep away from danger"
                    checked: side.app ? side.app.avoidDanger : false
                    enabled: side.app && side.app.useGround && side.app.groundReady
                    onToggled: (on) => side.app.avoidDanger = on
                }
                Small {
                    width: parent.width
                    visible: side.app && side.app.avoidDanger && side.app.groundReady && side.app.useGround
                    text: "Routes go round zones where every monster is 5 or more levels above " + (side.app && side.app.charData ? side.app.charData.name + " (level " + side.app.charData.level + ")" : "you") +
                          ", and the other faction's towns and cities, where that's not much longer. Not where you have a stop: you chose to go there."
                }
                WCheck {
                    width: parent.width
                    fontFamily: side.ff
                    text: side.app && side.app.missingFlights.length ? "Pick up the flight paths I'm missing (" + side.app.missingFlights.length + ")" : "Pick up the flight paths I'm missing"
                    checked: side.app ? side.app.collectFlights : false
                    enabled: side.app && side.app.missingFlights.length > 0
                    onToggled: (on) => side.app.collectFlights = on
                }
                Small { width: parent.width; visible: text !== ""; text: side.app ? side.app.collectText : "" }
                Row {
                    width: parent.width
                    spacing: 8
                    Small { width: parent.width - (resetPace.visible ? resetPace.width + 8 : 0); color: T.faint; text: side.app ? side.app.paceText : "" }
                    WButton {
                        id: resetPace
                        visible: side.app && side.app.learned.n > 0
                        text: "Reset"
                        fontFamily: side.ff
                        fontSize: 11
                        implicitHeight: 22
                        onClicked: side.app.resetPace()
                    }
                }
            }
            Row {
                spacing: 8
                WButton {
                    text: side.app && side.app.route ? "Plan again" : "Plan route"
                    primary: !(side.app && side.app.route)
                    fontFamily: side.ff
                    enabled: side.app && side.app.plannable > 0 && !side.app.planning
                    onClicked: side.app.planRoute()
                }
                WButton {
                    text: "Clear"
                    fontFamily: side.ff
                    enabled: side.app && !!side.app.route
                    onClicked: side.app.clearRoute()
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: side.app ? side.app.plannable + " stops ticked" : ""
                    color: T.muted
                    font.pixelSize: 11
                }
            }
            Rectangle {
                width: parent.width
                visible: side.app && side.app.planning
                height: visible ? 44 : 0
                color: T.panel2
                radius: 4
                border.color: T.borderHi
                Text {
                    x: 10; y: 7
                    text: "Planning over the ground…"
                    color: T.gold
                    font.pixelSize: 13
                    font.family: side.ff
                }
                Text {
                    x: 10; y: 25
                    width: parent.width - 20
                    elide: Text.ElideRight
                    text: side.app && side.app.routeJob ? (side.app.routeJob.progress || "") : ""
                    color: T.muted
                    font.pixelSize: 11
                }
            }
            Small {
                width: parent.width
                visible: side.app && !side.app.route && !side.app.planning
                text: "Tick zones on the Zones tab (and add any waypoints of your own below), then plan: the planner finds the quickest way through every stop, from where you start, and times it."
            }
            Small {
                width: parent.width
                visible: text !== ""
                color: "#e0a060"
                text: side.app ? side.app.planNote : ""
            }
            Rectangle {
                width: parent.width
                visible: side.app && !!side.app.route
                height: visible ? sumCol.implicitHeight + 16 : 0
                color: T.panel2
                radius: 4
                border.color: T.border
                Column {
                    id: sumCol
                    x: 10; y: 8
                    width: parent.width - 20
                    spacing: 6
                    Text {
                        width: parent.width
                        text: side.app ? side.app.routeSummary : ""
                        color: T.text
                        font.pixelSize: 13
                        font.family: side.ff
                        wrapMode: Text.WordWrap
                    }
                    Small {
                        width: parent.width
                        visible: text !== ""
                        color: T.text
                        text: side.app ? side.app.routeBreakdown : ""
                    }
                    Repeater {
                        model: side.app && side.app.route && side.app.route.warnings ? side.app.route.warnings : []
                        delegate: Small {
                            required property var modelData
                            width: sumCol.width
                            color: "#e0a060"
                            text: modelData
                        }
                    }
                    Small {
                        width: parent.width
                        visible: side.app && side.app.route && side.app.route.ground
                        text: "Times are estimates: the ground and buildings from the game's files, flights at their real speed, boats about 4½ minutes with the wait."
                        color: T.faint
                    }
                    WButton {
                        text: "Copy for the game"
                        primary: true
                        fontFamily: side.ff
                        onClicked: side.app.copyRoute()
                    }
                    Small {
                        width: parent.width
                        text: side.app && side.app.copied ? "Copied " + side.app.gameStops.length + " waypoints. In game type /there and press Ctrl+V (TomTom's /ttpaste takes it too)."
                                                           : "In game: /there, then Ctrl+V. TomTom's arrow then moves on by itself: round what's in the way, to each flight and boat, and on as you explore each place."
                        color: side.app && side.app.copied ? T.green : T.muted
                    }
                }
            }
            Rectangle {
                width: parent.width
                visible: side.app && !!side.app.route
                height: visible ? Math.min(stopList.contentHeight + 8, 360) : 0
                color: "#120c07"
                radius: 4
                border.color: T.border
                ListView {
                    id: stopList
                    anchors.fill: parent
                    anchors.margins: 4
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    model: side.app ? side.app.routeRows : []
                    delegate: Rectangle {
                        id: srow
                        required property var modelData
                        readonly property bool isStop: modelData.type === "stop"
                        width: stopList.width
                        height: 20
                        radius: 2
                        color: sma.containsMouse ? "#2c2114" : "transparent"
                        Text {
                            id: num
                            width: 30
                            anchors.verticalCenter: parent.verticalCenter
                            horizontalAlignment: Text.AlignRight
                            visible: srow.isStop
                            text: srow.isStop ? (srow.modelData.index + 1) + "." : ""
                            color: srow.isStop && srow.modelData.stop.kind === "manual" ? T.manual : T.gold
                            font.pixelSize: 11
                        }
                        Rectangle {
                            visible: !srow.isStop
                            x: 18; anchors.verticalCenter: parent.verticalCenter
                            width: 12; height: 12; radius: 3
                            color: srow.modelData.type === "fly" ? T.flight : srow.modelData.type === "hearth" ? T.hearth : T.sail
                            Text { anchors.centerIn: parent; text: srow.modelData.type === "fly" ? "F" : srow.modelData.type === "hearth" ? "H" : "B"; color: "white"; font.pixelSize: 8; font.bold: true }
                        }
                        Text {
                            anchors.left: num.right
                            anchors.leftMargin: 6
                            anchors.right: eta.left
                            anchors.rightMargin: 6
                            anchors.verticalCenter: parent.verticalCenter
                            text: srow.isStop ? srow.modelData.stop.title : srow.modelData.text
                            color: srow.isStop ? T.text : T.muted
                            font.pixelSize: 11
                            font.italic: !srow.isStop
                            elide: Text.ElideRight
                        }
                        Text {
                            id: eta
                            anchors.right: del.left
                            anchors.rightMargin: 8
                            anchors.verticalCenter: parent.verticalCenter
                            text: srow.isStop ? (srow.modelData.eta !== undefined ? R.fmtShort(srow.modelData.eta) : "")
                                              : (srow.modelData.secs ? "+" + R.fmtShort(srow.modelData.secs) : "")
                            color: srow.isStop ? T.muted : T.faint
                            font.pixelSize: 10
                        }
                        MouseArea {
                            id: sma
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                if (srow.isStop) side.app.flyToStop(srow.modelData.index)
                                else if (srow.modelData.at) side.app.map.flyToZoom(srow.modelData.at.u, srow.modelData.at.v, 6)
                            }
                        }
                        Text {
                            id: del
                            anchors.right: parent.right
                            anchors.rightMargin: 6
                            anchors.verticalCenter: parent.verticalCenter
                            text: "✕"
                            visible: srow.isStop
                            color: dma.containsMouse ? T.tomtom : T.faint
                            font.pixelSize: 11
                            MouseArea { id: dma; anchors.fill: parent; anchors.margins: -4; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; enabled: srow.isStop && !side.app.planning; onClicked: side.app.removeStop(srow.modelData.index) }
                        }
                    }
                }
            }
            Small {
                width: parent.width
                visible: side.app && !!side.app.route
                color: T.faint
                text: "Times are when you'd reach each stop from the start. Click a stop to fly there; ✕ takes it out" + (side.app && side.app.route && side.app.route.ground ? " (and plans again)." : ".")
            }

            Heading { text: "Waypoints of your own" }
            Small { width: parent.width; text: "Herbs, a quest, a trainer: type them as TomTom does, or right-click the map (Shift+click works too). They join the next route you plan." }
            Row {
                width: parent.width
                spacing: 6
                WField {
                    id: way
                    width: parent.width - addBtn.width - 6
                    placeholder: "/way Elwynn Forest 42.1 65.3 Herbs"
                    onAccepted: addBtn.add()
                }
                WButton {
                    id: addBtn
                    text: "Add"
                    fontFamily: side.ff
                    function add() {
                        var err = side.app.addWayText(way.text)
                        wayErr.text = err || ""
                        if (!err) way.text = ""
                    }
                    onClicked: add()
                }
            }
            Small { id: wayErr; width: parent.width; color: "#e07050"; visible: text !== "" }
            Repeater {
                model: side.app ? side.app.manual : []
                delegate: Item {
                    id: mrow
                    required property var modelData
                    required property int index
                    width: routeCol.width
                    height: 20
                    readonly property var placed: side.app.withWorld(modelData)
                    Rectangle { x: 4; y: 6; width: 8; height: 8; rotation: 45; color: T.manual }
                    Text {
                        x: 20
                        anchors.verticalCenter: parent.verticalCenter
                        width: parent.width - 40
                        text: (mrow.modelData.title || "Waypoint") + "  ·  " + mrow.placed.zone + " " + (mrow.modelData.x * 100).toFixed(1) + ", " + (mrow.modelData.y * 100).toFixed(1)
                        color: T.text
                        font.pixelSize: 11
                        elide: Text.ElideRight
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: if (mrow.placed.u !== null) side.app.map.flyToZoom(mrow.placed.u, mrow.placed.v, 6) }
                    }
                    Text {
                        anchors.right: parent.right
                        anchors.rightMargin: 6
                        anchors.verticalCenter: parent.verticalCenter
                        text: "✕"
                        color: xma.containsMouse ? T.tomtom : T.faint
                        font.pixelSize: 11
                        MouseArea { id: xma; anchors.fill: parent; anchors.margins: -4; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: side.app.removeManual(mrow.index) }
                    }
                }
            }
        }
    }
    Scroller { flick: routeFlick }

    // ---------------------------------------------------------------- Map
    Flickable {
        id: mapFlick
        visible: side.tab === 2
        anchors.top: head.bottom
        anchors.topMargin: 8
        anchors.bottom: parent.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        contentHeight: mapCol.implicitHeight + 16
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        Column {
            id: mapCol
            x: 16
            width: mapFlick.width - 32
            spacing: 8
            Heading { text: "On the map" }
            Column {
                spacing: 6
                width: parent.width
                WCheck { width: parent.width; fontFamily: side.ff; text: "Shade what I haven't explored"; checked: side.app.map.showShade; onToggled: (on) => side.app.map.showShade = on }
                WCheck { width: parent.width; fontFamily: side.ff; text: "Places to explore (gold)"; checked: side.app.map.showExplore; onToggled: (on) => side.app.map.showExplore = on }
                WCheck { width: parent.width; fontFamily: side.ff; text: "Dungeon and raid entrances"; checked: side.app.map.showDungeons; onToggled: (on) => side.app.map.showDungeons = on }
                WCheck { width: parent.width; fontFamily: side.ff; text: "Flight masters"; checked: side.app.map.showFlights; onToggled: (on) => side.app.map.showFlights = on }
                WCheck { width: parent.width; fontFamily: side.ff; text: "Boats and zeppelins"; checked: side.app.map.showBoats; onToggled: (on) => side.app.map.showBoats = on }
                WCheck { width: parent.width; fontFamily: side.ff; text: "TomTom waypoints"; checked: side.app.map.showTomTom; onToggled: (on) => side.app.map.showTomTom = on }
                WCheck { width: parent.width; fontFamily: side.ff; text: "Danger by level"; checked: side.app.map.showDanger; onToggled: (on) => side.app.map.showDanger = on }
                Flow {
                    width: parent.width
                    spacing: 10
                    visible: side.app && side.app.map.showDanger
                    Repeater {
                        model: [{ c: T.danger.red, n: "5+ above you" }, { c: T.danger.orange, n: "above" }, { c: T.danger.yellow, n: "your level" },
                                { c: T.danger.green, n: "below" }, { c: T.danger.grey, n: "far below" }]
                        delegate: Row {
                            required property var modelData
                            spacing: 4
                            Rectangle { width: 10; height: 10; radius: 2; color: parent.modelData.c; anchors.verticalCenter: parent.verticalCenter }
                            Text { text: parent.modelData.n; color: T.muted; font.pixelSize: 11 }
                        }
                    }
                }
                Small {
                    width: parent.width
                    visible: side.app && side.app.map.showDanger
                    text: !(side.app && side.app.charData && side.app.charData.level) ? "Needs your character's level: /reload in game."
                          : "Each zone's places tinted by its levels against " + side.app.charData.name + " (level " + side.app.charData.level + "), as the game colours quests. Red rings: the other faction's towns (round its flight masters); its cities shaded red."
                }
                WCheck { width: parent.width; fontFamily: side.ff; text: "Continent and sea names"; checked: side.app.map.showLabels; onToggled: (on) => side.app.map.showLabels = on }
                WCheck { width: parent.width; fontFamily: side.ff; text: "The game's minimap up close (OpenMap's detail)"; checked: side.app.map.showMinimap; onToggled: (on) => side.app.map.showMinimap = on }
            }
            Small { width: parent.width; text: side.app ? side.app.minimapText : "" }
            Column {
                width: parent.width
                spacing: 4
                visible: side.app && side.app.map.showMinimap
                WSlider {
                    width: parent.width
                    text: "Minimap strength"
                    percent: true
                    value: side.app.map.miniStrength
                    fontFamily: side.ff
                    onMoved: (v) => side.app.map.miniStrength = v
                }
                WSlider {
                    width: parent.width
                    text: "Minimap detail from zoom (1 = the whole world)"
                    from: 1; to: 60; step: 1; suffix: "x"
                    value: side.app.map.miniFrom
                    fontFamily: side.ff
                    onMoved: (v) => side.app.map.miniFrom = v
                }
                WSlider {
                    width: parent.width
                    text: "Minimap detail, most opacity"
                    percent: true
                    value: side.app.map.miniMost
                    fontFamily: side.ff
                    onMoved: (v) => side.app.map.miniMost = v
                }
                Small { width: parent.width; text: "OpenMap's settings, at its defaults (45%, 20x, 85%). For its detailed look at every zoom, set \"from zoom\" to 1." }
            }
            Heading { text: "Routes" }
            WCheck {
                width: parent.width
                fontFamily: side.ff
                text: "Show where routes can go (the ground)"
                checked: side.app.map.showGround
                enabled: side.app && side.app.groundReady
                onToggled: (on) => side.app.map.showGround = on
            }
            Flow {
                width: parent.width
                spacing: 10
                visible: side.app && side.app.groundReady
                Repeater {
                    model: [{ c: "#28a03c", n: "walkable" }, { c: "#d22818", n: "too steep" }, { c: "#286ee6", n: "swimming" },
                            { c: "#ff7800", n: "lava, slime" }, { c: "#e6c85a", n: "bridges, floors" }]
                    delegate: Row {
                        required property var modelData
                        spacing: 4
                        Rectangle { width: 10; height: 10; radius: 2; color: parent.modelData.c; anchors.verticalCenter: parent.verticalCenter }
                        Text { text: parent.modelData.n; color: T.muted; font.pixelSize: 11 }
                    }
                }
            }
            Small { width: parent.width; visible: text !== ""; color: "#e0a060"; text: side.app ? side.app.groundText : "" }
            Heading { text: "Live position" }
            WCheck {
                width: parent.width
                fontFamily: side.ff
                text: "Live position: follow where I am"
                checked: side.app ? side.app.liveOn : false
                onToggled: (on) => side.app.liveOn = on
            }
            Small {
                width: parent.width
                visible: !!side.app && !side.app.liveOn && side.app.liveInGame
                color: T.gold
                text: "Live position is on in game: tick it here too and the map follows you."
            }
            Small {
                width: parent.width
                color: "#e0a060"
                text: "Off by default, and it has to be on in two places: here, and in game (type /there, then Options, then Live position; it asks you to accept a disclaimer first). The addon then draws a small strip of coloured squares at the top-left of the screen, and the map reads it off the screen to move your arrow as you play. Reading the screen from outside the game is a grey area with Blizzard: use it at your own risk."
            }
            Small {
                width: parent.width
                visible: text !== ""
                color: side.app && side.app.liveWhere ? "#8fd18f" : T.text
                text: side.app ? side.app.liveText : ""
            }
            Heading { text: "Pins" }
            Small {
                width: parent.width
                text: side.app && side.app.pins.length ? "Notes on the map (not route stops). Click one to go to it." : "None yet. Right-click the map and choose \"Pin a note here\": pins are notes on the map, not route stops."
            }
            Repeater {
                model: side.app ? side.app.pins : []
                delegate: Item {
                    id: prow
                    required property var modelData
                    required property int index
                    width: mapCol.width
                    height: 20
                    readonly property var placed: side.app.withWorld(modelData)
                    Rectangle { x: 3; y: 5; width: 10; height: 10; radius: 5; color: T.pin; border.color: "white"; border.width: 1 }
                    Text {
                        x: 20
                        anchors.verticalCenter: parent.verticalCenter
                        width: parent.width - 40
                        text: (prow.modelData.title || "Pin") + "  ·  " + prow.placed.zone + " " + (prow.modelData.x * 100).toFixed(1) + ", " + (prow.modelData.y * 100).toFixed(1)
                        color: T.text
                        font.pixelSize: 11
                        elide: Text.ElideRight
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: if (prow.placed.u !== null) { side.app.map.flyToZoom(prow.placed.u, prow.placed.v, 6); side.app.map.flash = { u: prow.placed.u, v: prow.placed.v, at: Date.now() } }
                        }
                    }
                    Text {
                        anchors.right: parent.right
                        anchors.rightMargin: 6
                        anchors.verticalCenter: parent.verticalCenter
                        text: "✕"
                        color: pxma.containsMouse ? T.tomtom : T.faint
                        font.pixelSize: 11
                        MouseArea { id: pxma; anchors.fill: parent; anchors.margins: -4; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: side.app.removePin(prow.index) }
                    }
                }
            }
            WCheck {
                width: parent.width
                fontFamily: side.ff
                text: "Pins in game (as TomTom waypoints)"
                checked: side.app ? side.app.pinsInGame : false
                onToggled: (on) => side.app.pinsInGame = on
            }
            Small {
                width: parent.width
                color: "#e0a060"
                text: "Off by default. When it's on, the map writes your pins into the addon's folder; in game, turn on Desktop pins in /there's options (it asks you to accept a disclaimer first) and /reload. The TSM and Raider.IO apps update their addons the same way, but Blizzard has never said it's allowed: a grey area, so use it at your own risk."
            }
            Heading { text: "Keys" }
            Small {
                width: parent.width
                text: "Drag or arrow keys: pan  ·  wheel, + and −: zoom (to 48x, as OpenMap)  ·  Home: whole world  ·  F or middle-click: find me  ·  P: fold the panel  ·  double-click: zoom in  ·  right-click: waypoints, pins, plan a zone"
            }
            Heading { text: "About" }
            Small {
                width: parent.width
                text: "The map's art and data come from OpenMap (openmap.world, MIT), drawn from Blizzard's own maps and read from your installed copy. Explored areas come from the There and Back Again Forever addon each time you /reload or log out."
            }
            Small {
                width: parent.width
                color: T.faint
                text: side.app && side.app.world && side.app.world.openmap ? "OpenMap " + side.app.world.openmap.version : ""
            }
        }
    }
    Scroller { flick: mapFlick }

    // ---------------------------------------------------------------- Setup (everything a terminal used to do)
    Flickable {
        id: setupFlick
        visible: side.tab === 3
        anchors.top: head.bottom
        anchors.topMargin: 8
        anchors.bottom: parent.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        contentHeight: setupCol.implicitHeight + 16
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        onVisibleChanged: if (visible && side.app) side.app.keysCheckRequested()
        Column {
            id: setupCol
            x: 16
            width: setupFlick.width - 32
            spacing: 8
            readonly property var job: side.app ? side.app.job : null
            readonly property bool busy: !!(side.app && side.app.jobRunning)

            Heading { text: "The map" }
            Small {
                width: parent.width
                text: !side.app || !side.app.world ? "Not set up yet. Set up finds the game and OpenMap, installs the addon and builds the map (a few minutes the first time)."
                      : "Built from OpenMap " + (side.app.world.openmap ? side.app.world.openmap.version : "?") + ". It's made again by itself when OpenMap updates."
            }
            Flow {
                width: parent.width
                spacing: 6
                WButton {
                    text: side.app && side.app.world ? "Rebuild the map" : "Set up"
                    primary: !(side.app && side.app.world)
                    fontFamily: side.ff
                    onClicked: if (!setupCol.busy) { if (side.app.world) side.app.runJob("build"); else side.app.runSetup("") }
                }
                WButton {
                    visible: !!(side.app && side.app.world)
                    text: "Full setup again"
                    fontFamily: side.ff
                    onClicked: if (!setupCol.busy) side.app.runSetup("")
                }
            }
            Small {
                width: parent.width
                visible: !!(side.app && side.app.world)
                color: T.faint
                text: "Full setup finds the game again, reinstalls the addon and reads the ground and the minimap from the game's files again (a few minutes)."
            }
            Column {
                width: parent.width
                spacing: 6
                visible: !!(side.app && side.app.needGameFolder)
                Small {
                    width: parent.width
                    color: T.gold
                    text: "Setup couldn't find WoW Forever. Paste the game's \"World of Warcraft\" folder, the one inside your Wine prefix (for example ~/Faugus/battlenet/drive_c/Program Files (x86)/World of Warcraft):"
                }
                WField {
                    id: wowField
                    width: parent.width
                    placeholder: "…/drive_c/Program Files (x86)/World of Warcraft"
                    fontFamily: side.ff
                    onAccepted: if (text.trim() !== "") side.app.runSetup(text.trim())
                }
                WButton {
                    text: "Use this folder"
                    primary: true
                    fontFamily: side.ff
                    onClicked: if (wowField.text.trim() !== "") side.app.runSetup(wowField.text.trim())
                }
            }

            // what the last job said
            Column {
                width: parent.width
                spacing: 4
                visible: !!setupCol.job
                Text {
                    width: parent.width
                    wrapMode: Text.WordWrap
                    font.pixelSize: 12
                    font.family: side.ff
                    readonly property var j: setupCol.job
                    readonly property string jobTitle: j && side.app ? (side.app.jobTitles[j.kind] || j.kind) : ""
                    readonly property string jobLast: j && j.lines.length ? j.lines[j.lines.length - 1] : ""
                    color: !j || j.running ? T.gold : j.code === 0 ? "#8fd18f" : "#e0603a"
                    text: !j ? "" : j.running ? jobTitle + "…"
                          : j.kind === "keys" ? jobLast
                          : j.code === 0 ? jobTitle + ": done." + ({ setup: " Start the game (or /reload) with the addon on.", build: " /reload in game for the addon's new list of places." }[j.kind] || "")
                          : jobTitle + ": didn't finish. The last lines below say why."
                }
                Rectangle {
                    width: parent.width
                    visible: !!setupCol.job && setupCol.job.kind !== "keys" && setupCol.job.lines.length > 0
                    height: Math.min(240, logText.implicitHeight + 12)
                    color: "#0e0905"
                    border.color: "#3a2c16"
                    radius: 3
                    Flickable {
                        id: logFlick
                        anchors.fill: parent
                        anchors.margins: 6
                        contentHeight: logText.implicitHeight
                        clip: true
                        boundsBehavior: Flickable.StopAtBounds
                        onContentHeightChanged: contentY = Math.max(0, contentHeight - height)
                        Text {
                            id: logText
                            width: logFlick.width
                            wrapMode: Text.WrapAnywhere
                            color: T.muted
                            font.pixelSize: 10
                            font.family: "monospace"
                            text: setupCol.job ? setupCol.job.lines.join("\n") : ""
                        }
                    }
                }
            }

            Heading { text: side.app && side.app.keysInfo && side.app.keysInfo.platform === "windows" ? "Keys" : "Keys (niri)" }
            Small {
                width: parent.width
                readonly property var k: side.app ? side.app.keysInfo : null
                color: k && k.setUp ? "#8fd18f" : T.muted
                text: !k ? "Checking…"
                      : k.platform === "windows" ? (k.error ? k.error
                          : k.setUp ? "Set: " + k.keys.toggle + " shows or hides the map, from anywhere (the game too)."
                          : "Off. A key that shows or hides the map from anywhere, the game too.")
                      : !k.niri ? "niri isn't running here. In your desktop's keyboard settings, add a shortcut that runs  " + (side.app.cliPath || "tabaf") + " toggle  to show or hide the map."
                      : !k.includes ? "This needs niri 25.11 or newer (you have " + k.version + "): update niri, then come back."
                      : k.byHand ? "Your niri config already has a key for the map: " + (k.byHand.toggle || k.byHand.overlay) + " shows or hides it."
                      : k.setUp ? "Set: " + k.keys.toggle + " shows or hides the map. Change it here any time."
                      : "A key for niri that shows or hides the map, from anywhere."
            }
            Column {
                width: parent.width
                spacing: 6
                id: keysCol
                readonly property bool win: !!(side.app && side.app.keysInfo && side.app.keysInfo.platform === "windows")
                visible: win || !!(side.app && side.app.keysInfo && side.app.keysInfo.niri && side.app.keysInfo.includes && !side.app.keysInfo.byHand)
                Row {
                    spacing: 8
                    WField {
                        id: toggleKey
                        width: 130
                        fontFamily: side.ff
                        text: side.app && side.app.keysInfo ? (side.app.keysInfo.keys || side.app.keysInfo.defaults).toggle : "Mod+Alt+M"
                    }
                    Small { anchors.verticalCenter: parent.verticalCenter; text: "shows or hides the map" }
                }
                Flow {
                    width: parent.width
                    spacing: 6
                    WButton {
                        text: side.app.keysInfo && side.app.keysInfo.setUp ? "Change the key" : keysCol.win ? "Use this key" : "Add this key to niri"
                        primary: !(side.app.keysInfo && side.app.keysInfo.setUp)
                        fontFamily: side.ff
                        onClicked: if (!setupCol.busy) side.app.addKeys(toggleKey.text.trim())
                    }
                    WButton {
                        visible: !!(side.app.keysInfo && side.app.keysInfo.setUp)
                        text: keysCol.win ? "Turn it off" : "Remove it"
                        fontFamily: side.ff
                        onClicked: if (!setupCol.busy) side.app.removeKeys()
                    }
                }
                Small {
                    width: parent.width
                    color: T.faint
                    text: keysCol.win ? "Ctrl, Alt, Shift or Win with a letter or number (Ctrl+Alt+M), or F1 to F24. The map takes the key from every other program while it runs, the game included, so pick one you don't use in WoW. A key another program already holds can't be taken."
                          : "Mod is the Super (Windows) key. It goes in a file of its own, tabaf.kdl beside niri's config.kdl, with one include line at the top of config.kdl (your config is backed up first). niri checks it before anything changes and picks it up straight away. A key you already use is left alone."
                }
            }

            Heading { text: "From the game's files" }
            Small { width: parent.width; text: side.app ? side.app.minimapText : "" }
            WButton {
                text: side.app && side.app.minimap && side.app.minimap.continents ? "Make the minimap detail again" : "Make the minimap detail now"
                fontFamily: side.ff
                visible: !!(side.app && side.app.hasGeometry)
                onClicked: if (!setupCol.busy) side.app.runJob("minimap")
            }
            Small { width: parent.width; text: side.app ? (side.app.groundText || "Ground read: routes go round mountains, water and buildings.") : "" }
            WButton {
                text: side.app && side.app.groundReady ? "Read the ground again" : "Read the ground now"
                fontFamily: side.ff
                visible: !!(side.app && side.app.world)
                onClicked: if (!setupCol.busy) side.app.runJob("terrain")
            }
            Small { width: parent.width; color: T.faint; text: "Both are read from your game's own files once; read them again after a big game patch." }

            Heading { text: "Check the setup" }
            WButton {
                text: "Check"
                fontFamily: side.ff
                onClicked: if (!setupCol.busy) side.app.runJob("doctor")
            }
            Small { width: parent.width; text: "What the map found: the game, OpenMap, the addon, your saved data, and anything missing." }
        }
    }
    Scroller { flick: setupFlick }
    }
}
