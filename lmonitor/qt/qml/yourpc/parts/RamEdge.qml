import QtQuick
import Lmonitor
import "../draw.js" as D

// A desktop's memory module in its slot, seen from above: only its edge. The light on it is how full the memory is.
Slab {
    id: re
    property real xx: 304
    property real part: 0                   // 0..1
    property color tone: Tokens.ram
    box: [xx + 0.5, 73, 11, 144]; z0: 2.4; high: 11; r: 3; line: Tokens.light ? "#66748A" : "#59636F"; lw: 0.9
    shade: Gradient { orientation: Gradient.Horizontal
                      GradientStop { position: 0; color: Tokens.light ? "#EEF2F6" : "#4B5563" } GradientStop { position: 1; color: Tokens.light ? "#A7B2C0" : "#1E242D" } }
    Sketch { stroke: Tokens.light ? "#8492A5" : "#6B7686"; sw: 0.9
             d: { var s = ""; for (var k = 0; k < 7; ++k) { var y = 82 + k * 20; s += "M" + (re.xx + 1.4) + "," + y + " l2,4 M" + (re.xx + 10.6) + "," + y + " l-2,4 " } return s } }
    Rectangle { x: re.xx + 4.2; y: 79; width: 3.6; height: 132; radius: 1.8; color: Tokens.light ? "#5B6574" : "#0B0E12"
                Rectangle { anchors.bottom: parent.bottom; width: 3.6; height: 132 * Math.max(0, Math.min(1, re.part)); radius: 1.8; color: re.tone } }       // no movement: it changes a hair every second, and a second of drawing for it is not light
}
