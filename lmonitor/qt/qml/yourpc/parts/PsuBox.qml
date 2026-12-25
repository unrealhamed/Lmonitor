import QtQuick
import Lmonitor
import "../draw.js" as D

// The power supply's case: the holes at its back, the plug of the wall cable, its switch. Front = the fan behind its wires.
Slab {
    id: ps
    readonly property real px: box[0]
    readonly property real py: box[1]
    high: 14; r: 6; line: Tokens.light ? "#66748A" : "#59636F"; lw: 1.3
    shade: Gradient { GradientStop { position: 0; color: Tokens.light ? "#E4E9F0" : "#2A313B" } GradientStop { position: 1; color: Tokens.light ? "#AEB9C7" : "#14181E" } }
    Rectangle { x: ps.px + 4; y: ps.py + 4; width: ps.box[2] - 8; height: ps.box[3] - 8; radius: 4; color: "transparent"; border.width: 0.8; border.color: Tokens.tint(Tokens.light ? "#FFFFFF" : "#7A8698", 0.35) }
    Sketch { fill: Tokens.light ? "#66748A" : "#07090C"; d: { var s = ""; for (var j = 0; j < 8; ++j) for (var i = 0; i < 7; ++i) s += D.circle(ps.px + 134 + i * 8 + (j % 2) * 4, ps.py + 44 + j * 7, 2.6); return s } }
    Rectangle { x: ps.px + ps.box[2] - 34; y: ps.py + 44; width: 24; height: 30; radius: 3; color: Tokens.light ? "#46536A" : "#07090C"; border.width: 1; border.color: Tokens.ypEdge }
    Sketch { fill: Tokens.ypCopperA; d: D.rect(ps.px + 207.8, ps.py + 52, 2.4, 6) + D.rect(ps.px + 217.8, ps.py + 52, 2.4, 6) + D.rect(ps.px + 212.8, ps.py + 62, 2.4, 6) }
    Rectangle { x: ps.px + ps.box[2] - 30; y: ps.py + 82; width: 16; height: 12; radius: 2; color: Tokens.light ? "#46536A" : "#07090C"
                Rectangle { x: 1.5; y: 1.5; width: 6; height: 9; radius: 1; color: Tokens.ypFinL } }
    Text { x: ps.px + 130; y: ps.py + 23; width: ps.box[2] - 142; horizontalAlignment: Text.AlignRight; text: Tr.t("Power supply"); color: Tokens.light ? "#3A4350" : "#C7CDD8"
           font.family: Tokens.font; font.pixelSize: 12; font.weight: Font.Bold; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 7 }

    component Front: Item {                                 // apart from the case: a fan that turns is not kept in a picture
        id: face
        property var box: [0, 0, 0, 0]
        property real rps: 0
        readonly property color wire: Tokens.light ? "#F3F6FA" : "#7A8698"
        x: box[0] + 66; y: box[1] + 61
        Fan { close: true; r: 49; x: -r; y: -r; rps: face.rps; blades: 9; disc: Tokens.light ? Tokens.ypPartHi : Tokens.ypHole; edge: Tokens.light ? Tokens.ypEdge : Tokens.ypLine; hub: Tokens.ypShroudTop }
        Sketch { stroke: face.wire; sw: 1.3; d: D.circle(0, 0, 17) + D.circle(0, 0, 27) + D.circle(0, 0, 37) + D.circle(0, 0, 47) }
        Sketch { stroke: face.wire; sw: 1.8; d: "M9,9 L37.5,37.5 M-9,9 L-37.5,37.5 M9,-9 L37.5,-37.5 M-9,-9 L-37.5,-37.5" }
        Sketch { fill: Tokens.light ? "#D5DCE5" : "#8B96A5"; d: D.circle(39, 39, 2.6) + D.circle(-39, 39, 2.6) + D.circle(39, -39, 2.6) + D.circle(-39, -39, 2.6) }
        Rectangle { x: -11; y: -11; width: 22; height: 22; radius: 11; color: Tokens.light ? "#E4E9F0" : "#20262F"; border.width: 1.2; border.color: Tokens.light ? "#8492A5" : "#7A8698" }
    }
}
