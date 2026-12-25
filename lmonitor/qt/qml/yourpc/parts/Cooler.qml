import QtQuick
import Lmonitor
import "../draw.js" as D

// The cooling assembly of the laptop drawing (1.40.0): the fin stacks, copper plates on the chips and the flat heat pipes that
// run into the fins. All of it is still and kept as two pictures; only the dashes between them move (heat on its way).
Item {
    id: c
    property var fins: []
    property var sideFins: []
    property var plates: []                 // [x, y, w, h] of each chip
    property var pipes: []
    property var box: [0, 0, 600, 300]      // around all of it
    property bool still: false
    property real rise: 0                   // the map leans back: how much of the edges is seen (parts/Lift.qml)
    property real loose: 0                  // how far the screws stand out
    readonly property string allPipes: pipes.join(" ")

    Still {
        box: c.box; still: c.still
        Repeater {                          // the back stacks
            model: c.fins
            Item {
                readonly property var f: modelData
                Rectangle { visible: c.rise > 0.001; x: f[0]; y: f[1]; width: f[2]; height: f[3] + 3 * c.rise; radius: 2; color: Tokens.ypUnder }
                Rectangle { x: f[0]; y: f[1]; width: f[2]; height: f[3]; radius: 2; border.width: 1; border.color: Tokens.ypEdge
                            gradient: Gradient { GradientStop { position: 0; color: Tokens.ypAluA } GradientStop { position: 1; color: Tokens.ypAluB } } }
            }
        }
        Repeater {                          // the side stacks
            model: c.sideFins
            Item {
                readonly property var f: modelData
                Rectangle { visible: c.rise > 0.001; x: f[0]; y: f[1]; width: f[2]; height: f[3] + 3 * c.rise; radius: 2; color: Tokens.ypUnder }
                Rectangle { x: f[0]; y: f[1]; width: f[2]; height: f[3]; radius: 2; border.width: 1; border.color: Tokens.ypEdge
                            gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: Tokens.ypAluB } GradientStop { position: 0.5; color: Tokens.ypAluA } GradientStop { position: 1; color: Tokens.ypAluB } } }
            }
        }
        Repeater { model: c.plates; Plate { chip: modelData; rise: c.rise; loose: c.loose } }
        Pipes { d: c.allPipes }
    }
    HeatDash { d: c.allPipes; sw: 1.8; dashLen: 6; gapLen: 22 }      // heat on its way to the fins
    // the fins sit over the pipes (the pipes run through the stacks)
    Still {
        box: c.box; still: c.still
        Item {
            y: -2.6 * c.rise
            Sketch { fill: Tokens.ypFinL; opacity: 0.88
                     d: { var s = "", i, f; for (i = 0; i < c.fins.length; ++i) { f = c.fins[i]; s += D.fins(f[0] + 3, f[1] + 1.5, f[2] - 6, f[3] - 3, 3, 1.05, true) }
                          for (i = 0; i < c.sideFins.length; ++i) { f = c.sideFins[i]; s += D.fins(f[0] + 1.5, f[1] + 3, f[2] - 3, f[3] - 6, 3, 1.05, false) } return s } }
            Sketch { fill: Tokens.ypFinRail
                     d: { var s = "", i, f; for (i = 0; i < c.fins.length; ++i) { f = c.fins[i]; s += D.rect(f[0], f[1], f[2], 2) + D.rect(f[0], f[1] + f[3] - 2, f[2], 2) }
                          for (i = 0; i < c.sideFins.length; ++i) { f = c.sideFins[i]; s += D.rect(f[0], f[1], 2, f[3]) + D.rect(f[0] + f[2] - 2, f[1], 2, f[3]) } return s } }
        }
        Sketch { fill: Tokens.ypCopperB; stroke: Tokens.ypCuEdge; sw: 0.8        // the sealed pipe ends
                 d: { var s = ""; for (var i = 0; i < c.pipes.length; ++i) { var e = D.ends(c.pipes[i]); for (var j = 0; j < e.length; ++j) s += D.circle(e[j][0], e[j][1], 3.4) } return s } }
        Sketch { fill: Tokens.ypCuHi; opacity: 0.6
                 d: { var s = ""; for (var i = 0; i < c.pipes.length; ++i) { var e = D.ends(c.pipes[i]); for (var j = 0; j < e.length; ++j) s += D.circle(e[j][0] - 0.6, e[j][1] - 0.8, 1.2) } return s } }
    }
}
