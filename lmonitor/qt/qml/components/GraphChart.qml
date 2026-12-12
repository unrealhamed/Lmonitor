import QtQuick
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

// Graphs page chart: one or several lines that scroll at a constant speed.
// The lines are LiveLine's: a new point is drawn outside the plot and slides in by the clock.
// series: [[v, ...], ...] oldest first, `slots + extra` points, null = no data.
Item {
    id: root
    property var series: []
    property var colors: []
    property real maxValue: 100
    property real minValue: 0           // the bottom of the scale (temperatures start above 0)
    property string unit: ""
    property bool fill: true
    property int slots: 60              // points visible across the plot
    property int extra: 0               // points kept outside the plot
    property real slotMs: 1000
    property real scrollEnd: 0          // clock time of the newest point
    property real delayMs: 0            // the right edge shows the clock minus this
    property real lineWidth: 2
    property real rightMax: 0           // > 0: second scale on the right (fan RPM)
    property string rightKind: ""
    property string fmtKind: ""         // "net" / "rpm": how the scale numbers are written

    property bool axisEnd: false        // the scale at the right side (as seen in English; Persian is mirrored)
    property int divs: 2                // parts of the scale: a line and a number at each
    readonly property real plotX: axisEnd ? 0 : leftGap
    readonly property real leftGap: fmtKind === "" ? 44 : 62
    readonly property real rightGap: rightMax > 0 ? 58 : 0
    readonly property real plotW: Math.max(1, width - leftGap - rightGap)
    readonly property real step: slots > 1 ? plotW / (slots - 1) : 1
    function label(max, f, u, kind, min) {
        var x = (min || 0) + (max - (min || 0)) * f
        if (kind === "net") return Tokens.fmtNet(x, backend.settings.net_unit)
        if (kind === "rpm") return Math.round(x) + Tr.t(" RPM")
        return (x >= 100 || Math.round(x) === x ? Math.round(x) : x.toFixed(1)) + u
    }
    Repeater {
        model: root.divs + 1
        Text { x: root.axisEnd ? root.plotW + 8 : 0; y: root.height * index / root.divs - 7; width: root.leftGap - 6
               text: root.label(root.maxValue, 1 - index / root.divs, root.unit, root.fmtKind, root.minValue); color: Tokens.dim
               font.family: Tokens.font; font.pixelSize: 11 }
    }
    Repeater {
        model: root.rightMax > 0 ? [1, 0.5, 0] : []
        Text { x: root.width - 52; y: root.height * index / 2 - 7; width: 52
               horizontalAlignment: Text.AlignRight
               text: root.label(root.rightMax, modelData, "", root.rightKind); color: Tokens.dim
               font.family: Tokens.font; font.pixelSize: 11 }
    }
    Repeater {
        model: root.divs + 1
        Rectangle { x: root.plotX; width: root.plotW; height: 1; color: Tokens.line
                    y: Math.min(root.height - 1, Math.round(root.height * index / root.divs)) }
    }

    LiveLine {
        x: root.plotX; width: root.plotW; height: root.height
        series: root.series; colors: root.colors; lo: root.minValue; hi: root.maxValue
        slots: root.slots; extra: root.extra; slotMs: root.slotMs; endMs: root.scrollEnd; delayMs: root.delayMs
        lineWidth: root.lineWidth; fillTop: !root.fill ? 0 : (root.series || []).length > 1 ? 0.30 : 0.46
    }
}
