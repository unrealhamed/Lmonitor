import QtQuick
import QtQuick3D
import Lmonitor
import QtQuick3D.Helpers
import LmonitorIntro 1.0
import "Timeline.mjs" as TL
import "PcTimeline.mjs" as PT

// The one View3D of the intro and of Home: the prototype's camera (camAt + the landing shake),
// its three lights, its environment (a light probe made from env()), bloom; LaptopScene inside,
// or PcScene for a desktop (pc: its own camera keyframes, fov 30, and the cool fourth light).
View3D {
    id: v3
    property real t: 0
    property real dragYaw: 0
    property real dragPitch: 0
    property bool pc: false
    property real fov: pc ? 30 : 32                // vertical; narrowed at the hand-off (the fit)
    // what the scene shows (forwarded to whichever scene is made)
    property bool keep: false
    property string focusPart: ""
    property real focusK: 0
    property string hoverPart: ""
    property real hoverK: 0
    property vector3d scenePos: Qt.vector3d(0, 0, 0)
    property string brand: "LMONITOR"
    property real cpuHeat: 1
    property real gpuHeat: 1
    property real fanAngle: 0
    property real fanRateK: 0
    property bool low: false
    readonly property Node scene: sceneL.item
    readonly property var cam: pc ? PT.camAt(t, dragYaw, dragPitch) : TL.camAt(t, dragYaw, dragPitch)
    readonly property var cp: pc ? PT.camPos(cam, t) : TL.camPos(cam, t)
    camera: camera
    renderMode: View3D.Offscreen
    environment: ExtendedSceneEnvironment {
        backgroundMode: SceneEnvironment.Transparent
        clearColor: "transparent"
        antialiasingMode: SceneEnvironment.MSAA
        antialiasingQuality: Motion.lowEnd ? SceneEnvironment.Medium : SceneEnvironment.High   // a weak PC: lighter
        tonemapMode: SceneEnvironment.TonemapModeLinear
        exposure: 1.75
        lightProbe: Texture { textureData: IntroTex { name: "env" } }
        probeExposure: v3.pc ? .25 : 1.0
        specularAAEnabled: true
        glowEnabled: true
        glowHDRMinimumValue: 2.4
        glowStrength: .9
        glowIntensity: v3.pc ? .95 : .55
        glowBloom: v3.pc ? .12 : .05
        glowBlendMode: ExtendedSceneEnvironment.GlowBlendMode.Additive
        glowLevel: ExtendedSceneEnvironment.GlowLevel.Two | ExtendedSceneEnvironment.GlowLevel.Three | ExtendedSceneEnvironment.GlowLevel.Four
    }
    // camera: world = T(cam) RY(yaw) RX(-e)
    Node {
        position: Qt.vector3d(v3.cp[0] * 100, v3.cp[1] * 100, v3.cp[2] * 100)
        eulerRotation.y: v3.cam.yaw
        Node {
            eulerRotation.x: -v3.cam.e
            PerspectiveCamera { id: camera; fieldOfView: v3.fov; clipNear: 5; clipFar: 10000 }
        }
    }
    // the prototype's lights: key (warm, from above-left-front), cool fill, cool back
    component DirLight: Node {
        property vector3d dir
        property color col
        property real k
        eulerRotation.y: Math.atan2(dir.x, dir.z) * 180 / Math.PI
        Node { eulerRotation.x: -Math.asin(dir.y / dir.length()) * 180 / Math.PI
            DirectionalLight { color: col; brightness: k; ambientColor: "black" } }
    }
    DirLight { dir: Qt.vector3d(-.45, 1, .55); col: Qt.rgba(1, .97, .93, 1); k: 1.55 }
    DirLight { dir: Qt.vector3d(.8, .35, .3); col: v3.pc ? Qt.rgba(.72, .82, 1, 1) : Qt.rgba(.55, .75, 1, 1); k: v3.pc ? .3 : .45 }
    DirLight { dir: Qt.vector3d(0, .5, -1); col: Qt.rgba(.45, .65, 1, 1); k: .38 }

    // the desktop's fourth light: cool, from the open side, rising with the power-on
    DirLight { visible: v3.pc; dir: Qt.vector3d(.89, .18, .42); col: Qt.rgba(.72, .78, 1, 1)
               k: .42 * TL.lerp(.32, 1, TL.sm(TL.seg(v3.t, 3.6, 4.8))) }

    Loader3D { id: sceneL; sourceComponent: v3.pc ? pcC : lapC }
    Component { id: lapC
        LaptopScene { t: v3.t; camYaw: v3.cam.yaw; camPitch: v3.cam.e; keep: v3.keep; focus: v3.focusPart; focusK: v3.focusK
                      hover: v3.hoverPart; hoverK: v3.hoverK; position: v3.scenePos; brand: v3.brand; cpuHeat: v3.cpuHeat
                      gpuHeat: v3.gpuHeat; fanAngle: v3.fanAngle; fanRateK: v3.fanRateK } }
    Component { id: pcC
        PcScene { t: v3.t; camYaw: v3.cam.yaw; camPitch: v3.cam.e; keep: v3.keep; focus: v3.focusPart; focusK: v3.focusK
                  hover: v3.hoverPart; hoverK: v3.hoverK; position: v3.scenePos; brand: v3.brand; cpuHeat: v3.cpuHeat
                  gpuHeat: v3.gpuHeat; fanAngle: v3.fanAngle; fanRateK: v3.fanRateK; low: v3.low } }
}
