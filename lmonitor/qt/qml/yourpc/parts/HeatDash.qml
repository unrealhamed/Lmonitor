import QtQuick
import Lmonitor
import "../draw.js" as D

// Short bright dashes running along a line: heat moving through a pipe, air pushed by a fan, data on
// a wire. Each dash is a small item that is only moved and turned, once per frame (1.40.0; before,
// the whole dashed line was cut and drawn again for every step, so it moved ~30 times a second).
// d may hold several lines ("M... M..."); they all move at the same speed.
Item {
    id: h
    property string d: ""
    property color color: Tokens.ypDash
    property real sw: 2
    property real dashLen: 5
    property real gapLen: 15
    property real speed: 36                 // units a second
    readonly property var lines: D.lines(d)
    property real run: 0                    // how far everything has moved
    readonly property bool on: !Motion.reduced && !Motion.saver && d !== ""      // off = the dashes are not even made
    visible: on
    Connections { target: Motion; enabled: h.visible
                  function onStepped(dt) { h.run = (h.run + dt * h.speed) % 1e6 } }
    Repeater {
        model: h.on ? h.lines : []
        Item {
            id: line
            readonly property real len: modelData.len
            readonly property int n: Math.max(1, Math.round(len / (h.dashLen + h.gapLen)))
            readonly property real k: h.run / Math.max(1, len)
            PathInterpolator { id: probe; path: Path { PathSvg { path: modelData.d } } }
            Repeater {
                model: line.n
                Rectangle {
                    readonly property real p: (line.k + index / line.n) % 1
                    PathInterpolator { id: pi; path: probe.path; progress: p }
                    x: pi.x - width / 2; y: pi.y - height / 2; rotation: pi.angle
                    width: h.dashLen; height: h.sw; radius: height / 2; antialiasing: true
                    color: h.color
                    opacity: Math.min(1, p * line.len / 8, (1 - p) * line.len / 8)      // in and out at the ends
                }
            }
        }
    }
}
