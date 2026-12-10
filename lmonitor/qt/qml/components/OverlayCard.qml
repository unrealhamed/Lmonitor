import QtQuick
import QtQuick.Shapes
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

// 1.31.0: the "Card" design of the overlay - the second choice next to the classic bar
// (Overlay > Design). The same data as the bar (backend.overlay: the groups and items the user
// switched on, in the user's order, with the same warning colors); only the drawing differs:
// one tile per group, rings for usage and temperatures, a big FPS number with its frame-time line.
//
// Honest numbers: a ring is drawn only from a real reading; a missing sensor shows "--" and an
// empty ring. No animation between readings (no made-up in-between values, no lag).
// Cheap: one tile per group (created when the number of groups changes, not on every reading);
// a reading only changes texts and arc angles. The rings are QtQuick Shapes (no JS painting).
Item {
    id: card
    // Persian: inside the mirrored main window this turns itself back (as the bar does)
    property bool upright: false
    onUprightChanged: Tr.rev++
    function checkUpright() { card.upright = Tr.rtl && card.parent !== null && Tr.mirrored(card.parent) }
    transform: Scale { origin.x: card.width / 2; xScale: card.upright ? -1 : 1 }
    Connections { target: Tr; function onLangChanged() { Qt.callLater(function () { card.checkUpright() }) } }
    Component.onCompleted: Qt.callLater(function () { card.checkUpright() })

    property var model: ({groups: [], graph: null})
    property var style: ({})
    property string edge: ""                       // as OverlayBar: the screen edge it touches
    readonly property bool horizontal: (style.layout || "h") === "h"
    readonly property var groups: (model && model.groups) ? model.groups : []
    readonly property int u: Math.round((style.text || 11) * 1.4)          // the bar's text size
    readonly property real bgAlpha: (style.alpha || 80) / 100
    readonly property color bg: style.bg_hex || "#101010"
    readonly property string fontName: style.font_resolved || "Consolas"
    readonly property string valueHex: style.value_hex || "#ffffff"
    readonly property int gap: Math.max(3, Math.round(u * 0.3))
    readonly property int pad: Math.max(4, Math.round(u * 0.5))
    readonly property int tileW: Math.round(u * 10.5)
    readonly property color capColor: Qt.rgba(1, 1, 1, 0.5)

    // the size of the content; the window around it only grows (see OverlayWindow)
    implicitWidth: grid.implicitWidth + 2 * gap
    implicitHeight: grid.implicitHeight + 2 * gap
    readonly property real cx: edge === "right" ? width - implicitWidth
                             : edge === "center" ? Math.round((width - implicitWidth) / 2) : 0
    readonly property bool atTop: edge === "left" || edge === "right" || edge === "center"

    function find(g, key) {
        var its = g && g.items ? g.items : []
        for (var i = 0; i < its.length; ++i) if (its[i].key === key) return its[i]
        return null
    }
    // ring keys and their captions; everything else is a small line under the rings
    readonly property var ringCaps: ({c_use: "LOAD", g_use: "LOAD", r_use: "USED", c_temp: "TEMP",
                                      g_temp: "TEMP", g_hot: "HOT SPOT"})
    function isRing(k) { return ringCaps[k] !== undefined }
    // 0..1 from a real reading, -1 when there is none ("--", "N/A")
    function frac(it) {
        if (!it) return -1
        var v = parseFloat(it.value)
        if (isNaN(v)) return -1
        return Math.max(0, Math.min(1, v / (it.key === "g_hot" ? 110 : 100)))
    }
    function achromatic(c) { var q = Qt.color(c); return Math.abs(q.r - q.g) < 0.06 && Math.abs(q.g - q.b) < 0.06 }
    // a warning color (warm / hot / busy) wins; else the group's own color (FPS white, RAM gray: a soft blue)
    function tone(it, tint) {
        if (it && it.color && !Qt.colorEqual(it.color, card.valueHex)) return it.color
        return achromatic(tint) ? "#7fc8ff" : tint
    }
    // "45 W", "2310 MHz" - but "4%", "67°C" stay together
    function unitText(u) { return !u ? "" : (/^[%°]/.test(u) ? "" : " ") + u }
    // a sensor without a reading still says what it is: "-- W", not a bare "--"
    readonly property var units: ({c_pow: "W", g_pow: "W", c_clk: "MHz", g_clk: "MHz", g_mem: "GB", r_amt: "GB"})
    function line(items) {             // "45 W  2300 MHz  0.8/8 GB"
        var s = []
        for (var i = 0; i < items.length; ++i) {
            var it = items[i]
            if (String(it.value) === "--" && !it.unit && units[it.key]) { s.push("-- " + units[it.key]); continue }
            s.push((it.tag ? it.tag + " " : "") + (it.value !== undefined ? it.value : it.text) + card.unitText(it.unit))
        }
        return s.join("   ")
    }

    Rectangle {                         // the card
        x: card.cx; width: card.implicitWidth; height: card.implicitHeight
        readonly property int r: Math.round(card.u * 0.75)
        topLeftRadius: card.atTop || card.edge === "left" ? 0 : r
        topRightRadius: card.atTop || card.edge === "right" ? 0 : r
        bottomLeftRadius: card.edge === "left" ? 0 : r
        bottomRightRadius: card.edge === "right" ? 0 : r
        color: Qt.rgba(Qt.color(card.bg).r, Qt.color(card.bg).g, Qt.color(card.bg).b, card.bgAlpha)
        border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.07)
    }

    Grid {
        id: grid
        x: card.cx + card.gap; y: card.gap
        columns: card.horizontal ? Math.max(1, card.groups.length) : 1
        spacing: card.gap
        // every tile of a column (vertical) or a row (horizontal) gets the same size
        readonly property real colW: {
            var m = card.tileW
            for (var i = 0; i < rep.count; ++i) { var t = rep.itemAt(i); if (t) m = Math.max(m, t.needW) }
            return m
        }
        readonly property real rowH: {
            var m = 0
            for (var i = 0; i < rep.count; ++i) { var t = rep.itemAt(i); if (t) m = Math.max(m, t.needH) }
            return m
        }
        Repeater {
            id: rep
            model: card.groups.length              // a tile per group; a reading does not rebuild them
            Rectangle {
                id: tile
                readonly property var g: card.groups[index] || null
                readonly property string kind: !g ? "" : g.name === "FPS" ? "fps"
                                              : (g.name === "CPU" || g.name === "GPU" || g.name === "RAM") ? "ring" : "text"
                readonly property real needW: (ld.item ? ld.item.implicitWidth : 0) + 2 * card.pad
                readonly property real needH: (ld.item ? ld.item.implicitHeight : 0) + 2 * card.pad
                width: card.horizontal ? needW : grid.colW
                height: card.horizontal ? grid.rowH : needH
                radius: Math.round(card.u * 0.5)
                color: Qt.rgba(1, 1, 1, 0.045)
                Loader {
                    id: ld
                    x: card.pad; y: card.pad
                    width: tile.width - 2 * card.pad
                    sourceComponent: tile.kind === "fps" ? fpsTile : tile.kind === "ring" ? ringTile
                                   : tile.kind === "text" ? textTile : null
                }
                Binding { target: ld.item; property: "g"; value: tile.g; when: ld.item !== null }
            }
        }
    }

    // ---- the group name, left of every tile
    component Label: Text {
        property int u: 15
        property string fontName: ""
        font.family: fontName; font.pixelSize: Math.round(u * 0.68); font.bold: true
        font.letterSpacing: u * 0.08
    }

    // ---- a ring: the value inside, a caption under it
    component Ring: Item {
        id: ring
        property real frac: -1                      // 0..1; -1 = no reading
        property color tone: "white"
        property string value: "--"
        property string unit: ""
        property string caption: ""
        property int u: 15
        property string fontName: ""
        property color capColor: "gray"
        readonly property int d: Math.round(u * 2.9)
        readonly property real sw: Math.max(2, Math.round(u * 0.2))
        implicitWidth: Math.max(d, cap.implicitWidth)
        implicitHeight: d + cap.implicitHeight + Math.round(u * 0.15)
        Shape {
            x: (ring.width - ring.d) / 2
            width: ring.d; height: ring.d
            preferredRendererType: Shape.CurveRenderer
            ShapePath {                             // the track
                strokeColor: Qt.rgba(1, 1, 1, 0.13); strokeWidth: ring.sw; fillColor: "transparent"
                PathAngleArc { centerX: ring.d / 2; centerY: ring.d / 2
                               radiusX: (ring.d - ring.sw) / 2; radiusY: radiusX; startAngle: 0; sweepAngle: 360 }
            }
            ShapePath {                             // the reading
                strokeColor: ring.frac > 0.004 ? ring.tone : "transparent"
                strokeWidth: ring.sw; fillColor: "transparent"; capStyle: ShapePath.RoundCap
                PathAngleArc { centerX: ring.d / 2; centerY: ring.d / 2
                               radiusX: (ring.d - ring.sw) / 2; radiusY: radiusX
                               startAngle: -90; sweepAngle: 360 * Math.max(0, ring.frac) }
            }
        }
        Row {
            x: (ring.width - width) / 2; y: (ring.d - height) / 2
            Text { id: val; text: ring.value; color: "white"; font.family: ring.fontName
                   font.pixelSize: ring.value.length > 3 ? Math.round(ring.u * 0.72) : Math.round(ring.u * 0.9) }
            Text { text: ring.unit; color: Qt.rgba(1, 1, 1, 0.65); font.family: ring.fontName
                   font.pixelSize: Math.round(ring.u * 0.52); anchors.baseline: val.baseline }
        }
        Text { id: cap; x: (ring.width - width) / 2; y: ring.d + Math.round(ring.u * 0.15)
               text: ring.caption; color: ring.capColor; font.family: ring.fontName
               font.pixelSize: Math.round(ring.u * 0.5); font.letterSpacing: ring.u * 0.06 }
    }

    // ---- FPS: the big number, frame time at the right, avg / 1% low, the frame-time line
    Component {
        id: fpsTile
        Item {
            id: ft
            property var g: null
            readonly property var main: card.find(g, "fps")
            readonly property var avg: card.find(g, "avg")
            readonly property var low: card.find(g, "low")
            readonly property var frame: card.find(g, "ft")
            readonly property var graph: card.model ? card.model.graph : null
            readonly property bool graphOn: !!(g && g.graph) && !!graph && graph.length > 1
            readonly property var big: main || avg || low || frame
            readonly property string bigKey: big ? big.key : ""
            implicitWidth: Math.max(top.implicitWidth, stats.implicitWidth, card.tileW - 2 * card.pad)
            implicitHeight: fcol.implicitHeight
            Column {
            id: fcol
            width: ft.width
            spacing: Math.round(card.u * 0.2)
            Item {
                id: top
                width: ft.width; height: Math.max(num.implicitHeight, ms.implicitHeight)
                implicitWidth: lab.implicitWidth + num.implicitWidth + ms.implicitWidth + card.u * 1.2
                Label { id: lab; u: card.u; fontName: card.fontName; text: ft.g ? ft.g.name : ""
                        color: ft.g ? ft.g.color : "white"; anchors.baseline: num.baseline }
                Text { id: num; x: lab.implicitWidth + Math.round(card.u * 0.5)
                       text: ft.big ? String(ft.big.value !== undefined ? ft.big.value : ft.big.text) : "--"
                       color: ft.big ? ft.big.color : "white"; font.family: card.fontName
                       font.pixelSize: String(text).length > 4 ? Math.round(card.u * 1.3) : Math.round(card.u * 2.0) }
                Text { id: ms; anchors.right: parent.right; anchors.baseline: num.baseline
                       visible: ft.frame !== null && ft.big !== null && ft.frame.key !== ft.big.key
                       text: ft.frame ? ft.frame.value + " " + (ft.frame.unit || "") : ""
                       color: ft.frame ? ft.frame.color : "white"; font.family: card.fontName
                       font.pixelSize: Math.round(card.u * 0.85) }
            }
            Row {
                id: stats
                visible: (ft.avg !== null && ft.avg.key !== ft.bigKey) || (ft.low !== null && ft.low.key !== ft.bigKey)
                spacing: Math.round(card.u * 0.8)
                Repeater {
                    model: 2                        // avg, 1% low (a count: a reading does not rebuild them)
                    Row {
                        readonly property var itm: index === 0 ? ft.avg : ft.low
                        visible: itm !== null && itm.key !== ft.bigKey
                        spacing: Math.round(card.u * 0.3)
                        Text { text: itm ? Tr.t(itm.key === "avg" ? "AVG" : "1% LOW") : ""
                               color: card.capColor; font.family: card.fontName
                               font.pixelSize: Math.round(card.u * 0.55); font.letterSpacing: card.u * 0.05
                               anchors.baseline: sv.baseline }
                        Text { id: sv; text: itm ? itm.value : ""; color: itm ? itm.color : "white"
                               font.family: card.fontName; font.pixelSize: Math.round(card.u * 0.8) }
                    }
                }
            }
            Sparkline {
                visible: ft.graphOn
                width: ft.width; height: visible ? Math.round(card.u * 1.7) : 0
                values: ft.graph || []
                // the scale follows the usual frame time (as the bar's line): spikes reach the top
                maxValue: { var v = (values || []).slice().sort(function (a, b) { return a - b })
                            return v.length ? Math.max(1, v[Math.floor(v.length / 2)] * 2.2) : 1 }
                slots: Math.max(2, values.length)
                slide: false
                fill: false
                lineWidth: Math.max(1, card.u * 0.09)
                color: "white"
            }
            }
        }
    }

    // ---- CPU / GPU / RAM: the name, rings, the other numbers in one line under them
    Component {
        id: ringTile
        Column {
            id: rt
            property var g: null
            readonly property var items: g && g.items ? g.items : []
            readonly property var rings: items.filter(function (it) { return card.isRing(it.key) })
            readonly property var amt: card.find(g, "r_amt")          // RAM: "5.1/16GB" big next to the ring
            readonly property var rest: items.filter(function (it) { return !card.isRing(it.key) && it.key !== "r_amt" })
            spacing: Math.round(card.u * 0.3)
            Row {
                id: head
                spacing: Math.round(card.u * 0.6)
                Label { u: card.u; fontName: card.fontName; text: rt.g ? rt.g.name : ""; width: Math.round(card.u * 2.6)
                        color: rt.g ? rt.g.color : "white"; anchors.verticalCenter: parent.verticalCenter }
                Repeater {
                    model: rt.rings.length          // a count: a reading only changes the values
                    Ring { readonly property var itm: rt.rings[index] || ({})
                           u: card.u; fontName: card.fontName; capColor: card.capColor
                           frac: card.frac(itm); tone: card.tone(itm, rt.g ? rt.g.color : "white")
                           value: String(itm.value !== undefined ? itm.value : itm.text)
                           unit: itm.unit === "°C" ? "°" : (itm.unit || "")
                           caption: Tr.t(card.ringCaps[itm.key] || "") }
                }
                Text { visible: rt.amt !== null; anchors.verticalCenter: parent.verticalCenter
                       text: rt.amt ? rt.amt.value + (rt.amt.unit || "") : ""
                       color: rt.amt ? rt.amt.color : "white"; font.family: card.fontName
                       font.pixelSize: Math.round(card.u * 1.05) }
            }
            Text { id: more; visible: rt.rest.length > 0; text: card.line(rt.rest)
                   color: Qt.rgba(1, 1, 1, 0.82); font.family: card.fontName; font.pixelSize: Math.round(card.u * 0.72) }
        }
    }

    // ---- NET / FAN / anything else: the name and its numbers
    Component {
        id: textTile
        Row {
            id: tt
            property var g: null
            spacing: Math.round(card.u * 0.6)
            Label { u: card.u; fontName: card.fontName; text: tt.g ? tt.g.name : ""; width: Math.round(card.u * 2.6)
                    color: tt.g ? tt.g.color : "white"; anchors.verticalCenter: parent.verticalCenter }
            Column {
                spacing: Math.round(card.u * 0.1)
                Repeater {
                    model: tt.g && tt.g.items ? tt.g.items.length : 0
                    Row {
                        readonly property var itm: tt.g.items[index] || ({})
                        spacing: Math.round(card.u * 0.3)
                        Text { visible: !!itm.tag; text: itm.tag || ""; color: card.capColor
                               font.family: card.fontName; font.pixelSize: Math.round(card.u * 0.75); anchors.baseline: tv.baseline }
                        Text { id: tv; text: (itm.value !== undefined ? itm.value : itm.text) + card.unitText(itm.unit)
                               color: itm.color; font.family: card.fontName; font.pixelSize: Math.round(card.u * 0.85) }
                    }
                }
            }
        }
    }
}
