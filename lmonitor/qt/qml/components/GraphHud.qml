import QtQuick
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

// The graph overlay (1.43.0: capsules). One capsule for each chart - its name, its line, its number - under each other, with
// nothing behind them; they are one window, so they move together. What is off: a soft orange glow behind that capsule only,
// and its line and number turn orange. Fans: a taller capsule with a row for each fan, so two fans are always
// two lines (their speeds are nearly the same: in one plot they lay on each other). Its words are English in both languages. Used by the real overlay window AND the settings preview (sample lines, animate: false).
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
    readonly property int capH: px(34)
    readonly property int fansH: px(50)
    function heightOf(i) { return keys[i] === "fans" ? fansH : capH }
    function topOf(i) { var y = margin; for (var j = 0; j < i; ++j) y += heightOf(j) + gap; return y }
    readonly property real glassX: margin
    readonly property real glassW: px(280)
    readonly property real glassH: topOf(keys.length) - gap - margin
    implicitWidth: glassW + 2 * margin
    implicitHeight: glassH + 2 * margin
    width: implicitWidth; height: implicitHeight

    // one entry per chosen chart, even before the first numbers arrive
    function itemFor(i) {
        var list = info && info.items ? info.items : []
        for (var j = 0; j < list.length; ++j) if (list[j].key === keys[i]) return list[j]
        return {key: keys[i], title: "", unit: "", text: "--", series: [], max: 100, color: accent, off: false}
    }

    Repeater {
        model: hud.keys.length
        Item {
            id: tile
            readonly property var it: hud.itemFor(index)
            readonly property bool off: it.off === true
            readonly property color c: off ? hud.warm : it.color || hud.accent
            x: hud.margin; y: hud.topOf(index); z: off ? -1 : 0       // its glow stays behind the others
            width: hud.glassW; height: hud.heightOf(index)
            readonly property int nr: index
            // the rows in this capsule: one, or one for each fan (more than three: one row, all lines in it)
            readonly property int fans: it.key === "fans" && it.lines ? it.lines.length : 0
            readonly property int rows: fans > 1 && fans < 4 ? fans : 1
            OverlayGlass { anchors.fill: parent; radius: Math.min(height / 2, hud.capH / 2); k: hud.k; alpha: hud.alpha; alarm: tile.off; still: !hud.animate }
            Repeater {
                model: tile.rows
                Item {
                    id: line
                    readonly property var fan: tile.rows > 1 ? tile.it.lines[index] : null
                    readonly property color c: tile.off ? hud.warm : fan ? fan.color : tile.c
                    readonly property string value: String(fan ? fan.text : tile.it.text)
                    readonly property bool none: value === "--"
                    readonly property real pad: tile.rows > 1 ? hud.px(5) : 0
                    width: tile.width; height: (tile.height - 2 * pad) / tile.rows; y: pad + index * height
                    OverlayText {
                        x: hud.px(14); width: hud.px(84); anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideRight
                        text: line.fan ? "Fan " + line.fan.name : tile.it.title || ""; color: line.c; glass: hud.alpha
                        font.family: Tokens.font; font.pixelSize: hud.px(12); font.weight: Font.Bold
                    }
                    SlidePlot {
                        objectName: "hudPlot" + (tile.nr + index * 100)        // read by the smoothness test
                        x: hud.px(102); width: hud.px(98); height: Math.min(hud.px(21), line.height - hud.px(3)); anchors.verticalCenter: parent.verticalCenter
                        series: line.fan ? line.fan.series : tile.it.series || []; lines: line.fan ? null : tile.it.lines || null
                        max: tile.it.max || 100; ink: line.c; plain: tile.off; lineWidth: 1.6 * hud.k
                        points: hud.points; extra: hud.extra; slotMs: hud.slotMs; endMs: hud.endMs; delayMs: hud.delayMs + (tile.it.late_ms || 0)
                        nowMs: hud.nowMs; moving: hud.smooth
                    }
                    OverlayText {                            // no reading: one quiet dash
                        id: num
                        anchors.right: unit.left; anchors.verticalCenter: parent.verticalCenter
                        text: line.none ? "\u2014" : line.value; color: tile.off ? hud.warm : line.none ? Qt.rgba(1, 1, 1, 0.5) : "white"; glass: hud.alpha
                        font.family: hud.numFont; font.pixelSize: hud.px(line.fan ? 14 : 16); font.weight: Font.DemiBold
                    }
                    OverlayText {
                        id: unit
                        anchors.right: parent.right; anchors.rightMargin: hud.px(14); anchors.baseline: num.baseline
                        text: line.none ? "" : (tile.it.unit === "%" || tile.it.unit === "°C" || !tile.it.unit ? "" : " ") + (tile.it.unit || "")
                        color: tile.off ? hud.warm : Qt.rgba(1, 1, 1, 0.66); glass: hud.alpha; font.family: hud.numFont; font.pixelSize: hud.px(11)
                    }
                }
            }
        }
    }
}
