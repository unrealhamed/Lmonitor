import QtQuick
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

// The overlay bar (1.42.0: the "smart bar"). Used by the real overlay window AND the previews, so what you see in the
// settings is what the game shows (there with sample numbers and `still`).
// model: Backend.overlay_view - {groups: [{name, color, items: [{key, tag, value, unit, off}]}], graph, simple, off, cause}
// style: backend.settings
//   Simple (model.simple)  a small capsule: FPS and 1% Low. When something is off it opens for a few seconds and says
//                          what (model.cause), then closes. "Always open" (bar_open): its four numbers stay on show.
//   Custom                 the same capsule with the numbers the user picked; layout "v": one glass strip, a row for each
//                          group with its colour on the left and the names in one column.
// Everything is white; only what is off turns orange. Cheap: one text for a group's numbers; a reading only changes the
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
    property string side: "left"                // where it stands in its window: the window may be wider than the bar
    readonly property bool simple: !!model && model.simple === true
    readonly property bool open: style.bar_open === true
    readonly property bool horizontal: simple || (style.layout || "h") === "h"
    readonly property real k: (style.text || 11) / 11
    readonly property real a: (style.alpha === undefined ? 60 : style.alpha) / 100
    readonly property color warm: "#ffb14a"
    readonly property int px: Math.round(12 * k)
    readonly property int bigPx: Math.round(16 * k)
    readonly property int labelPx: Math.max(8, Math.round(10 * k))
    readonly property int margin: Math.round(12 * k)      // room for the shadow and the glow
    readonly property int padX: Math.round((horizontal ? 13 : 0) * k)
    readonly property int padY: Math.round((horizontal ? 5 : 0) * k)
    readonly property var cause: simple && model.cause ? model.cause : null
    readonly property bool alarm: simple && (cause !== null || (model.off || []).length > 0)
    readonly property bool graphOn: !simple && !!model.graph && model.graph.length > 1

    // ---- the glass, and its place in the window
    readonly property real wantW: (horizontal ? row.implicitWidth : col.implicitWidth) + 2 * padX
    property real glassW: wantW
    Behavior on glassW { enabled: bar.simple && !bar.still && bar.ready; NumberAnimation { duration: Motion.ms(320); easing.type: Easing.OutCubic } }
    property bool ready: false
    readonly property real glassH: (horizontal ? Math.round(bigPx * 1.35) : col.implicitHeight) + 2 * padY
    // The window of a smart bar is as wide as the bar with its message from the start: a window that changes its size over a
    // game costs the game frames.
    readonly property real spare: simple && !still ? 17 * px : 0
    implicitWidth: Math.ceil((still ? wantW : row0W + spare) + 2 * margin)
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
    // one group's numbers: the value bold, its unit small and quieter; the FPS leads (its text is drawn larger, the rest of
    // its line smaller)
    function markup(g) {
        var s = "", fps = g.name === "FPS"
        for (var i = 0; i < g.items.length; ++i) {
            var it = g.items[i], lead = fps && it.key === "fps"
            var c = it.off ? bar.warm : "#ffffff", rest = fps ? 1 : 2, tag = it.tag === "1% Low" ? "1%" : it.tag
            if (i > 0) s += fps ? "&nbsp;" : "&nbsp;&nbsp;"
            if (tag) s += "<font size='" + rest + "' color='" + hex(c, 0.68) + "'>" + esc(tag) + "&nbsp;</font>"
            s += (lead || !fps ? "<b>" : "<font size='" + rest + "'>") + "<font color='" + hex(c, lead || !fps || it.off ? 1 : 0.75) + "'>" + esc(it.value) + "</font>" + (lead || !fps ? "</b>" : "</font>")
            if (it.unit) s += "<font size='" + rest + "' color='" + hex(c, it.off ? 1 : 0.66) + "'>" + esc(it.unit) + "</font>"
        }
        return s
    }
    ListModel { id: lm }
    property bool reorder: false
    function sync() {
        var gs = (model && model.groups) ? model.groups : []
        if (simple && !open) gs = gs.filter(function (g) { return g.name === "FPS" })
        var keep = {}
        for (var i = 0; i < gs.length; ++i) keep[gs[i].name] = true
        for (var r = lm.count - 1; r >= 0; --r) if (!keep[lm.get(r).name]) lm.remove(r)
        for (var n = 0; n < gs.length; ++n) {
            var idx = -1, d = {name: gs[n].name, tint: String(gs[n].color), html: markup(gs[n]), off: gs[n].items.some(function (x) { return x.off === true })}
            for (var j = n; j < lm.count; ++j) if (lm.get(j).name === d.name) { idx = j; break }
            if (idx < 0) { lm.insert(n, d); continue }
            if (idx !== n) { if (!bar.still) { bar.reorder = true; settle.restart() } lm.move(idx, n, 1) }
            for (var f in d) if (lm.get(n)[f] !== d[f]) lm.setProperty(n, f, d[f])
        }
    }
    onModelChanged: sync()
    onStyleChanged: sync()
    Component.onCompleted: { sync(); Qt.callLater(function () { if (typeof bar.checkUpright === "function") { bar.checkUpright(); bar.ready = true } }) }
    Timer { id: settle; interval: 450; onTriggered: bar.reorder = false }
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
        alpha: bar.a; alarm: bar.alarm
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
                    model: bar.horizontal ? lm : null
                    Item {
                        id: cell
                        readonly property int lead: index > 0 ? Math.round(17 * bar.k) : 0
                        width: lead + inner.width; height: bar.glassH - 2 * bar.padY
                        Split { visible: index > 0; x: Math.round(8 * bar.k); anchors.verticalCenter: parent.verticalCenter }
                        Glow { visible: !bar.simple && model.off; x: cell.lead - 6 * bar.k; width: inner.width + 12 * bar.k; height: parent.height + 2 * bar.k; y: -bar.k }
                        Row {
                            id: inner
                            x: cell.lead; spacing: Math.round(6 * bar.k); anchors.verticalCenter: parent.verticalCenter
                            OverlayText { text: model.name; color: model.name === "FPS" ? Qt.rgba(1, 1, 1, 0.78) : model.tint; glass: bar.a
                                          font.pixelSize: bar.labelPx; font.weight: Font.Bold; anchors.baseline: vals.baseline }
                            // as wide as its widest text of the last seconds: the bar does not step sideways each time a
                            // number gets or loses a digit (98% <-> 100%)
                            OverlayText { id: vals; text: model.html; textFormat: Text.StyledText; glass: bar.a
                                   property real held: 0
                                   function hold() {
                                       if (bar.still || implicitWidth >= held || held - implicitWidth > bar.px * 1.3) { held = implicitWidth; shrink.stop() }
                                       else if (!shrink.running) shrink.start()
                                   }
                                   onImplicitWidthChanged: hold()
                                   Component.onCompleted: hold()
                                   property Timer _t: Timer { id: shrink; interval: 10000; onTriggered: vals.held = vals.implicitWidth }
                                   width: Math.max(held, implicitWidth)
                                   font.pixelSize: model.name === "FPS" ? bar.bigPx : bar.px }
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
                    still: bar.still; x: Math.round(17 * bar.k); width: Math.round(78 * bar.k); height: parent.height
                    values: bar.horizontal && bar.graphOn ? bar.model.graph : []; gap: bar.model.graph_gap || 0; atMs: bar.model.graph_ms || 0
                    color: (bar.model.off || []).indexOf("ft") >= 0 ? bar.warm : "white"; lineWidth: 1.3 * bar.k
                }
            }
            Item {                               // why it opened: the name of the part and one plain word
                id: why
                property var c: null             // stays while the bar closes over it
                Connections { target: bar; function onCauseChanged() { if (bar.cause) why.c = bar.cause } }
                Component.onCompleted: c = bar.cause
                visible: bar.cause !== null; width: visible ? whyRow.width + 17 * bar.k : 0; height: parent.height
                Split { x: Math.round(8 * bar.k); anchors.verticalCenter: parent.verticalCenter }
                Row { id: whyRow; x: Math.round(17 * bar.k); anchors.verticalCenter: parent.verticalCenter; spacing: Math.round(6 * bar.k)
                      OverlayText { visible: text !== ""; text: why.c ? why.c.label : ""; color: why.c ? why.c.color : "white"; glass: bar.a; font.pixelSize: bar.labelPx; font.weight: Font.Bold; anchors.verticalCenter: parent.verticalCenter }
                      OverlayText { visible: text !== ""; text: why.c ? why.c.value : ""; color: bar.warm; glass: bar.a; font.pixelSize: bar.px; font.weight: Font.Bold; anchors.verticalCenter: parent.verticalCenter }
                      OverlayText { text: why.c ? Tr.t(why.c.word) : ""; color: bar.warm; glass: bar.a; font.family: Tr.lang === "fa" ? Tokens.font : "Cascadia Mono"; font.pixelSize: bar.px; anchors.verticalCenter: parent.verticalCenter } }
            }
        }
    }

    Column {                                     // ---- the strip: a row for each group
        id: col
        visible: !bar.horizontal
        x: glass.x; y: glass.y
        readonly property real nameW: Math.round(34 * bar.k)
        property real valW: 0
        move: bar.reorder ? glide : null
        Repeater {
            model: bar.horizontal ? null : lm
            Item {
                id: line
                implicitWidth: Math.round(10 * bar.k) + col.nameW + Math.round(8 * bar.k) + vv.implicitWidth + Math.round(12 * bar.k)
                width: implicitWidth; height: Math.round((model.name === "FPS" ? 30 : 27) * bar.k)
                Rectangle { visible: index > 0; x: 1; width: glass.width - 2; height: 1; color: Qt.rgba(1, 1, 1, 0.09 * Math.min(1, bar.a / 0.2)) }
                Glow { visible: model.off; x: 4 * bar.k; y: 3 * bar.k; width: glass.width - 8 * bar.k; height: parent.height - 6 * bar.k }
                Rectangle {                      // its colour
                    readonly property bool first: index === 0
                    readonly property bool last: index === lm.count - 1 && !stripGraph.visible
                    x: 1; y: first ? Math.round(6 * bar.k) : 1; width: 2; height: parent.height - y - (last ? Math.round(6 * bar.k) : 0)
                    color: model.off ? bar.warm : model.tint; opacity: 0.9
                }
                OverlayText { x: Math.round(10 * bar.k); text: model.name; color: model.tint; glass: bar.a; font.pixelSize: Math.max(8, Math.round(9 * bar.k)); font.weight: Font.Bold; font.letterSpacing: 0.6
                              anchors.baseline: vv.baseline }
                OverlayText { id: vv; x: Math.round(18 * bar.k) + col.nameW; anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: index === 0 ? Math.round(bar.k) : 0; text: model.html; textFormat: Text.StyledText; glass: bar.a
                              font.pixelSize: model.name === "FPS" ? Math.round(18 * bar.k) : Math.round(13 * bar.k) }
            }
        }
        Item {
            id: stripGraph
            visible: bar.graphOn && !bar.horizontal
            width: Math.round(120 * bar.k); height: visible ? Math.round(30 * bar.k) : 0
            FrameGraph {
                still: bar.still; x: Math.round(10 * bar.k); y: Math.round(4 * bar.k); width: glass.width - 20 * bar.k; height: Math.round(20 * bar.k)
                values: stripGraph.visible ? bar.model.graph : []; gap: bar.model.graph_gap || 0; atMs: bar.model.graph_ms || 0
                color: (bar.model.off || []).indexOf("ft") >= 0 ? bar.warm : "white"; lineWidth: 1.3 * bar.k
            }
        }
    }
}
