import QtQuick
import QtQuick.Effects
import Lmonitor

// Shows the inside of an opened part (details/*.qml) over the zoomed picture. It opens like an
// iris from where the part was clicked (0.9 s, while the picture settles from 1.18x to 1x)
// and closes backwards: the detail plays its own closing (layers fall back, labels fade),
// then the picture comes back. The mask exists only while the iris moves (no cost after).
Item {
    id: host
    property var page
    property string shownName: ""
    property string ready: ""            // the picture that is being loaded for the next opening
    property string part: ""
    signal revealed()                    // the detail covers the stage: the picture can rest
    property bool covered: false
    onRevealed: covered = true
    onHiding: covered = false
    signal hiding()                      // the picture should come back now

    // the detail scenes that exist (others: the part is only zoomed)
    readonly property var available: ["GpuExploded", "CpuCores", "RamSticks", "NvmeBoard", "SataBoard",
                                      "HddPlatter", "DriveBox", "LaptopChips", "BatteryCells", "FanOpen"]
    readonly property bool fx: GraphicsInfo.api !== GraphicsInfo.Software
    property real ox: width / 2
    property real oy: height / 2
    property real iris: 0                // 0 closed .. 1 fully open
    property real cam: 1                 // the picture's zoom while it opens (1.18 -> 1)
    visible: shownName !== ""

    function show(name, p, x, y, delay) {
        if (available.indexOf(name) < 0) return
        openTimer.name = name; openTimer.p = p
        ready = name
        ox = x; oy = y
        openTimer.interval = Math.max(1, delay)
        openTimer.start()
    }
    function hide() {
        openTimer.stop()
        if (shownName === "") { ready = ""; return }
        irisIn.stop()
        if (loader.item && loader.item.leave) loader.item.leave()
        closeSeq.restart()
    }
    Timer {
        id: openTimer
        property string name: ""
        property string p: ""
        onTriggered: {
            if (host.page.openPart !== p) return
            if (loader.status === Loader.Loading) { interval = 16; start(); return }      // a slow drive: a moment later
            host.part = p
            host.shownName = name
            host.opacity = 1
            if (loader.item && loader.item.enter) loader.item.enter()
            if (Motion.reduced || !host.fx) { host.iris = 1; host.cam = 1; fadeIn.restart(); return }
            irisIn.restart()
        }
    }
    NumberAnimation { id: fadeIn; target: host; property: "opacity"; from: 0; to: 1; duration: 250
                      onFinished: host.revealed() }
    SequentialAnimation {
        id: irisIn
        ScriptAction { script: { host.iris = 0; host.cam = 1.18 } }
        ParallelAnimation {
            NumberAnimation { target: host; property: "iris"; to: 1; duration: 900
                              easing.type: Easing.BezierSpline; easing.bezierCurve: [0.65, 0, 0.25, 1, 1, 1] }
            NumberAnimation { target: host; property: "cam"; to: 1; duration: 1000; easing.type: Easing.OutCubic }
            SequentialAnimation { PauseAnimation { duration: 350 } ScriptAction { script: host.revealed() } }
        }
    }
    SequentialAnimation {
        id: closeSeq
        PauseAnimation { duration: Motion.reduced ? 0 : 430 }
        ScriptAction { script: host.hiding() }
        NumberAnimation { target: host; property: "opacity"; to: 0; duration: 300; easing.type: Easing.InQuad }
        ScriptAction { script: { host.shownName = ""; host.ready = ""; host.part = ""; host.iris = 0 } }
    }

    // ---- the content (masked by a growing circle while the iris opens)
    Item {
        id: content
        anchors.fill: parent
        layer.enabled: host.fx && host.iris < 1 && host.visible
        layer.effect: MultiEffect {
            maskEnabled: true
            maskSource: maskItem
            maskThresholdMin: 0.5
            maskSpreadAtMin: 0.02
        }
        // covers the drawing while the iris opens or closes; once the drawing rests the wallpaper shows through
        Rectangle { anchors.fill: parent; color: Tokens.bg0; opacity: host.covered ? 0 : 1; visible: opacity > 0
                    Behavior on opacity { NumberAnimation { duration: 250 } } }
        Item {                               // the detail is a picture: the same in Persian
            id: upright
            anchors.fill: parent
            transform: [Scale { origin.x: upright.width / 2; xScale: Tr.rtl ? -1 : 1 },
                        Scale { origin.x: upright.width / 2; origin.y: upright.height / 2; xScale: host.cam; yScale: host.cam }]
            Loader {
                id: loader
                active: host.ready !== ""; asynchronous: true
                source: active ? "details/" + host.ready + ".qml" : ""
                readonly property var b: item && item.bounds ? item.bounds : [0, 0, 820, 640]
                readonly property real fit: Math.min(upright.width / b[2], upright.height / b[3])
                x: upright.width / 2 - (b[0] + b[2] / 2) * fit
                y: upright.height / 2 - (b[1] + b[3] / 2) * fit
                scale: fit
                transformOrigin: Item.TopLeft
                onLoaded: { item.page = host.page; item.part = host.part || openTimer.p }
            }
            Binding { target: loader.item; property: "part"; value: host.part; when: loader.item !== null && host.part !== "" }
            Connections {
                target: loader.item
                ignoreUnknownSignals: true
                function onPick(p) { host.page.switchPart(p) }
            }
        }
    }
    Item {
        id: maskItem
        anchors.fill: parent
        visible: false
        layer.enabled: host.fx && host.iris < 1 && host.visible
        readonly property real far: Math.max(Math.hypot(host.ox, host.oy), Math.hypot(width - host.ox, host.oy),
                                              Math.hypot(host.ox, height - host.oy), Math.hypot(width - host.ox, height - host.oy))
        Rectangle {
            readonly property real r: Math.max(1, maskItem.far * host.iris)
            x: host.ox - r; y: host.oy - r; width: 2 * r; height: 2 * r; radius: r
            color: "white"
        }
    }
}
