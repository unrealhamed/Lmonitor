import QtQuick
import Lmonitor

// Dashes running along a line: heat moving through a pipe, air pushed by a fan, data on a
// wire. Moved ~30 times a second by the page's clock (nothing while not on screen).
Sketch {
    id: h
    property color color: Tokens.ypDash
    property real dashLen: 5
    property real gapLen: 15
    property real speed: 36                 // units a second
    stroke: color; sw: 2
    moving: true
    dash: [dashLen / sw, gapLen / sw]
    property real acc: 0
    Connections {
        target: Motion; enabled: h.visible && !Motion.reduced
        function onStepped(dt) {
            h.acc += dt
            if (h.acc >= 0.033) { h.dashOffset = (h.dashOffset - h.acc * h.speed / h.sw) % ((h.dashLen + h.gapLen) / h.sw); h.acc = 0 }
        }
    }
}
