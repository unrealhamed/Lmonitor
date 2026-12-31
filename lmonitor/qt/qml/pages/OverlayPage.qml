import QtQuick
import QtQuick.Window
import Lmonitor
import "../Lmonitor/terms.js" as Terms
import "../components"

// Overlay settings (1.42.0): one page, two steps. 1: pick a look - Simple, Custom, Dashboard or Graph (OverlayPresets in
// the engine). 2: only that look's own settings, all of them, in two columns. The card of the picked look is the preview:
// it is drawn again after every change. The overlays themselves are switched on and off in the sidebar
// (components/NavMenu.qml) and with the overlay's key (F9; it is changed in Settings > Keyboard). Every control writes through the backend (engine validation) and is saved.
// The previews are fixed pictures with sample numbers (1.41.1: backend.sampleBars / sampleHuds, engine OverlaySample) made
// by the real OverlayBar / OverlayCard / GraphHud: no readings, no timers. The page takes one thing from the readings:
// which ones a game's overlay cannot get on this PC (backend.overlayHints, told only when it changes).
Item {
    id: page
    readonly property Item scroller: flick       // Back returns to the same place (Main.qml)
    readonly property var s: backend.settings
    // the same settings, the bar as a column. (Object.assign asked Qt for the whole map again for every key: 18 ms each time)
    readonly property var column: { var o = s, r = {}; for (var k in o) r[k] = o[k]; r.layout = "v"; return r }
    readonly property string look: backend.overlayPreset           // "minimal" / "custom" / "card" / "graph"
    readonly property bool isGraph: look === "graph"
    // 1.44.0: a pick shows on its card at once, the settings of the old look fade out, and only then the look is changed: that builds the
    // new overlay on the screen and holds the window for 40 to 80 ms. Nothing moves in that moment, so it is not seen.
    property string wanted: ""
    readonly property string picked: wanted !== "" ? wanted : look
    function pickLook(key) {
        if (key === picked) return
        wanted = key
        if (Motion.still) change(); else { swapIn.stop(); fadeOut.restart() }
    }
    function change() { var k = wanted; if (k !== "" && k !== look) backend.setOverlayPreset(k); else swapIn.restart(); wanted = "" }
    onLeaving: if (wanted !== "" && wanted !== look) { fadeOut.stop(); backend.keepOverlayPreset(wanted) }       // left with a pick on its way
    readonly property var h: backend.hudStyles[0] || ({})
    readonly property var place: backend.overlayPlace
    readonly property var places: backend.overlayPlaces            // each look rests at its own place
    readonly property var hudRel: (backend.hudStates[0] || ({rel: {x: 1, y: 0}})).rel
    readonly property bool wide: width >= 860
    property Item picture: null                  // the background of the first card, shown by the other three too
    Component.onCompleted: backend.refreshSamples()
    function say(t) { var w = page.Window.window; if (w && w.toast) w.toast(t) }
    readonly property var looks: [
        {key: "minimal", title: "Simple", note: "A small FPS bar that opens when a part gets too hot or too busy."},
        {key: "custom", title: "Custom", note: "A bar with the numbers you choose."},
        {key: "card", title: "Dashboard", note: "Rings for GPU, CPU and RAM. In a game also a Frame time graph."},
        {key: "graph", title: "Graph", note: "Small live graphs of the numbers you choose."}]
    readonly property string lookName: Tr.t((looks.filter(function (x) { return x.key === look })[0] || looks[0]).title)
    // one line per group of numbers: its icon and its name
    readonly property var groupInfo: ({FPS: ["game", "Frame rate"], GPU: ["gpu", "Graphics card"], CPU: ["chip", "Processor"],
                                       RAM: ["ram", "Memory"], NET: ["net", "Network"], FAN: ["fan", "Fans"]})
    readonly property var order: (s.order ? s.order.groups : []).filter(function (n) { return look !== "minimal" || ["FPS", "GPU", "CPU", "RAM"].indexOf(n) >= 0 })

    component Note: Text { color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.3; wrapMode: Text.WordWrap; lineHeight: 1.1 }
    component Step: Item {                       // "1  Choose how the overlay looks"
        id: st
        property int n: 1
        property string text: ""
        property string side: ""
        width: parent ? parent.width : 400; height: 24
        Rectangle { width: 22; height: 22; radius: 11; color: Tokens.accentA(0.18); anchors.verticalCenter: parent.verticalCenter
                    Text { anchors.centerIn: parent; text: st.n; color: Tokens.accent; font.family: Tokens.font; font.pixelSize: 12; font.weight: Font.Bold } }
        Text { id: stT; x: 32; anchors.verticalCenter: parent.verticalCenter; text: st.text; color: Tokens.text; font.family: Tokens.font; font.pointSize: 10.4; font.weight: Font.DemiBold }
        Note { visible: st.side !== "" && page.wide; x: stT.x + stT.width + 12; width: parent.width - x; elide: Text.ElideRight; maximumLineCount: 1; wrapMode: Text.NoWrap; anchors.verticalCenter: parent.verticalCenter; text: st.side }
    }
    component Chip: Rectangle {                  // filled when on; `n`: its place among the chosen ones
        id: ch
        property string text: ""
        property bool on: false
        property int n: 0
        signal clicked()
        activeFocusOnTab: true
        Accessible.role: Accessible.CheckBox; Accessible.checked: on; Accessible.name: text
        Keys.onSpacePressed: ch.clicked()
        Keys.onReturnPressed: ch.clicked()
        FocusRing {}
        width: chRow.width + (n > 0 ? 18 : 22); height: 28; radius: 14
        color: on ? Tokens.accentA(0.14) : cma.containsMouse ? Qt.tint(Tokens.cardHi, Tokens.fg(0.05)) : Tokens.cardHi
        border.width: 1; border.color: on ? Tokens.accentA(0.45) : Tokens.line
        Behavior on color { ColorAnimation { duration: Motion.ms(140) } }
        Row { id: chRow; anchors.centerIn: parent; spacing: 6
              Rectangle { visible: ch.n > 0; width: 17; height: 17; radius: 8.5; color: Tokens.accent; anchors.verticalCenter: parent.verticalCenter
                          Text { anchors.centerIn: parent; text: ch.n; color: Tokens.accentText; font.family: Tokens.font; font.pixelSize: 10; font.weight: Font.DemiBold } }
              Text { text: ch.text; color: ch.on ? Tokens.accent : Tokens.text; anchors.verticalCenter: parent.verticalCenter
                     font.family: Tokens.font; font.pointSize: 8.4; font.weight: ch.on ? Font.DemiBold : Font.Normal } }
        MouseArea { id: cma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: ch.clicked() }
    }
    component Arrow: Rectangle {                 // move a line up / down
        id: ar
        property bool down: false
        signal clicked()
        width: 26; height: 26; radius: 8; color: arMa.containsMouse && enabled ? Tokens.accentA(0.16) : Tokens.well; opacity: enabled ? 1 : 0.35
        activeFocusOnTab: enabled
        Accessible.role: Accessible.Button; Accessible.name: Tr.t(down ? "Later on the overlay" : "Earlier on the overlay")
        Keys.onSpacePressed: ar.clicked()
        Keys.onReturnPressed: ar.clicked()
        FocusRing { gap: 1 }
        Icon { anchors.centerIn: parent; name: "chev"; size: 13; rotation: ar.down ? 90 : -90; color: arMa.containsMouse && ar.enabled ? Tokens.accent : Tokens.sub }
        HintArea { id: arMa; enabled: ar.enabled; text: ar.down ? "Later on the overlay" : "Earlier on the overlay"; onClicked: ar.clicked() }
    }
    // a card of one look. It is built when that look is picked, or a little after the page rests, and then it stays: building
    // it anew with every pick held the window still for 35 to 100 ms (1.44.0)
    property int warm: 0                         // how many of them may be made
    Timer { interval: page.warm ? 160 : 700; repeat: true; running: page.visible && page.warm < 10 && !swapIn.running && !fadeOut.running; onTriggered: page.warm++ }
    // The page opens in some pictures, a card or two in each, while it still fades in: all at once held the window still for 95 to 111 ms (1.46.0)
    property int stage: 0
    Timer { interval: 1; repeat: true; running: page.visible && page.stage < 5; onTriggered: page.stage++ }
    signal leaving()                             // Main.qml: another page opens now
    component Part: Loader {
        property bool when: false
        property bool built: false
        property int turn: 0                     // one after the other, each one whole and while nothing moves here. Made bit by bit in the background,
                                                 // a setting that changed meanwhile took them apart half-made, with an error for each (2026-12-27)
        onWhenChanged: if (when) built = true
        Component.onCompleted: if (when) built = true
        active: (when || built || page.warm > turn) && page.stage > (turn === 0 || turn === 7 || turn === 8 ? 0 : turn < 5 ? 1 : turn === 6 || turn === 9 ? 3 : 2)
        visible: when; width: parent ? parent.width : 400
    }
    component Head: Item {                       // the first line of a card: icon, name, a longer note under it
        id: hd
        property string icon: "layers"
        property string title: ""
        property string note: ""
        property string side: ""
        width: parent ? parent.width : 400; height: Math.max(44, hdCol.height + 20)
        Rectangle { x: 16; y: 12; width: 28; height: 28; radius: 7; color: Tokens.well; Icon { anchors.centerIn: parent; name: hd.icon } }
        Column { id: hdCol; x: 56; y: hd.note !== "" ? 11 : 17; width: parent.width - x - 16 - (hd.side !== "" ? hdS.implicitWidth + 30 : 0); spacing: 2
                 Text { width: parent.width; text: Tr.t(hd.title); color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.6; font.weight: Font.DemiBold; wrapMode: Text.WordWrap }
                 Text { visible: hd.note !== ""; width: parent.width; text: Tr.t(hd.note); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.3; wrapMode: Text.WordWrap } }
        Rectangle { visible: hd.side !== ""; anchors.right: parent.right; anchors.rightMargin: 16; y: 15; width: hdS.implicitWidth + 16; height: 22; radius: 11; color: Tokens.accentA(0.14)
                    Text { id: hdS; anchors.centerIn: parent; text: hd.side; color: Tokens.accent; font.family: Tokens.font; font.pointSize: 8.2; font.weight: Font.DemiBold } }
    }

    // ---- the four pictures
    // the Simple bar twice: as it is most of the time, and at the moment something is off
    Component { id: tileMin; Column { spacing: 0
        Repeater { model: page.s.bar_open ? ["alert"] : ["minimal", "alert"]
                   OverlayBar { still: true; model: backend.sampleBars[modelData]; style: backend.settings } } } }
    // always under each other: a long line was too small to read here
    Component { id: tileCustom; OverlayBar { still: true; model: backend.sampleBars.custom; style: page.column } }
    Component { id: tileCard; OverlayCard { still: true; model: backend.sampleBars.card; style: backend.settings } }
    Component { id: tileHud; GraphHud { info: backend.sampleHuds[0]; animate: false; style: page.h } }

    // games with anti-cheat: beside the few settings of Simple in the first column, else in the second - two columns of about one height.
    // (One card moved from column to column: after a few looks it was gone and left a hole, 1.44.0.)
    readonly property bool fewSettings: look === "minimal" && s.bar_open !== true
    Component {
        id: antiCheat
        Card {
            id: safeCard
            readonly property var safe: backend.overlayHints.safe
            width: parent.width; height: safeCol.height
            Column { id: safeCol; width: parent.width
                Head { icon: "shield"; title: "Games with anti-cheat"; note: "Some games (Warzone, Valorant, Fortnite...) do not like programs that read sensors." }
                ListRow { first: true; title: "Safe mode"
                          note: safeCard.safe.active ? Tr.line(Tr.t("Active now") + (safeCard.safe.game ? "  ·  " + safeCard.safe.game : "")) : Tr.t("Not active now")
                          Segmented { model: ["Automatic", "Always on", "Off"]; index: ["auto", "always", "off"].indexOf(page.s.safe_mode)
                                      onPicked: function (i) { backend.setSetting("safe_mode", ["auto", "always", "off"][i]) } } }
                Item { width: parent.width; height: safeN.height + 16
                       Note { id: safeN; x: 16; y: 2; width: parent.width - 32
                              text: Tr.t(page.s.safe_mode === "off" ? "Every sensor is read in every game. No program can promise what an anti-cheat accepts."
                                         : page.s.safe_mode === "always" ? "The CPU's temperature, power and speed are never read in any game."
                                         : "While such a game is open, the CPU's temperature, power and speed show \"—\". FPS, GPU, RAM and the overlay keep working.") } }
            }
        }
    }

    Flickable {
        id: flick
        anchors.fill: parent
        contentWidth: width; contentHeight: body.height + 32
        boundsBehavior: Flickable.StopAtBounds
        Column {
            id: body
            width: flick.width; spacing: 14
            Note { x: 4; width: parent.width - 8; font.pointSize: 9.2; color: Tokens.sub; text: Tr.t("Live numbers on top of your game. Pick a look first, then set it up.") }

            Step { objectName: "sampleNote"; n: 1; text: Tr.t("Choose how the overlay looks"); side: Tr.t("Preview with sample numbers") }
            Grid {
                id: tiles
                objectName: "looks"
                Spot { name: "looks" }
                width: parent.width; spacing: 12; columns: page.wide ? 4 : 2
                readonly property real w: Math.floor((width - (columns - 1) * spacing) / columns)
                Repeater {
                    model: page.looks
                    Item {
                        id: tile
                        objectName: "preset_" + modelData.key
                        readonly property bool on: page.picked === modelData.key
                        width: tiles.w; height: scene.height + 76
                        function pick() { page.pickLook(modelData.key) }
                        activeFocusOnTab: true
                        Accessible.role: Accessible.RadioButton; Accessible.checked: on; Accessible.name: Tr.t(modelData.title)
                        Keys.onSpacePressed: pick()
                        Keys.onReturnPressed: pick()
                        Keys.onEnterPressed: pick()
                        scale: tma.pressed ? 0.985 : 1
                        Behavior on scale { NumberAnimation { duration: Motion.ms(140) } }
                        Glass { anchors.fill: parent; radius: 14; line: tma.containsMouse && !tile.on ? Tokens.lineStrong : Tokens.line }
                        Rectangle { anchors.fill: parent; radius: 14; color: Tokens.accentA(0.10); border.width: 2; border.color: Tokens.accent; opacity: tile.on ? 1 : 0
                                    Behavior on opacity { NumberAnimation { duration: Motion.ms(130) } } }
                        ScenePreview {               // the whole overlay, as big as the picture allows
                            id: scene
                            shared: index > 0; picture: index > 0 ? page.picture : null       // one picture, painted once for all four
                            Component.onCompleted: if (index === 0) page.picture = scenery
                            objectName: "tilePreview_" + modelData.key
                            x: 7; y: 7; width: parent.width - 14; height: Math.round(Math.max(130, Math.min(190, width * 0.6)))
                            minScale: 0.15; clip: true; sceneRadius: 9
                            fx: modelData.key === "graph" ? page.hudRel.x : page.places[modelData.key].x
                            fy: modelData.key === "graph" ? page.hudRel.y : page.places[modelData.key].y
                            overlay: ({minimal: tileMin, custom: tileCustom, card: tileCard, graph: tileHud})[modelData.key]
                        }
                        Rectangle {                  // the tick of the picked one
                            anchors.right: parent.right; anchors.rightMargin: 14; y: scene.y + scene.height + 12; width: 20; height: 20; radius: 10; color: Tokens.accent
                            opacity: tile.on ? 1 : 0; scale: tile.on ? 1 : 0.4
                            Behavior on opacity { NumberAnimation { duration: Motion.ms(160) } }
                            Behavior on scale { NumberAnimation { duration: Motion.ms(140); easing.type: Easing.OutCubic } }
                            Icon { anchors.centerIn: parent; name: "check"; size: 12; stroke: 3; color: Tokens.accentText }
                        }
                        Text { x: 14; y: scene.y + scene.height + 9; text: Tr.t(modelData.title); color: tile.on ? Tokens.accent : Tokens.text
                               font.family: Tokens.font; font.pointSize: 10; font.weight: Font.DemiBold }
                        Note { x: 14; y: scene.y + scene.height + 30; width: parent.width - 28; text: Tr.t(modelData.note) + (modelData.key === "custom" && page.s.layout !== "v" ? " " + Tr.t("In the game it is one line.") : ""); maximumLineCount: 2; elide: Text.ElideRight }
                        FocusRing { gap: 2; radius: 16 }
                        MouseArea { id: tma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: tile.pick() }
                    }
                }
            }

            Item { width: 1; height: 2 }
            Step { n: 2; text: Tr.t("Set up: ") + page.lookName; side: Tr.t("Every change shows on the card above.") }
            Item {
                id: work
                width: parent.width; height: Math.max(one.height, page.wide ? two.height : one.height + 14 + two.height)
                readonly property real w: page.wide ? (width - 14) / 2 : width
                property real lift: 0
                transform: Translate { y: work.lift }
                ParallelAnimation {              // the new settings rise softly into their place
                    id: swapIn
                    onStarted: if (!Motion.still) { work.opacity = 0; work.lift = 14 }
                    // (a short rest first: the picture with the new cards is drawn while they are still out of sight)
                    SequentialAnimation {
                        PauseAnimation { duration: Motion.ms(50) }
                        ParallelAnimation {
                            NumberAnimation { target: work; property: "opacity"; to: 1; duration: Motion.ms(220); easing.type: Easing.OutCubic }
                            NumberAnimation { target: work; property: "lift"; to: 0; duration: Motion.ms(300); easing.type: Easing.OutCubic }
                        }
                    }
                }
                SequentialAnimation {            // the old ones out, then the change; a second click on the way starts the wait again
                    id: fadeOut
                    NumberAnimation { target: work; property: "opacity"; to: 0; duration: Motion.ms(110); easing.type: Easing.OutQuad }
                    PauseAnimation { duration: 40 }        // the card's own movement (130 ms) is over too
                    ScriptAction { script: page.change() }
                }
                Connections { target: page; function onLookChanged() { swapIn.restart() } }

                Column {                             // ---- the first column
                    id: one
                    width: work.w; spacing: 14
                    Part { turn: 0;                           // the smart bar: what it does, and always open or not
                        when: page.look === "minimal"
                        sourceComponent: Card {
                            objectName: "smartBar"
                            width: parent.width; height: sbRows.height
                            Column { id: sbRows; width: parent.width
                                Head { icon: "spark"; title: "A bar that speaks up when it matters"
                                       note: "Most of the time you only see FPS and 1% Low. When a part gets very hot or is completely busy, it opens, shows that part's load and temperature, and closes when all is normal again." }
                                ListRow { title: "Always open"; note: "All four numbers stay on the screen."
                                          ToggleSwitch { checked: page.s.bar_open === true; onToggled: function (v) { backend.setSetting("bar_open", v) } } }
                            }
                        }
                    }
                    Part { turn: 1;                           // the bar: what it shows and in which order
                        when: page.look === "custom" || page.look === "minimal" && page.s.bar_open === true      // the order counts only while all four are shown
                        sourceComponent: Card {
                            objectName: "barShows"
                            width: parent.width; height: showsHead.height + lines.height + 10
                            Head { id: showsHead; icon: "layers"; title: page.look === "minimal" ? "Order when it is open" : "What the overlay shows"
                                   note: page.look === "minimal" ? "The arrows change which number comes first."
                                                                 : "Click a number to show or hide it. The arrows change the order on the overlay." }
                            Item {
                                id: lines
                                y: showsHead.height; width: parent.width
                                property int rev: 0      // a line got higher: the ones below it move
                                readonly property var tops: {
                                    rev; var y = 0, out = {}
                                    for (var i = 0; i < page.order.length; ++i) {
                                        out[page.order[i]] = y
                                        for (var j = 0; j < lineRep.count; ++j) { var it = lineRep.itemAt(j); if (it && it.key === page.order[i]) y += it.height }
                                    }
                                    out.all = y; return out
                                }
                                height: tops.all || 0
                                Timer { id: gliding; interval: 600 }     // the lines glide only after an arrow; else they lay on each other while the page opened
                                Repeater {
                                    id: lineRep
                                    model: backend.groups
                                    onItemAdded: lines.rev++
                                    Item {
                                        id: ln
                                        readonly property string key: modelData.name
                                        readonly property int pos: page.order.indexOf(key)
                                        readonly property var info: page.groupInfo[key] || ["dots", key]
                                        readonly property bool simple: page.look === "minimal"
                                        readonly property bool shows: simple || modelData.items.some(function (x) { return page.s.show[x.key] === true })
                                        readonly property string sample: {
                                            var g = (backend.sampleBars.minimal || ({groups: []})).groups.filter(function (x) { return x.name === ln.key })[0]
                                            return g && g.items.length ? g.items[0].value + (g.items[0].unit || "") : ""
                                        }
                                        objectName: "line_" + key
                                        visible: pos >= 0; width: lines.width; height: simple ? 46 : Math.max(50, gf.height + 18)
                                        onHeightChanged: lines.rev++
                                        y: lines.tops[key] || 0
                                        Behavior on y { enabled: gliding.running; NumberAnimation { duration: Motion.ms(480); easing.type: Easing.OutBack; easing.overshoot: 0.9 } }
                                        Rectangle { x: 16; width: parent.width - 32; height: 1; color: Tokens.line }
                                        Rectangle { x: 16; anchors.verticalCenter: parent.verticalCenter; width: 28; height: 28; radius: 7; color: ln.shows ? Tokens.accentA(0.14) : Tokens.well
                                                    Icon { anchors.centerIn: parent; name: ln.info[0]; color: ln.shows ? Tokens.accent : Tokens.dim } }
                                        Column { x: 54; anchors.verticalCenter: parent.verticalCenter; width: ln.simple ? 200 : 96
                                                 Text { width: parent.width; elide: Text.ElideRight; text: Tr.t(ln.info[1]); color: ln.shows ? Tokens.text : Tokens.sub; font.family: Tokens.font; font.pointSize: 9.2; font.weight: Font.DemiBold }
                                                 Note { visible: !ln.simple; width: parent.width; elide: Text.ElideRight; maximumLineCount: 1; font.pointSize: 7.8; text: Tr.t(ln.shows ? "on the overlay" : "not shown") } }
                                        Text { visible: ln.simple; anchors.right: mv.left; anchors.rightMargin: 16; anchors.verticalCenter: parent.verticalCenter; text: Tr.line(ln.sample); color: Tokens.sub
                                               font.family: Tokens.font; font.pointSize: 9.4; font.weight: Font.DemiBold }
                                        Flow {
                                            id: gf
                                            visible: !ln.simple; x: 156; anchors.verticalCenter: parent.verticalCenter; width: mv.x - x - 10; spacing: 6
                                            Repeater {
                                                model: modelData.items
                                                Row { spacing: 3
                                                    Chip { text: Tr.t(modelData.label); on: page.s.show[modelData.key] === true
                                                           onClicked: {
                                                               if (on && Object.keys(page.s.show).filter(function (k) { return page.s.show[k] }).length < 2) { page.say("One number has to stay."); return }
                                                               backend.setShow(modelData.key, !on)
                                                           } }
                                                    InfoDot { term: Terms.of(modelData.label); anchors.verticalCenter: parent.verticalCenter } }
                                            }
                                        }
                                        Row { id: mv; anchors.right: parent.right; anchors.rightMargin: 16; anchors.verticalCenter: parent.verticalCenter; spacing: 4
                                              Arrow { enabled: ln.pos > 0; onClicked: { gliding.restart(); backend.moveGroup(ln.key, -1) } }
                                              Arrow { down: true; enabled: ln.pos < page.order.length - 1; onClicked: { gliding.restart(); backend.moveGroup(ln.key, 1) } } }
                                    }
                                }
                            }
                        }
                    }
                    Part { turn: 2;                           // the graph overlay: its charts
                        when: page.isGraph
                        sourceComponent: Card {
                            width: parent.width; height: chHead.height + chFlow.height + 18
                            readonly property var items: page.h.hud_items || []
                            id: charts
                            Head { id: chHead; icon: "graph"; title: "Charts"; side: Tr.line(charts.items.length + " " + Tr.t("of") + " " + backend.hudCatalog.length)
                                   note: "Pick as many as you like, even all of them. Charts of the same part stay together, and the part you pick first comes first. FPS and Frame time need an open game." }
                            Flow { id: chFlow; x: 16; y: chHead.height + 4; width: parent.width - 32; spacing: 6
                                   Repeater { model: backend.hudCatalog
                                              Chip { objectName: "chart_" + modelData.key; text: Tr.t(modelData.title); n: charts.items.indexOf(modelData.key) + 1; on: n > 0
                                                     onClicked: { if (on && charts.items.length < 2) { page.say("One chart has to stay."); return } backend.setHudItem(0, modelData.key, !on) } } } }
                        }
                    }
                    Part { turn: 3;
                        when: page.isGraph
                        sourceComponent: Card {
                            width: parent.width; height: gRows.height
                            Column { id: gRows; width: parent.width
                                ListRow { icon: "clock"; title: "How many seconds each graph shows"; noteLines: 3
                                          note: page.h.hud_window === 0 ? "New numbers come 4 times a second. Frame time shows the slowest frame, so you can see each Stutter."
                                                                        : "The last minute. Good for seeing when a game got slower."
                                          Segmented { model: ["6 s", "1 min"]; index: page.h.hud_window === 60 ? 1 : 0
                                                      onPicked: function (i) { backend.setHudSetting(0, "hud_window", i ? 60 : 0) } } }
                                ListRow { icon: "pin"; title: "Position"; note: "Pick a spot. Or, while this window is open, drag the overlay with the mouse."
                                          PosGrid { columns: 3; cells: ["tl", "tc", "tr", "ml", "mc", "mr", "bl", "bc", "br"]; value: page.h.hud_pos || ""; at: page.hudRel
                                                    onPicked: function (v) { backend.setHudSetting(0, "hud_pos", v) } } }
                            }
                        }
                    }
                    Part { turn: 4;                           // the dashboard: place, size, background
                        when: page.look === "card"
                        sourceComponent: Card {
                            width: parent.width; height: dRows.height
                            Column { id: dRows; width: parent.width
                                ListRow { icon: "pin"; title: "Position"; note: "Pick a spot. Or, while this window is open, drag the overlay with the mouse."
                                          PosGrid { columns: 3; cells: ["left", "center", "right", "ml", "mc", "mr", "bl", "bc", "br"]; value: page.s.pos; at: page.place
                                                    onPicked: function (v) { backend.setSetting("pos", v) } } }
                                SliderItem { label: Tr.t("Dashboard size"); unit: "%"; from: 80; to: 160; step: 5; value: page.s.card_size; onMoved: function (v) { backend.setSetting("card_size", v) } }
                                SliderItem { label: Tr.t("Background"); unit: "%"; from: 0; to: 100; step: 5; value: page.s.card_alpha; onMoved: function (v) { backend.setSetting("card_alpha", v) } }
                                Item { width: parent.width; height: dNote.height + 12
                                       Note { id: dNote; x: 16; width: parent.width - 32; text: Tr.t("At 0% only the numbers show, with a soft shadow so you can still read them.") } }
                                ScreenRow {}
                            }
                        }
                    }
                    Part { turn: 5;                           // every game keeps its own overlay, whichever look it has (Settings.PROFILE_KEYS)
                        when: true
                        sourceComponent: Card {
                            id: games
                            readonly property var gp: backend.gameProfile
                            width: parent.width; height: gameCol.height
                            Column { id: gameCol; width: parent.width
                                ListRow { icon: "game"; title: "Settings for each game"
                                          note: !games.gp.on ? "Every game uses the same overlay settings."
                                                : games.gp.game ? Tr.line(Tr.t("Playing now: ") + games.gp.game + Tr.t(". Changes you make now are kept for this game only."))
                                                : "Change the overlay while a game is open, and that game keeps its own settings."
                                          ToggleSwitch { checked: games.gp.on === true; onToggled: function (v) { backend.setSetting("profiles_on", v) } } }
                                Flow {                   // the games that have their own: a click on x, and once more, puts one back
                                    visible: games.gp.on === true && games.gp.games.length > 0; x: 56; width: parent.width - 72; spacing: 6; bottomPadding: 14
                                    Repeater { model: games.gp.games
                                        Rectangle {
                                            id: gmc
                                            property bool ask: false
                                            width: gcRow.width + 20; height: 28; radius: 14; color: ask ? Tokens.tint(Tokens.danger, 0.12) : Tokens.cardHi; border.width: 1; border.color: ask ? Tokens.tint(Tokens.danger, 0.5) : Tokens.line
                                            Row { id: gcRow; anchors.centerIn: parent; spacing: 7
                                                  Text { anchors.verticalCenter: parent.verticalCenter; color: gmc.ask ? Tokens.danger : Tokens.text; font.family: Tokens.font; font.pointSize: 8.4
                                                         text: gmc.ask ? Tr.t("Use the normal settings? Click again") : Tr.line(modelData.name + " · " + Tr.t(modelData.look)) }
                                                  Icon { anchors.verticalCenter: parent.verticalCenter; name: "undo"; size: 12; color: gmc.ask ? Tokens.danger : Tokens.dim } }
                                            Timer { interval: 5000; running: gmc.ask; onTriggered: gmc.ask = false }
                                            activeFocusOnTab: true
                                            function press() { if (ask) backend.forgetGame(modelData.exe); else ask = true }
                                            Keys.onSpacePressed: press()
                                            Keys.onReturnPressed: press()
                                            FocusRing {}
                                            HintArea { text: "Put this game back to the normal overlay settings"; onClicked: gmc.press() }
                                        } }
                                }
                            }
                        }
                    }
                    Part { turn: 6; when: page.fewSettings; sourceComponent: antiCheat }
                }

                Column {                             // ---- the second column
                    id: two
                    x: page.wide ? work.w + 14 : 0; y: page.wide ? 0 : one.height + 14
                    width: work.w; spacing: 14
                    Part { turn: 7;                           // the bar: place and look
                        when: page.look === "minimal" || page.look === "custom"
                        sourceComponent: Card {
                            width: parent.width; height: bRows.height
                            Column { id: bRows; width: parent.width
                                ListRow { objectName: "posRow"; icon: "pin"; title: "Position"; note: "Pick a spot. Or, while this window is open, drag the overlay with the mouse."
                                          PosGrid { columns: 3; cells: ["left", "center", "right", "ml", "mc", "mr", "bl", "bc", "br"]; value: page.s.pos; at: page.place      // dragged: the nearest spot
                                                    onPicked: function (v) { backend.setSetting("pos", v) } } }
                                ListRow { visible: page.look === "custom"; icon: "overlay"; title: "Direction"; note: "Side by side, or one under the other."
                                          Segmented { model: ["Horizontal", "Vertical"]; index: page.s.layout === "v" ? 1 : 0; onPicked: function (i) { backend.setSetting("layout", i === 1 ? "v" : "h") } } }
                                SliderItem { label: Tr.t("Text size"); unit: " pt"; from: 8; to: 18; step: 1; value: page.s.text; onMoved: function (v) { backend.setSetting("text", v) } }
                                SliderItem { label: Tr.t("Background"); unit: "%"; from: 0; to: 100; step: 5; value: page.s.alpha; onMoved: function (v) { backend.setSetting("alpha", v) } }
                                Item { width: parent.width; height: bNote.height + 12
                                       Note { id: bNote; x: 16; width: parent.width - 32; text: Tr.t("At 0% only the numbers show, with a soft shadow so you can still read them.") } }
                                ScreenRow {}
                            }
                        }
                    }
                    Part { turn: 8;                           // the graph overlay: its look
                        when: page.isGraph
                        sourceComponent: Card {
                            width: parent.width; height: lRows.height
                            Column { id: lRows; width: parent.width
                                Head { icon: "spark"; title: "Look" }
                                ListRow { title: "Color"
                                          Row { spacing: 9
                                                Repeater { model: backend.hudThemes
                                                    Rectangle {
                                                        id: th
                                                        readonly property bool on: page.h.hud_theme === modelData.key
                                                        width: 22; height: 22; radius: 11; border.width: modelData.key === "mono" ? 1 : 0; border.color: Tokens.lineStrong
                                                        gradient: Gradient { orientation: Gradient.Horizontal
                                                                             GradientStop { position: 0.15; color: modelData.colors[0] }
                                                                             GradientStop { position: 0.5; color: modelData.colors[1] }
                                                                             GradientStop { position: 0.85; color: modelData.colors[2] } }
                                                        Rectangle { anchors.centerIn: parent; width: 30; height: 30; radius: 15; color: "transparent"; border.width: 2; border.color: Tokens.accent
                                                                    opacity: th.on ? 1 : 0; scale: th.on ? 1 : 0.8
                                                                    Behavior on opacity { NumberAnimation { duration: Motion.ms(160) } }
                                                                    Behavior on scale { NumberAnimation { duration: Motion.ms(260); easing.type: Easing.OutBack } } }
                                                        activeFocusOnTab: true
                                                        Accessible.role: Accessible.RadioButton; Accessible.name: modelData.name
                                                        Keys.onSpacePressed: backend.setHudSetting(0, "hud_theme", modelData.key)
                                                        Keys.onReturnPressed: backend.setHudSetting(0, "hud_theme", modelData.key)
                                                        FocusRing { gap: 6 }
                                                        MouseArea { anchors.fill: parent; anchors.margins: -4; cursorShape: Qt.PointingHandCursor; onClicked: backend.setHudSetting(0, "hud_theme", modelData.key) }
                                                    } } } }
                                ListRow { title: "Size"; Segmented { model: ["Small", "Medium", "Large"]; index: ["s", "m", "l"].indexOf(page.h.hud_size)
                                                                     onPicked: function (i) { backend.setHudSetting(0, "hud_size", ["s", "m", "l"][i]) } } }
                                SliderItem { label: Tr.t("How solid the background is"); unit: "%"; from: 0; to: 100; step: 5; value: page.h.hud_alpha || 0
                                             onMoved: function (v) { backend.setHudSetting(0, "hud_alpha", v) } }
                                ListRow { title: "Motion"; note: "Power saver: one step a second."
                                          Segmented { model: ["Smooth", "Power saver"]; index: page.h.hud_motion === "saver" ? 1 : 0
                                                      onPicked: function (i) { backend.setHudSetting(0, "hud_motion", i === 1 ? "saver" : "smooth") } } }
                                ScreenRow { graph: true }
                            }
                        }
                    }
                    Note { visible: page.isGraph; x: 4; width: parent.width - 8; text: Tr.t("The graphs move together as one piece, and your clicks go to the game.") }
                    Card {                           // readings this PC does not give the overlay, each with its reason
                        id: gaps
                        objectName: "missingRow"
                        readonly property var items: backend.overlayHints.gaps || []
                        visible: items.length > 0; width: parent.width; height: visible ? gapF.height + 24 : 0
                        Flow {
                            id: gapF
                            x: 16; y: 12; width: parent.width - 32; spacing: 8
                            Text { text: Tr.t("Hard to read in games:"); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.4; height: 26; verticalAlignment: Text.AlignVCenter }
                            Repeater { model: gaps.items
                                Rectangle {          // the reading's name, then its "i": one piece each
                                    width: gapRow.width + 18; height: 26; radius: 13; color: Tokens.well
                                    Row { id: gapRow; anchors.centerIn: parent; spacing: 6
                                          Text { text: Tr.t(modelData.t); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.4; font.weight: Font.DemiBold; anchors.verticalCenter: parent.verticalCenter }
                                          WhyDot { kind: modelData.k; missing: true; anchors.verticalCenter: parent.verticalCenter } }
                                } }
                        }
                    }
                    Part { turn: 9; when: !page.isGraph && !page.fewSettings; sourceComponent: antiCheat }
                    Note { x: 4; width: parent.width - 8       // exclusive full screen (FurMark, some games): nothing outside the game can draw there
                           text: Tr.t("The overlay does not show over a game? Choose \"Borderless\" or \"Windowed\" in the game's display settings. A few programs take the whole screen for themselves, and then no window can stand over them.") }
                }
            }
            ConfirmButton { objectName: "overlayReset"; anchors.horizontalCenter: parent.horizontalCenter; small: true; danger: true
                            label: page.isGraph ? "Put the graph settings back" : "Put the overlay settings back"
                            question: Tr.t("Back to how it was at the start?"); onConfirmed: page.isGraph ? backend.resetHud(0) : backend.resetSettings() }
        }
    }
    component ScreenRow: ListRow {               // only with a second screen
        id: scr
        property bool graph: false
        icon: "monitor"; title: "Show on"; visible: backend.screens.length > 1
        Segmented { model: ["Main screen"].concat(backend.screenLabels)
                    index: ["primary"].concat(backend.screens).indexOf(scr.graph ? page.h.hud_monitor : page.s.monitor)
                    onPicked: function (i) { var v = ["primary"].concat(backend.screens)[i]; if (scr.graph) backend.setHudSetting(0, "hud_monitor", v); else backend.setSetting("monitor", v) } }
    }
}
