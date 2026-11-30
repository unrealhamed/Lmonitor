import QtQuick
import QtQuick3D

// A pan-head Phillips screw standing on its node's origin (upright: pointing +z).
Node {
    property var mats
    property real r: 2.4
    Part { s: ({kind: "screw", r: r, h: 1.5}); materials: mats ? mats.screw : [] }
    Part { s: ({kind: "cross", r: r, h: 1.5}); materials: mats ? mats.black : [] }
}
