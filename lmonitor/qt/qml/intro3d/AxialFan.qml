import QtQuick
import QtQuick3D
import LmonitorIntro 1.0

// An axial fan (the prototype's fan()): a square frame with its struts, the ARGB ring, the blades
// with motion blur when they spin fast, the hub and its sticker. frame: false = a graphics card's
// fan (no frame, a thin metal ring instead). Lies in its own xy plane, blowing along z.
// Units: the prototype's (the parent scene is scaled by 100).
Node {
    id: f
    property real half: .54                 // half the frame's side
    property bool frame: true
    property bool rgbOn: false
    property color rgb: "black"             // ARGB colour (display values, may go above 1 via rgbK)
    property real rgbK: 1
    property real ang: 0                    // radians
    property real span: 0                   // the blur span of this frame (radians)
    property real bright: 1
    property color bc: "#3A414C"            // blade colour
    property int maxCopies: 5               // "low" quality: fewer blur copies
    readonly property real th: .25
    readonly property real r: half * (frame ? .94 : 1)
    readonly property int ns: span > .03 ? maxCopies : 1

    // ---- the square frame and its four struts
    Model {
        visible: f.frame
        geometry: IntroMesh { spec: '{"kind":"sqring","r":0.94,"th":0.25}' }
        scale: Qt.vector3d(f.half, f.half, 1)
        materials: Mat { col: "#15181D"; spec: .45; shin: 40; bright: f.bright }
    }
    Repeater3D {
        model: f.frame ? 4 : 0
        Node {
            z: -f.th / 2 + .02
            eulerRotation.z: (index * Math.PI / 2 + .5) * 180 / Math.PI
            Model { source: "#Cube"; x: f.half * .55; scale: Qt.vector3d(f.half * .8 / 100, .035 / 100, .03 / 100)
                    materials: Mat { col: "#15181D"; bright: f.bright } }
        }
    }
    // ---- the ARGB ring (unlit, it blooms) / a card fan's metal ring
    Model {
        visible: f.rgbOn
        geometry: IntroMesh { spec: '{"kind":"annulus","r0":0.9,"r1":1,"sg":48}' }
        z: f.th / 2 + .004; eulerRotation.x: 90; scale: Qt.vector3d(f.r, 1, f.r)
        materials: UnlitMat { col: Qt.rgba(f.rgb.r * .35, f.rgb.g * .35, f.rgb.b * .35, 1); emi: Qt.rgba(f.rgb.r * 1.6 * f.rgbK, f.rgb.g * 1.6 * f.rgbK, f.rgb.b * 1.6 * f.rgbK, 1) }
    }
    Model {
        visible: !f.frame
        geometry: IntroMesh { spec: '{"kind":"annulus","r0":0.98,"r1":1.06,"sg":48}' }
        z: .004; eulerRotation.x: 90; scale: Qt.vector3d(f.r, 1, f.r)
        materials: Mat { col: "#2B3038"; spec: .6; metal: .5; bright: f.bright }
    }
    // ---- the hub
    Model { source: "#Cylinder"; eulerRotation.x: 90; scale: Qt.vector3d(f.r * .35 / 50, .16 / 100, f.r * .35 / 50)
            materials: Mat { col: "#191C22"; spec: .4; bright: f.bright } }
    // ---- the blades (5 translucent copies spread over this frame's turn when fast) and the sticker
    Repeater3D {
        model: f.maxCopies
        Node {
            id: cpN
            visible: index < f.ns
            readonly property bool bl: f.ns > 1
            readonly property real al: bl ? Math.min(1, 1.9 / f.ns) : 1
            eulerRotation.z: (f.ang - f.span * (index / Math.max(1, f.ns - 1))) * 180 / Math.PI
            Model {
                geometry: IntroMesh { spec: f.frame ? '{"kind":"axial","nb":9,"r0":0.36,"r1":1,"th":0.13}' : '{"kind":"axial","nb":11,"r0":0.33,"r1":1,"th":0.1}' }
                scale: Qt.vector3d(f.r * .96, f.r * .96, 1)
                materials: Mat { col: f.bc; spec: .7; shin: 40; bright: f.bright; alpha: cpN.al
                                 emi: f.rgbOn ? f.rgb : "black"; emiK: f.rgbOn ? .2 : 0 }
            }
            Model {
                geometry: IntroMesh { spec: '{"kind":"plane","w":1,"d":1}' }
                z: .083; eulerRotation.x: 90; scale: Qt.vector3d(f.r * .68, 1, f.r * .68)
                materials: Mat { map: Texture { generateMipmaps: true; mipFilter: Texture.Linear; textureData: IntroTex { name: "pc_hub" } }
                                 spec: .4; bright: f.bright; alpha: cpN.al; cutout: true }
            }
        }
    }
}
