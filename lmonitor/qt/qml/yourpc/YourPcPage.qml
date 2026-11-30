import QtQuick
import QtQuick.Window
import Lmonitor
import "../components"
import "parts"
import "fmt.js" as F

// Home > "Your PC" (docs/design/your-pc/HANDOFF.md): a drawing of this computer, made from
// the parts Windows reports (lmonitor/hardware_layout.py), with live readings on every part,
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
    property bool testApart: false          // the same: take the 3D laptop apart
    onTestApartChanged: if (sceneLoader.item && sceneLoader.item.is3d) sceneLoader.item.apart = testApart ? 1 : 0
    focus: true
    Keys.onEscapePressed: close()

    // ---------------------------------------------------------------- open / close a part
    // (HANDOFF section 6) a ripple where it was clicked, a light sweep over the part, the
    // other parts step back, the camera flies to the part (950 ms), and from 620 ms the
    // detail picture opens like an iris from the click; Back / Esc plays it all backwards.
    property string openPart: ""
    property bool busy: false
    readonly property var details: laptop ? ({cpu: "LaptopChips", gpu: "LaptopChips", ram: "RamSticks", nvme: "NvmeBoard",
                                              battery: "BatteryCells"})
                                          : ({gpu: "GpuExploded", cpu: "CpuCores", ram: "RamSticks", nvme: "NvmeBoard",
                                              ssd: "SataBoard", hdd: "HddPlatter"})
    // another part while one is open: the open one closes, then the new one opens (any view)
    property string pendingPart: ""
    function open(part, sx, sy) {
        var it = sceneLoader.item
        if (it && openPart !== "" && part !== openPart && !busy) { pendingPart = part; close(); return }
        if (!it || openPart !== "" || busy) return
        if (it.is3d) { open3d(it, part, sx, sy); return }
        if (!it.boxes[part]) return
        var b = it.boxes[part]
        if (sx < 0) { sx = b[0] + b[2] / 2; sy = b[1] + b[3] / 2 }
        openPart = part
        it.openPart = part
        it.hoverPart = ""
        holder.leaving = true; holder.ax = 0; holder.ay = 0
        panel.part = part
        ripple.start(sx, sy)
        scan.start(b)
        cam.fly(b, Motion.reduced ? 250 : 950)
        var name = details[part] || ""
        var o = sceneLoader.mapToItem(stage, sx, sy)
        detail.show(name, part, o.x, o.y, Motion.reduced ? 0 : 620)
        page.forceActiveFocus()
    }
    // the 3D view: its own camera flies to the part, then the inside opens like in 2D
    function open3d(it, part, sx, sy) {
        if (!details[part] && part !== "fans" && part !== "psu") return
        if (sx < 0) { var a = it.anchorsAt[part] || [width / 3, height / 2]; sx = a[0]; sy = a[1] }
        openPart = part
        it.openPart = part
        it.hoverPart = ""
        panel.part = part
        it.focusPart(part)
        if (it.ownDetail === true) { backBtn.shown = true; page.forceActiveFocus(); return }   // real 3D: the part opens in place
        var o = sceneLoader.mapToItem(stage, sx, sy)
        detail.show(details[part] || "", part, o.x, o.y, Motion.reduced ? 0 : 620)
        page.forceActiveFocus()
    }
    // inside an opened part, go to another one that the same picture shows (laptop: CPU <-> GPU)
    function switchPart(p) {
        var it = sceneLoader.item
        if (!it || openPart === "" || busy || p === openPart || details[p] !== details[openPart]) return
        openPart = p
        it.openPart = p
        panel.part = p
        detail.part = p
    }
    function close() {
        var it = sceneLoader.item
        if (!it || openPart === "" || busy) return
        busy = true
        var had = detail.shownName !== ""
        detail.hide()
        backBtn.shown = false
        closeTimer.interval = had && !Motion.reduced ? 480 : 0
        closeTimer.start()
    }
    Timer {
        id: closeTimer
        onTriggered: {
            if (page.view3d && sceneLoader.item && sceneLoader.item.is3d) sceneLoader.item.focusPart("")
            else cam.fly(null, Motion.reduced ? 250 : 850)
            panel.part = ""
            var it = sceneLoader.item
            if (it) it.openPart = ""
            page.openPart = ""
            page.busy = false
            if (page.pendingPart !== "") { var p = page.pendingPart; page.pendingPart = ""; switchOpen.part = p; switchOpen.restart() }
        }
    }
    Timer { id: switchOpen; property string part: ""; interval: 60; onTriggered: page.open(part, -1, -1) }
    readonly property var d: backend.dashboard
    readonly property bool ready: d && d.ready === true
    readonly property var hw: backend.hardwareLayout
    readonly property bool known: hw && hw.ready === true && !hw.failed
    readonly property bool laptop: known && hw.kind === "laptop"
    readonly property var yp: ready && d.yp ? d.yp : null
    readonly property var cards: ready && d.cards ? d.cards : ({})
    readonly property var now: ready && d.now ? d.now : ({})
    readonly property var st: ready && d.status ? d.status : ({})
    readonly property var game: now.game || null
    readonly property var cfg: backend.settings
    // Personalize > 3D view (off by default); never with the software renderer (it cannot draw
    // perspective)
    readonly property bool view3d: cfg.view3d === true && GraphicsInfo.api !== GraphicsInfo.Software
    Binding { target: Motion; property: "plainShapes"; value: page.view3d || (page.Window.window !== null && page.Window.window.introOn === true) }   // also while the launch intro shows this drawing in perspective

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
    // the launch intro (1.25; the 3D intro of 1.27 uses StageSlot): where the drawing's case is on the window, so the
    // intro's laptop / PC lands exactly on it
    function schematicRect() {
        var it = sceneLoader.item
        if (!it || sceneLoader.own) return null
        var c = page.laptop ? [20, 130, 580, 510] : [40, 20, 510, 580]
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
    Binding { target: Motion; property: "reduced"
              value: page.cfg.motion === "reduced" || (page.cfg.motion !== "full" && page.cfg.sys_anim === false) }

    // "Laptop · Core i7-12700H · RTX 4070 Laptop · 2 × 8 GB"
    readonly property string summary: {
        if (!known) return ""
        var parts = [Tr.t(laptop ? "Laptop" : "Desktop PC"), F.cpuModel(hw.cpu)]
        if (hw.gpu.discrete && hw.gpu.name) parts.push(F.shortGpu(hw.gpu.name))
        else parts.push(Tr.t("Integrated graphics"))
        var stv = hw.ram.sticks
        if (stv.length && stv.every(function (s) { return s.gb === stv[0].gb }) && stv[0].gb)
            parts.push(stv.length + " × " + stv[0].gb + " GB")
        else if (hw.ram.total_gb) parts.push(hw.ram.total_gb + " GB")
        if (hw.drives.length > 1) parts.push(Tr.line(hw.drives.length + Tr.t(" drives")))
        return F.join(parts)
    }

    // ---------------------------------------------------------------- header
    Item {
        id: head
        width: parent.width; height: 62
        opacity: page.headIn
        transform: Translate { y: 14 * (1 - page.headIn) }
        Column {
            anchors.verticalCenter: parent.verticalCenter; spacing: 2
            Text { text: Tr.t("Your PC"); color: Tokens.text
                   font.family: Tokens.fontDisplay; font.pixelSize: Tokens.fsTitle; font.weight: Font.DemiBold }
            Text { text: page.known ? Tr.line(page.summary) : Tr.t("Looking at your PC...")
                   color: Tokens.sub; font.family: Tokens.font; font.pixelSize: 13 }
        }
        Row {                                           // the same three switches as the Classic Home
            id: switches
            anchors.right: parent.right; y: 0; spacing: 8
            QuickSwitch { label: "Overlay"; on: backend.settings.on === true
                          onToggled: function (v) { backend.setSetting("on", v) } }
            QuickSwitch { label: "Graph overlay"; on: (backend.hudStyles[0] || ({})).hud_on === true
                          onToggled: function (v) { backend.setHudSetting(0, "hud_on", v) } }
            QuickSwitch { label: "Start with Windows"; on: backend.autostart === true
                          onToggled: function (v) { backend.setAutostart(v) } }
        }
        Row {
            anchors.right: parent.right; y: switches.height + 8; spacing: 18
            Row {                                       // the game in front, or idle
                spacing: 7; anchors.verticalCenter: parent.verticalCenter
                Rectangle { width: 8; height: 8; radius: 4; anchors.verticalCenter: parent.verticalCenter
                            color: page.game ? Tokens.ypHot : Tokens.dim }
                Text { text: page.game ? Tr.line(page.game.name + " · " + page.game.fps + " FPS") : Tr.t("Idle")
                       color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.375; font.weight: Font.DemiBold }
            }
            Text {                                      // laptop: on the charger / battery
                visible: page.laptop && page.yp !== null && page.yp.battery !== null
                anchors.verticalCenter: parent.verticalCenter
                readonly property var b: page.yp && page.yp.battery ? page.yp.battery : ({})
                text: Tr.line(Tr.t(b.plugged ? "Plugged in" : "On battery") + " · " + F.pct(b.pct))
                color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.375
            }
            Text {                                      // the overlay (desktop)
                visible: !page.laptop
                anchors.verticalCenter: parent.verticalCenter
                text: Tr.line(Tr.t("Overlay") + " " + Tr.t(page.cfg.on ? "on" : "off"))
                color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.375
            }
            Text {                                      // the last PC check
                visible: (page.st.covered || 0) > 0
                anchors.verticalCenter: parent.verticalCenter
                text: Tr.line(Tr.t("Health") + " " + page.st.score)
                color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.375
            }
        }
    }

    // ---------------------------------------------------------------- the picture
    // small window: the panel goes under the picture, so the picture keeps the whole width
    readonly property bool narrow: width < 980
    // a smaller window: the panel a little narrower, so the hardware picture gets the room (1.27.0)
    readonly property bool windowed: width < 1300
    readonly property real panelW: narrow ? width : windowed ? Math.max(288, Math.min(390, width * 0.27)) : Math.max(300, Math.min(390, width * 0.29))
    // small window: the picture keeps the whole width and the panel follows below it (this
    // part then scrolls); otherwise the panel stands beside the picture
    Flickable {
        id: scroller
        y: head.height + 12
        width: page.width; height: page.height - y
        contentWidth: width
        contentHeight: page.narrow ? stage.height + 28 + side.contentHeight + 8 : height
        interactive: page.narrow
        boundsBehavior: Flickable.StopAtBounds
        clip: true
    Item {
        id: stage
        x: 0; y: 0
        width: page.narrow ? page.width : page.width - page.panelW - (page.windowed ? 18 : 24)
        height: page.narrow ? Math.max(300, Math.min(page.width * 0.56, scroller.height - 120)) : scroller.height
        clip: true

        Text {
            visible: !page.known
            anchors.centerIn: parent
            text: Tr.t("Looking at your PC...")
            color: Tokens.dim; font.family: Tokens.font; font.pixelSize: 14
            opacity: !page.known ? 0.65 + 0.35 * Motion.wave(1.4) : 1   // on the page's 50 Hz clock (an animator kept the window drawing)
        }

        // the drawing is the same in Persian (a picture of hardware is not text): this undoes
        // the window's mirroring; the labels' texts read normally inside it
        Item {
            id: holder
            anchors.fill: parent
            // a gentle 3D tilt that follows the pointer (HANDOFF: +-5 / +-4 degrees)
            property real ax: 0
            property real ay: 0
            Behavior on ax { NumberAnimation { duration: holder.leaving ? 400 : 260; easing.type: Easing.OutCubic } }
            Behavior on ay { NumberAnimation { duration: holder.leaving ? 400 : 260; easing.type: Easing.OutCubic } }
            property bool leaving: false
            Scale { id: mirrorS; origin.x: holder.width / 2; xScale: Tr.rtl ? -1 : 1 }
            Rotation { id: rotX; origin.x: holder.width / 2; origin.y: holder.height / 2
                       axis { x: 1; y: 0; z: 0 } angle: holder.ax }
            Rotation { id: rotY; origin.x: holder.width / 2; origin.y: holder.height / 2
                       axis { x: 0; y: 1; z: 0 } angle: holder.ay }
            transform: Math.abs(holder.ax) + Math.abs(holder.ay) > 0.01 && !page.view3d ? [mirrorS, rotX, rotY] : [mirrorS]
            // zoomed in, some shapes would be drawn past the stage edge (they ignore clipping when
            // scaled up): the picture is then drawn into one texture of exactly the stage's size
            layer.enabled: cam.k > 0.001
            layer.smooth: true
            // layers inside a tilted (3D) item are not cut by the stage edge: the tilt is off
            // while a part is open (it is flat then anyway)
            Loader {
                id: sceneLoader
                active: page.known
                // desktop: the same live 3D view (intro3d/PcScene.qml) with 3D on, else the 2D drawing
                // laptop: the 2D drawing unless Personalize > 3D view is on (off by default); then the
                // live 3D view (intro3d/, drawn from the window's top layer) when it can be drawn
                source: page.laptop ? (!page.view3d ? "LaptopScene.qml"
                                       : page.Window.window && page.Window.window.real3dOk === true ? "../intro3d/StageSlot.qml"
                                       : backend.real3d ? "real3d/RealLaptop.qml" : "Laptop3D.qml")
                                    : (page.view3d && page.Window.window && page.Window.window.real3dOk === true ? "../intro3d/StageSlot.qml" : "DesktopScene.qml")
                // windowed: the drawing's tighter bounds (the label column only as wide as its texts)
                readonly property var b: item ? (page.windowed && item.boundsTight ? item.boundsTight : item.bounds) : [0, 0, 820, 640]
                readonly property real fit: Math.min(holder.width / b[2], holder.height / b[3])
                // the camera: overview = the whole drawing fitted to the stage
                readonly property real camX: b[0] + b[2] / 2 + (cam.x1 - b[0] - b[2] / 2) * cam.k
                readonly property real camY: b[1] + b[3] / 2 + (cam.y1 - b[1] - b[3] / 2) * cam.k
                readonly property real camS: fit * Math.pow(Math.max(0.01, cam.s1 / fit), cam.k)
                // the 3D view fills the stage and has its own camera
                readonly property bool own: item !== null && item.is3d === true
                x: own ? 0 : holder.width / 2 - camX * camS
                y: own ? 0 : holder.height / 2 - camY * camS
                scale: own ? 1 : camS
                transformOrigin: Item.TopLeft
                Behavior on opacity { NumberAnimation { duration: 350 } }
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
            Binding { target: sceneLoader.item; property: "width"; value: holder.width; when: sceneLoader.own }
            Binding { target: sceneLoader.item; property: "height"; value: holder.height; when: sceneLoader.own }
            Binding { target: Motion; property: "sceneScale"; value: sceneLoader.camS * Screen.devicePixelRatio }
            Binding { target: sceneLoader.item; property: "live"; value: page.yp; when: sceneLoader.item !== null }
            Binding { target: sceneLoader.item; property: "cards"; value: page.cards; when: sceneLoader.item !== null }
            Binding { target: sceneLoader.item; property: "hoverPart"; value: page.testHover; when: sceneLoader.item !== null && page.testHover !== "" }
            Connections {
                target: sceneLoader.item
                ignoreUnknownSignals: true
                function onHovered(part) { if (page.openPart === "") sceneLoader.item.hoverPart = part }
                function onPicked(part, x, y) { page.open(part, x, y) }
                function onCloseAsked() { page.close() }
            }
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
            cursorShape: Qt.PointingHandCursor
            onClicked: page.close()
        }

        Rectangle {
            id: backBtn
            property bool shown: false
            z: 20; x: 0; y: 0; height: 38; width: backRow.width + 26; radius: 10
            color: backMouse.containsMouse ? Tokens.raised : Tokens.card
            border.width: 1; border.color: backBtn.activeFocus ? Tokens.accent : Tokens.lineStrong
            opacity: shown ? 1 : 0; visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: 220 } }
            Row { id: backRow; anchors.centerIn: parent; spacing: 8
                  Text { text: "\uE72B"; color: Tokens.text; font.family: Tokens.iconFont; font.pixelSize: 13
                         anchors.verticalCenter: parent.verticalCenter }
                  Text { text: Tr.t("Your PC"); color: Tokens.text; font.family: Tokens.font; font.pixelSize: 13
                         font.weight: Font.DemiBold; anchors.verticalCenter: parent.verticalCenter } }
            MouseArea { id: backMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                        onClicked: page.close() }
        }

        HoverHandler {
            id: tiltHover
            enabled: !Motion.reduced && page.openPart === ""
            onPointChanged: {
                if (!hovered || stage.width <= 0) return
                holder.leaving = false
                var x = point.position.x / stage.width - 0.5, y = point.position.y / stage.height - 0.5
                if (Tr.rtl) x = -x
                holder.ax = -y * 4
                holder.ay = x * 5
            }
            onHoveredChanged: if (!hovered) { holder.leaving = true; holder.ax = 0; holder.ay = 0 }
        }

        Row {                                           // hint at the bottom
            anchors.left: parent.left; anchors.bottom: parent.bottom; spacing: 8
            visible: page.known
            opacity: page.openPart === "" ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 250 } }
            Text { text: ""; color: Tokens.dim; font.family: Tokens.iconFont; font.pixelSize: 13
                   anchors.verticalCenter: parent.verticalCenter }
            Text { text: Tr.t(sceneLoader.item && sceneLoader.item.is3d === true ? "Click a part to look inside · drag to turn · wheel to zoom" : "Click any part to look inside"); color: Tokens.dim
                   font.family: Tokens.font; font.pixelSize: 12; anchors.verticalCenter: parent.verticalCenter }
        }
    }

    // ---------------------------------------------------------------- the panel
    Rectangle { x: page.narrow ? 0 : stage.width + (page.windowed ? 9 : 12); y: page.narrow ? stage.height + 12 : 0
                width: page.narrow ? page.width : 1; height: page.narrow ? 1 : stage.height; color: Tokens.line }
    // the panel: live usage while nothing is open, the opened part's details otherwise
    Item {
        id: side
        x: page.narrow ? 0 : stage.width + (page.windowed ? 18 : 24); y: page.narrow ? stage.height + 28 : 0
        width: page.panelW; height: page.narrow ? contentHeight : stage.height
        readonly property bool showLive: page.openPart === ""
        readonly property real contentHeight: showLive ? live.contentHeight : panel.contentHeight
        LivePanel {
            id: live
            wide: page.narrow
            width: parent.width; height: page.narrow ? contentHeight : parent.height
            page: page
            opacity: side.showLive ? 1 : 0; visible: opacity > 0.01
            Behavior on opacity { NumberAnimation { duration: 250; easing.type: Easing.InOutQuad } }
        }
        Panel {
            id: panel
            objectName: "ypPanel"
            wide: page.narrow
            width: parent.width; height: page.narrow ? contentHeight : parent.height
            page: page
            opacity: side.showLive ? 0 : 1; visible: opacity > 0.01
            Behavior on opacity { NumberAnimation { duration: 250; easing.type: Easing.InOutQuad } }
        }
    }
    }
}
