import QtQuick
import Lmonitor

// One layer of an exploded view, seen from above at an angle (isometric). Its children are
// drawn flat around (0, 0) and turned by the isometric matrix; under it the edge of the plate
// (`thick` units, a darker color) gives it depth. explode() lifts it to `dy` (staggered by
// `delay`), implode() brings it back. While open it bobs gently (render thread, only on screen).
Item {
    id: iso
    property real cx: 330; property real cy: 332
    property real dy: 0
    property int delay: 0                   // ms
    property real thick: 7
    property real plateW: 300; property real plateH: 130; property real plateR: 10
    property color side: "#0C0F13"
    property real off: 0                    // where it is now (0 = closed)
    default property alias drawing: topItem.data
    x: cx; y: cy + off

    Matrix4x4 { id: m; matrix: Qt.matrix4x4(0.866, -0.866, 0, 0, 0.5, 0.5, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1) }
    function explode() { closeAnim.stop(); openAnim.restart() }
    function implode() { openAnim.stop(); closeAnim.restart() }
    function now() { openAnim.stop(); closeAnim.stop(); off = dy }
    SequentialAnimation {
        id: openAnim
        PauseAnimation { duration: Motion.reduced ? 0 : iso.delay }
        NumberAnimation { target: iso; property: "off"; to: iso.dy; duration: Motion.reduced ? 250 : 1000
                          easing.type: Easing.BezierSpline; easing.bezierCurve: [0.2, 0.85, 0.25, 1, 1, 1] }
    }
    NumberAnimation { id: closeAnim; target: iso; property: "off"; to: 0; duration: Motion.reduced ? 200 : 500
                      easing.type: Easing.BezierSpline; easing.bezierCurve: [0.55, 0, 0.8, 0.3, 1, 1] }

    Item {
        id: bob
        // gentle bob while open (a 7.2 s wave from the page clock)
        y: iso.dy !== 0 ? 3 * Motion.wave(7.2, iso.delay / 400) * Math.min(1, Math.abs(iso.off / iso.dy)) : 0
        Item {                               // the plate's edge (depth)
            y: iso.thick; visible: iso.thick > 0
            transform: m
            Rectangle { x: -iso.plateW / 2; y: -iso.plateH / 2; width: iso.plateW; height: iso.plateH; radius: iso.plateR
                        color: iso.side }
        }
        Item { id: topItem; transform: m }
    }
}
