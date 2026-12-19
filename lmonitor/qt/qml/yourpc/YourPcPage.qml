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
    focus: true
    Keys.onEscapePressed: close()

    // ---------------------------------------------------------------- open / close a part
    // (HANDOFF section 6) a ripple where it was clicked, a light sweep over the part, the
    // other parts step back, the camera flies to the part (950 ms), and from 620 ms the
    // detail picture opens like an iris from the click; Back / Esc plays it all backwards.
    property string openPart: ""
    property bool busy: false
    readonly property var details: laptop ? ({cpu: "LaptopChips", gpu: "LaptopChips", pipes: "LaptopChips", ram: "RamSticks", nvme: "NvmeBoard",
                                              battery: "BatteryCells"})
                                          : ({gpu: "GpuExploded", cpu: "CpuCores", ram: "RamSticks", nvme: "NvmeBoard",
                                              ssd: "SataBoard", hdd: "HddPlatter"})
    // another part while one is open: the open one closes, then the new one opens (any view)
    property string pendingPart: ""
    function open(part, sx, sy) {
        var it = sceneLoader.item
        if (it && openPart !== "" && part !== openPart && !busy) { pendingPart = part; close(); return }
        if (!it || openPart !== "" || busy) return
        if (!it.boxes[part]) return
        var b = it.boxes[part]
        if (sx < 0) { sx = b[0] + b[2] / 2; sy = b[1] + b[3] / 2 }
        openPart = part
        it.openPart = part
        it.hoverPart = ""
        panel.part = part
        ripple.start(sx, sy)
        scan.start(b)
        cam.fly(b, Motion.reduced ? 250 : 950)
        var name = details[part] || ""
        var o = sceneLoader.mapToItem(stage, sx, sy)
        detail.show(name, part, o.x, o.y, Motion.reduced ? 0 : 620)          // (its picture is loaded meanwhile)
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
            cam.fly(null, Motion.reduced ? 250 : 850)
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
                            : page.laptop ? [20, 130, 580, 510] : [40, 20, 510, 580]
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
    // 1.41.0: nothing moves on its own only in Lite mode for older PCs (Settings > Appearance)
    Binding { target: Motion; property: "reduced"; value: page.cfg.ui_solid === true }

    // ---------------------------------------------------------------- on the window's toolbar
    component Sw: Row {                                  // a switch with its name
        id: sw
        property string label: ""
        property bool on: false
        signal toggled(bool v)
        spacing: 8
        Text { anchors.verticalCenter: parent.verticalCenter; text: Tr.t(sw.label); color: Tokens.sub
               font.family: Tokens.font; font.pointSize: 8.6; font.weight: Font.DemiBold }
        ToggleSwitch { anchors.verticalCenter: parent.verticalCenter; checked: sw.on; onToggled: function (v) { sw.toggled(v) } }
    }
    // 1.41.0: the overlay and Start with Windows in one soft box. The overlay's switch turns all
    // overlays on / off (like the Overlay page); a click on its name opens a small menu with each
    // overlay's own switch - the bar or the dashboard (one window: one of them at a time) and the graph overlay.
    property bool ovMenu: false
    component MenuRow: Item {                           // one overlay in the menu: icon, name, note, switch
        id: mr
        property string icon: ""
        property string title: ""
        property string note: ""
        property bool on: false
        signal toggled(bool v)
        width: 288; height: 54
        Rectangle { x: 12; anchors.verticalCenter: parent.verticalCenter; width: 28; height: 28; radius: 8
                    color: mr.on ? Tokens.accentA(0.16) : Tokens.well
                    Icon { anchors.centerIn: parent; name: mr.icon; color: mr.on ? Tokens.accent : Tokens.sub } }
        Column { x: 50; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 50 - 62; spacing: 2
                 Text { width: parent.width; text: Tr.t(mr.title); elide: Text.ElideRight; color: Tokens.text
                        font.family: Tokens.font; font.pointSize: 9.2; font.weight: Font.DemiBold }
                 Text { width: parent.width; text: Tr.t(mr.note); elide: Text.ElideRight; color: Tokens.dim
                        font.family: Tokens.font; font.pointSize: 7.9 } }
        ToggleSwitch { anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter
                       checked: mr.on; onToggled: function (v) { mr.toggled(v) } }
    }
    property Component acts: Component {
        Item {
            id: actsRoot
            implicitWidth: actsCol.width; implicitHeight: actsCol.height
            Column {
            id: actsCol
            spacing: 6; opacity: page.headIn
            Rectangle {                                 // the switches, in one box like the panels
                id: swBox
                objectName: "homeSwitches"
                anchors.right: parent.right
                width: swRow.width + 20; height: 36; radius: 18
                color: Tokens.cardHi; border.width: 1; border.color: Tokens.line
                Row {
                    id: swRow
                    anchors.centerIn: parent; spacing: 12
                    Rectangle {                         // the overlay's name: opens the menu
                        id: ovName
                        objectName: "homeOverlayMenu"
                        anchors.verticalCenter: parent.verticalCenter
                        width: ovNameRow.width + 18; height: 26; radius: 13
                        color: page.ovMenu || ovMa.containsMouse ? Tokens.well : "transparent"
                        Row { id: ovNameRow; anchors.centerIn: parent; spacing: 5
                              Text { anchors.verticalCenter: parent.verticalCenter; text: Tr.t("Overlay"); color: Tokens.text
                                     font.family: Tokens.font; font.pointSize: 8.6; font.weight: Font.DemiBold }
                              Icon { anchors.verticalCenter: parent.verticalCenter; name: "chev"; size: 12; color: Tokens.sub
                                     rotation: page.ovMenu ? -90 : 90
                                     Behavior on rotation { NumberAnimation { duration: 160 } } } }
                        MouseArea { id: ovMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                    onClicked: page.ovMenu = !page.ovMenu }
                    }
                    ToggleSwitch { anchors.verticalCenter: parent.verticalCenter; checked: backend.overlayOn
                                   onToggled: function (v) { backend.setOverlayOn(v) } }
                    Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 1; height: 18; color: Tokens.line }
                    Sw { anchors.verticalCenter: parent.verticalCenter; label: "Start with Windows"; on: backend.autostart === true
                         onToggled: function (v) { backend.setAutostart(v) } }
                }
            }
            Row {
                anchors.right: parent.right; spacing: 16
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
                    text: Tr.line(Tr.t("Overlay") + " " + Tr.t(page.cfg.on ? "on" : "off"))
                    color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.2
                }
                Text {                                  // the last PC check
                    visible: (page.st.covered || 0) > 0
                    text: Tr.line(Tr.t("Health") + " " + page.st.score)
                    color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.2
                }
            }
            }
            MouseArea {                                 // a click anywhere else closes the menu (and still does its job)
                parent: actsRoot.Window.window ? actsRoot.Window.window.contentItem : actsRoot
                anchors.fill: parent; z: 999; enabled: page.ovMenu
                onPressed: function (mouse) {
                    var p = ovMenuBox.mapFromItem(this, mouse.x, mouse.y), q = ovName.mapFromItem(this, mouse.x, mouse.y)
                    var inMenu = p.x >= 0 && p.y >= 0 && p.x <= ovMenuBox.width && p.y <= ovMenuBox.height
                    var inName = q.x >= 0 && q.y >= 0 && q.x <= ovName.width && q.y <= ovName.height
                    if (!inMenu && !inName) page.ovMenu = false
                    mouse.accepted = false
                }
            }
            Rectangle {                                 // the menu: each overlay's own switch
                id: ovMenuBox
                objectName: "homeOverlayList"
                visible: page.ovMenu
                z: 10
                x: swBox.x + swRow.x + ovName.x - 4; y: swBox.y + swBox.height + 8
                width: menuCol.width; height: menuCol.height + 12; radius: 14
                color: Tokens.menu; border.width: 1; border.color: Tokens.lineStrong
                opacity: page.ovMenu ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: 140 } }
                readonly property var st: backend.settings
                Column {
                    id: menuCol
                    y: 6
                    Text { x: 14; height: 24; verticalAlignment: Text.AlignVCenter; text: Tr.t("Overlays"); color: Tokens.dim
                           font.family: Tokens.font; font.pointSize: 7.8; font.weight: Font.DemiBold }
                    MenuRow { objectName: "menuBar"; icon: "overlay"; title: "Bar overlay"; note: "The bar or the dashboard - one of them at a time."
                              on: ovMenuBox.st.on === true && ovMenuBox.st.ov_design !== "card"
                              onToggled: function (v) { if (v) backend.setSetting("ov_design", "bar"); backend.setSetting("on", v) } }
                    MenuRow { objectName: "menuDashboard"; icon: "chip"; title: "Dashboard overlay"; note: "FPS, CPU, GPU and RAM with rings."
                              on: ovMenuBox.st.on === true && ovMenuBox.st.ov_design === "card"
                              onToggled: function (v) { if (v) backend.setSetting("ov_design", "card"); backend.setSetting("on", v) } }
                    MenuRow { objectName: "menuGraph"; icon: "graph"; title: "Graph overlay"; note: "Live charts over the game."
                              on: (backend.hudStyles[0] || ({})).hud_on === true
                              onToggled: function (v) { backend.setHudSetting(0, "hud_on", v) } }
                    Rectangle { x: 12; width: 264; height: 1; color: Tokens.line }
                    Item { width: 288; height: 36
                           Text { x: 14; anchors.verticalCenter: parent.verticalCenter; text: Tr.t("Overlay settings"); color: Tokens.accent
                                  font.family: Tokens.font; font.pointSize: 8.8; font.weight: Font.DemiBold }
                           MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                       onClicked: { page.ovMenu = false; actsRoot.Window.window.goTo("Overlay") } } }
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
            text: Tr.t("Windows did not say whether this is a laptop or a desktop PC, so no drawing is shown. Every reading is in the panel.")
            color: Tokens.dim; font.family: Tokens.font; font.pixelSize: 14
        }

        // the drawing is the same in Persian (a picture of hardware is not text): this undoes
        // the window's mirroring; the labels' texts read normally inside it
        Item {
            id: holder
            anchors.fill: parent
            transform: Scale { origin.x: holder.width / 2; xScale: Tr.rtl ? -1 : 1 }
            // zoomed in, some shapes would be drawn past the stage edge (they ignore clipping when
            // scaled up): the picture is then drawn into one texture of exactly the stage's size
            layer.enabled: cam.k > 0.001
            layer.smooth: true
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
            Binding { target: Motion; property: "sceneScale"; value: sceneLoader.camS * Screen.devicePixelRatio }
            Binding { target: sceneLoader.item; property: "live"; value: page.yp; when: sceneLoader.item !== null }
            Binding { target: sceneLoader.item; property: "cards"; value: page.cards; when: sceneLoader.item !== null }
            Binding { target: sceneLoader.item; property: "hoverPart"; value: page.testHover; when: sceneLoader.item !== null && page.testHover !== "" }
            Connections {
                target: sceneLoader.item
                ignoreUnknownSignals: true
                function onHovered(part) { if (page.openPart === "") sceneLoader.item.hoverPart = part }
                function onPicked(part, x, y) { page.open(part, x, y) }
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
            z: 20; x: 4; y: 4; height: 38; width: backRow.width + 30; radius: 12
            color: backMouse.containsMouse ? Tokens.accentHover : Tokens.accent
            opacity: shown ? 1 : 0; visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: 220 } }
            Row { id: backRow; anchors.centerIn: parent; spacing: 6
                  Icon { name: "back"; size: 20; stroke: 3; color: Tokens.accentText; anchors.verticalCenter: parent.verticalCenter }
                  Text { text: Tr.t("All parts"); color: Tokens.accentText; font.family: Tokens.font; font.pointSize: 10.5
                         font.weight: Font.Bold; anchors.verticalCenter: parent.verticalCenter } }
            MouseArea { id: backMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                        onClicked: page.close() }
        }

        Row {                                           // hint at the bottom
            anchors.left: parent.left; anchors.bottom: parent.bottom; spacing: 8
            visible: page.known
            property real openK: page.openPart === "" ? 1 : 0
            Behavior on openK { NumberAnimation { duration: 250 } }
            opacity: openK * page.headIn
            Icon { name: "search"; size: 13; color: Tokens.dim; anchors.verticalCenter: parent.verticalCenter }
            Text { text: Tr.t("Click any part to look inside"); color: Tokens.dim
                   font.family: Tokens.font; font.pixelSize: 12; anchors.verticalCenter: parent.verticalCenter }
        }
    }

    // ---------------------------------------------------------------- the panel
    Rectangle { x: page.narrow ? 0 : stage.width + 20; y: page.narrow ? stage.height + 12 : 0
                width: page.narrow ? page.width : 1; height: page.narrow ? 1 : stage.height; color: Tokens.line; opacity: page.headIn }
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
            Behavior on opacity { NumberAnimation { duration: 250; easing.type: Easing.InOutQuad } }
        }
        Panel {
            id: panel
            objectName: "ypPanel"
            width: parent.width; height: page.narrow ? contentHeight : parent.height
            page: page
            opacity: side.showLive ? 0 : 1; visible: opacity > 0.01
            Behavior on opacity { NumberAnimation { duration: 250; easing.type: Easing.InOutQuad } }
        }
    }
    }
}
