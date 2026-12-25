import QtQuick
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

// The graph overlay (1.43.0: capsules). One capsule for each part of the PC - FPS, graphics card, processor, RAM, fans - with
// a row for each of its charts: name, line, number (user, 2026-12-25: what belongs together stands together). The parts stand
// in the order the user picked them, with nothing behind them; they are one window, so they move together. What is off: a soft
// orange glow behind that capsule, and only the line and number of that row turn orange. Its words are English in both
// languages. Used by the real overlay window AND the settings preview (sample lines, animate: false).
// info:  {items: [{key, title, unit, text, series, lines, max, color, off}], accent}
// style: backend.settings (hud_* keys)
// Motion "smooth": a new reading is drawn outside the plot and slides in at a constant speed (SlidePlot), one step with every picture of
// Qt's own beat (qt/pace.py): a timer of 33 ms fell between two beats, and its steps were uneven. Motion "saver": one step per reading. Its size comes from the settings only.
Item {
    id: hud
    // Persian: inside the mirrored main window this turns itself back, so time runs left to right
    property bool upright: false
    onUprightChanged: Tr.rev++                  // texts inside check their direction again
    function checkUpright() { hud.upright = Tr.rtl && hud.parent !== null && Tr.mirrored(hud.parent) }
    transform: Scale { origin.x: hud.width / 2; xScale: hud.upright ? -1 : 1 }
    Component.onCompleted: Qt.callLater(function () { if (typeof hud.checkUpright === "function") hud.checkUpright() })   // the object may be gone by then
    Connections { target: Tr; function onLangChanged() { Qt.callLater(function () { if (typeof hud.checkUpright === "function") hud.checkUpright() }) } }
    property var info: ({items: [], accent: "#35d6ff"})
    property var style: ({})
    readonly property var keys: style.hud_items || []
    readonly property string size: style.hud_size || "m"
    readonly property color accent: info && info.accent ? info.accent : "#35d6ff"
    readonly property color warm: "#ffb14a"
    readonly property real alpha: (style.hud_alpha === undefined ? 65 : style.hud_alpha) / 100
    property bool animate: true                          // false: never move (hidden page)
    readonly property bool smooth: (style.hud_motion || "smooth") === "smooth" && animate
    readonly property int points: info && info.points ? info.points : 60
    readonly property int extra: info && info.extra ? info.extra : 0
    readonly property real slotMs: info && info.slot_ms ? info.slot_ms : 1000
    readonly property real endMs: info && info.end_ms ? info.end_ms : 0
    readonly property real delayMs: info && info.delay_ms ? info.delay_ms : 0
    property real nowMs: 0
    FrameAnimation {                                     // one clock for every chart of the overlay
        running: hud.smooth && hud.visible
        onTriggered: hud.nowMs = Date.now()
    }

    readonly property real k: size === "s" ? 0.88 : size === "l" ? 1.3 : 1.0
    function px(v) { return Math.round(v * k) }
    readonly property string numFont: "Bahnschrift"      // Windows' condensed "DIN" face
    readonly property int margin: px(12)                 // room for the shadow and the glow
    readonly property int gap: px(5)
    readonly property int rowH: px(25)
    readonly property int padY: px(6)
    // the parts, each with its charts: [["fps", "ft"], ["g_temp", "g_use"], ...]
    readonly property var parts: {
        var out = [], at = {}
        for (var i = 0; i < keys.length; ++i) {
            var q = keys[i] === "fps" || keys[i] === "ft" ? "fps" : keys[i] === "fans" ? "fans" : keys[i].charAt(0)
            if (at[q] === undefined) { at[q] = out.length; out.push([]) }
            out[at[q]].push(keys[i])
        }
        return out
    }
    // fans always have room for two rows: the size comes from the settings only, never from the readings
    function heightOf(i) { return (parts[i][0] === "fans" ? 2 : parts[i].length) * rowH + 2 * padY }
    function topOf(i) { var y = margin; for (var j = 0; j < i; ++j) y += heightOf(j) + gap; return y }
    readonly property real glassX: margin
    readonly property real glassW: px(290)
    readonly property real glassH: topOf(parts.length) - gap - margin
    implicitWidth: glassW + 2 * margin
    implicitHeight: glassH + 2 * margin
    width: implicitWidth; height: implicitHeight

    // the rows of a part: one entry per chosen chart, even before the first numbers arrive; one per fan
    function rowsOf(i) {
        var list = info && info.items ? info.items : [], out = []
        for (var n = 0; n < parts[i].length; ++n) {
            var it = {key: parts[i][n], title: "", unit: "", text: "--", series: [], max: 100, color: accent, off: false}
            for (var j = 0; j < list.length; ++j) if (list[j].key === parts[i][n]) it = list[j]
            var fans = it.key === "fans" && it.lines ? it.lines : []
            if (fans.length > 1 && fans.length < 4)
                for (var f = 0; f < fans.length; ++f)
                    out.push({title: "Fan " + fans[f].name, unit: it.unit, text: fans[f].text, series: fans[f].series, max: it.max, color: fans[f].color, late_ms: it.late_ms})
            else out.push(it)
        }
        return out
    }

    Repeater {
        model: hud.parts.length
        Item {
            id: tile
            readonly property int nr: index
            readonly property var rows: hud.rowsOf(index)
            readonly property bool off: rows.some(function (x) { return x.off === true })
            x: hud.margin; y: hud.topOf(index); z: off ? -1 : 0       // its glow stays behind the others
            width: hud.glassW; height: hud.heightOf(index)
            OverlayGlass { anchors.fill: parent; radius: Math.min(height / 2, hud.px(18)); k: hud.k; alpha: hud.alpha; alarm: tile.off; still: !hud.animate }
            Repeater {
                model: tile.rows.length
                Item {
                    id: line
                    readonly property var it: tile.rows[index] || ({})
                    readonly property color c: it.off === true ? hud.warm : it.color || hud.accent
                    readonly property bool none: String(it.text) === "--"
                    width: tile.width; height: (tile.height - 2 * hud.padY) / tile.rows.length; y: hud.padY + index * height
                    OverlayText {
                        x: hud.px(14); width: hud.px(84); anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideRight
                        text: line.it.title || ""; color: line.c; glass: hud.alpha
                        font.family: Tokens.font; font.pixelSize: hud.px(12); font.weight: Font.Bold
                    }
                    SlidePlot {
                        objectName: "hudPlot" + (tile.nr * 10 + index)        // read by the smoothness test
                        x: hud.px(102); width: hud.px(94); height: Math.min(hud.px(20), line.height - hud.px(4)); anchors.verticalCenter: parent.verticalCenter
                        series: line.it.series || []; lines: line.it.lines || null
                        max: line.it.max || 100; ink: line.c; plain: line.it.off === true; lineWidth: 1.6 * hud.k
                        points: hud.points; extra: hud.extra; slotMs: hud.slotMs; endMs: hud.endMs; delayMs: hud.delayMs + (line.it.late_ms || 0)
                        nowMs: hud.nowMs; moving: hud.smooth
                    }
                    OverlayText {                            // no reading: one quiet dash
                        id: num
                        anchors.right: unit.left; anchors.verticalCenter: parent.verticalCenter
                        text: line.none ? "\u2014" : line.it.text; color: line.it.off === true ? hud.warm : line.none ? Qt.rgba(1, 1, 1, 0.5) : "white"; glass: hud.alpha
                        font.family: hud.numFont; font.pixelSize: hud.px(19); font.weight: Font.Bold
                    }
                    OverlayText {
                        id: unit
                        anchors.right: parent.right; anchors.rightMargin: hud.px(14); anchors.baseline: num.baseline
                        text: line.none ? "" : (line.it.unit === "%" || line.it.unit === "°C" || !line.it.unit ? "" : " ") + (line.it.unit || "")
                        color: line.it.off === true ? hud.warm : Qt.rgba(1, 1, 1, 0.66); glass: hud.alpha; font.family: hud.numFont; font.pixelSize: hud.px(12)
                    }
                }
            }
        }
    }
}
