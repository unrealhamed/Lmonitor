import QtQuick
import Lmonitor

// A flat piece with a height, in the map's coordinates: on the map only its top is seen, leaned back its front edge too. The
// picture leans straight back, so the edge of a rounded box is a taller rounded box under it: one rectangle, whatever the height.
Item {
    id: sl
    property var rig                        // the Lift
    property var box: [0, 0, 10, 10]
    property real z0: 0                     // how high it starts
    property real high: 2
    property real r: 3
    property color fill: "transparent"
    property color line: "transparent"
    property real lw: 1
    property color side: Tokens.ypUnder
    property Gradient shade: null
    readonly property real rise: rig ? rig.rise : 0
    default property alias drawing: top.data                    // on its top
    x: box[0]; y: box[1]; width: box[2]; height: box[3]
    Rectangle { visible: sl.rise > 0.001; y: -(sl.z0 + sl.high) * sl.rise; width: sl.width; height: sl.height + sl.high * sl.rise; radius: sl.r; color: sl.side }
    Rectangle { y: -(sl.z0 + sl.high) * sl.rise; width: sl.width; height: sl.height; radius: sl.r; color: sl.fill; gradient: sl.shade
                border.width: sl.line.a > 0 ? sl.lw : 0; border.color: sl.line }
    Item { id: top; x: -sl.box[0]; y: -sl.box[1] - (sl.z0 + sl.high) * sl.rise }
}
