import QtQuick
import Lmonitor

// Copper heat pipes: an edge, the copper, its lighter middle and a fine shine.
Item {
    id: pi
    property string d: ""
    Sketch { d: pi.d; stroke: Tokens.ypCuEdge; sw: 7.4 }
    Sketch { d: pi.d; stroke: Tokens.ypCopperB; sw: 6 }
    Sketch { d: pi.d; stroke: Tokens.ypCopperA; sw: 3.6 }
    Sketch { x: -0.6; y: -1.1; d: pi.d; stroke: Tokens.ypCuHi; sw: 1; opacity: 0.75 }
}
