import QtQuick
import Lmonitor
import "../draw.js" as D

// The grey paste between a chip and its cooler, with the marks of the plate that came off.
Item {
    id: pa
    property var rig
    property var box: [0, 0, 40, 40]
    property real z0: 0
    readonly property real cx: box[0] + box[2] / 2
    readonly property real cy: box[1] + box[3] / 2
    readonly property color tone: Tokens.light ? "#A5AEBB" : "#8791A0"
    readonly property string d: D.blob(cx, cy, box[2] / 2, box[3] / 2)
    y: -z0 * rig.rise
    Sketch { d: pa.d; fill: Qt.darker(pa.tone, 1.6) }
    Item {
        y: -pa.rig.rise
        Sketch { d: pa.d; fill: pa.tone; stroke: Qt.lighter(pa.tone, 1.2); sw: 0.5 }
        Sketch { d: D.smears(pa.cx, pa.cy, pa.box[2] / 2, pa.box[3] / 2); stroke: Qt.darker(pa.tone, 1.17); sw: 1.1 }
    }
}
