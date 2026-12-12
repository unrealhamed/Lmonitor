import QtQuick
import Lmonitor
import "../draw.js" as D

// The cooling assembly of the laptop drawing (1.40.0): the exhaust grille in the case edge, the duct,
// the fin stacks, copper plates on the chips and the flat heat pipes that run into the fins. All of
// it is still; only the dashes on the pipes move (heat on its way), on the page's clock.
Item {
    id: c
    property var fins: []
    property var sideFins: []
    property var plates: []                 // [x, y, w, h] of each chip
    property var pipes: []
    property real caseTop: 40
    readonly property string allPipes: pipes.join(" ")
    readonly property bool slim: fins.length > 0 && fins[0][3] < 20      // low stacks (other families): a smaller grille

    Repeater {                              // the back stacks: grille, duct, aluminium
        model: c.fins
        Item {
            readonly property var f: modelData
            Rectangle { x: f[0] - 4; y: c.caseTop + 0.5; width: f[2] + 8; height: 11; radius: 3; color: Tokens.ypDuctIn; border.width: 0.8; border.color: Tokens.ypEdge }
            Sketch { fill: Tokens.ypLouver
                     d: { var s = ""; for (var x = f[0] + 4; x <= f[0] + f[2] - 8; x += 6) s += "M" + x + "," + (c.caseTop + 2.5) + " l3,0 l2,7 l-3,0 Z "; return s } }
            Sketch { visible: f[1] > c.caseTop + 14; fill: Tokens.ypDuct; stroke: Tokens.light ? Tokens.ypEdge : Tokens.ypLine; sw: 0.8
                     d: "M" + (f[0] - 2) + "," + f[1] + " L" + (f[0] + 2) + "," + (c.caseTop + 12) + " L" + (f[0] + f[2] - 2) + "," + (c.caseTop + 12) + " L" + (f[0] + f[2] + 2) + "," + f[1] + " Z" }
            Rectangle { x: f[0]; y: f[1]; width: f[2]; height: f[3]; radius: 2; border.width: 1; border.color: Tokens.ypEdge
                        gradient: Gradient { GradientStop { position: 0; color: Tokens.ypAluA } GradientStop { position: 1; color: Tokens.ypAluB } } }
        }
    }
    Repeater {                              // the side stacks: the air leaves through the case side
        model: c.sideFins
        Item {
            readonly property var f: modelData
            readonly property bool out: f[0] < 300
            Rectangle { x: out ? f[0] - 5.5 : f[0] + 10.5; y: f[1] - 4; width: 7; height: f[3] + 8; radius: 3; color: Tokens.ypDuctIn; border.width: 0.8; border.color: Tokens.ypEdge }
            Sketch { fill: Tokens.ypLouver
                     d: { var s = "", x = out ? f[0] - 4.5 : f[0] + 16.5, k = out ? 5 : -5
                          for (var y = f[1] + 4; y <= f[1] + f[3] - 8; y += 6) s += "M" + x + "," + y + " l0,3 l" + k + ",2 l0,-3 Z "; return s } }
            Rectangle { x: f[0]; y: f[1]; width: f[2]; height: f[3]; radius: 2; border.width: 1; border.color: Tokens.ypEdge
                        gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: Tokens.ypAluB } GradientStop { position: 0.5; color: Tokens.ypAluA } GradientStop { position: 1; color: Tokens.ypAluB } } }
        }
    }
    Repeater {                              // the copper plates with their four arms and screws
        model: c.plates
        Item {
            readonly property real px: modelData[0] - 8
            readonly property real py: modelData[1] - 8
            readonly property real pw: modelData[2] + 16
            readonly property real ph: modelData[3] + 16
            Rectangle { x: px; y: py; width: pw; height: ph; radius: 5; border.width: 1; border.color: Tokens.ypPlateL
                        gradient: Gradient { GradientStop { position: 0; color: Tokens.ypPlateA } GradientStop { position: 1; color: Tokens.ypPlateB } } }
            Sketch { stroke: Tokens.ypPlateL; sw: 3; opacity: 0.7
                     d: "M" + (px - 5) + "," + (py + 6) + " L" + (px + 4) + "," + (py + 14) + " M" + (px + pw + 5) + "," + (py + 6) + " L" + (px + pw - 4) + "," + (py + 14)
                        + " M" + (px - 5) + "," + (py + ph - 6) + " L" + (px + 4) + "," + (py + ph - 14) + " M" + (px + pw + 5) + "," + (py + ph - 6) + " L" + (px + pw - 4) + "," + (py + ph - 14) }
            Repeater {
                model: [[-5, 6], [pw + 5, 6], [-5, ph - 6], [pw + 5, ph - 6]]
                Rectangle { x: px + modelData[0] - 4; y: py + modelData[1] - 4; width: 8; height: 8; radius: 4; color: Tokens.light ? Tokens.ypBody : Tokens.ypPart; border.width: 1; border.color: Tokens.ypEdge
                            Rectangle { anchors.centerIn: parent; width: 2.8; height: 2.8; radius: 1.4; color: Tokens.ypEdge } }
            }
        }
    }
    // the pipes: an edge, the copper, its lighter middle and a fine shine
    Sketch { d: c.allPipes; stroke: Tokens.ypCuEdge; sw: 7.4 }
    Sketch { d: c.allPipes; stroke: Tokens.ypCopperB; sw: 6 }
    Sketch { d: c.allPipes; stroke: Tokens.ypCopperA; sw: 3.6 }
    Sketch { x: -0.6; y: -1.1; d: c.allPipes; stroke: Tokens.ypCuHi; sw: 1; opacity: 0.75 }
    HeatDash { d: c.allPipes; sw: 1.8; dashLen: 6; gapLen: 22 }      // heat on its way to the fins
    // the fins sit over the pipes (the pipes run through the stacks)
    Sketch { fill: Tokens.ypFinL; opacity: 0.88
             d: { var s = "", i, f; for (i = 0; i < c.fins.length; ++i) { f = c.fins[i]; s += D.fins(f[0] + 3, f[1] + 1.5, f[2] - 6, f[3] - 3, 3, 1.05, true) }
                  for (i = 0; i < c.sideFins.length; ++i) { f = c.sideFins[i]; s += D.fins(f[0] + 1.5, f[1] + 3, f[2] - 3, f[3] - 6, 3, 1.05, false) } return s } }
    Sketch { fill: Tokens.ypFinRail
             d: { var s = "", i, f; for (i = 0; i < c.fins.length; ++i) { f = c.fins[i]; s += D.rect(f[0], f[1], f[2], 2) + D.rect(f[0], f[1] + f[3] - 2, f[2], 2) }
                  for (i = 0; i < c.sideFins.length; ++i) { f = c.sideFins[i]; s += D.rect(f[0], f[1], 2, f[3]) + D.rect(f[0] + f[2] - 2, f[1], 2, f[3]) } return s } }
    Sketch { fill: Tokens.ypCopperB; stroke: Tokens.ypCuEdge; sw: 0.8        // the sealed pipe ends
             d: { var s = ""; for (var i = 0; i < c.pipes.length; ++i) { var e = D.ends(c.pipes[i]); for (var j = 0; j < e.length; ++j) s += D.circle(e[j][0], e[j][1], 3.4) } return s } }
    Sketch { fill: Tokens.ypCuHi; opacity: 0.6
             d: { var s = ""; for (var i = 0; i < c.pipes.length; ++i) { var e = D.ends(c.pipes[i]); for (var j = 0; j < e.length; ++j) s += D.circle(e[j][0] - 0.6, e[j][1] - 0.8, 1.2) } return s } }
}
