import QtQuick
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

// The overlay bar (1.43.0: the "smart bar"). Used by the real overlay window AND the previews, so what you see in the
// settings is what the game shows (there with sample numbers and `still`).
// model: Backend.overlay_view - {groups: [{name, color, items: [{key, tag, value, unit, off}]}], graph, simple, off}
// style: backend.settings
//   Simple (model.simple)  a small capsule: FPS and 1% Low. A part that is off joins it with its load and its
//                          temperature, until it is normal again. "Always open" (bar_open): its four numbers stay on show.
//   Custom                 the same capsule with the numbers the user picked; layout "v": one glass strip, a row for each
//                          group with its colour on the left and the names in one column. Its temperatures and
//                          loads are white, yellow, red or dark red (engine.Thresholds): no glow, nothing is added (user, 2026-12-25).
// All letters and numbers have one size (user: small units and labels were hard to read). Cheap: one text for a group's numbers; a reading only changes the
// texts whose numbers changed.
Item {
    id: bar
    // Persian: inside the mirrored main window this turns itself back, so time runs left to right
    property bool upright: false
    onUprightChanged: Tr.rev++                  // texts inside check their direction again
    function checkUpright() { bar.upright = Tr.rtl && bar.parent !== null && Tr.mirrored(bar.parent) }
    transform: Scale { origin.x: bar.width / 2; xScale: bar.upright ? -1 : 1 }
    Connections { target: Tr; function onLangChanged() { Qt.callLater(function () { if (typeof bar.checkUpright === "function") bar.checkUpright() }) } }
    property var model: ({groups: [], graph: null})
    property var style: ({})
    property bool still: false                  // a fixed picture: no timer, nothing glides
    property bool paced: false                  // the overlay's window gives the beat of the frame-time line (OverlayWindow.qml)
    readonly property bool sliding: !still && (rowLine.sliding || stripLine.sliding)
    function beat(dt) { if (rowLine.sliding) rowLine.step(); if (stripLine.sliding) stripLine.step() }
    property string side: "left"                // where it stands in its window: the window may be wider than the bar
    readonly property bool simple: !!model && model.simple === true
    readonly property bool open: style.bar_open === true
    readonly property bool horizontal: simple || (style.layout || "h") === "h"
    readonly property real k: (style.text || 11) / 11
    readonly property real a: (style.alpha === undefined ? 60 : style.alpha) / 100
    readonly property color warm: "#ffb14a"
    readonly property string fontName: style.font_resolved || "Consolas"
    component Tx: OverlayText { font.family: bar.fontName; glass: bar.a }
    readonly property int px: Math.round((style.text || 11) * 1.4)
    readonly property int margin: Math.round(12 * k)      // room for the glow
    readonly property int padX: Math.round((horizontal ? 13 : 0) * k)
    readonly property int padY: Math.round((horizontal ? 5 : 0) * k)
    readonly property bool alarm: simple && (model.groups || []).some(function (g) { return bar.isOff(g) })
    function isOff(g) { return g.items.some(function (x) { return x.off === true }) }
    readonly property bool graphOn: !simple && !!model.graph && model.graph.length > 1

    // ---- the glass, and its place in the window
    readonly property real wantW: (horizontal ? row.implicitWidth : col.implicitWidth) + 2 * padX
    property real glassW: wantW
    Behavior on glassW { enabled: bar.simple && !bar.still && bar.ready; NumberAnimation { duration: Motion.ms(320); easing.type: Easing.OutCubic } }
    property bool ready: false
    readonly property real glassH: (horizontal ? Math.round(px * 1.35) : col.implicitHeight) + 2 * padY
    // The window of a smart bar has room for two parts from the start: a window that changes its size over a game costs the
    // game frames. restW: the bar when nothing is off.
    readonly property real spare: simple && !still ? 17 * px : 0
    property real restW: 0
    onRow0WChanged: if (!alarm || !restW) restW = row0W
    onAlarmChanged: if (!alarm) restW = row0W
    implicitWidth: Math.ceil((still ? wantW : Math.max(row0W, restW + spare)) + 2 * margin)
    implicitHeight: Math.ceil(glassH + 2 * margin)
    readonly property real row0W: horizontal ? groupsRow.implicitWidth + graphCell.width + 2 * padX : wantW
    width: implicitWidth; height: implicitHeight
    readonly property real glassX: side === "right" ? width - margin - glassW : side === "center" ? Math.round((width - glassW) / 2) : margin

    function hex(c, f) {                                   // #AARRGGBB for styled text
        c = Qt.color(c)
        function h(v) { var s = Math.round(v * 255).toString(16); return s.length < 2 ? "0" + s : s }
        return "#" + h(c.a * f) + h(c.r) + h(c.g) + h(c.b)
    }
    function esc(t) { return String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;") }
    // one group's numbers: the value and its unit bold, the names between them a little quieter
    function markup(g) {
        var s = ""
        for (var i = 0; i < g.items.length; ++i) {
            var it = g.items[i], c = bar.simple ? (it.off ? bar.warm : "#ffffff") : it.tone || "#ffffff"
            if (i > 0) s += "&nbsp;"
            if (it.tag) s += "<font color='" + hex(bar.simple ? c : "#ffffff", 0.72) + "'>" + esc(it.tag) + "</font>&nbsp;"
            s += "<font color='" + hex(c, 1) + "'><b>" + esc(it.value) + esc(it.unit || "") + "</b></font>"
        }
        return s
    }
    ListModel { id: lm }
    property bool reorder: false
    function sync() {
        var gs = (model && model.groups) ? model.groups : []
        if (simple && !open) gs = gs.filter(function (g) { return g.name === "FPS" || bar.isOff(g) })
        var keep = {}
        for (var i = 0; i < gs.length; ++i) keep[gs[i].name] = true
        for (var r = lm.count - 1; r >= 0; --r) if (!keep[lm.get(r).name]) lm.remove(r)
        for (var n = 0; n < gs.length; ++n) {
            var idx = -1, d = {name: gs[n].name, tint: String(gs[n].color), html: markup(gs[n]), off: isOff(gs[n])}
            for (var j = n; j < lm.count; ++j) if (lm.get(j).name === d.name) { idx = j; break }
            if (idx < 0) { lm.insert(n, d); continue }
            if (idx !== n) { if (!bar.still) { bar.reorder = true; moved.restart() } lm.move(idx, n, 1) }
            for (var f in d) if (lm.get(n)[f] !== d[f]) lm.setProperty(n, f, d[f])
        }
    }
    // the width is right at once, not one picture later (OverlayWindow sizes its window by it)
    function settle() {
        for (var i = 0; i < cells.count; ++i) { var c = cells.itemAt(i); if (c) c.inner.forceLayout() }
        groupsRow.forceLayout(); row.forceLayout(); col.forceLayout()
    }
    onModelChanged: sync()
    onStyleChanged: sync()
    Component.onCompleted: { sync(); Qt.callLater(function () { if (typeof bar.checkUpright === "function") { bar.checkUpright(); bar.ready = true } }) }
    Timer { id: moved; interval: 450; onTriggered: bar.reorder = false }
    Transition { id: glide; NumberAnimation { properties: "x,y"; duration: Motion.ms(280); easing.type: Easing.OutCubic } }
    component Split: Rectangle { width: 1; height: Math.round(bar.px * 1.0); color: Qt.rgba(1, 1, 1, 0.2) }
    component Glow: Rectangle {                  // behind the one group that is off
        radius: Math.min(height / 2, 9 * bar.k); color: Qt.rgba(bar.warm.r, bar.warm.g, bar.warm.b, 0.16)
        border.width: 1; border.color: Qt.rgba(bar.warm.r, bar.warm.g, bar.warm.b, 0.42)
    }

    OverlayGlass {
        id: glass
        x: bar.glassX; y: bar.margin; width: bar.glassW; height: bar.glassH; k: bar.k; still: bar.still
        radius: bar.horizontal ? height / 2 : Math.round(12 * bar.k)
        alpha: bar.a; alarm: bar.alarm; shadow: false
    }

    Item {                                       // ---- the capsule
        visible: bar.horizontal; clip: bar.simple && !bar.still
        x: glass.x; y: glass.y; width: glass.width; height: glass.height
        Row {
            id: row
            x: bar.padX; anchors.verticalCenter: parent.verticalCenter
            spacing: 0
            Row {
                id: groupsRow
                move: bar.reorder ? glide : null
                Repeater {
                    id: cells
                    model: bar.horizontal ? lm : null
                    Item {
                        id: cell
                        property alias inner: inner
                        readonly property int lead: index > 0 ? Math.round(17 * bar.k) : 0
                        width: lead + inner.width; height: bar.glassH - 2 * bar.padY
                        Split { visible: index > 0; x: Math.round(8 * bar.k); anchors.verticalCenter: parent.verticalCenter }
                        Glow { visible: model.off && bar.simple && bar.open; x: cell.lead - 6 * bar.k; width: inner.width + 12 * bar.k; height: parent.height + 2 * bar.k; y: -bar.k }
                        Row {
                            id: inner
                            x: cell.lead; spacing: Math.round(6 * bar.k); anchors.verticalCenter: parent.verticalCenter
                            Tx { text: model.name; color: model.name === "FPS" ? Qt.rgba(1, 1, 1, 0.78) : model.tint
                                          font.pixelSize: bar.px; font.weight: Font.Bold; anchors.baseline: vals.baseline }
                            // as wide as its widest text of the last seconds: the bar does not step sideways each time a
                            // number gets or loses a digit (98% <-> 100%)
                            Tx { id: vals; text: model.html; textFormat: Text.StyledText
                                   property real held: 0
                                   function hold() {
                                       if (bar.still || implicitWidth >= held || held - implicitWidth > bar.px * 1.3) { held = implicitWidth; shrink.stop() }
                                       else if (!shrink.running) shrink.start()
                                   }
                                   onImplicitWidthChanged: hold()
                                   Component.onCompleted: hold()
                                   property Timer _t: Timer { id: shrink; interval: 10000; onTriggered: vals.held = vals.implicitWidth }
                                   width: Math.max(held, implicitWidth)
                                   font.pixelSize: bar.px }
                        }
                    }
                }
            }
            Item {                               // the frame-time graph
                id: graphCell
                visible: bar.graphOn && bar.horizontal; anchors.verticalCenter: parent.verticalCenter
                width: visible ? Math.round(17 * bar.k + 78 * bar.k) : 0; height: Math.round(18 * bar.k)
                Split { x: Math.round(8 * bar.k); anchors.verticalCenter: parent.verticalCenter }
                FrameGraph {
                    id: rowLine
                    paced: bar.paced; still: bar.still; x: Math.round(17 * bar.k); width: Math.round(78 * bar.k); height: parent.height
                    values: bar.horizontal && bar.graphOn ? bar.model.graph : []; gap: bar.model.graph_gap || 0; atMs: bar.model.graph_ms || 0
                    color: "white"; lineWidth: 1.3 * bar.k
                }
            }
        }
    }

    Column {                                     // ---- the strip: a row for each group
        id: col
        visible: !bar.horizontal
        x: glass.x; y: glass.y
        readonly property real nameW: Math.round(34 * bar.k)
        move: bar.reorder ? glide : null
        Repeater {
            model: bar.horizontal ? null : lm
            Item {
                implicitWidth: Math.round(10 * bar.k) + col.nameW + Math.round(8 * bar.k) + vv.implicitWidth + Math.round(12 * bar.k)
                width: implicitWidth; height: Math.round(27 * bar.k)
                Rectangle { visible: index > 0; x: 1; width: glass.width - 2; height: 1; color: Qt.rgba(1, 1, 1, 0.09 * Math.min(1, bar.a / 0.2)) }
                Rectangle {                      // its colour
                    readonly property bool first: index === 0
                    readonly property bool last: index === lm.count - 1 && !stripGraph.visible
                    x: 1; y: first ? Math.round(6 * bar.k) : 1; width: 2; height: parent.height - y - (last ? Math.round(6 * bar.k) : 0)
                    color: model.tint; opacity: 0.9
                }
                Tx { x: Math.round(10 * bar.k); text: model.name; color: model.tint; font.pixelSize: bar.px; font.weight: Font.Bold
                              anchors.baseline: vv.baseline }
                Tx { id: vv; x: Math.round(18 * bar.k) + col.nameW; anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: index === 0 ? Math.round(bar.k) : 0; text: model.html; textFormat: Text.StyledText
                              font.pixelSize: bar.px }
            }
        }
        Item {
            id: stripGraph
            visible: bar.graphOn && !bar.horizontal
            width: Math.round(120 * bar.k); height: visible ? Math.round(30 * bar.k) : 0
            FrameGraph {
                id: stripLine
                paced: bar.paced; still: bar.still; x: Math.round(10 * bar.k); y: Math.round(4 * bar.k); width: glass.width - 20 * bar.k; height: Math.round(20 * bar.k)
                values: stripGraph.visible ? bar.model.graph : []; gap: bar.model.graph_gap || 0; atMs: bar.model.graph_ms || 0
                color: "white"; lineWidth: 1.3 * bar.k
            }
        }
    }
}
