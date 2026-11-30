import QtQuick
import Lmonitor
import "../intro3d"
import "../intro3d/ease.js" as E
import "keys.js" as K

// The 2D startup intro (Home in 2D, every start): the 2D counterpart of the 3D intro
// (intro3d/Intro3D.qml) with the same sequence - the Lmonitor mark, this computer's brand, the
// laptop that lands on a light grid, its lid opens and the screen boots, the keyboard lights up,
// the keys fly off, the inside (the Home drawing itself) powers on and moves exactly onto Home's
// schematic; then a light wave and the app's own entrance.
// Built to be light on weak PCs: plain rectangles, text and one cached grid picture - no layers,
// effects, shaders or 3D. One clock t (FrameAnimation, only while the window shows); every part
// reads its own clamped copy of it (flyT, openT, keyT, ...) so it is re-evaluated only while that
// part moves, not for the whole intro. Design space 1600 x 900, fitted to the window.
// Desktop PCs: the mark and the brand only (no laptop), then the app comes in.
Item {
    id: root
    objectName: "intro2d"
    property var plan: ({})
    property var hw: ({})
    property var live: null
    property bool shown: true
    property var targetRect: null              // function () -> Home's schematic case {x, y, w, h} (window)
    property bool appReady: true               // the app behind has its first data (Home is built)
    signal appEntrance()
    signal introDone()

    readonly property bool laptop: plan.laptop === true
    readonly property real handoffAt: laptop ? 6.65 : 2.9
    readonly property real endAt: laptop ? 7.3 : 3.4
    property real t: 0
    readonly property bool playing: t < endAt
    readonly property bool covering: t < (laptop ? handoffAt : 2.8)   // the app behind is hidden (not drawn)
    property bool entered: false
    property bool doneSent: false

    // the clock waits on the dark background until the app behind has built Home with its first
    // data and frames come smoothly again (measured: the first ~0.5 s of a start is one busy
    // stretch - the animation started in it stuttered), at most 1.5 s
    property bool started: false
    property int calm: 0
    property real waited: 0
    property double last: 0
    // the clock: real time between frames (capped at 50 ms after a hiccup), one step per frame
    FrameAnimation {
        running: root.playing && root.shown
        onRunningChanged: root.last = 0
        onTriggered: {
            var now = Date.now(), dt = root.last > 0 ? Math.min((now - root.last) / 1000, .05) : 0
            root.last = now
            if (!root.started) {
                root.waited += dt
                root.calm = root.appReady && dt > 0 && dt < .03 ? root.calm + 1 : 0
                if (root.calm >= 4 || root.waited > 1.5) root.started = true
                return
            }
            root.t += dt; root.check()
        }
    }
    Timer {                                    // whatever the frames do: the intro starts within 1.5 s
        interval: 1500; running: !root.started && root.shown
        onTriggered: root.started = true
    }
    function check() {
        if (!entered && t >= handoffAt) { entered = true; appEntrance() }
        if (!doneSent && t >= endAt) { doneSent = true; introDone() }
    }
    function skip() { started = true; if (t < handoffAt) { t = handoffAt; check() } }
    focus: true
    Keys.onPressed: function (e) { root.skip(); e.accepted = true }
    MouseArea { anchors.fill: parent; enabled: root.t < root.handoffAt; acceptedButtons: Qt.AllButtons; onPressed: root.skip() }

    // ---- the clamped clocks (a binding on one of them is quiet outside its span)
    readonly property real ovT: Math.min(t, 3.0)
    readonly property real flyT: E.clamp(t, 2.3, 3.8)
    readonly property real ringT: E.clamp(t, 3.2, 4.6)
    readonly property real openT: E.clamp(t, 3.4, 5.95)
    readonly property real keyT: E.clamp(t, 3.9, 6.45)
    readonly property real inT: E.clamp(t, 5.0, 6.3)
    readonly property real camT: E.clamp(t, 5.9, 6.8)
    readonly property real endT: E.clamp(t, 6.6, 7.7)

    // ---- the background, the mark and the brand (the same layer as the 3D intro, without effects)
    IntroOverlay2D {
        anchors.fill: parent
        lite: true
        t: root.ovT
        plan: root.plan
        laptop: root.laptop
        fadeK: root.laptop ? E.prog(root.endT, 6.65, 0.6, "ease") : E.prog(root.t, 2.8, 0.5, "ease")
        fadeMark: root.laptop ? 1 : 1 - E.prog(root.t, 2.8, 0.5, "ease")
    }

    // ================================================================ the laptop
    readonly property real s: Math.min(width / 1600, height / 900)
    readonly property real ox: (width - 1600 * s) / 2
    readonly property real oy: (height - 900 * s) / 2
    readonly property real bw: 560
    readonly property real bh: 380
    // fly in (2.35 .. 3.6), landing shake, the camera backs off while the lid opens and then goes
    // over the keyboard (3.4 .. 5.9), then it moves the case onto Home's schematic (5.95 .. 6.75)
    readonly property real flyK: E.prog(flyT, 2.35, 1.25, "fly")
    readonly property real shake: E.frames([[0, 0], [0.2, 5], [0.45, -3], [0.7, 1.5], [1, 0]], E.prog(flyT, 3.3, 0.45), "easeout")
    readonly property real openP: E.clamp((openT - 3.4) / 2.5, 0, 1)
    readonly property real camZoom: E.frames([[0, 1], [0.4, .85], [0.66, .85], [1, 1.08]], openP, "view")
    readonly property real camY: E.frames([[0, 0], [0.4, 170], [0.66, 170], [1, 0]], openP, "view")
    readonly property real camK: E.prog(camT, 5.95, 0.8, "cam")
    property var target: null                  // read once when the camera starts moving (and on resize)
    onCamKChanged: if (camK > 0 && target === null) target = targetRect ? targetRect() : null
    onWidthChanged: if (target !== null) target = targetRect ? targetRect() : null
    onHeightChanged: if (target !== null) target = targetRect ? targetRect() : null
    // the case in window coordinates: centre and pixels per design unit
    readonly property real restS: s * camZoom * E.lerp(0.3, 1, flyK)
    readonly property real restX: ox + 800 * s
    readonly property real restY: oy + (470 + camY + 260 * (1 - flyK) + shake) * s
    readonly property bool hasTarget: target !== null && target.w > 0
    readonly property real lapS: hasTarget ? E.lerp(restS, target.w / bw, camK) : restS
    readonly property real lapX: hasTarget ? E.lerp(restX, target.x + target.w / 2, camK) : restX
    readonly property real lapY: hasTarget ? E.lerp(restY, target.y + target.h / 2, camK) : restY

    // the lid: hinge on the rear edge; 0 = closed, 90 = upright, 178 = flat open
    readonly property real lidA: E.frames([[0, 0], [0.06, 6], [0.42, 102], [0.58, 104], [1, 178]], E.clamp((openT - 3.4) / 1.65, 0, 1), "open")
    readonly property real lidC: Math.cos(lidA * Math.PI / 180)

    // the grid floor and the two light rings of the landing (window coordinates, under the laptop)
    Image {
        id: floor
        source: "floor.png"
        asynchronous: true
        width: 1300 * root.lapS; height: width
        x: root.lapX - width / 2; y: root.lapY - height / 2
        opacity: root.laptop ? E.prog(root.flyT, 2.7, 1.1, "ease") * (1 - E.prog(root.inT, 5.45, 0.6, "ease")) : 0
        visible: opacity > 0.01
    }
    Repeater {
        model: root.laptop ? [{at: 3.28, c: Qt.rgba(0.47, 0.78, 1, 0.7)}, {at: 3.42, c: Qt.rgba(0.69, 0.55, 1, 0.5)}] : []
        Rectangle {
            readonly property real k: E.prog(root.ringT, modelData.at, 1.1, "ring")
            visible: root.t >= modelData.at && k < 1
            readonly property real d: E.lerp(100, 1000, k) * root.lapS
            width: d; height: d * 0.62; radius: height / 2
            x: root.lapX - width / 2; y: root.lapY - height / 2
            color: "transparent"; border.width: 2; border.color: modelData.c
            opacity: 1 - k
        }
    }

    Item {
        id: lap
        visible: root.laptop && root.t >= 2.35 && root.t < root.endAt
        width: root.bw; height: root.bh
        x: root.lapX - root.bw / 2; y: root.lapY - root.bh / 2
        transformOrigin: Item.Center
        scale: root.lapS
        rotation: -12 * (1 - root.flyK)
        opacity: Math.min(1, root.flyK * 2)

        // ---- the base
        Rectangle { x: 0; y: 8; width: root.bw; height: root.bh; radius: 18; color: "#07090C"; opacity: 0.7 }   // its edge below
        Item {
            id: innards                        // the inside: the Home drawing itself, dark until it powers on
            width: root.bw; height: root.bh; clip: true
            visible: root.t >= 5.15
            Rectangle { anchors.fill: parent; radius: 18; color: "#0E1217" }
            Loader {
                id: scene
                active: root.laptop && root.started
                asynchronous: true             // made while the logo plays, not when it is needed
                source: "../yourpc/LaptopScene.qml"
                x: -20; y: -130
                enabled: false
                onLoaded: { item.labelReveal = 0; item.flowReveal = 1 }
            }
            Binding { target: scene.item; property: "hw"; value: root.hw; when: scene.item !== null }
            Binding { target: scene.item; property: "live"; value: root.live; when: scene.item !== null }
            Rectangle { anchors.fill: parent; color: "#05070A"; opacity: 0.85 * (1 - E.prog(root.inT, 5.35, 0.9, "ease")) }
        }
        Item {
            id: deck
            readonly property real op: 1 - E.prog(root.inT, 5.25, 0.7, "ease")
            visible: op > 0.01
            opacity: op
            width: root.bw; height: root.bh
            Rectangle { anchors.fill: parent; radius: 18; border.width: 1; border.color: "#3A424E"
                        gradient: Gradient { GradientStop { position: 0; color: "#272C34" } GradientStop { position: 1; color: "#1A1E24" } } }
            Rectangle { x: 30; y: 20; width: 500; height: 10; radius: 5; color: "#0F1216" }            // hinge
            Repeater { model: [14, root.bw - 36]                                                     // speakers
                       Column { x: modelData; y: 58; spacing: 3; Repeater { model: 30; Rectangle { width: 22; height: 2; color: "#0E1115" } } } }
            Rectangle { x: root.bw - 42; y: 20; width: 6; height: 6; radius: 3; color: "#2DD4A0"
                        opacity: E.prog(root.openT, 3.6, 0.2) }                                     // power LED
            // the keyboard well: its backlight is one moving rainbow band seen between the keys
            Item {
                id: well
                x: 40; y: 46; width: 480; height: 196; clip: true
                visible: root.t < 6.5
                Rectangle { anchors.fill: parent; radius: 8; color: "#0B0D11" }
                Rectangle {
                    readonly property real ph: root.keyT < 4.0 ? 0 : ((root.keyT - 4.0) / 2.2) % 1
                    opacity: E.prog(root.keyT, 4.0, 0.5, "ease") * 0.55
                    visible: opacity > 0.01
                    x: -2 * well.width * ph; width: well.width * 3; height: well.height
                    gradient: Gradient { orientation: Gradient.Horizontal
                        GradientStop { position: 0.0; color: "#3AB0FF" } GradientStop { position: 0.17; color: "#B18CFF" }
                        GradientStop { position: 0.33; color: "#2DD4A0" } GradientStop { position: 0.5; color: "#3AB0FF" }
                        GradientStop { position: 0.67; color: "#B18CFF" } GradientStop { position: 0.83; color: "#2DD4A0" }
                        GradientStop { position: 1.0; color: "#3AB0FF" } }
                }
            }
        }
        // ---- the keys: each flies off toward the viewer (5.1 .. 6.4)
        Repeater {
            model: K.KEYS
            Rectangle {
                readonly property var d: modelData
                readonly property real fk: E.prog(root.keyT, d[5] + 0.25, 0.85, "kfly")
                visible: fk < 0.999 && root.t < 6.5
                x: d[0] + d[7] * 1.3 * fk; y: d[1] + d[8] * 1.3 * fk - 60 * fk
                width: d[2]; height: d[3]; radius: d[11] ? 9 : 4
                scale: 1 + d[6] / 520 * fk
                rotation: d[10] * 0.35 * fk
                opacity: 1 - fk
                color: d[11] ? "#1D2229" : "#14181D"
                border.width: 1; border.color: d[11] ? "#2C333D" : "#262C35"
            }
        }
        // the scan line as the inside powers on
        Rectangle {
            readonly property real p: E.prog(root.inT, 5.3, 0.9, "scan")
            visible: root.t >= 5.3 && root.t <= 6.2
            y: (root.bh - 4) * p; width: root.bw; height: 4
            opacity: p < 0.15 ? p / 0.15 : p > 0.85 ? (1 - p) / 0.15 : 1
            gradient: Gradient { orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "transparent" } GradientStop { position: 0.3; color: "#3AB0FF" }
                GradientStop { position: 0.5; color: "#B8FFE6" } GradientStop { position: 0.7; color: "#3AB0FF" } GradientStop { position: 1; color: "transparent" } }
        }

        // ---- the lid. Closed it lies on the deck; opening, it folds up toward the hinge (seen from
        // above: its height is cos(angle)); past upright its inside (the screen) shows above the hinge
        Item {
            id: lidOut                         // outside: brushed metal with the brand
            visible: root.lidA < 90
            width: root.bw; height: root.bh
            transform: Scale { origin.y: 0; yScale: Math.max(0.001, root.lidC) }
            Rectangle {
                anchors.fill: parent; radius: 18; border.width: 1; border.color: "#4A5361"; clip: true
                gradient: Gradient { orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: "#353C46" } GradientStop { position: 0.45; color: "#23282F" } GradientStop { position: 1; color: "#2E343D" } }
                Text { anchors.centerIn: parent; text: root.plan.brand || ""; color: "#8F99A8"; opacity: 0.85
                       font.family: Tokens.font; font.pixelSize: 30; font.weight: Font.ExtraBold; font.letterSpacing: 10 }
                Rectangle {                    // the light sweep over the lid
                    readonly property real k: E.prog(root.flyT, 2.9, 0.9, "ease")
                    visible: k > 0 && k < 1
                    x: -parent.width + 2 * parent.width * k; width: parent.width; height: parent.height
                    gradient: Gradient { orientation: Gradient.Horizontal
                        GradientStop { position: 0.3; color: "transparent" } GradientStop { position: 0.5; color: Qt.rgba(1, 1, 1, 0.18) } GradientStop { position: 0.7; color: "transparent" } }
                }
            }
            Rectangle { anchors.fill: parent; radius: 18; color: "black"; opacity: 0.55 * (1 - root.lidC) }   // turning away from the light
        }
        Item {
            id: lidIn                          // inside: the bezel and the screen, above the hinge
            readonly property real op: 1 - E.prog(root.inT, 5.0, 0.6, "ease")
            visible: root.lidA >= 90 && op > 0.01
            opacity: op
            y: -root.bh; width: root.bw; height: root.bh
            transform: Scale { origin.y: root.bh; yScale: Math.max(0.001, -root.lidC) }
            Rectangle {
                anchors.fill: parent; radius: 18; color: "#06080B"; border.width: 1; border.color: "#2A313B"
                Rectangle {
                    id: scr
                    x: 14; y: 14; width: root.bw - 28; height: root.bh - 36; radius: 6; color: "#0E1217"; clip: true
                    readonly property real on: E.prog(root.openT, 3.95, 1.0, "ease")
                    readonly property real bright: on < 0.25 ? on / 0.25 * 2.4 : E.lerp(2.4, 1, (on - 0.25) / 0.75)
                    Image { anchors.fill: parent; source: "../intro3d/screen.png"; asynchronous: true
                            sourceSize.width: 532; fillMode: Image.PreserveAspectCrop }
                    Rectangle {                // the boot screen with the icon
                        anchors.fill: parent; color: "#0B0E13"; opacity: 1 - E.prog(root.openT, 4.55, 0.35, "ease"); visible: opacity > 0.01
                        Rectangle { anchors.centerIn: parent; width: 46; height: 46; radius: 13; color: Tokens.accent
                                    readonly property real k: E.prog(root.openT, 4.05, 0.4, "pop")
                                    scale: E.lerp(0.2, 1, k); opacity: Math.min(1, k * 3) }
                    }
                    Rectangle { anchors.fill: parent; color: "white"; opacity: Math.max(0, Math.min(0.75, scr.bright - 1)) * 0.6 }
                    Rectangle { anchors.fill: parent; color: "black"; opacity: Math.max(0, 1 - Math.min(1, scr.bright)) }
                }
            }
            Rectangle { anchors.fill: parent; radius: 18; color: "black"; opacity: 0.5 * (1 + root.lidC) }   // still turning up
        }
        // the screen's light on the keyboard
        Rectangle {
            x: 30; y: 0; width: root.bw - 60; height: 140
            opacity: E.prog(root.openT, 4.05, 0.8, "ease") * (1 - E.prog(root.inT, 5.2, 0.6, "ease")) * 0.35
            visible: opacity > 0.01 && root.lidA >= 90
            gradient: Gradient { GradientStop { position: 0; color: "#3AB0FF" } GradientStop { position: 1; color: "transparent" } }
        }
    }

    // ---- the light wave of the handoff, from the schematic's centre
    Rectangle {
        readonly property real k: E.prog(root.endT, 6.6, 1.0, "out")
        readonly property real sz: 40 + k * 1100 * root.s
        visible: root.laptop && root.t >= 6.6 && k < 1
        x: root.lapX - sz / 2; y: root.lapY - sz / 2
        width: sz; height: sz; radius: sz / 2
        color: "transparent"
        border.width: 2 + 3 * (1 - k); border.color: Qt.rgba(58 / 255, 176 / 255, 1, .8)
        opacity: (1 - k) * .85
    }
}
