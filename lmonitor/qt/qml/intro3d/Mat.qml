import QtQuick
import QtQuick3D

// The prototype's lit material, as PBR: colour x brightness, metal, its Blinn-Phong shininess as
// roughness, emissive glow, optional texture and fade.
PrincipledMaterial {
    property color col: "white"
    property real spec: .25
    property real shin: 32
    property real metal: 0
    property color emi: "black"
    property real emiK: 0
    property real bright: 1
    property real alpha: 1
    property Texture map: null
    property bool cutout: false             // the texture's alpha cuts holes (mesh panels, round stickers)
    baseColor: Qt.rgba(col.r * bright, col.g * bright, col.b * bright, 1)
    baseColorMap: map
    metalness: metal
    roughness: Math.min(.8, Math.sqrt(2 / (shin + 2)) + .06)
    specularAmount: spec * .4
    emissiveFactor: Qt.vector3d(emi.r * emiK, emi.g * emiK, emi.b * emiK)
    opacity: alpha
    alphaMode: alpha < .999 ? PrincipledMaterial.Blend : cutout ? PrincipledMaterial.Mask : PrincipledMaterial.Opaque
    alphaCutoff: .5
    cullMode: Material.NoCulling
}
