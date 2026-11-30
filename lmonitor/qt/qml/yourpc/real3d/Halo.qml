import QtQuick
import QtQuick3D

// The accent glow around a part (pointer over it / opened): a thin ring at the part's top.
Node {
    property var mats
    property real w: 20
    property real d: 20
    property real r: 3
    property bool on: false
    property real k: on ? 1 : 0
    Behavior on k { NumberAnimation { duration: 180 } }
    visible: k > 0.01
    Part { s: ({kind: "frame", w: w + 6, d: d + 6, r: r + 3, t: 1.1, h: 0.3}); materials: mats ? mats.halo : []; opacity: k; pickable: false }
    Part { s: ({kind: "frame", w: w + 9, d: d + 9, r: r + 4.5, t: 2.6, h: 0.2}); materials: mats ? mats.halo : []; opacity: 0.25 * k; pickable: false }
}
