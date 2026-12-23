import QtQuick
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

// The overlay bar. Used by the real overlay window AND the previews, so what you see
// in the settings is what the game shows (1.41.1: there with sample numbers and `still`).
// model: {groups:[{name,color,items:[{key,label,text,tag,value,unit,color}]}], graph:[..]|null}
// style: backend.settings
//
// 1.30.0 design: read at a glance. Per group its name in the group's color, then the numbers,
// all at one size (small units / names were hard to read over a game); tags ("avg", "1% Low",
// "hot") a little quieter. No "|" characters between groups: a thin line. Kept short: one
// space between items.
// Cheap: two Text objects per group (label + one styled text with all its numbers); a reading
// only changes the text of the groups whose numbers changed.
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
    readonly property bool horizontal: (style.layout || "h") === "h"
    readonly property int px: Math.round((style.text || 11) * 1.4)
    readonly property int labelPx: px          // group names as big as the numbers (1.30.0 feedback)
    readonly property bool glass: style.look === "glass"
    readonly property real bgAlpha: glass ? 0.22 : (style.alpha || 80) / 100
    readonly property string fontName: style.font_resolved || "Consolas"
    readonly property int padX: Math.round(px * 0.5)
    readonly property int padY: Math.round(px * 0.35)
    property bool reorder: false
    property bool still: false                  // a fixed picture: no timer, nothing glides
    // which screen edge the bar touches ("left", "right", "center" = top middle, "" = free):
    // there the corners are square and the bar sits flush against that side of its window
    property string edge: ""
    implicitWidth: (horizontal ? row.implicitWidth : col.implicitWidth) + 2 * padX
    implicitHeight: (horizontal ? row.implicitHeight : col.implicitHeight) + 2 * padY
    width: implicitWidth; height: implicitHeight
    // The overlay window only grows (resizing a window above a game every second costs the
    // game frames); the visible bar is always exactly as big as its content and sits at the
    // chosen side of that window.
    readonly property real cx: edge === "right" ? width - implicitWidth
                             : edge === "center" ? Math.round((width - implicitWidth) / 2) : 0
    readonly property bool atTop: edge === "left" || edge === "right" || edge === "center"
    // units and tags: the value color, faded
    function dim(c) { var q = Qt.color(c || "#ffffff"); return Qt.rgba(q.r, q.g, q.b, 0.72) }
    function hex(c) {                                   // #AARRGGBB for styled text
        function h(v) { var s = Math.round(v * 255).toString(16); return s.length < 2 ? "0" + s : s }
        return "#" + h(c.a) + h(c.r) + h(c.g) + h(c.b)
    }

    function esc(t) { return String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;") }
    function markup(g) {
        var vb = style.weight !== "normal"
        var unitC = hex(dim(style.value_hex || "#ffffff"))
        var s = ""
        for (var i = 0; i < g.items.length; ++i) {
            var it = g.items[i]
            var value = it.value !== undefined ? it.value : it.text
            if (i > 0) s += "&nbsp;"
            // everything at the same size (feedback: small units / tags were hard to read);
            // tags ("1% Low", "hot") a little quieter so the numbers lead
            if (it.tag) s += "<font color='" + unitC + "'>" + esc(it.tag) + "</font>&nbsp;"
            s += "<font color='" + it.color + "'>" + (vb ? "<b>" : "") + esc(value) + esc(it.unit || "")
                 + (vb ? "</b>" : "") + "</font>"
        }
        return s
    }
    ListModel { id: lm }
    function sync() {
        var gs = (model && model.groups) ? model.groups : []
        var keep = {}
        for (var i = 0; i < gs.length; ++i) keep[gs[i].name] = true
        for (var r = lm.count - 1; r >= 0; --r) if (!keep[lm.get(r).name]) lm.remove(r)
        for (var k = 0; k < gs.length; ++k) {
            var h = markup(gs[k]), idx = -1
            for (var j = k; j < lm.count; ++j) if (lm.get(j).name === gs[k].name) { idx = j; break }
            if (idx < 0) lm.insert(k, {name: gs[k].name, tint: String(gs[k].color), html: h})
            else {
                if (idx !== k) { if (!bar.still) { bar.reorder = true; settle.restart() } lm.move(idx, k, 1) }
                if (lm.get(k).html !== h) lm.setProperty(k, "html", h)
                if (lm.get(k).tint !== String(gs[k].color)) lm.setProperty(k, "tint", String(gs[k].color))
            }
        }
    }
    onModelChanged: sync()
    onStyleChanged: sync()
    Component.onCompleted: { sync(); Qt.callLater(function () { if (typeof bar.checkUpright === "function") bar.checkUpright() }) }
    Timer { id: settle; interval: 450; onTriggered: bar.reorder = false }
    Transition { id: glide; NumberAnimation { properties: "x,y"; duration: Motion.ms(280); easing.type: Easing.OutCubic } }

    Rectangle {
        x: bar.cx; width: bar.implicitWidth; height: bar.implicitHeight
        readonly property int r: Math.round(bar.px * 0.45)
        topLeftRadius: bar.atTop || bar.edge === "left" ? 0 : r
        topRightRadius: bar.atTop || bar.edge === "right" ? 0 : r
        bottomLeftRadius: bar.edge === "left" ? 0 : r
        bottomRightRadius: bar.edge === "right" ? 0 : r
        color: Qt.rgba(Qt.color(style.bg_hex || "#101010").r,
                       Qt.color(style.bg_hex || "#101010").g,
                       Qt.color(style.bg_hex || "#101010").b, bar.bgAlpha)
        border.width: bar.glass ? 1 : 0
        border.color: Qt.rgba(1, 1, 1, 0.18)
    }

    Row {
        id: row
        visible: bar.horizontal
        x: bar.cx + bar.padX; y: bar.padY
        spacing: 0
        move: bar.reorder ? glide : null
        Repeater {
            model: bar.horizontal ? lm : null
            Row {
                spacing: Math.round(bar.px * 0.4)
                Rectangle {                     // a thin line between two groups
                    visible: index > 0; width: 1; height: Math.round(bar.px * 0.9)
                    anchors.verticalCenter: parent.verticalCenter
                    color: Qt.rgba(1, 1, 1, 0.16)
                }
                Text { color: model.tint; text: model.name; font.family: bar.fontName; font.pixelSize: bar.labelPx
                       font.bold: bar.style.label_weight !== "normal"
                       anchors.baseline: vals.baseline }
                // as wide as its widest text of the last seconds: the whole bar stepped sideways each time
                // a number got or lost a digit (98 % <-> 100 %)
                Text { id: vals; text: model.html; textFormat: Text.StyledText
                       property real held: 0
                       function hold() {
                           if (bar.still || implicitWidth >= held || held - implicitWidth > bar.px * 1.3) { held = implicitWidth; shrink.stop() }
                           else if (!shrink.running) shrink.start()
                       }
                       onImplicitWidthChanged: hold()
                       Component.onCompleted: hold()
                       property Timer _t: Timer { id: shrink; interval: 10000; onTriggered: vals.held = vals.implicitWidth }
                       width: Math.max(held, implicitWidth)
                       font.family: bar.fontName; font.pixelSize: bar.px }
                Item { width: 1; height: 1 }
            }
        }
        Item {                                  // the frame-time graph, after a thin line
            visible: !!bar.model.graph && bar.model.graph.length > 1
            width: visible ? sp.width + Math.round(bar.px * 0.9) : 0; height: bar.px + 4
            Rectangle { width: 1; height: Math.round(bar.px * 0.9); anchors.verticalCenter: parent.verticalCenter
                        color: Qt.rgba(1, 1, 1, 0.16) }
            FrameGraph {
                id: sp
                still: bar.still
                x: Math.round(bar.px * 0.65); width: Math.round(bar.px * 5.5); height: parent.height
                values: bar.horizontal ? bar.model.graph || [] : []; gap: bar.model.graph_gap || 0; atMs: bar.model.graph_ms || 0
                color: bar.style.value_hex || Tokens.cyan
            }
        }
    }
    Column {
        id: col
        visible: !bar.horizontal
        x: bar.cx + bar.padX; y: bar.padY
        spacing: Math.round(bar.px * 0.2)
        move: bar.reorder ? glide : null
        Repeater {
            model: bar.horizontal ? null : lm
            Row {
                spacing: Math.round(bar.px * 0.5)
                // the labels in one column, the numbers lined up after them
                Text { color: model.tint; text: model.name; font.family: bar.fontName; font.pixelSize: bar.labelPx
                       font.bold: bar.style.label_weight !== "normal"
                       width: bar.labelPx * 2.1; anchors.baseline: vv.baseline }
                Text { id: vv; text: model.html; textFormat: Text.StyledText
                       font.family: bar.fontName; font.pixelSize: bar.px }
            }
        }
        FrameGraph {                            // the frame-time graph under the lines
            visible: !!bar.model.graph && bar.model.graph.length > 1
            still: bar.still
            width: Math.round(bar.px * 8); height: visible ? Math.round(bar.px * 1.6) : 0
            values: bar.horizontal ? [] : bar.model.graph || []; gap: bar.model.graph_gap || 0; atMs: bar.model.graph_ms || 0
            color: bar.style.value_hex || Tokens.cyan
        }
    }
}
