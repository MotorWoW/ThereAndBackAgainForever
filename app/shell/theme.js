.pragma library
// There and Back Again Forever's look: Blizzard's dark leather and gold, as OpenMap's own panels use it.

var panel = "#f0150f09"          // panel background (dark leather, slightly see-through)
var panelSolid = "#1a130b"
var panel2 = "#2a1f12"           // raised rows / fields
var border = "#6e5326"           // gold-brown frame
var borderHi = "#c9a24a"
var gold = "#ffd100"             // GameFontNormal
var text = "#f1e4c3"             // GameFontHighlight, warmed
var muted = "#a2916c"
var faint = "#6f6450"
var red1 = "#8e1f12"             // Blizzard's red button
var red2 = "#5a110a"
var green = "#9ccf5a"
var explore = "#ffd140"          // OpenMap's places-to-explore gold (1, 0.82, 0.25)
var route = "#b3261a"            // the route's ink
var routeDark = "#3a1408"
var start = "#4fa34a"
var manual = "#5aa6e6"
var pin = "#e2574c"
var flight = "#5b8fe0"           // a route's flights
var sail = "#2f8f7a"             // ... and boats
var hearth = "#a478e0"           // ... and the hearthstone
var tomtom = "#e04030"
var alliance = "#4a86d8"
var horde = "#c8402e"
var neutral = "#e0c060"
var sea = "#807d69"              // OpenMap's sea where no map paints one (0.50, 0.49, 0.41)
var shadow = "#cc000000"

var speeds = [
    { name: "On foot", yps: 7.0 },
    { name: "60% mount", yps: 11.2 },
    { name: "100% mount", yps: 14.0 },
]

// danger by level (the game's quest colours), for the danger shading
var danger = { red: "#e0402e", orange: "#ee8a2c", yellow: "#e8d04a", green: "#5cbf4a", grey: "#9a9a9a" }
var dangerFill = { red: "#57e0402e", orange: "#4dee8a2c", yellow: "#42e8d04a", green: "#3d5cbf4a", grey: "#389a9a9a" }
var dangerTown = "#29e0402e"      // an enemy town's ring, inside
var dangerCity = "#4de0402e"      // ... an enemy city
var dangerEdge = "#e6e0402e"      // ... their edges
