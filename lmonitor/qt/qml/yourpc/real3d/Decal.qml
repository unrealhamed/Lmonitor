import QtQuick
import QtQuick3D

// A flat picture lying on top of something (w x d mm): a texture file, or a live 2D item
// (labels with this PC's own numbers). upright: standing, facing +z (desktop parts).
Model {
    id: dc
    property real w: 10
    property real d: 10
    property url tex: ""
    property Item item: null
    property real rough: 0.5
    property real metal: 0
    property real alpha: 1
    property bool upright: false
    source: "#Rectangle"
    pickable: true
    eulerRotation.x: upright ? 0 : -90
    scale: Qt.vector3d(w / 100, d / 100, 1)
    materials: PrincipledMaterial {
        baseColorMap: Texture {
            source: dc.item ? "" : dc.tex
            sourceItem: dc.item
            generateMipmaps: true
            mipFilter: Texture.Linear
        }
        roughness: dc.rough
        metalness: dc.metal
        opacity: dc.alpha
        alphaMode: PrincipledMaterial.Blend
        cullMode: Material.NoCulling
    }
}
