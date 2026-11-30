import QtQuick
import QtQuick3D

// A camera-facing square (the prototype's bb()): pos in the parent's units, size = its width.
// yaw / pitch: the camera's (degrees) - the parents of a sprite are never rotated.
Node {
    id: sp
    property vector3d pos
    property real size: .1
    property real yaw: 0
    property real pitch: 0
    property var geom
    property Material mat: null
    position: pos
    eulerRotation.y: yaw
    Node {
        eulerRotation.x: -sp.pitch
        Model { id: m; geometry: sp.geom; materials: sp.mat ? [sp.mat] : []; eulerRotation.x: 90; scale: Qt.vector3d(sp.size, 1, sp.size); pickable: false; castsShadows: false; receivesShadows: false }
    }
}
