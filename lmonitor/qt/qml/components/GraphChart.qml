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
    property bool fill: true
    property int slots: 60              // points visible across the plot
    property int extra: 0               // points kept outside the plot
    property real slotMs: 1000
    property real scrollEnd: 0          // clock time of the newest point
    property real delayMs: 0            // the right edge shows the clock minus this
    property real lineWidth: 2
    property bool wideLabels: false     // speeds and fan speeds: longer numbers beside the plot
    property bool axisEnd: false        // the scale at the right side (as seen in English; Persian is mirrored)
    property var ticks: []              // the lines of the scale: [{v, t}] (scale.js): round numbers, each once
    readonly property real plotX: axisEnd ? 0 : leftGap
    readonly property real leftGap: wideLabels ? 72 : 48
    readonly property real plotW: Math.max(1, width - leftGap)
    readonly property real step: slots > 1 ? plotW / (slots - 1) : 1
    // where a value of the scale is now (the scale glides to a new one, its lines go with it)
    function yOf(v) { return height * (1 - (v - minValue) / Math.max(1e-9, maxValue - minValue)) }
    readonly property string tickKey: JSON.stringify(ticks || [])       // text: made again only when the scale is another one, not at every reading
    Repeater {
        model: JSON.parse(root.tickKey)
        Item {
            readonly property real at: root.yOf(modelData.v)
            visible: at > -1.5 && at < root.height + 1.5
            Text { x: root.axisEnd ? root.plotW + 8 : 0; y: parent.at - 7; width: root.leftGap - 6
                   text: modelData.t; color: Tokens.dim; font.family: Tokens.font; font.pixelSize: 11 }
            Rectangle { x: root.plotX; width: root.plotW; height: 1; color: Tokens.line; y: Math.max(0, Math.min(root.height - 1, Math.round(parent.at))) }
        }
    }

    LiveLine {
        x: root.plotX; width: root.plotW; height: root.height
        series: root.series; colors: root.colors; lo: root.minValue; hi: root.maxValue
        slots: root.slots; extra: root.extra; slotMs: root.slotMs; endMs: root.scrollEnd; delayMs: root.delayMs
        lineWidth: root.lineWidth; fillTop: !root.fill ? 0 : (root.series || []).length > 1 ? 0.30 : 0.46
    }
}
