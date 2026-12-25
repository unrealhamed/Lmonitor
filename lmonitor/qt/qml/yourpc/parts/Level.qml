import QtQuick
import QtQuick.Window
import Lmonitor

// One layer of a lifted part. Its children are drawn in the map's own coordinates; the Lift moves the whole layer.
// While it fades it is one picture (piece by piece, what lies under each piece would shine through).
Item {
    id: le
    property var rig
    property int n: 0                       // which layer of the Lift
    property real show: 1
    readonly property var c: rig.c
    readonly property bool lit: rig.hot < 0 || rig.hot === n || rig.t < 2
    width: 820; height: 640
    x: c.X - c.fx * c.s
    y: c.Y - c.fy * c.s * c.f + c.dy[n] + rig.bob(n)
    transform: Scale { xScale: le.c.s; yScale: le.c.s * le.c.f }
    property real near: lit ? 1 : 0.2
    Behavior on near { NumberAnimation { duration: Motion.ms(180) } }
    opacity: show * near
    visible: opacity > 0.004
    layer.enabled: visible && opacity < 0.996
    layer.smooth: true
    layer.textureSize: { var k = Math.min(3, Math.max(1, Motion.sceneScale * c.s)); return Qt.size(Math.ceil(width * k), Math.ceil(height * k)) }
}
