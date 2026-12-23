import QtQuick
import Lmonitor
import "ease.js" as E
import "keys.js" as K

// The startup intro (every start) - the Lmonitor mark, this computer's brand, the
// laptop that lands on a light grid, its lid opens and the screen boots, the keyboard lights up,
// the keys fly off, the inside (the Home drawing itself) powers on and moves exactly onto Home's
// schematic; then a light wave and the app's own entrance.
// The stage is the app's own background in light and dark, so the handoff changes nothing behind it.
// Built to be light on weak PCs: plain rectangles, text and one cached grid picture - no layers,
// effects, shaders or 3D. One clock t (FrameAnimation, only while the window shows); every part
// reads its own clamped copy of it (flyT, openT, keyT, ...) so it is re-evaluated only while that
// part moves, not for the whole intro. Design space 1600 x 900, fitted to the window.
// Desktop PCs (1.28.0, the 2D version of the former 3D desktop intro): the tower lands on the grid,
// powers on (its LED, the RGB strip, the fans start), a light sweeps over the glass, the glass door
// swings open on its back hinge, the inside (the Home drawing itself) powers on under a scan line,
// the parts come apart and back together, and it moves exactly onto Home's drawing.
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
    readonly property bool lt: Tokens.light          // light mode: a light stage and a light computer, no black anywhere
    readonly property real handoffAt: laptop ? 6.76 : 7.66
    readonly property real endAt: laptop ? 7.75 : 8.65
    property real t: 0
    readonly property bool playing: t < endAt
    readonly property bool covering: t < handoffAt   // the app behind is hidden (not drawn)
    // the swap: the stage is the app's own background and the drawing lies exactly on Home's, so both
    // just go - no fade that would dim the drawing (the app is drawn under them for a few frames first)
    readonly property bool gone: t >= handoffAt + 0.06
    property bool entered: false
    property bool doneSent: false

    // the clock waits on the empty background until the app behind has built Home with its first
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
    readonly property real endT: E.clamp(t, 6.6, 7.8)

    // ---- the background, the mark and the brand (without effects)
    IntroOverlay2D {
        anchors.fill: parent
        lite: true
        t: root.ovT
        plan: root.plan
        laptop: root.laptop
        fadeK: root.gone ? 1 : 0
        fadeMark: 1
    }

    // ================================================================ the laptop
    readonly property real s: Math.min(width / 1600, height / 900)
    readonly property real ox: (width - 1600 * s) / 2
    readonly property real oy: (height - 900 * s) / 2
    readonly property real bw: laptop ? 560 : 640
    readonly property real bh: laptop ? 380 : 604
    // desktop clocks (clamped as above)
    readonly property real dOnT: E.clamp(t, 3.5, 4.6)
    readonly property real dDoorT: E.clamp(t, 2.85, 6.4)
    readonly property real dInT: E.clamp(t, 5.0, 6.4)
    readonly property real dApartT: E.clamp(t, 5.9, 7.3)
    readonly property real dCamT: E.clamp(t, 6.8, 7.75)
    readonly property real dEndT: E.clamp(t, 7.3, 8.7)
    // fly in (2.35 .. 3.6), landing shake, the camera backs off while the lid opens and then goes
    // over the keyboard (3.4 .. 5.9), then it moves the case onto Home's schematic (5.95 .. 6.75)
    readonly property real flyK: E.prog(flyT, 2.35, 1.25, "fly")
    readonly property real shake: E.frames([[0, 0], [0.2, 5], [0.45, -3], [0.7, 1.5], [1, 0]], E.prog(flyT, 3.3, 0.45), "easeout")
    readonly property real openP: E.clamp((openT - 3.4) / 2.5, 0, 1)
    readonly property real camZoom: E.frames([[0, 1], [0.4, .85], [0.66, .85], [1, 1.08]], openP, "view")
    readonly property real camY: E.frames([[0, 0], [0.4, 170], [0.66, 170], [1, 0]], openP, "view")
    readonly property real camK: laptop ? E.prog(camT, 5.95, 0.8, "cam") : E.prog(dCamT, 6.85, 0.8, "cam")
    // the desktop: a slight push-in while the door opens, then back
    readonly property real dZoom: 1 + 0.06 * E.prog(dDoorT, 4.9, 1.0, "ease") * (1 - E.prog(dInT, 6.0, 0.4, "ease"))
    property var target: null                  // read once when the camera starts moving (and on resize)
    onCamKChanged: if (camK > 0 && target === null) target = targetRect ? targetRect() : null
    onWidthChanged: if (target !== null) target = targetRect ? targetRect() : null
    onHeightChanged: if (target !== null) target = targetRect ? targetRect() : null
    // the case in window coordinates: centre and pixels per design unit
    readonly property real restS: laptop ? s * camZoom * E.lerp(0.3, 1, flyK) : s * 0.9 * dZoom * E.lerp(0.3, 1, flyK)
    readonly property real restX: ox + 800 * s
    readonly property real restY: laptop ? oy + (470 + camY + 260 * (1 - flyK) + shake) * s : oy + (468 + 260 * (1 - flyK) + shake) * s
    readonly property bool hasTarget: target !== null && target.w > 0
    readonly property real lapS: hasTarget ? E.lerp(restS, target.w / bw, camK) : restS
    readonly property real lapX: hasTarget ? E.lerp(restX, target.x + target.w / 2, camK) : restX
    readonly property real lapY: hasTarget ? E.lerp(restY, target.y + target.h / 2, camK) : restY

    // what is behind the drawing goes while the camera lands, so at the handoff the copy looks exactly
    // like Home's own drawing under it
    readonly property real backK: 1 - (laptop ? E.prog(camT, 5.95, 0.65, "ease") : E.prog(dCamT, 6.85, 0.5, "ease"))

    // the lid: hinge on the rear edge; 0 = closed, 90 = upright, 178 = flat open
    readonly property real lidA: E.frames([[0, 0], [0.06, 6], [0.42, 102], [0.58, 104], [1, 178]], E.clamp((openT - 3.4) / 1.65, 0, 1), "open")
    readonly property real lidC: Math.cos(lidA * Math.PI / 180)

    // the grid floor and the two light rings of the landing (window coordinates, under the laptop)
    Image {
        id: floor
        source: root.lt ? "floor_light.png" : "floor.png"
        asynchronous: true
        width: 1300 * root.lapS; height: width
        x: root.lapX - width / 2; y: root.lapY - height / 2
        opacity: E.prog(root.flyT, 2.7, 1.1, "ease") * (1 - (root.laptop ? E.prog(root.inT, 5.45, 0.6, "ease") : E.prog(root.dInT, 6.0, 0.4, "ease")))
        visible: opacity > 0.01
    }
    Repeater {
        model: root.lt ? [{at: 3.28, c: Qt.rgba(0.12, 0.55, 0.9, 0.55)}, {at: 3.42, c: Qt.rgba(0.55, 0.39, 0.9, 0.4)}]
                       : [{at: 3.28, c: Qt.rgba(0.47, 0.78, 1, 0.7)}, {at: 3.42, c: Qt.rgba(0.69, 0.55, 1, 0.5)}]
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
        visible: root.laptop && root.t >= 2.35 && !root.gone
        width: root.bw; height: root.bh
        x: root.lapX - root.bw / 2; y: root.lapY - root.bh / 2
        transformOrigin: Item.Center
        scale: root.lapS
        rotation: -12 * (1 - root.flyK)
        opacity: Math.min(1, root.flyK * 2)

        // ---- the base
        Rectangle { x: 0; y: 8; width: root.bw; height: root.bh; radius: 18; color: root.lt ? "#9AA3B0" : "#07090C"; opacity: (root.lt ? 0.45 : 0.7) * root.backK }   // its edge below
        Item {
            id: innards                        // the inside: the Home drawing itself, dark until it powers on
            width: root.bw; height: root.bh; clip: true
            visible: root.t >= 5.15
            Rectangle { anchors.fill: parent; radius: 26; color: root.lt ? "#EEF2F7" : "#0E1217"; opacity: root.backK }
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
            Rectangle { anchors.fill: parent; radius: 18; color: root.lt ? "#C7CED8" : "#05070A"; opacity: 0.85 * (1 - E.prog(root.inT, 5.35, 0.9, "ease")) }
        }
        Item {
            id: deck
            readonly property real op: 1 - E.prog(root.inT, 5.25, 0.7, "ease")
            visible: op > 0.01
            opacity: op
            width: root.bw; height: root.bh
            Rectangle { anchors.fill: parent; radius: 18; border.width: 1; border.color: root.lt ? "#AFB7C3" : "#3A424E"
                        gradient: Gradient { GradientStop { position: 0; color: root.lt ? "#DDE2E8" : "#272C34" } GradientStop { position: 1; color: root.lt ? "#C9CFD7" : "#1A1E24" } } }
            Rectangle { x: 30; y: 20; width: 500; height: 10; radius: 5; color: root.lt ? "#AAB2BE" : "#0F1216" }            // hinge
            Repeater { model: [14, root.bw - 36]                                                     // speakers
                       Column { x: modelData; y: 58; spacing: 3; Repeater { model: 30; Rectangle { width: 22; height: 2; color: root.lt ? "#9AA3AF" : "#0E1115" } } } }
            Rectangle { x: root.bw - 42; y: 20; width: 6; height: 6; radius: 3; color: "#2DD4A0"
                        opacity: E.prog(root.openT, 3.6, 0.2) }                                     // power LED
            // the keyboard well: its backlight is one moving rainbow band seen between the keys
            Item {
                id: well
                x: 40; y: 46; width: 480; height: 196; clip: true
                visible: root.t < 6.5
                Rectangle { anchors.fill: parent; radius: 8; color: root.lt ? "#B9C0CA" : "#0B0D11" }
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
                color: d[11] ? (root.lt ? "#D6DBE2" : "#1D2229") : (root.lt ? "#EEF1F4" : "#14181D")
                border.width: 1; border.color: d[11] ? (root.lt ? "#B3BAC5" : "#2C333D") : (root.lt ? "#B6BDC8" : "#262C35")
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
                anchors.fill: parent; radius: 18; border.width: 1; border.color: root.lt ? "#AEB6C2" : "#4A5361"; clip: true
                gradient: Gradient { orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: root.lt ? "#DCE1E7" : "#353C46" } GradientStop { position: 0.45; color: root.lt ? "#C6CCD5" : "#23282F" } GradientStop { position: 1; color: root.lt ? "#D5DAE1" : "#2E343D" } }
                Text { anchors.centerIn: parent; text: root.plan.brand || ""; color: root.lt ? "#7C8696" : "#8F99A8"; opacity: 0.85
                       font.family: Tokens.font; font.pixelSize: 30; font.weight: Font.ExtraBold; font.letterSpacing: 10 }
                Rectangle {                    // the light sweep over the lid
                    readonly property real k: E.prog(root.flyT, 2.9, 0.9, "ease")
                    visible: k > 0 && k < 1
                    // 1.42.0: it has the lid's round corners itself, only the light in it moves (a moving one showed square corners)
                    readonly property real p: -0.2 + 1.4 * k
                    readonly property real peak: Math.max(0, Math.min(1, Math.min(p + 0.2, 1.2 - p) / 0.2)) * (root.lt ? 0.6 : 0.18)
                    id: lidLight
                    anchors.fill: parent; radius: 18
                    gradient: Gradient { orientation: Gradient.Horizontal
                        GradientStop { position: Math.max(0, lidLight.p - 0.2); color: Qt.rgba(1, 1, 1, 0) } GradientStop { position: Math.max(0, Math.min(1, lidLight.p)); color: Qt.rgba(1, 1, 1, lidLight.peak) }
                        GradientStop { position: Math.min(1, lidLight.p + 0.2); color: Qt.rgba(1, 1, 1, 0) } }
                }
            }
            Rectangle { anchors.fill: parent; radius: 18; color: root.lt ? "#7F8998" : "black"; opacity: 0.55 * (1 - root.lidC) }   // turning away from the light
        }
        Item {
            id: lidIn                          // inside: the bezel and the screen, above the hinge
            readonly property real op: 1 - E.prog(root.inT, 5.0, 0.6, "ease")
            visible: root.lidA >= 90 && op > 0.01
            opacity: op
            y: -root.bh; width: root.bw; height: root.bh
            transform: Scale { origin.y: root.bh; yScale: Math.max(0.001, -root.lidC) }
            Rectangle {
                anchors.fill: parent; radius: 18; color: root.lt ? "#C3CAD4" : "#06080B"; border.width: 1; border.color: root.lt ? "#AEB6C2" : "#2A313B"
                Rectangle {
                    id: scr
                    x: 14; y: 14; width: root.bw - 28; height: root.bh - 36; radius: 6; color: "#0E1217"; clip: true      // dark in the light theme too: a screen that is still off
                    // 1.41.1: the screen boots Lmonitor - its logo, its name and a loading line in the app's own colours.
                    // (It showed a picture of one particular laptop's Home page, the same on every PC.)
                    Rectangle {
                        anchors.fill: parent; color: "#0E1217"
                        Rectangle {            // a soft glow of the accent behind the logo
                            anchors.centerIn: parent; width: parent.width * 0.9; height: width; radius: width / 2
                            gradient: Gradient { GradientStop { position: 0; color: Qt.rgba(Tokens.accent.r, Tokens.accent.g, Tokens.accent.b, 0) }
                                                 GradientStop { position: 0.5; color: Qt.rgba(Tokens.accent.r, Tokens.accent.g, Tokens.accent.b, 0.22) }
                                                 GradientStop { position: 1; color: Qt.rgba(Tokens.accent.r, Tokens.accent.g, Tokens.accent.b, 0) } }
                            opacity: E.prog(root.openT, 3.6, 0.7, "ease")       // glowing already when the inside comes into view
                        }
                        Column {
                            anchors.centerIn: parent; spacing: 12
                            readonly property real k: E.prog(root.openT, 3.6, 0.45, "pop")
                            scale: E.lerp(0.4, 1, k); opacity: Math.min(1, k * 2.5)
                            Image { anchors.horizontalCenter: parent.horizontalCenter; width: 64; height: 64; source: "../Lmonitor/logo.png"
                                    sourceSize.width: 128; sourceSize.height: 128; smooth: true }
                            Text { anchors.horizontalCenter: parent.horizontalCenter; text: "Lmonitor"; color: "#F2F5F9"
                                   font.family: Tokens.fontDisplay; font.pixelSize: 22; font.weight: Font.Bold }
                            Rectangle {        // the loading line
                                anchors.horizontalCenter: parent.horizontalCenter; width: 120; height: 3; radius: 1.5; color: Qt.rgba(1, 1, 1, 0.12)
                                Rectangle { height: parent.height; radius: 1.5; color: Tokens.accent
                                            width: parent.width * E.prog(root.openT, 4.3, 1.4, "ease") }
                            }
                        }
                    }
                }
            }
            Rectangle { anchors.fill: parent; radius: 18; color: "black"; opacity: 0.35 * (1 + root.lidC) }   // still turning up
        }
        // the screen's light on the keyboard
        Rectangle {
            x: 30; y: 0; width: root.bw - 60; height: 140
            opacity: E.prog(root.openT, 4.05, 0.8, "ease") * (1 - E.prog(root.inT, 5.2, 0.6, "ease")) * 0.35
            visible: opacity > 0.01 && root.lidA >= 90
            gradient: Gradient { GradientStop { position: 0; color: "#3AB0FF" } GradientStop { position: 1; color: "transparent" } }
        }
    }

    // ================================================================ the desktop PC
    // (case coordinates 0..640 x 0..604 = the Home drawing's case; its inside IS that drawing)
    Item {
        id: desk
        visible: !root.laptop && root.t >= 2.35 && !root.gone
        width: root.bw; height: root.bh
        x: root.lapX - root.bw / 2; y: root.lapY - root.bh / 2
        transformOrigin: Item.Center
        scale: root.lapS
        rotation: -8 * (1 - root.flyK)
        opacity: Math.min(1, root.flyK * 2)
        // power: the inside wakes (3.6 .. 4.4), the RGB fades in, the LED lights
        readonly property real pw: E.prog(root.dOnT, 3.6, 0.8, "ease")
        readonly property real rgb: E.prog(root.dOnT, 3.7, 0.6, "ease")
        // the glass door: hinged at the back (right) edge, swings open 4.95 .. 5.95, fades 5.75 .. 6.25
        readonly property real doorA: E.frames([[0, 0], [0.1, 3], [1, 112]], E.clamp((root.dDoorT - 4.95) / 1.0, 0, 1), "open")
        readonly property real doorC: Math.cos(doorA * Math.PI / 180)
        readonly property real glassA: 1 - E.prog(root.dDoorT, 5.75, 0.5, "ease")

        Rectangle { x: 6; y: 10; width: root.bw; height: root.bh; radius: 22; color: root.lt ? "#9AA3B0" : "#07090C"; opacity: (root.lt ? 0.45 : 0.7) * root.backK }   // its edge below
        // the inside: the Home drawing itself, dark until it powers on and the door is open
        Item {
            id: dInside
            width: root.bw; height: root.bh; clip: true
            Loader {
                id: dScene
                active: !root.laptop && root.started
                asynchronous: true             // made while the logo plays, not when it is needed
                source: "../yourpc/DesktopScene.qml"
                x: -40; y: -18
                enabled: false
                onLoaded: { item.labelReveal = 0; item.flowReveal = 0 }
            }
            Binding { target: dScene.item; property: "hw"; value: root.hw; when: dScene.item !== null }
            Binding { target: dScene.item; property: "live"; value: root.live; when: dScene.item !== null }
            // the parts come apart (6.0 .. 6.45) and go back (6.55 .. 6.95)
            Binding { target: dScene.item; property: "apart"; when: dScene.item !== null
                      value: 2.2 * E.prog(root.dApartT, 6.0, 0.45, "ease") * (1 - E.prog(root.dApartT, 6.55, 0.4, "ease")) }
            Binding { target: dScene.item; property: "flowReveal"; when: dScene.item !== null; value: E.prog(root.dEndT, 7.3, 0.3, "ease") }
            Rectangle { anchors.fill: parent; radius: 22; color: root.lt ? "#C7CED8" : "#05070A"
                        opacity: Math.max(0, 0.88 - 0.38 * desk.pw - 0.5 * E.prog(root.dInT, 5.2, 0.8, "ease")) }
        }
        // the RGB strip along the front edge: one moving rainbow band
        Item {
            x: 6; y: 40; width: 6; height: root.bh - 80; clip: true
            opacity: desk.rgb; visible: opacity > 0.01
            Rectangle {
                readonly property real ph: root.t < 3.7 ? 0 : ((root.t - 3.7) / 2.2) % 1
                y: -2 * parent.height * ph; width: parent.width; height: parent.height * 3; radius: 3
                gradient: Gradient {
                    GradientStop { position: 0.0; color: "#3AB0FF" } GradientStop { position: 0.17; color: "#B18CFF" }
                    GradientStop { position: 0.33; color: "#2DD4A0" } GradientStop { position: 0.5; color: "#3AB0FF" }
                    GradientStop { position: 0.67; color: "#B18CFF" } GradientStop { position: 0.83; color: "#2DD4A0" }
                    GradientStop { position: 1.0; color: "#3AB0FF" } }
            }
        }
        // the power button on the top, front: its LED lights at power-on
        Rectangle { x: 70; y: -5; width: 34; height: 8; radius: 4; color: root.lt ? "#C9CFD7" : "#1A1D22"; border.width: 1; border.color: root.lt ? "#AEB6C2" : "#2A313B" }
        Rectangle { x: 80; y: -3; width: 14; height: 4; radius: 2; color: "#3AB0FF"; opacity: E.prog(root.dOnT, 3.55, 0.2) }
        // the glass side panel: tinted, with its frame; seen edge-on as it swings toward the back
        Item {
            id: glass
            visible: desk.glassA > 0.01 && desk.doorA < 90
            width: root.bw; height: root.bh
            opacity: desk.glassA
            transform: Scale { origin.x: root.bw; xScale: Math.max(0.001, desk.doorC) }
            Rectangle {
                anchors.fill: parent; radius: 22; border.width: 2; border.color: root.lt ? "#AEB6C2" : "#3A4250"
                gradient: Gradient { orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: root.lt ? Qt.rgba(0.86, 0.89, 0.92, 0.62) : Qt.rgba(0.16, 0.2, 0.26, 0.62) }
                    GradientStop { position: 0.55; color: root.lt ? Qt.rgba(0.78, 0.82, 0.86, 0.5) : Qt.rgba(0.08, 0.1, 0.14, 0.5) }
                    GradientStop { position: 1; color: root.lt ? Qt.rgba(0.84, 0.86, 0.9, 0.6) : Qt.rgba(0.14, 0.18, 0.24, 0.6) } }
            }
            // the light band: resting on the back edge, then running to the front (4.55 .. 5.1)
            Rectangle {
                readonly property real k: E.prog(root.dDoorT, 4.55, 0.55, "ease")
                visible: root.t > 2.9 && root.t < 5.2
                x: E.lerp(root.bw - 70, -50, k); width: 120; height: root.bh
                opacity: 0.55 * (k > 0.9 ? (1 - k) * 10 : 1)
                gradient: Gradient { orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: "transparent" } GradientStop { position: 0.5; color: Qt.rgba(0.85, 0.92, 1, 0.55) }
                    GradientStop { position: 1; color: "transparent" } }
            }
            Rectangle { anchors.fill: parent; radius: 22; color: root.lt ? "#7F8998" : "black"; opacity: 0.6 * (1 - desk.doorC) }   // turning away from the light
        }
        // the scan line as the inside powers on
        Rectangle {
            readonly property real p: E.prog(root.dInT, 5.4, 0.9, "scan")
            visible: root.t >= 5.4 && root.t <= 6.3
            y: (root.bh - 4) * p; width: root.bw; height: 4
            opacity: p < 0.15 ? p / 0.15 : p > 0.85 ? (1 - p) / 0.15 : 1
            gradient: Gradient { orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "transparent" } GradientStop { position: 0.3; color: "#3AB0FF" }
                GradientStop { position: 0.5; color: "#B8FFE6" } GradientStop { position: 0.7; color: "#3AB0FF" } GradientStop { position: 1; color: "transparent" } }
        }
    }


    // ---- the light wave of the handoff, from the schematic's centre
    Rectangle {
        readonly property real at: root.laptop ? 6.71 : 7.61
        readonly property real k: E.prog(root.laptop ? root.endT : root.dEndT, at, 1.0, "out")
        readonly property real sz: 40 + k * 1100 * root.s
        visible: root.t >= at && k < 1
        x: root.lapX - sz / 2; y: root.lapY - sz / 2
        width: sz; height: sz; radius: sz / 2
        color: "transparent"
        border.width: 2 + 3 * (1 - k); border.color: Qt.rgba(58 / 255, 176 / 255, 1, .8)
        opacity: (1 - k) * .85
    }
}
