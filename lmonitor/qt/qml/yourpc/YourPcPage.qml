import QtQuick
import QtQuick.Window
import Lmonitor
import "../components"
import "parts"
import "fmt.js" as F

// Home > "Your PC" (docs/design/your-pc/HANDOFF.md): a drawing of this computer, made from
// the parts Windows reports (lmonitor/hardware/hardware_layout.py), with live readings on every part,
// and a panel with what matters right now. Everything shown is a real reading; unknown = "—".
// Moving things (fans, air, heat) run only while this page is on screen (Motion).
Item {
    id: page
    objectName: "ypPage"
    property string testHover: ""           // set only by the screenshot tests (no pointer there)
    property string testOpen: ""            // the same: open a part
    onTestOpenChanged: if (testOpen) open(testOpen, -1, -1)
    property string testSwitch: ""          // the same: switch to another part inside
    onTestSwitchChanged: if (testSwitch) switchPart(testSwitch)
    focus: true
    Keys.onEscapePressed: close()

    // ---------------------------------------------------------------- open / close a part
    // (HANDOFF section 6) a ripple where it was clicked, a light sweep over the part, the
    // other parts step back, the camera flies to the part (950 ms), and from 620 ms the
    // detail picture opens like an iris from the click; Back / Esc plays it all backwards.
    // 1.43.0: the cooler, the processor and the graphics card are not zoomed: the drawing itself leans back and lifts them out (parts/Lift.qml).
    property string openPart: ""
    property bool busy: false
    readonly property var details: laptop ? ({ram: "RamSticks", nvme: "NvmeBoard",
                                              m2sata: "NvmeBoard", ssd: "SataBoard", hdd: "HddPlatter", drive: "DriveBox", battery: "BatteryCells", fans: "FanOpen"})
                                          : ({ram: "RamSticks", nvme: "NvmeBoard", m2sata: "NvmeBoard",
                                              ssd: "SataBoard", hdd: "HddPlatter", drive: "DriveBox"})
    // another part while one is open: the open one closes, then the new one opens (any view)
    property string pendingPart: ""
    // the laptop fan that is open, the speeds every fan text shows (the panel, the picture), a fan's name
    property int openFan: 0
    readonly property var fanSpeeds: d && d.fans && d.fans.length ? d.fans : yp && yp.fans ? yp.fans : []
    function fanName(i) {
        var nm = ((yp || {}).fan_names || [])[i]
        return nm ? Tr.line(Tr.rtl ? Tr.t("fan") + " " + Tr.t(nm) : nm + " " + Tr.t("fan")) : Tr.line(Tr.t("Fan") + " " + (i + 1))
    }
    function open(part, sx, sy) {
        var it = sceneLoader.item
        if (it && openPart !== "" && part !== openPart && !busy) { pendingPart = part; close(); return }
        if (!it || openPart !== "" || busy) return
        if (!it.boxes[part]) return
        var b = it.boxes[part]
        if (part === "fans" && it.fanAt) { openFan = sx < 0 ? 0 : it.fanAt(sx, sy); b = it.fanBox(openFan) }
        if (sx < 0) { sx = b[0] + b[2] / 2; sy = b[1] + b[3] / 2 }
        openPart = part
        it.openPart = part
        it.hoverPart = ""
        panel.part = part
        ripple.start(sx, sy)
        page.forceActiveFocus()
        if (it.lifts(part)) { it.rig.go(part, part === "pipes" ? 1 : 2); backBtn.shown = true; return }
        scan.start(b)
        cam.fly(b, Motion.reduced ? 250 : 950)
        var name = details[part] || ""
        var o = sceneLoader.mapToItem(stage, sx, sy)
        detail.show(name, part, o.x, o.y, Motion.reduced ? 0 : 620)          // (its picture is loaded meanwhile)
    }
    // the lifted cooler shows its chips: one of them opens on from there
    function switchPart(p) {
        var it = sceneLoader.item
        if (!it || !it.lifted || busy || p === openPart || !it.lifts(p) || it.rig.t < 1 || it.rig.goal !== 1) return
        if (it.onCard !== undefined && p === "gpu") { pendingPart = p; close(); return }       // a desktop's card is lifted by itself: the cooler goes back first
        openPart = p
        it.openPart = p
        panel.part = p
        it.rig.go(p, 2)
    }
    function close() {
        var it = sceneLoader.item
        if (!it || openPart === "" || busy) return
        busy = true
        if (it.lifted) { backBtn.shown = false; panel.part = ""; page.openPart = ""; it.openPart = ""; it.rig.go(it.rig.part, 0); return }
        var had = detail.shownName !== ""
        detail.hide()
        backBtn.shown = false
        closeTimer.interval = had && !Motion.reduced ? 480 : 0
        closeTimer.start()
    }
    Timer {
        id: closeTimer
        onTriggered: {
            cam.fly(null, Motion.reduced ? 250 : 850)
            panel.part = ""
            var it = sceneLoader.item
            if (it) it.openPart = ""
            page.openPart = ""
            page.closed()
        }
    }
    function closed() {
        busy = false
        if (page.pendingPart !== "") { var p = page.pendingPart; page.pendingPart = ""; switchOpen.part = p; switchOpen.restart() }
    }
    Timer { id: switchOpen; property string part: ""; interval: 60; onTriggered: page.open(part, -1, -1) }
    readonly property var d: backend.dashboard
    onDChanged: Motion.sceneMoved()          // once a second: the kept pictures check that they still lie on the screen's own dots
    readonly property bool ready: d && d.ready === true
    readonly property bool sceneReady: sceneLoader.status === Loader.Ready && sceneLoader.item !== null && !!sceneLoader.item.boxes
    readonly property var hw: backend.hardwareLayout
    readonly property bool known: hw && hw.ready === true && !hw.failed
    readonly property bool laptop: known && hw.kind === "laptop"
    // 1.40.1: neither a laptop nor a desktop could be told: no drawing (never a wrong one)
    readonly property bool unsure: known && hw.kind !== "laptop" && hw.kind !== "desktop"
    readonly property var yp: ready && d.yp ? d.yp : null
    readonly property var cards: ready && d.cards ? d.cards : ({})
    readonly property var now: ready && d.now ? d.now : ({})
    readonly property var st: ready && d.status ? d.status : ({})
    readonly property var game: now.game || null
    readonly property var cfg: backend.settings

    Component.onCompleted: backend.setYourPcOpen(true)
    // the parts come in one after the other the first time the page is really seen (not
    // while the window waits hidden in the tray)
    property bool introDone: false
    function maybeIntro() {
        var it = sceneLoader.item
        if (introDone || !it || !Motion.active) return
        if (page.Window.window && page.Window.window.introHolding === true) return     // the launch intro plays first
        introDone = true
        it.introAll()
        it.delayedLabels()
        panel.intro()
    }
    Connections { target: Motion; function onActiveChanged() { page.maybeIntro() } }
    // the launch intro: where the drawing's case is on the window, so the intro's laptop / PC
    // lands exactly on it
    function schematicRect() {
        var it = sceneLoader.item
        if (!it) return null
        var c = it.caseRect ? [it.caseRect[0], it.caseRect[1], it.caseRect[0] + it.caseRect[2], it.caseRect[1] + it.caseRect[3]]
                            : page.laptop ? [20, 130, 580, 510] : [20, 14, 560, 594]
        var a = it.mapToItem(null, c[0], c[1]), b = it.mapToItem(null, c[2], c[3])
        return {x: Math.min(a.x, b.x), y: Math.min(a.y, b.y), w: Math.abs(b.x - a.x), h: Math.abs(b.y - a.y)}
    }
    // ...and when it hands off: the drawing is already in place (no parts rising), the header
    // rises, the panel rows come in one after another, the labels draw in, numbers count up
    property real headIn: 1
    function handoffEntrance() {
        introDone = true
        headRise.restart()
        var it = sceneLoader.item
        if (it) { it.flowReveal = 1; labelsIn.restart() }
        live.entrance()
    }
    SequentialAnimation { id: headRise
        ScriptAction { script: page.headIn = 0 }
        PauseAnimation { duration: 120 }
        NumberAnimation { target: page; property: "headIn"; to: 1; duration: 550; easing.type: Easing.BezierSpline; easing.bezierCurve: [0.2, 0.85, 0.25, 1, 1, 1] } }
    SequentialAnimation { id: labelsIn
        ScriptAction { script: if (sceneLoader.item) sceneLoader.item.labelReveal = 0 }
        PauseAnimation { duration: 250 }
        NumberAnimation { target: sceneLoader.item; property: "labelReveal"; to: 1; duration: 550; easing.type: Easing.OutCubic } }
    Component.onDestruction: backend.setYourPcOpen(false)
    // Motion.active (the clock of everything that moves) is set by Main.qml: only while this
    // page is the one shown, the window is on screen and no full-screen game is in front
    // 1.41.0: nothing moves on its own only in Lite mode for older PCs (Settings > Appearance) or with animations off in Windows
    Binding { target: Motion; property: "reduced"; value: page.cfg.ui_solid === true || page.cfg.sys_anim === false || page.cfg.motion === "saver" }

    // ---------------------------------------------------------------- on the window's toolbar
    // What the PC is doing. The overlay's switches are in the sidebar since 1.42.0.
    property Component acts: Component {
        Item {
            id: actsRoot
            implicitWidth: actsCol.width; implicitHeight: actsCol.height
            Row {
            id: actsCol
            spacing: 18; opacity: page.headIn
            Row {
                anchors.verticalCenter: parent.verticalCenter; spacing: 16
                Row {                                   // the game in front, or idle
                    spacing: 7
                    Rectangle { width: 7; height: 7; radius: 3.5; anchors.verticalCenter: parent.verticalCenter
                                color: page.game ? Tokens.ypHot : Tokens.dim }
                    Text { text: page.game ? Tr.line(page.game.name + " · " + page.game.fps + " FPS") : Tr.t("Idle")
                           color: Tokens.text; font.family: Tokens.font; font.pointSize: 8.2; font.weight: Font.DemiBold }
                }
                Text {                                  // laptop: on the charger / battery
                    visible: page.laptop && page.yp !== null && page.yp.battery !== null
                    readonly property var b: page.yp && page.yp.battery ? page.yp.battery : ({})
                    text: Tr.line(Tr.t(b.plugged ? "Plugged in" : "On battery") + " · " + F.pct(b.pct))
                    color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.2
                }
                Text {                                  // the overlay (desktop)
                    visible: !page.laptop
                    text: Tr.line(Tr.t("Overlay") + " " + Tr.t(backend.overlayOn ? "on" : "off"))
                    color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.2
                }
            }
            }
        }
    }

    // ---------------------------------------------------------------- the picture
    // small window: the panel goes under the picture, so the picture keeps the whole width
    readonly property bool narrow: width < 760
    // a smaller window: the panel a little narrower, so the hardware picture gets the room (1.27.0)
    readonly property bool windowed: width < 1300
    // 1.40.0: live usage and the parts next to the drawing; wider for an opened part, to read it easily
    readonly property real panelW: narrow ? width : openPart !== "" ? 340 : windowed ? 284 : 320
    // small window: the picture keeps the whole width and the panel follows below it (this
    // part then scrolls); otherwise the panel stands beside the picture
    Flickable {
        id: scroller
        y: 0
        width: page.width; height: page.height
        contentWidth: width
        contentHeight: page.narrow ? stage.height + 28 + side.contentHeight + 8 : height
        interactive: page.narrow
        boundsBehavior: Flickable.StopAtBounds
        clip: true
    Item {
        id: stage
        Spot { name: "home" }
        x: 0; y: 0
        width: page.narrow ? page.width : page.width - page.panelW - 40
        height: page.narrow ? Math.max(300, Math.min(page.width * 0.56, scroller.height - 120)) : scroller.height
        clip: true

        Text {
            visible: !page.known
            anchors.centerIn: parent
            text: Tr.t("Looking at your PC...")
            color: Tokens.dim; font.family: Tokens.font; font.pixelSize: 14
            opacity: !page.known ? 0.65 + 0.35 * Motion.wave(1.4) : 1   // on the page's 50 Hz clock (an animator kept the window drawing)
        }

        Text {
            visible: page.unsure
            anchors.centerIn: parent
            width: Math.min(parent.width - 60, 420)
            horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
            text: Tr.t("Windows did not say if this is a laptop or a desktop PC, so there is no drawing. All numbers are at the side.")
            color: Tokens.dim; font.family: Tokens.font; font.pixelSize: 14
        }

        // the drawing is the same in Persian (a picture of hardware is not text): this undoes
        // the window's mirroring; the labels' texts read normally inside it
        Item {
            id: holder
            anchors.fill: parent
            transform: Scale { origin.x: holder.width / 2; xScale: Tr.rtl ? -1 : 1 }
            Loader {
                id: sceneLoader
                active: page.known && !page.unsure
                source: page.laptop ? "LaptopScene.qml" : "DesktopScene.qml"
                // windowed: the drawing's tighter bounds (the label column only as wide as its texts)
                readonly property var b: item ? (page.windowed && item.boundsTight ? item.boundsTight : item.bounds) : [0, 0, 820, 640]
                readonly property real fit: Math.min(holder.width / b[2], holder.height / b[3])
                // the camera: overview = the whole drawing fitted to the stage
                readonly property real camX: b[0] + b[2] / 2 + (cam.x1 - b[0] - b[2] / 2) * cam.k
                readonly property real camY: b[1] + b[3] / 2 + (cam.y1 - b[1] - b[3] / 2) * cam.k
                readonly property real camS: fit * Math.pow(Math.max(0.01, cam.s1 / fit), cam.k)
                x: holder.width / 2 - camX * camS
                y: holder.height / 2 - camY * camS
                scale: camS
                transformOrigin: Item.TopLeft
                Behavior on opacity { NumberAnimation { duration: Motion.ms(350) } }
                onLoaded: page.maybeIntro()
                Rectangle {
                    id: ripple
                    z: 50; visible: false
                    property real r: 3
                    x: cx - r; y: cy - r; width: 2 * r; height: 2 * r; radius: r
                    property real cx: 0; property real cy: 0
                    color: "transparent"; border.width: 1.5; border.color: Tokens.accent
                    function start(x, y) { cx = x; cy = y; if (!Motion.reduced) rippleAnim.restart() }
                    SequentialAnimation {
                        id: rippleAnim
                        ScriptAction { script: ripple.visible = true }
                        ParallelAnimation {
                            NumberAnimation { target: ripple; property: "r"; from: 3; to: 70; duration: 800; easing.type: Easing.OutCubic }
                            NumberAnimation { target: ripple; property: "opacity"; from: 0.95; to: 0; duration: 800; easing.type: Easing.OutCubic }
                        }
                        ScriptAction { script: ripple.visible = false }
                    }
                }
                Item {
                    id: scan                         // a band of light sweeping down over the part
                    z: 49; visible: false; clip: true
                    property real h: 10
                    Rectangle {
                        id: band
                        width: parent.width; height: scan.h * 0.35
                        gradient: Gradient {
                            GradientStop { position: 0; color: Tokens.accentA(0) }
                            GradientStop { position: 0.85; color: Tokens.accentA(0.25) }
                            GradientStop { position: 1; color: Qt.rgba(0.72, 1, 0.9, 0.9) }
                        }
                    }
                    function start(b) {
                        if (Motion.reduced) return
                        x = b[0]; y = b[1]; width = b[2]; h = b[3]; height = b[3]
                        scanAnim.restart()
                    }
                    SequentialAnimation {
                        id: scanAnim
                        ScriptAction { script: { scan.visible = true; band.y = 0; band.opacity = 0 } }
                        ParallelAnimation {
                            NumberAnimation { target: band; property: "y"; from: 0; to: scan.h * 0.65; duration: 1000; easing.type: Easing.InOutCubic }
                            SequentialAnimation {
                                NumberAnimation { target: band; property: "opacity"; to: 1; duration: 120 }
                                PauseAnimation { duration: 730 }
                                NumberAnimation { target: band; property: "opacity"; to: 0; duration: 150 }
                            }
                        }
                        ScriptAction { script: scan.visible = false }
                    }
                }
            }
            // the camera: k = 0 the whole drawing, 1 = the open part (x1, y1, s1)
            QtObject {
                id: cam
                property real k: 0
                property real x1: 0; property real y1: 0; property real s1: 1
                function fly(box, ms) {
                    flight.stop()
                    if (box) {
                        var w = box[2] * 1.25, h = box[3] * 1.25
                        x1 = box[0] + box[2] / 2; y1 = box[1] + box[3] / 2
                        s1 = Math.min(holder.width / w, holder.height / h, sceneLoader.fit * 3.2)
                    }
                    flightAnim.to = box ? 1 : 0
                    flightAnim.duration = ms
                    flight.start()
                }
            }
            SequentialAnimation {
                id: flight
                NumberAnimation { id: flightAnim; target: cam; property: "k"; easing.type: Easing.InOutCubic }
                ScriptAction { script: if (cam.k > 0.5) backBtn.shown = true }
            }
            Binding { target: sceneLoader.item; property: "hw"; value: page.hw; when: sceneLoader.item !== null }
            Binding { target: Motion; property: "sceneScale"; value: sceneLoader.camS * Screen.devicePixelRatio }
            Binding { target: sceneLoader.item; property: "whole"; value: cam.k <= 0.001; when: sceneLoader.item !== null }
            Binding { target: sceneLoader.item; property: "live"; value: page.yp; when: sceneLoader.item !== null }
            Binding { target: sceneLoader.item; property: "cards"; value: page.cards; when: sceneLoader.item !== null }
            Binding { target: sceneLoader.item; property: "hoverPart"; value: page.testHover; when: sceneLoader.item !== null && page.testHover !== "" }
            Connections {
                target: sceneLoader.item
                ignoreUnknownSignals: true
                function onHovered(part) { if (page.openPart === "") sceneLoader.item.hoverPart = part }
                function onPicked(part, x, y) { page.open(part, x, y) }
            }
            Connections { target: sceneLoader.item ? sceneLoader.item.rig : null
                          function onArrived(at) { if (at === 0 && page.busy) page.closed() } }
        }

        DetailHost {
            id: detail
            z: 16                                      // above the "go back" click area: its chips stay clickable
            anchors.fill: parent
            page: page
            onRevealed: sceneLoader.opacity = 0
            onHiding: sceneLoader.opacity = 1
        }

        // while a part is open, a click anywhere in the picture goes back (as Back / Esc do)
        MouseArea {
            anchors.fill: parent
            z: 15
            enabled: page.openPart !== "" && !page.busy
            visible: enabled
            // the lifted drawing: a chip on it opens, a layer is shown by itself, anything else goes back
            readonly property var it: enabled && sceneLoader.item && sceneLoader.item.lifted ? sceneLoader.item : null
            property bool onLayer: false
            function under(m) { var q = mapToItem(it, m.x, m.y); return it.hit(q.x, q.y) }
            hoverEnabled: it !== null
            cursorShape: onLayer ? Qt.ArrowCursor : Qt.PointingHandCursor
            onItChanged: onLayer = false
            onPositionChanged: function (m) { if (!it) return; var h = under(m); onLayer = h.layer !== undefined; it.rig.hot = onLayer ? h.layer : -1 }
            onExited: if (it) { it.rig.hot = -1; onLayer = false }
            onClicked: function (m) {
                var h = it ? under(m) : ({})
                if (h.part) page.switchPart(h.part); else if (h.layer !== undefined) it.rig.hot = h.layer; else page.close()
            }
        }

        Rectangle {
            id: backBtn
            property bool shown: false
            z: 20; x: 4; y: 4; height: 38; width: backRow.width + 30; radius: 12
            color: backMouse.containsMouse ? Tokens.accentHover : Tokens.accent
            opacity: shown ? 1 : 0; visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: Motion.ms(220) } }
            Row { id: backRow; anchors.centerIn: parent; spacing: 6
                  Icon { name: "back"; size: 20; stroke: 3; color: Tokens.accentText; anchors.verticalCenter: parent.verticalCenter }
                  Text { text: Tr.t("All parts"); color: Tokens.accentText; font.family: Tokens.font; font.pointSize: 10.5
                         font.weight: Font.Bold; anchors.verticalCenter: parent.verticalCenter } }
            MouseArea { id: backMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                        onClicked: page.close() }
        }
    }

    // ---------------------------------------------------------------- the panel
    Rectangle { x: page.narrow ? 0 : stage.width + 20; y: page.narrow ? stage.height + 12 : 0
                width: page.narrow ? page.width : 1; height: page.narrow ? 1 : Math.min(stage.height, Math.round(side.contentHeight) - 18); color: Tokens.line; opacity: page.headIn
                // 1.42.0: as long as what stands beside it, not down to the end of the page
                Behavior on height { enabled: !page.narrow; NumberAnimation { duration: Motion.ms(250); easing.type: Easing.OutCubic } } }
    // the panel: live usage and the parts while nothing is open, the opened part's details otherwise
    Item {
        id: side
        x: page.narrow ? 0 : stage.width + 40; y: page.narrow ? stage.height + 28 : 0
        width: page.panelW; height: page.narrow ? contentHeight : stage.height
        readonly property bool showLive: page.openPart === ""
        readonly property real contentHeight: showLive ? live.contentHeight : panel.contentHeight
        LivePanel {
            id: live
            objectName: "ypLive"
            page: page
            wide: page.narrow
            width: parent.width; height: page.narrow ? contentHeight : parent.height
            opacity: side.showLive ? 1 : 0; visible: opacity > 0.01
            Behavior on opacity { NumberAnimation { duration: Motion.ms(250); easing.type: Easing.InOutQuad } }
        }
        Panel {
            id: panel
            objectName: "ypPanel"
            width: parent.width; height: page.narrow ? contentHeight : parent.height
            page: page
            opacity: side.showLive ? 0 : 1; visible: opacity > 0.01
            Behavior on opacity { NumberAnimation { duration: Motion.ms(250); easing.type: Easing.InOutQuad } }
        }
    }
    }
}
