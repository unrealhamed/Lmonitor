import QtQuick
import QtQuick.Window
import Lmonitor
import "."                      // components/Text.qml

// The guided tour (1.42.0): the first card of a new install, the "What's new" card after an update, the walk itself and the
// last card. The walk dims the window but for one part (a Spot by name), puts a ring around it and a small card beside it.
// Steps are data ({page, spot, icon, title, text}: lmonitor/data/tour.json, whatsnew.json); a step whose part is not there
// is left out quietly. Main.qml decides when it may come and builds this only while it is open. No blur, no shader, and
// nothing keeps moving: the ring breathes three times and rests. Lite mode, Power saver, no Windows animations: all at once.
Item {
    id: tour
    property var app                             // Main.qml's window
    property string kind: ""                     // welcome / news / walk / done
    property bool fresh: false                   // the walk is the one of What's new
    property string version: ""
    property var steps: []
    property int at: 0                           // the step on screen
    signal closed(string how)                    // done / skip / later: Main.qml remembers it, takes the window back and removes this
    readonly property var cur: steps[at] || ({})
    readonly property bool walking: kind === "walk"
    property bool settled: false                 // the card stands at its part and can be read
    property bool leaving: false
    opacity: leaving ? 0 : 1
    Behavior on opacity { NumberAnimation { duration: Motion.ms(200) } }

    function both(p) { return !p ? "" : Tr.lang === "fa" ? Tr.line(keyed(p[1])) : keyed(p[0]) }
    function keyed(t) { return t.replace("{key}", key).replace("{mark}", "\u2066" + (backend.settings.mark_key || "Ctrl+Shift+M") + "\u2069").replace("{look}", function () { return "\u2066" + (backend.keyPicker.lookOf(key) || key) + "\u2069" }) }
    readonly property string key: backend.settings.overlay_key || "F9"
    function takeKeys() { Qt.callLater(function () { if (!tour.leaving) keys.forceActiveFocus() }) }
    Component.onCompleted: takeKeys()
    Connections { target: tour.Window.window; function onActiveChanged() { if (tour.Window.window.active) tour.takeKeys() } }

    // ---- the walk
    property int want: 0                         // the step being looked for, and which way
    property int way: 1
    property int tries: 0
    function walk() {
        at = 0; settled = false; ring.aim(-30, -30, width + 60, height + 60, false)       // the light closes in from the whole window
        kind = "walk"; go(0, 1); takeKeys()
    }
    function go(i, d) {
        if (i >= steps.length) { if (steps.length) finish(); else end("done"); return }
        if (i < 0) { i = 0; d = 1 }
        want = i; way = d; tries = 0; settled = false
        app.tourPage(steps[i].page); takeKeys()
        seek.restart()
    }
    function next() {
        if (kind === "welcome" || kind === "news") walk()
        else if (kind === "done") end("done")
        else if (settled) go(at + 1, 1)
    }
    function back() { if (walking && settled && at > 0) go(at - 1, -1) }
    function finish() { seek.stop(); settled = false; kind = "done"; takeKeys() }
    function end(how) { if (leaving) return; seek.stop(); how_ = how; leaving = true; endT.start() }
    property string how_: ""
    Timer { id: endT; interval: Motion.ms(210); onTriggered: tour.closed(tour.how_) }
    Timer {                                      // the page can still be building: wait a little for the part
        id: seek
        interval: 40; repeat: true
        onTriggered: {
            var s = tour.steps[tour.want], ready = tour.app.tourReady, it = ready ? Spots.find(s.spot) : null
            tour.tries++
            if (it && (tour.tries > 3 || Motion.still)) {
                stop(); tour.reveal(it); tour.at = tour.want; tour.follow(); tour.settled = true; ring.greet()
            } else if (!it && tour.tries > (ready ? 25 : 100)) {
                stop()
                tour.steps = tour.steps.filter(function (x, i) { return i !== tour.want })
                tour.go(tour.way > 0 ? tour.want : tour.want - 1, tour.way)
            }
        }
    }
    function reveal(it) {                        // scrolls its page to it, with a little room
        var f = app.pageScroller
        if (!f || !app.inside(it, f.contentItem)) return
        var y = it.mapToItem(f.contentItem, 0, 0).y, to = f.contentY
        if (it.height + 40 > f.height) to = y - 14
        else if (y - 14 < f.contentY || y + it.height + 14 > f.contentY + f.height) to = y - (f.height - it.height) / 2
        to = Math.max(0, Math.min(to, f.contentHeight - f.height))
        if (Math.abs(to - f.contentY) < 2) return
        scroll.target = f; scroll.to = to; scroll.restart()
    }
    NumberAnimation { id: scroll; property: "contentY"; duration: Motion.ms(380); easing.type: Easing.OutCubic }
    function boxOf(it) {                         // where it is in this item (the window's page is mirrored in Persian)
        var a = it.mapToItem(tour, 0, 0), b = it.mapToItem(tour, it.width, it.height)
        return {x: Math.min(a.x, b.x), y: Math.min(a.y, b.y), r: Math.max(a.x, b.x), b: Math.max(a.y, b.y)}
    }
    function follow() {
        var it = walking && cur.spot ? Spots.find(cur.spot) : null
        if (!it) return
        var q = boxOf(it), f = app.pageScroller, g = 7
        if (f && app.inside(it, f.contentItem)) { var v = boxOf(f); q.y = Math.max(q.y, v.y); q.b = Math.min(q.b, v.b) }
        var x = Math.max(6, q.x - g), y = Math.max(6, q.y - g)
        ring.aim(x, y, Math.min(width - 6, q.r + g) - x, Math.max(20, Math.min(height - 6, q.b + g) - y), true)
    }
    Timer { interval: 80; repeat: true; running: tour.walking && tour.settled && !tour.leaving; onTriggered: tour.follow() }     // the window can change size, a menu can still be opening

    // ---- the keyboard
    Item {
        id: keys
        focus: true
        Accessible.role: Accessible.Dialog
        Accessible.name: tour.walking ? tour.both(tour.cur.title) + ". " + tour.both(tour.cur.text) : tour.kind === "news" ? Tr.t("Lmonitor was updated") : tour.kind === "done" ? Tr.t("You are ready!") : Tr.t("Welcome to Lmonitor")
    }
    Keys.onPressed: function (e) {
        var k = e.key, fwd = Tr.rtl ? Qt.Key_Left : Qt.Key_Right, bwd = Tr.rtl ? Qt.Key_Right : Qt.Key_Left
        if (k === Qt.Key_Tab || k === Qt.Key_Backtab) return
        e.accepted = true                        // nothing reaches the page behind
        if (k === Qt.Key_Escape) end(walking ? "skip" : kind === "done" ? "done" : "later")
        else if (e.isAutoRepeat) return
        else if (k === Qt.Key_Return || k === Qt.Key_Enter || k === Qt.Key_Space) next()
        else if (k === fwd && walking) next()
        else if (k === bwd) back()
    }

    // ---- the dark around the part: one frame with an open middle, so it costs one rectangle
    readonly property color dark: Qt.rgba(0, 0, 0, Tokens.light ? 0.46 : 0.62)
    MouseArea { anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.AllButtons; onPressed: tour.takeKeys(); onWheel: function (w) { w.accepted = true } }
    Rectangle { anchors.fill: parent; color: tour.dark; opacity: tour.walking ? 0 : 1; visible: opacity > 0
                Behavior on opacity { NumberAnimation { duration: Motion.ms(260) } } }
    Item {
        id: ring
        objectName: "tourRing"
        anchors.fill: parent
        opacity: tour.walking ? 1 : 0; visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: Motion.ms(260) } }
        property real tx: 0; property real ty: 0; property real tw: 0; property real th: 0       // where it goes ...
        property real hx: tx; property real hy: ty; property real hw: tw; property real hh: th   // ... and where it is
        property bool glide: false
        readonly property int time: 460
        Behavior on hx { enabled: ring.glide; NumberAnimation { duration: Motion.ms(ring.time); easing.type: Easing.InOutCubic } }
        Behavior on hy { enabled: ring.glide; NumberAnimation { duration: Motion.ms(ring.time); easing.type: Easing.InOutCubic } }
        Behavior on hw { enabled: ring.glide; NumberAnimation { duration: Motion.ms(ring.time); easing.type: Easing.InOutCubic } }
        Behavior on hh { enabled: ring.glide; NumberAnimation { duration: Motion.ms(ring.time); easing.type: Easing.InOutCubic } }
        function aim(x, y, w, h, soft) {
            glide = soft
            if (Math.abs(tx - x) > 0.5) tx = x
            if (Math.abs(ty - y) > 0.5) ty = y
            if (Math.abs(tw - w) > 0.5) tw = w
            if (Math.abs(th - h) > 0.5) th = h
        }
        property real wave: 1
        function greet() { waveAnim.stop(); wave = 1; if (!Motion.still && !Clock.lowEnd) waveAnim.start() }
        SequentialAnimation { id: waveAnim; loops: 3
            PauseAnimation { duration: 420 }
            NumberAnimation { target: ring; property: "wave"; from: 0; to: 1; duration: 1100; easing.type: Easing.OutCubic } }
        readonly property int r: 18
        readonly property real far: Math.max(tour.width, tour.height) + 80
        Rectangle { x: ring.hx - ring.far; y: ring.hy - ring.far; width: ring.hw + 2 * ring.far; height: ring.hh + 2 * ring.far
                    radius: ring.far + ring.r; color: "transparent"; border.width: ring.far; border.color: tour.dark }
        Repeater {                               // the soft light around the ring
            model: Tokens.solid ? 0 : 3
            Rectangle { readonly property int g: 2 * index + 2
                        x: ring.hx - g; y: ring.hy - g; width: ring.hw + 2 * g; height: ring.hh + 2 * g; radius: ring.r + g
                        color: "transparent"; border.width: 2; border.color: Tokens.accentA(0.30 - 0.09 * index) }
        }
        Rectangle { readonly property real g: 14 * ring.wave
                    visible: ring.wave < 1; opacity: 0.7 * (1 - ring.wave)
                    x: ring.hx - g; y: ring.hy - g; width: ring.hw + 2 * g; height: ring.hh + 2 * g; radius: ring.r + g
                    color: "transparent"; border.width: 2; border.color: Tokens.accent }
        Rectangle { x: ring.hx; y: ring.hy; width: ring.hw; height: ring.hh; radius: ring.r; color: "transparent"; border.width: 2; border.color: Tokens.accent }
    }

    // a panel of the tour: menu glass, a little accent light from the top
    component Sheet: Item {
        id: sheet
        default property alias inner: hold.data
        MouseArea { anchors.fill: parent; hoverEnabled: true; onPressed: tour.takeKeys() }
        Glass { anchors.fill: parent; radius: Tokens.radius + 2; fill: Tokens.menu; line: Tokens.accentA(0.55) }
        Rectangle { visible: !Tokens.solid; anchors.fill: parent; anchors.margins: 1; radius: Tokens.radius + 1
                    gradient: Gradient { GradientStop { position: 0; color: Tokens.accentA(0.13) } GradientStop { position: 0.5; color: "transparent" } } }
        Item { id: hold; anchors.fill: parent; LayoutMirroring.enabled: Tr.rtl; LayoutMirroring.childrenInherit: true }
    }
    component Tile: Rectangle {                  // an icon on a small tile
        property string icon: "spark"
        width: 34; height: 34; radius: 10; color: Tokens.accentA(0.16)
        Icon { anchors.centerIn: parent; name: parent.icon; size: Math.round(parent.width * 0.53); color: Tokens.accent }
    }

    // ---- the small card beside the part
    Sheet {
        id: tip
        objectName: "tourTip"
        visible: opacity > 0; opacity: tour.walking && tour.placed ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: Motion.ms(220) } }
        width: 404; height: tipCol.height + 36
        readonly property point spot: tour.place(ring.tx, ring.ty, ring.tw, ring.th, width, height, tour.width, tour.height)
        x: Math.round(spot.x); y: Math.round(spot.y)
        Behavior on x { enabled: ring.glide && tip.opacity > 0; NumberAnimation { duration: Motion.ms(ring.time); easing.type: Easing.InOutCubic } }
        Behavior on y { enabled: ring.glide && tip.opacity > 0; NumberAnimation { duration: Motion.ms(ring.time); easing.type: Easing.InOutCubic } }
        Column {
            id: tipCol
            x: 20; y: 18; width: parent.width - 40; spacing: 14
            Item {                               // what it says: it fades while the card travels
                width: parent.width; height: Math.max(34, said.height)
                opacity: tour.settled ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: Motion.ms(tour.settled ? 260 : 110) } }
                Tile { id: tipIcon; anchors.left: parent.left; icon: tour.cur.icon || "spark" }
                Column {
                    id: said
                    anchors.left: tipIcon.right; anchors.leftMargin: 12; width: parent.width - 46; spacing: 5
                    Text { objectName: "tourTitle"; width: parent.width; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignLeft; text: tour.both(tour.cur.title)
                           color: Tokens.text; font.family: Tokens.font; font.pointSize: 11.2; font.weight: Font.Bold }
                    Text { objectName: "tourText"; width: parent.width; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignLeft; text: tour.both(tour.cur.text)
                           color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.6; lineHeight: 1.18 }
                }
            }
            Item {
                width: parent.width; height: 30
                Pill { id: skipB; objectName: "tourSkip"; anchors.left: parent.left; label: "Skip"; onClicked: tour.end("skip") }
                Row {                            // where you are
                    anchors.left: skipB.right; anchors.right: btns.left; anchors.leftMargin: 12; anchors.verticalCenter: parent.verticalCenter; spacing: 5
                    Repeater { model: tour.steps.length
                               Rectangle { width: index === tour.at ? 14 : 5; height: 5; radius: 2.5; color: index === tour.at ? Tokens.accent : index < tour.at ? Tokens.accentA(0.45) : Tokens.fg(0.2)
                                           Behavior on width { NumberAnimation { duration: Motion.ms(240); easing.type: Easing.OutCubic } } } }
                }
                Row {
                    id: btns
                    anchors.right: parent.right; spacing: 8
                    Pill { objectName: "tourBack"; visible: tour.at > 0; label: "Back"; onClicked: tour.back() }
                    Pill { objectName: "tourNext"; primary: true; label: "Next"; onClicked: tour.next() }
                }
            }
        }
    }
    property bool placed: false                  // from the first part on
    onSettledChanged: if (settled) placed = true
    // Beside the part where there is room: a tall or narrow part gets it at its side, a wide one under it; else inside, low
    function place(x, y, w, h, cw, ch, W, H) {
        var g = 16, clamp = function (v, most) { return Math.max(14, Math.min(v, most - 14)) }
        var sideY = clamp(y + Math.min(h - ch, h / 2 - ch / 2), H - ch), midX = clamp(x + w / 2 - cw / 2, W - cw)
        var spots = {right: [x + w + g, sideY, x + w + g + cw + 14 <= W], left: [x - g - cw, sideY, x - g - cw >= 14],
                     under: [midX, y + h + g, y + h + g + ch + 14 <= H], over: [midX, y - g - ch, y - g - ch >= 14]}
        var side = Tr.rtl ? ["left", "right"] : ["right", "left"]
        var order = h > H * 0.45 || w < 320 ? side.concat(["under", "over"]) : ["under", "over"].concat(side)
        for (var i = 0; i < 4; ++i) if (spots[order[i]][2]) return Qt.point(spots[order[i]][0], spots[order[i]][1])
        return Qt.point(midX, clamp(y + h - ch - 22, H - ch))
    }

    // ---- the cards in the middle: welcome, what's new, ready
    Loader {
        id: middle
        anchors.centerIn: parent
        active: tour.kind !== "" && !tour.walking
        sourceComponent: tour.kind === "news" ? newsCard : tour.kind === "done" ? doneCard : helloCard
    }
    component Big: Text { width: parent.width; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignHCenter; color: Tokens.text; font.family: Tokens.font; font.pixelSize: 25; font.weight: Font.Bold }
    component Say: Text { width: parent.width; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignHCenter; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 10.4; lineHeight: 1.2 }
    component Come: SequentialAnimation {        // a tile or a row comes in, one after the other
        id: come
        property Item who; property int n: 0
        running: !Motion.still
        PropertyAction { target: come.who; property: "k"; value: 0 }
        PauseAnimation { duration: 120 + come.n * 55 }
        NumberAnimation { target: come.who; property: "k"; to: 1; duration: 420; easing.type: Easing.OutBack; easing.overshoot: 1.1 }
    }
    Component {
        id: helloCard
        Sheet {
            objectName: "tourWelcome"
            width: 500; height: hello.height + 62
            Appear {}
            Column {
                id: hello
                x: 34; y: 32; width: parent.width - 68; spacing: 12
                Item {                           // what is inside: its pages as tiles around the logo
                    width: parent.width; height: 116
                    LayoutMirroring.enabled: false; LayoutMirroring.childrenInherit: true
                    Repeater {
                        model: [["graph", -178, 44], ["game", -124, 14], ["overlay", -70, 58], ["chip", 70, 58], ["shield", 124, 14], ["search", 178, 44]]
                        Tile { id: tl
                               property real k: 1
                               icon: modelData[0]; width: 42; height: 42; radius: 13; color: Tokens.accentA(0.12); border.width: 1; border.color: Tokens.accentA(0.22)
                               x: parent.width / 2 - 21 + modelData[1] * k; y: modelData[2]; opacity: Math.min(1, Math.max(0, k)); scale: 0.7 + 0.3 * k
                               Come { who: tl; n: Math.abs(index - 2.5) } }
                    }
                    Rectangle { anchors.centerIn: parent; width: 92; height: 92; radius: 28; color: Tokens.accentA(0.14); border.width: 1; border.color: Tokens.accentA(0.4)
                                Image { anchors.centerIn: parent; width: 58; height: 58; source: "../Lmonitor/logo.png"; sourceSize.width: 116; sourceSize.height: 116; smooth: true; mipmap: true } }
                }
                Big { text: Tr.t("Welcome to Lmonitor") }
                Say { text: Tr.t("Want to see what it can do for you?") + "\n" + Tr.t("It takes about a minute.") }
                Item { width: 1; height: 4 }
                Row { anchors.horizontalCenter: parent.horizontalCenter; spacing: 10
                      Pill { objectName: "tourStart"; height: 38; implicitWidth: 150; radius: 11; primary: true; label: "Show me"; onClicked: tour.next() }
                      Pill { objectName: "tourLater"; height: 38; implicitWidth: 100; radius: 11; label: "Later"; onClicked: tour.end("later") } }
            }
        }
    }
    Component {
        id: newsCard
        Sheet {
            objectName: "tourNews"
            width: 480; height: news.height + 58
            Appear {}
            Column {
                id: news
                x: 30; y: 28; width: parent.width - 60; spacing: 8
                Tile { anchors.horizontalCenter: parent.horizontalCenter; icon: "spark"; width: 54; height: 54; radius: 17 }
                Big { text: Tr.t("Lmonitor was updated") }
                Say { text: Tr.line(Tr.t(tour.steps.length === 1 ? "1 new thing" : tour.steps.length + " new things") + " · " + Tr.t("Version ") + tour.version) }
                Item { width: 1; height: 2 }
                Repeater {
                    model: tour.steps.slice(0, 8)
                    Rectangle {
                        id: nr
                        property real k: 1
                        width: news.width; height: 42; radius: 12; color: Tokens.well; opacity: Math.min(1, k)
                        transform: Translate { y: 10 * (1 - nr.k) }
                        Come { who: nr; n: index }
                        Tile { id: nrI; anchors.left: parent.left; anchors.leftMargin: 7; anchors.verticalCenter: parent.verticalCenter; width: 28; height: 28; radius: 8; icon: modelData.icon || "spark" }
                        Text { anchors.left: nrI.right; anchors.leftMargin: 11; width: parent.width - 60; anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideRight; horizontalAlignment: Text.AlignLeft
                               text: tour.both(modelData.title); color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.8; font.weight: Font.DemiBold }
                    }
                }
                Item { width: 1; height: 6 }
                Row { anchors.horizontalCenter: parent.horizontalCenter; spacing: 10
                      Pill { objectName: "tourStart"; height: 38; implicitWidth: 150; radius: 11; primary: true; label: "Show me"; onClicked: tour.next() }
                      Pill { objectName: "tourLater"; height: 38; implicitWidth: 100; radius: 11; label: "Close"; onClicked: tour.end("later") } }
            }
        }
    }
    Component {
        id: doneCard
        Sheet {
            id: dc
            objectName: "tourDone"
            // the first run also says if something important cannot be read yet, with its fix (engine Missing, the same as the "i")
            readonly property var d: backend.dashboard || ({})
            readonly property string gap: tour.fresh ? "" : ["cpu", "fps"].filter(function (k) { return (dc.d.can || ({}))[k] === "missing" && (dc.d.why || ({}))[k] })[0] || ""
            readonly property var why: gap ? d.why[gap] : null
            width: 460; height: done.height + 60
            Appear {}
            Column {
                id: done
                x: 32; y: 30; width: parent.width - 64; spacing: 10
                Tile { id: okT; property real k: 1; anchors.horizontalCenter: parent.horizontalCenter; icon: "check"; width: 60; height: 60; radius: 30; scale: 0.6 + 0.4 * k; Come { who: okT } }
                Big { text: Tr.t(tour.fresh ? "That is what's new" : "You are ready!") }
                Say { text: Tr.t(tour.fresh ? "You can see this again any time in Settings." : "Open a game and play for a minute or more. Then look at Sessions to see how smooth it was.") }
                Rectangle {
                    objectName: "tourGap"
                    visible: dc.why !== null; width: parent.width; height: gapCol.height + 24; radius: 12; color: Tokens.well
                    Column { id: gapCol; anchors.left: parent.left; anchors.leftMargin: 14; y: 12; width: parent.width - 28; spacing: 8
                             Text { width: parent.width; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignLeft; text: Tr.t(dc.gap === "cpu" ? "CPU temperature is not shown yet" : "FPS is not shown yet"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.4; font.weight: Font.DemiBold }
                             Text { width: parent.width; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignLeft; text: dc.why ? Tr.t(dc.why.text) : ""; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9; lineHeight: 1.15 }
                             Pill { visible: !!(dc.why && dc.why.fix); anchors.left: parent.left; small: true
                                    label: dc.why && dc.why.fix ? ({admin: "Open again as administrator", pawnio: "Install PawnIO", presentmon: "Start the FPS counter again"})[dc.why.fix] || "" : ""
                                    onClicked: { var f = dc.why.fix; tour.end("done"); backend.fixMissing(f) } } }
                }
                Item { width: 1; height: 4 }
                Pill { objectName: "tourEnd"; anchors.horizontalCenter: parent.horizontalCenter; height: 38; implicitWidth: 190; radius: 11; primary: true
                       label: tour.fresh ? "Got it" : "Start using Lmonitor"; onClicked: tour.end("done") }
            }
        }
    }
}
