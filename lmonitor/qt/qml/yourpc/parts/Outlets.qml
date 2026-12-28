import QtQuick
import Lmonitor

// Where a laptop's warm air leaves its case: the grilles in the edge and the short ducts behind them. They belong to the case
// and stay there when the cooler is lifted out.
Item {
    id: c
    property var fins: []
    property var sideFins: []
    property real caseTop: 40
    property var ends: [20, 580]            // where the straight part of the back edge begins and ends: no grille sticks out of a round corner
    property real axis: 300                 // the middle of the case: the slats on its right side lean the other way
    Repeater {                              // at the back
        model: c.fins
        Item {
            readonly property var f: modelData
            readonly property real x0: Math.max(c.ends[0], f[0] - 4)
            readonly property real x1: Math.min(c.ends[1], f[0] + f[2] + 4)
            Rectangle { x: x0; y: c.caseTop + 0.5; width: x1 - x0; height: 11; radius: 3; color: Tokens.ypDuctIn; border.width: 0.8; border.color: Tokens.ypEdge }
            Sketch { fill: Tokens.ypLouver
                     d: { var s = "", k = f[0] + f[2] / 2 > c.axis ? -1 : 1, from = k > 0 ? x0 + 4 : x1 - 4
                          for (var x = 4; x <= x1 - x0 - 16; x += 6) s += "M" + (from + k * x) + "," + (c.caseTop + 2.5) + " l" + 3 * k + ",0 l" + 2 * k + ",7 l" + -3 * k + ",0 Z "; return s } }
            Sketch { visible: f[1] > c.caseTop + 14; fill: Tokens.ypDuct; stroke: Tokens.light ? Tokens.ypEdge : Tokens.ypLine; sw: 0.8
                     d: "M" + (f[0] - 2) + "," + f[1] + " L" + (x0 + 6) + "," + (c.caseTop + 12) + " L" + (x1 - 6) + "," + (c.caseTop + 12) + " L" + (f[0] + f[2] + 2) + "," + f[1] + " Z" }
        }
    }
    Repeater {                              // through the case's side
        model: c.sideFins
        Item {
            readonly property var f: modelData
            readonly property bool out: f[0] < c.axis
            Rectangle { x: out ? f[0] - 5.5 : f[0] + f[2] - 1.5; y: f[1] - 4; width: 7; height: f[3] + 8; radius: 3; color: Tokens.ypDuctIn; border.width: 0.8; border.color: Tokens.ypEdge }
            Sketch { fill: Tokens.ypLouver
                     d: { var s = "", x = out ? f[0] - 4.5 : f[0] + f[2] + 4.5, k = out ? 5 : -5
                          for (var y = f[1] + 4; y <= f[1] + f[3] - 8; y += 6) s += "M" + x + "," + y + " l0,3 l" + k + ",2 l0,-3 Z "; return s } }
        }
    }
}
