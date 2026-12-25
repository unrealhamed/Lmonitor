import QtQuick
import Lmonitor
import "../draw.js" as D

// An M.2 drive on a desktop's motherboard: its memory chips, its controller, its contacts, the screw that holds it.
Slab {
    id: st
    property var dl: ({})
    readonly property color chip: Tokens.light ? "#2F3A4C" : "#0B0E12"
    z0: 2.4; high: 2.4; r: 2.5; fill: Tokens.light ? "#7E8B9E" : "#1C222B"; line: Tokens.light ? "#56647A" : "#59636F"; lw: 0.9
    Rectangle { x: st.box[0] + 5; y: st.box[1] + 3; width: 29; height: 10; radius: 1; color: st.chip }
    Rectangle { x: st.box[0] + 37; y: st.box[1] + 3; width: 22; height: 10; radius: 1; color: st.chip }
    Rectangle { x: st.box[0] + 63; y: st.box[1] + 3.5; width: 12; height: 9; radius: 1; color: Tokens.light ? "#C6CFDA" : "#4B5563" }
    Sketch { fill: Tokens.ypCopperA; d: D.row(st.box[0] + 95, st.box[1] + 1.8, 5, 1, 8, 1.6, true, 2) }
    Rectangle { x: st.box[0] - 3.4; y: st.box[1] + 4.6; width: 6.8; height: 6.8; radius: 3.4; color: Tokens.light ? "#E4E9F0" : Tokens.ypFinL
                Rectangle { anchors.centerIn: parent; width: 2.8; height: 2.8; radius: 1.4; color: Tokens.ypHole } }
    DriveLed { x: st.box[0] + 82; y: st.box[1] + 6; dl: st.dl }
}
