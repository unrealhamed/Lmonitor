import QtQuick
import Lmonitor
import "../m3d.js" as M

// A box with real depth in the 3D view: four walls and a top face, standing on z0, `depth`
// high. It is placed in world coordinates (x right, y toward the front, z up); the parent
// item carries the camera. Children are drawn on the top face (its own coordinates: 0..w,
// 0..h), so a chip, a label or a fan sits on the box. Walls are shaded darker than the top
// so the light seems to come from above.
Item {
    id: b
    property real bx: 0
    property real by: 0
    property real bw: 10
    property real bh: 10
    property real z0: 0
    property real depth: 4
    property real lift: 0                       // raised (hover / taking apart), added to z0
    property color faceColor: Tokens.ypPart
    property color side: Qt.darker(faceColor, 1.35)
    property color edge: Tokens.ypLineHi
    property real radius: 3
    property real edgeWidth: 1
    property bool walls: true
    property bool showBack: true
    property bool showLeft: true
    property bool showRight: true
    property bool showFront: true
    property bool showTop: true
    default property alias faceContent: topFace.data
    readonly property real zt: z0 + lift + depth
    x: 0; y: 0; width: 0; height: 0

    // the walls: back, left, right, front (drawn first, the top covers what it should)
    Rectangle { visible: b.walls && b.showBack && b.depth > 0.5; width: b.bw; height: b.depth; color: Qt.darker(b.side, 1.25)
                transform: Matrix4x4 { matrix: M.toQt(M.faceFront(b.bx, b.by, b.z0 + b.lift, b.depth)) } }
    Rectangle { visible: b.walls && b.showLeft && b.depth > 0.5; width: b.bh; height: b.depth; color: Qt.darker(b.side, 1.12)
                transform: Matrix4x4 { matrix: M.toQt(M.faceSide(b.bx, b.by, b.z0 + b.lift, b.depth)) } }
    Rectangle { visible: b.walls && b.showRight && b.depth > 0.5; width: b.bh; height: b.depth; color: Qt.darker(b.side, 1.12)
                transform: Matrix4x4 { matrix: M.toQt(M.faceSide(b.bx + b.bw, b.by, b.z0 + b.lift, b.depth)) } }
    Rectangle { visible: b.walls && b.showFront && b.depth > 0.5; width: b.bw; height: b.depth; color: b.side
                gradient: Gradient { GradientStop { position: 0; color: Qt.lighter(b.side, 1.18) } GradientStop { position: 1; color: b.side } }
                transform: Matrix4x4 { matrix: M.toQt(M.faceFront(b.bx, b.by + b.bh, b.z0 + b.lift, b.depth)) } }
    Rectangle {
        id: topFace
        visible: b.showTop
        width: b.bw; height: b.bh; radius: b.radius
        color: b.faceColor; border.width: b.edgeWidth; border.color: b.edge
        antialiasing: true
        transform: Matrix4x4 { matrix: M.toQt(M.faceTop(b.bx, b.by, b.bw, b.bh, b.zt)) }
    }
}
