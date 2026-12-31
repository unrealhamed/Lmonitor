import QtQuick
import QtQuick.Window
import QtQuick.Effects
import Lmonitor
import "components"
import "pages"
import "intro2d"

Window {
    id: win
    // "Text and button size" (Personalize) makes everything bigger or smaller: the content is
    // laid out on a smaller / larger sheet and scaled to the window.
    readonly property real zoom: backend.ui.zoom || 1
    width: 1320; height: 820
    minimumWidth: Math.min(1120 * zoom, Screen.desktopAvailableWidth - 40)
    minimumHeight: Math.min(760 * zoom, Screen.desktopAvailableHeight - 60)
    visible: !backend.startHidden          // started by Windows: tray only
    title: "Lmonitor"
    color: Tokens.bg0

    // The sidebar's groups and their pages (components/NavMenu.qml, 1.42.0: no tabs on the page any more). `label` stays the
    // key other code uses (backend.pageRequested, goTo); `name` is what the sidebar and the page's head call it.
    readonly property bool classicHome: backend.settings.home_style === "classic"
    readonly property var pages: [
        // Your PC / Classic stay 0 / 1: the Home pages are found by index
        {label: "Your PC", src: "yourpc/YourPcPage.qml", group: "home", live: true},
        {label: "Classic", src: "pages/Dashboard.qml", group: "home", live: true},
        {label: "Sessions", src: "pages/SessionsPage.qml", group: "ses", tool: "sessions"},
        {label: "Overlay", name: "Overlay settings", src: "pages/OverlayPage.qml", group: "ovl"},
        {label: "Hardware", name: "Overview", src: "pages/HardwarePage.qml", group: "hw", live: true},
        {label: "Cooling test", name: "PC cooling", src: "pages/CoolingTestPage.qml", group: "hw", tool: "cooling"},
        {label: "PC check", src: "pages/ReportsPage.qml", group: "hw", tool: "reports"},
        {label: "Graphs", name: "Live graphs", src: "pages/GraphsPage.qml", group: "graphs", live: true},
        {label: "Network usage", src: "pages/NetUsagePage.qml", group: "graphs", live: true},
        {label: "Optimizer", src: "pages/OptimizerPage.qml", group: "tools", tool: "opt"},
        {label: "Storage", src: "pages/StoragePage.qml", group: "tools", tool: "storage"},
        {label: "Settings", src: "pages/PersonalizePage.qml", group: "set"},
        {label: "Phone", src: "pages/PhonePage.qml", group: "set"},
        {label: "About", src: "pages/About.qml", group: "set"}
    ]
    readonly property var groups: [
        {key: "home", label: "Home", icon: "home"},
        {key: "ses", label: "Sessions", icon: "game"},
        {key: "ovl", label: "Overlay", icon: "overlay"},
        {key: "hw", label: "Hardware", icon: "chip"},
        {key: "graphs", label: "Graphs", icon: "graph"},
        {key: "tools", label: "Tools", icon: "sliders"}
    ]
    readonly property var footGroup: ({key: "set", label: "Settings", icon: "gear"})
    // 1.41.0: Home is one page - Your PC, or Classic when Settings > Home style says so. The other
    // one is not offered in the sidebar or in the search.
    readonly property int homePage: classicHome ? 1 : 0
    readonly property bool failShown: updBar.failed          // the failed download is said at the bottom of the window
    function groupPages(key) {
        if (key === "home") return [homePage]
        var out = []
        for (var i = 0; i < pages.length; ++i) if (pages[i].group === key) out.push(i)
        return out
    }
    function groupOf(i) { return pages[i] ? pages[i].group : "home" }
    property var lastIn: ({})                // the page each group opened last
    function indexOfLabel(name) {
        var alias = {"Home": classicHome ? "Classic" : "Your PC", "Personalize": "Settings",
                     "Graph overlay": "Overlay"}       // its settings are on the Overlay page
        name = alias[name] || name
        for (var i = 0; i < pages.length; ++i) if (pages[i].label === name) return i
        return -1
    }
    // 1.45.0: made small beside the core, the window ends (qt/app.py); opened again it is back on the same page, scrolled the same
    readonly property int backPage: backend.back.page ? indexOfLabel(backend.back.page) : -1
    property int page: backPage >= 0 ? backPage : classicHome ? 1 : 0
    function leaving() { return JSON.stringify(Object.assign(place(), {page: pages[page].label, hist: hist})) }
    // Back (the button, Alt + Left, the mouse's back button): the places before, {page, y, keep}. 1.42.0: a page
    // comes back scrolled where it was left (`scroller`) and with what it wants to keep (`keep` / `restore`).
    property var hist: backPage >= 0 && backend.back.hist ? backend.back.hist : []
    property int dir: 1                      // where the new page lies in the sidebar: under (1) or above (-1) the last one
    function show(i, back) {
        if (i < 0 || i === page) return
        dir = i > page ? 1 : -1
        if (!back) { returning = null; var h = hist.slice(); h.push(place()); if (h.length > 40) h.shift(); hist = h }
        page = i
        var l = Object.assign({}, lastIn); l[groupOf(i)] = i; lastIn = l
    }
    function groupPage(key) { return key === "home" ? homePage : lastIn[key] !== undefined ? lastIn[key] : groupPages(key)[0] }
    function openGroup(key) { show(groupPage(key), false) }
    // The pointer rests on a page's name: its files are read meanwhile, beside the window's own thread, so its first opening does
    // not hold the window (1.44.0: PC cooling 0.24 s -> 0.06 s). A page nobody points at costs nothing.
    property var _warm: ({})
    function warm(i) {
        if (i < 0 || i === page) return
        if (_warm[i] === undefined) _warm[i] = Qt.createComponent(pages[i].src, Component.Asynchronous, win)
        if (pages[i].group === "tools") { tools.ahead("opt"); tools.ahead("storage") }      // (both: from one of them the other is a click away)
    }
    function goBack() {
        if (covered) return closeTop()                              // a box over the page: only that one closes
        if (partOpen && !partDirect) return closeTop()              // an opened part of the drawing first
        if (innerOpen) { content.item.innerBack(); return true }    // a step inside the page (the cooling test's result)
        if (!hist.length) return closeTop()
        var h = hist.slice(); var was = h.pop(); hist = h
        returning = was                                             // (taken by the page when it is there)
        show(was.page, true)
        return true
    }
    function place() {
        var it = content.item
        return {page: page, y: it && it.scroller ? it.scroller.contentY : 0, keep: it && it.keep ? it.keep() : null}
    }
    property var returning: backPage >= 0 ? backend.back : null
    Timer {                                  // the content can come a moment later: until it is long enough (or the user scrolls)
        id: scrollBack
        property real y: 0; property real last: 0; property int tries: 0
        interval: 40; repeat: true
        function begin(to) { y = to; last = 0; tries = 0; if (to > 0) { step(); restart() } else stop() }
        function step() {
            var f = content.item ? content.item.scroller : null
            if (!f || f.moving || Math.abs(f.contentY - last) > 1) { stop(); return }
            f.contentY = last = Math.max(0, Math.min(y, f.contentHeight - f.height))
            if (++tries > 50 || (last >= y - 1 && tries > 5)) stop()
        }
        onTriggered: step()
    }
    // the keyboard (1.42.0): Tab stays inside a box that covers the page, and the page scrolls to the button it reaches
    property Item lastFocus: null
    function inside(it, box) { for (; it; it = it.parent) if (it === box) return true; return false }
    property real pressedAt: 0               // the last click: what it moves the keyboard to gets no focus line (FocusRing)
    onActiveFocusItemChanged: {
        var it = activeFocusItem
        Motion.keys = Date.now() - pressedAt > 350
        if (!it || !it.activeFocusOnTab) { lastFocus = it; return }
        if (covered && (must.visible ? !inside(it, must) : inside(it, stage))) {
            if (tourOpen && !must.visible) { tourLoader.item.takeKeys(); return }
            var box = must.visible ? must : palette.open ? palette : shareSid >= 0 ? shareLoader : why.visible ? why : errReport.visible ? errReport : null
            var to = box ? box.nextItemInFocusChain(true) : null
            if (to && inside(to, box)) to.forceActiveFocus()
            else if (lastFocus && lastFocus !== it) lastFocus.forceActiveFocus()
            return
        }
        lastFocus = it
        var f = content.item ? content.item.scroller : null
        if (!f || !inside(it, f.contentItem)) return
        var y = it.mapToItem(f.contentItem, 0, 0).y, room = 24
        if (y - room < f.contentY) f.contentY = Math.max(0, y - room)
        else if (y + it.height + room > f.contentY + f.height) f.contentY = Math.min(Math.max(0, f.contentHeight - f.height), y + it.height + room - f.height)
    }
    // what lies over the page, and closing it: the same for Back and Esc (Esc never leaves a page)
    readonly property bool blocked: introOn || tourOpen || backend.update.mandatory === true      // they have buttons of their own
    readonly property bool covered: blocked || palette.open || why.visible || shareSid >= 0 || errReport.visible
    readonly property bool building: content.status === Loader.Loading       // qt/app.py: the first page is still being built
    readonly property bool onOverlay: pages[page].label === "Overlay"
    readonly property bool partOpen: !!content.item && content.item.objectName === "ypPage" && content.item.openPart !== ""
    readonly property bool innerOpen: !!content.item && content.item.inner === true
    property bool partDirect: false          // opened from another page ("Show on the map"): Back returns there
    function closeTop() {
        if (blocked) return false
        if (palette.open) palette.close()
        else if (why.visible) why.close()
        else if (shareSid >= 0) shareSid = -1
        else if (errReport.visible) errReport.close()
        else if (partOpen) content.item.close()
        else return false
        return true
    }
    Connections { target: content.item; ignoreUnknownSignals: true
                  function onOpenPartChanged() { if (content.item && content.item.openPart === "") win.partDirect = false } }
    Connections { target: backend; function onPageRequested(name) { win.goTo(name) } }
    function goTo(name) { show(indexOfLabel(name), false) }
    property real testWanted: 0              // a saved cooling test to open with its page (PC check)
    function openTest(w) { testWanted = w; goTo("Cooling test") }
    function openSession(id) { tools.sessionWanted(id); goTo("Sessions") }      // Back returns to the page it came from
    // Hardware > a part: Your PC opens with that part (once its drawing is ready)
    property string wantPart: ""
    function openPart(part) { var from = page; wantPart = part; show(0, false); partDirect = from !== 0; partTimer.tries = 0; partTimer.restart() }
    Timer { id: partTimer; property int tries: 0; interval: 250; repeat: true
            onTriggered: {
                var it = content.item
                tries++
                if (it && it.objectName === "ypPage" && typeof it.open === "function" && it.sceneReady === true) {
                    stop(); it.open(win.wantPart, -1, -1); win.wantPart = ""
                } else if (tries > 40) { stop(); win.wantPart = "" }
            } }
    // 1.42.0: "Alt+Left" only once: with StandardKey.Back beside it the key was there twice, and Qt then runs neither
    Shortcut { sequence: "Alt+Left"; onActivated: win.goBack() }
    Shortcut { sequence: "Back"; onActivated: win.goBack() }
    Shortcut { sequence: "Escape"; enabled: !win.blocked && (win.covered || win.partOpen); onActivated: win.closeTop() }
    Shortcut { sequence: "Ctrl+K"; enabled: !win.blocked; onActivated: palette.toggle() }
    Shortcut { sequence: "Ctrl+F"; enabled: win.free("Ctrl+F"); onActivated: palette.toggle() }
    // 1.43.0: the few keys people know from the browser. Not when the user made one of them the overlay's key: that one wins.
    readonly property string ovKey: backend.settings.overlay_key || "F9"
    function free(key) { return !blocked && key !== ovKey }
    Shortcut { sequences: ["Ctrl+=", "Ctrl++"]; enabled: win.free("Ctrl+=") && win.free("Ctrl+Num +"); onActivated: win.resizeText(1) }
    Shortcut { sequence: "Ctrl+-"; enabled: win.free("Ctrl+-") && win.free("Ctrl+Num -"); onActivated: win.resizeText(-1) }
    Shortcut { sequence: "Ctrl+0"; enabled: win.free("Ctrl+0") && win.free("Ctrl+Num 0"); onActivated: win.resizeText(0) }
    Shortcut { sequence: "F11"; autoRepeat: false; enabled: win.free("F11"); onActivated: win.fullScreen() }
    Shortcut { sequence: "PgDown"; enabled: !win.covered && win.free("Page Down"); onActivated: win.leaf(1) }
    Shortcut { sequence: "PgUp"; enabled: !win.covered && win.free("Page Up"); onActivated: win.leaf(-1) }
    // Settings > "Text and button size", one step at a time; 0 = back to 100 %. Written once the wheel rests: the window is laid out again.
    property int textSize: 0
    function resizeText(way) {
        var l = backend.uiScales, i = l.indexOf(textSize || backend.settings.ui_scale)
        textSize = way === 0 ? 100 : l[Math.max(0, Math.min(l.length - 1, i + way))]
        toast("Text and button size: " + textSize + "%"); textSizeT.restart()
    }
    Timer { id: textSizeT; interval: 160; onTriggered: { if (win.textSize !== backend.settings.ui_scale) backend.setSetting("ui_scale", win.textSize); win.textSize = 0 } }
    property int wasShown: Window.Windowed
    function fullScreen() {
        if (visibility === Window.FullScreen) { backend.leavingFullScreen(wasShown === Window.Maximized); visibility = wasShown; backend.leftFullScreen(); return }
        wasShown = visibility === Window.Maximized ? Window.Maximized : Window.Windowed
        backend.enteringFullScreen()
        visibility = Window.FullScreen
        toast("Press F11 again to leave full screen.")
    }
    function leaf(way) {                     // Page Up / Page Down
        var f = content.item ? content.item.scroller : null
        if (!f || f.contentHeight <= f.height) return
        leafA.stop(); leafA.target = f
        leafA.to = Math.max(0, Math.min(f.contentHeight - f.height, f.contentY + way * f.height * 0.85)); leafA.start()
    }
    NumberAnimation { id: leafA; property: "contentY"; duration: Motion.ms(180); easing.type: Easing.OutCubic }
    onPageChanged: {
        here()
        if (page !== 0) { partTimer.stop(); wantPart = ""; partDirect = false }
        why.close(); hint.owner = null                              // an open explanation belongs to the page that was left
        tools.setPage(pages[page].tool || "")
        content.open()                                              // after its data: the page never starts empty
        backend.setGraphFast(pages[page].live === true)              // 4 readings a second for the live charts
    }

    // Nothing is prepared or animated while the window is hidden or minimized,
    // and the per-frame clock only runs on a page with moving charts.
    readonly property bool shown: visible && visibility !== Window.Minimized && visibility !== Window.Hidden
    onShownChanged: { backend.setUiVisible(shown); here() }
    Binding { target: Tr; property: "lang"; value: backend.settings.language || "en" }
    // a full-screen game in front: no animation at all (the window can't be seen anyway)
    readonly property var liveNow: backend.live || ({})
    onLiveNowChanged: Clock.feed(liveNow)
    Binding { target: Clock; property: "told"; value: backend.dashboard }
    Component.onCompleted: { if (backPage >= 0) tools.setPage(pages[page].tool || ""); backend.pace(screenHz); backend.setGraphFast(pages[page].live === true) }
    Binding { target: Clock; property: "active"; value: win.shown && !backend.covered && win.pages[win.page].live === true }
    // the Your PC home page: its fans, air and heat move only while it is on screen
    // 1.42.0: menus, folds and page changes move only when nothing says no: Lite mode, Animations > Power saver, or
    // animations switched off in Windows
    Binding { target: Motion; property: "still"; value: win.calm || lookSwap.busy }
    readonly property bool calm: backend.settings.ui_solid === true || backend.settings.motion === "saver" || backend.settings.sys_anim === false
    Binding { target: Tokens; property: "solid"; value: backend.settings.ui_solid === true }
    Binding { target: Tokens; property: "brands"; value: backend.brands }          // the makers' colours of this PC's processor and graphics card
    Binding { target: Clock; property: "lowEnd"; value: backend.lowEnd === true }
    Binding { target: Clock; property: "calm"; value: win.calm }
    // 1.44.0: nobody works with this window: another program has the focus and the pointer has not moved over it for 1.5 s
    property bool away: false
    function here() { away = false; if (active) leave.stop(); else leave.restart() }
    onActiveChanged: { if (!active) settled = false; here() }
    Timer { id: leave; interval: 1500; onTriggered: win.away = !win.active }
    // A game still runs behind this window (it was left with Alt+Tab). 1.45.0: Home always rested then, and people took it for frozen. 1.47.0 (user): it
    // moves while the window is the one in front, and rests at once when the game is, without the wait of `away`. It starts at rest, so that
    // the window comes back quickly beside a busy game.
    property bool settled: false
    Timer { interval: 1500; running: win.active && win.shown && !win.settled; onTriggered: win.settled = true }
    readonly property bool beside: Clock.dash.ready === true ? Clock.dash.now.recording === true : backPage >= 0
    Binding { target: Clock; property: "away"; value: win.away || win.beside && win.page === 0 && !(win.active && win.settled) }
    onAwayChanged: backend.setAway(away)
    Connections { target: backend; function onTouched() { win.here() } }
    // one step for every movement of the program (qt/pace.py)
    readonly property real screenHz: backend.screenHz[backend.screens.indexOf(win.Screen.name)] || 60
    onScreenHzChanged: backend.pace(screenHz)
    Connections { target: Clock; function onLowEndChanged() { backend.pace(win.screenHz) } }
    Binding { target: Motion; property: "active"
              value: win.shown && !backend.covered && win.page === 0 }

    // Persian: the whole window is drawn mirrored (sidebar on the right, rows from the
    // right); every Text turns itself back (components/Text.qml), charts keep time
    // running left to right.
    // ---- the launch intro (intro2d/Intro2D.qml): over the window while the app loads behind it;
    // Home waits with its own entrance until the handoff (introHolding)
    readonly property var introPlan: backend.introPlan
    property bool introOn: introPlan.mode === "full" || introPlan.mode === "short"
    readonly property bool gaming: !!(Clock.dash && Clock.dash.now && Clock.dash.now.game)
    property bool introHolding: introOn
    property real sideIn: introOn ? 0 : 1           // the sidebar slides in at the handoff
    NumberAnimation { id: sideAnim; target: win; property: "sideIn"; from: 0; to: 1; duration: Motion.ms(650)
                      easing.type: Easing.BezierSpline; easing.bezierCurve: [0.2, 0.85, 0.25, 1, 1, 1] }
    function introHandoff() {
        introHolding = false
        sideAnim.restart()
        if (content.item && content.item.handoffEntrance) content.item.handoffEntrance()
    }

    Item {
    id: stage
    HoverHandler {                      // the pointer moves: somebody is here (`away`). Qt tells its place with every picture, also when it rests
        property point was: Qt.point(-1, -1)
        onPointChanged: { var p = point.position; if (p.x === was.x && p.y === was.y) return; was = Qt.point(p.x, p.y); win.here() }
    }
    opacity: win.introCover ? 0 : 1
    width: win.width / win.zoom; height: win.height / win.zoom
    // the window goes out of focus (blurred) behind the share box; not with the
    // software renderer, which cannot draw effects
    property real blurAmount: win.shareSid >= 0 ? 1 : 0
    Behavior on blurAmount { NumberAnimation { duration: Motion.ms(260) } }
    layer.enabled: blurAmount > 0 && !Tokens.solid && GraphicsInfo.api !== GraphicsInfo.Software
    layer.effect: MultiEffect { blurEnabled: true; blurMax: 40; blur: stage.blurAmount }
    transform: [Scale { origin.x: stage.width / 2; xScale: Tr.rtl ? -1 : 1 },
                Scale { xScale: win.zoom; yScale: win.zoom }]

    Rectangle { anchors.fill: parent; color: Tokens.bg0 }
    Wallpaper { anchors.fill: parent }        // still soft colors behind the glass (drawn once)

    NavMenu {                           // the sidebar: a floating glass panel, as tall as its content
        id: side
        z: 5
        transform: Translate { x: -(side.width + 24) * (1 - win.sideIn) }
        x: 12; y: 12; maxHeight: parent.height - 24
        app: win; flyHome: stage
        narrow: stage.width < 1200
        onSearch: palette.toggle()
    }

    Item {                              // the page's head: Back, then where you are: group > page
        id: toolbar
        opacity: win.sideIn                  // after the start animation it comes in with the sidebar
        x: side.x + (side.narrow ? 70 : 228) + 28; y: 12
        width: parent.width - x - 28; height: 50; z: 3
        Rectangle {
            id: backBtn
            visible: win.hist.length > 0 || win.innerOpen
            width: visible ? 40 : 0; height: 40; radius: 12
            anchors.verticalCenter: parent.verticalCenter
            color: backMa.containsMouse ? Tokens.accentA(0.26) : Tokens.accentA(0.15)
            border.width: 1; border.color: Tokens.accentA(0.45)
            activeFocusOnTab: visible
            Accessible.role: Accessible.Button; Accessible.name: Tr.t("Back")
            Keys.onSpacePressed: win.goBack()
            Keys.onReturnPressed: win.goBack()
            FocusRing {}
            Icon { anchors.centerIn: parent; name: "back"; size: 24; stroke: 3; color: Tokens.accent }
            MouseArea { id: backMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                        onClicked: win.goBack() }
        }
        Item {                          // the old name leaves and the new one comes, in the direction you go in the sidebar
            id: crumbs
            x: backBtn.width + (backBtn.visible ? 12 : 0); width: Math.max(60, parent.width - x - pageActs.width - 20); height: parent.height; clip: true
            property int turn: 0
            readonly property int page: win.page
            function info(i) {
                var p = win.pages[i], g = win.groups.filter(function (x) { return x.key === p.group })[0] || win.footGroup
                var alone = p.group === "home" || win.groupPages(p.group).length < 2 && p.group !== "ovl" || p.label === "Settings"
                return {key: p.group, parent: alone ? "" : g.label, name: p.group === "home" ? "Home" : alone ? g.label : p.name || p.label}
            }
            onPageChanged: { var a = turn ? c1 : c0, b = turn ? c0 : c1; b.d = info(page); turn = 1 - turn; a.leave(-win.dir); b.enter(win.dir) }
            component Crumb: Row {
                id: cr
                property var d: ({key: "", parent: "", name: ""})
                property real dy: 0
                spacing: 9; visible: opacity > 0; y: (parent.height - height) / 2 - (subT.visible ? 9 : 0) + dy
                function enter(s) { go.stop(); dy = Motion.still ? 0 : 28 * s; opacity = Motion.still ? 1 : 0; go.toY = 0; go.toO = 1; go.restart() }
                function leave(s) { go.stop(); go.toY = 28 * s; go.toO = 0; if (Motion.still) opacity = 0; else go.restart() }
                ParallelAnimation { id: go
                    property real toY: 0; property real toO: 1
                    NumberAnimation { target: cr; property: "dy"; to: go.toY; duration: Motion.ms(450); easing.type: Easing.OutExpo }
                    NumberAnimation { target: cr; property: "opacity"; to: go.toO; duration: Motion.ms(go.toO ? 300 : 200) } }
                Text { id: up; visible: cr.d.parent !== ""; anchors.baseline: nm.baseline; text: Tr.t(cr.d.parent); color: upMa.containsMouse ? Tokens.accent : Tokens.sub
                       font.family: Tokens.fontDisplay; font.pixelSize: 15; font.weight: Font.DemiBold
                       MouseArea { id: upMa; anchors.fill: parent; anchors.margins: -6; enabled: up.visible; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                   onClicked: if (!side.narrow) side.openKey = cr.d.key } }
                Icon { visible: up.visible; name: "chev"; size: 14; color: Tokens.dim; anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: 2 }
                Text { id: nm; text: Tr.t(cr.d.name); color: Tokens.text; font.family: Tokens.fontDisplay; font.pixelSize: 23; font.weight: Font.Bold }
            }
            Crumb { id: c0; objectName: "crumb"; Component.onCompleted: d = crumbs.info(win.page) }
            Crumb { id: c1; opacity: 0 }
            Text {                      // a short line under the name (the page's `subtitle`)
                id: subT
                visible: text !== ""; x: 0; y: parent.height / 2 + 6
                text: content.item && content.item.subtitle ? content.item.subtitle : ""
                color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.9
            }
        }
    }
    Loader {                            // a small capsule beside the page's name (its `tag`, 1.43.0)
        z: 4
        readonly property Item nameNow: crumbs.turn ? c1 : c0
        x: toolbar.x + crumbs.x + nameNow.width + 16; y: toolbar.y + (toolbar.height - height) / 2
        visible: x + width < pageActs.x - 8
        sourceComponent: content.item && content.item.tag ? content.item.tag : null
    }
    Loader {                            // the page's own controls, on the title's line (its `acts`)
        id: pageActs
        z: 4
        x: toolbar.x + toolbar.width - width; y: toolbar.y + (toolbar.height - height) / 2
        sourceComponent: content.item && content.item.acts ? content.item.acts : null
    }
    MouseArea {                         // the mouse's back button
        anchors.fill: parent; acceptedButtons: Qt.BackButton; z: -1
        onClicked: win.goBack()
    }

    Item {                              // the page scrolls inside this; a little wider, for the panels' shadows
    id: pageArea
    clip: true
    x: toolbar.x - 16; y: toolbar.y + toolbar.height
    width: toolbar.width + 32
    height: parent.height - y - (updBar.visible ? updBar.height + 24 : updLoad.visible ? updLoad.height + 24 : 0)    // the last rows stay above the bar
    // The page on screen. Each page is built when it opens and leaves with the next one, except Sessions: the largest one is
    // built once, in small steps while nobody waits for it, and stays (1.42.0: its first opening stopped the window for 0.2 s).
    Item {
        id: content
        property bool kept: false            // the page on screen is the one that stays
        readonly property Item item: kept ? stay.item : once.item
        readonly property int status: kept ? stay.status : once.status
        // 1.45.0: the window comes back with its sidebar at once and the page follows in small steps (qt/app.py `piecewise`): built in one
        // go, the window was there only after the last piece of Home
        property bool begun: false
        function open() {
            var p = win.pages[win.page]
            once.asynchronous = !begun && win.backPage >= 0 && !win.introOn; begun = true
            if (once.item && once.item.leaving) once.item.leaving()
            if (p.label === "Sessions" && stay.status === Loader.Loading) stay.asynchronous = false      // wanted now: the rest at once
            kept = p.label === "Sessions" && stay.status === Loader.Ready
            if (!kept) { once.source = p.src; return }
            once.source = ""
            stay.item.enter(); came()
        }
        Component.onCompleted: open()
        Loader { id: once; anchors.fill: parent; onLoaded: content.came() }
        Loader { id: stay; anchors.fill: parent; visible: content.kept; asynchronous: true; active: false; source: "pages/SessionsPage.qml" }
        Timer { interval: 700; running: win.visible && !win.introHolding && !stay.active && !win.beside && content.status === Loader.Ready     // (1.45.0: not while a game runs beside it)
                onTriggered: stay.active = true }
        // a page grows with the window up to 1560 wide (1.41.1: was 1120 - a wide window kept a third of it empty),
        // in the middle; pages lay out in more columns when wide. The drawing of the PC takes all.
        width: win.page === 0 ? toolbar.width : Math.min(1560, toolbar.width)
        property real dy: 0                  // a new page comes in a little from where it lies in the sidebar
        x: (parent.width - width) / 2; y: 8 + dy; height: parent.height - 8 - (win.page === 0 ? 14 : 0)
        opacity: 0
        function came() {
            once.asynchronous = false
            fadeIn.stop()
            if (Motion.still || win.introHolding) { opacity = 0; settle.stop(); fadeIn.start() }
            else { opacity = 0.01; dy = 14 * win.dir; settle.restart() }
            var was = win.returning; win.returning = null
            if (was && was.keep && item.restore) item.restore(was.keep)
            scrollBack.begin(was ? was.y : 0)
            if (win.testWanted > 0 && item.openSaved && !item.running) item.openSaved(win.testWanted)
            win.testWanted = 0
        }
        // A new page's first pictures take long (its texts and lines are laid out): a movement begun meanwhile jumps over its first
        // steps. It is drawn unseen (0.01: with 0 it would not be drawn at all) and comes in after the first quick picture (1.44.0).
        FrameAnimation { id: settle
            onTriggered: if ((currentFrame > 1 && frameTime < (backend.lowEnd ? 0.045 : 0.026)) || elapsedTime > 0.25) { stop(); fadeIn.restart() } }
        ParallelAnimation { id: fadeIn
            NumberAnimation { target: content; property: "opacity"; from: 0; to: 1; duration: Motion.ms(Motion.reduced ? 0 : 260); easing.type: Easing.OutCubic }
            NumberAnimation { target: content; property: "dy"; from: Motion.still || win.introHolding ? 0 : 14 * win.dir; to: 0; duration: Motion.ms(420); easing.type: Easing.OutExpo } }
    }
    }
    // A new version: shown on every page until installed or "Later" (comes back for the
    // next version, or after a restart).
    property string laterVersion: ""
    property bool laterFail: false
    Rectangle {
        id: updBar
        readonly property bool on: backend.update.mandatory !== true && backend.update.state === "available" && backend.update.version !== stage.laterVersion
        // a download that failed: say so here too, with a way to try it again
        readonly property bool failed: backend.update.mandatory !== true && backend.update.state === "error" && backend.update.download === true && !stage.laterFail
        Connections { target: backend; function onUpdateChanged() { if (backend.update.state === "downloading") stage.laterFail = false } }
        visible: on || failed
        z: 10
        x: toolbar.x; y: stage.height - height - 16
        width: toolbar.width; height: 56 + updLink.height + (updLink.visible ? 10 : 0); radius: Tokens.radius; color: "transparent"
        Glass { anchors.fill: parent; radius: parent.radius; fill: Tokens.menu; line: Tokens.accentA(0.6) }
        GetFromGitHub { id: updLink; x: 12; y: 54; width: parent.width - 24; open: updBar.failed }
        Rectangle { x: 18; y: 23; width: 10; height: 10; radius: 5; color: Tokens.accent }
        Text { x: 40; y: 28 - height / 2; width: parent.width - 330; elide: Text.ElideRight
               text: updBar.failed ? Tr.t("The download did not work. Your current version is still there.") : Tr.line(Tr.t("A new version is available: ") + (backend.update.version || ""))
               color: Tokens.text; font.family: Tokens.font; font.pixelSize: 14; font.bold: true }
        Row {
            anchors.right: parent.right; anchors.rightMargin: 10; y: 13; spacing: 8
            Pill { primary: true; label: Tr.t(updBar.failed ? "Try again" : "Install now"); onClicked: backend.installUpdate() }
            Pill { label: Tr.t("Later"); onClicked: { if (updBar.failed) stage.laterFail = true; else stage.laterVersion = backend.update.version } }
        }
    }
    Rectangle {                              // while it downloads (1.31.2: the real progress, size and speed)
        id: updLoad
        visible: !backend.update.mandatory && ["downloading", "ready"].indexOf(backend.update.state) >= 0
        z: 10; x: toolbar.x; y: stage.height - height - 16
        width: toolbar.width; height: upg.implicitHeight + 32; radius: Tokens.radius; color: "transparent"
        Glass { anchors.fill: parent; radius: parent.radius; fill: Tokens.menu; line: Tokens.accentA(0.6) }
        UpdateProgress { id: upg; x: 22; y: 16; width: parent.width - 44; u: backend.update; visible: parent.visible; live: win.shown && !win.away && !backend.covered }
    }
    Card {                                  // shown instead of a blank page when a page cannot load
        visible: content.status === Loader.Error
        x: toolbar.x; y: pageArea.y + 20; width: Math.min(toolbar.width, 820); height: Math.min(pageArea.height - 40, 420)
        Text { x: 20; y: 16; text: Tr.t("This page could not be loaded"); color: Tokens.danger
               font.family: Tokens.font; font.pixelSize: 18; font.bold: true }
        Text { x: 20; y: 50; width: parent.width - 40; height: parent.height - 66; wrapMode: Text.WrapAnywhere
               elide: Text.ElideRight; color: Tokens.sub; text: backend.qmlErrors || Tr.t("Details are in the console window.")
               font.family: "Consolas"; font.pixelSize: 11 }
    }
    }
    // 1.42.0: one short line at the top after a switch did more than it says ("Bar is on. Dashboard is off ...")
    function toast(text) { toastBox.text = text; toastBox.on = true; toastTimer.restart() }
    Timer { id: toastTimer; interval: 1600 + 30 * toastBox.text.length; onTriggered: toastBox.on = false }
    Item {
        id: toastBox
        property string text: ""
        property bool on: false
        property real k: on ? 1 : 0
        Behavior on k { NumberAnimation { duration: Motion.ms(toastBox.on ? 380 : 200); easing.type: toastBox.on ? Easing.OutBack : Easing.OutCubic } }
        z: 58; visible: k > 0; opacity: Math.min(1, k); scale: win.zoom; transformOrigin: Item.Top
        width: toastT.implicitWidth + 34; height: 38; x: (win.width - width) / 2; y: 4 + 14 * k
        Repeater { model: Tokens.solid ? 0 : 5
                   Rectangle { readonly property int g: 2 * index + 1; x: -g; y: 3 - index; width: toastBox.width + 2 * g; height: toastBox.height + 2 * g; radius: 12 + g; color: "transparent"
                               border.width: 2; border.color: Qt.rgba(0, 0, 0, (Tokens.light ? 0.05 : 0.17) * (1 - index / 5)) } }
        Glass { anchors.fill: parent; radius: 12; fill: Tokens.menu; line: Tokens.lineStrong }
        Text { id: toastT; objectName: "toast"; anchors.centerIn: parent; text: Tr.t(toastBox.text); color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.3; font.weight: Font.DemiBold }
    }
    Item {                              // over everything, takes nothing: it only sees that the mouse was pressed
        anchors.fill: parent; z: 999
        PointHandler { acceptedButtons: Qt.AllButtons; onActiveChanged: { win.pressedAt = Date.now(); if (active) Motion.keys = false } }
        WheelHandler {                  // Ctrl + the wheel: text size, like in a browser; without Ctrl the page scrolls as always
            acceptedModifiers: Qt.ControlModifier; enabled: !win.blocked; target: null
            property real turned: 0     // a touchpad sends small pieces: one step for each notch (120)
            onWheel: function (e) {
                turned += e.angleDelta.y
                if (Math.abs(turned) >= 120) { win.resizeText(turned > 0 ? 1 : -1); turned = 0 }
                e.accepted = true
            }
        }
    }
    // 1.41.0: why a reading shows "--" (components/WhyDot.qml opens it), above every page
    function explainMissing(kind, item) {
        var p = item.mapToItem(why, item.width / 2, 0)
        why.at = Qt.point(p.x, p.y); why.term = null; why.kind = kind
    }
    // 1.42.0: what a word means (components/InfoDot.qml), in the same box
    function explainTerm(title, text, item) {
        var p = item.mapToItem(why, item.width / 2, 0)
        hint.owner = null
        why.at = Qt.point(p.x, p.y); why.kind = ""; why.term = [title, text]
    }
    // 1.42.0: the hint of the item under the mouse (components/HintArea.qml)
    function showHint(text, item) {
        if (why.visible) return
        for (var q = win.shareSid >= 0 ? item : null; q; q = q.parent) if (q === stage) return       // the page lies behind the share box
        var a = item.mapToItem(hint, 0, 0), b = item.mapToItem(hint, item.width, item.height)       // mirrored in Persian
        hint.at = Qt.rect(Math.min(a.x, b.x), Math.min(a.y, b.y), Math.abs(b.x - a.x), Math.abs(b.y - a.y))
        hint.text = text; hint.owner = item
    }
    function hideHint(item) { if (hint.owner === item) hint.owner = null }
    HintBox {
        id: hint
        z: 57
        width: win.width / win.zoom; height: win.height / win.zoom
        transform: Scale { xScale: win.zoom; yScale: win.zoom }
    }
    WhyBox {
        id: why
        z: 55
        width: win.width / win.zoom; height: win.height / win.zoom
        transform: Scale { xScale: win.zoom; yScale: win.zoom }
    }
    // 1.41.0: share a game session as a picture (components/ShareDialog.qml)
    property int shareSid: -1                    // the session being shared (-1: the share box is closed)
    function openShare(sid) { hint.owner = null; shareCool = 0; shareSid = sid }
    property real shareCool: 0                  // 1.41.1: or a cooling test (its "when")
    function openCoolShare(when) { hint.owner = null; shareCool = when; shareSid = 0 }
    Connections { target: Clock; function onDashChanged() { if (Clock.dash.err_new === true) errReport.active = true } }
    Loader {                                    // 1.41.0: a new error can be reported (never by itself). 1.45.0: made with the first one, not at every start
        id: errReport
        z: 54; active: false
        visible: item !== null && win.shown && !win.introOn && !win.tourOpen && (item.offered || item.reading)
        function close() { if (item) item.close() }
        sourceComponent: ErrorReport {}
        width: win.width / win.zoom; height: win.height / win.zoom
        transform: Scale { xScale: win.zoom; yScale: win.zoom }
    }
    Loader {                                    // built only while it is open (1.41.0: no cost on Home)
        id: shareLoader
        z: 56
        active: win.shareSid >= 0
        width: win.width / win.zoom; height: win.height / win.zoom
        transform: Scale { xScale: win.zoom; yScale: win.zoom }
        sourceComponent: ShareDialog {
            sid: win.shareSid; cool: win.shareCool
            onSidChanged: if (sid < 0) win.shareSid = -1
        }
    }
    SearchPalette {                          // Ctrl+K: go to any page by name
        id: palette
        z: 60
        width: win.width / win.zoom; height: win.height / win.zoom
        transform: Scale { xScale: win.zoom; yScale: win.zoom }
        pages: win.pages
        hidden: [1 - win.homePage]
        onPicked: function (i) { win.show(i, false) }
    }
    // the startup intro (intro2d/Intro2D.qml): plain 2D items, light enough for weak PCs
    Loader {
        id: intro2dLoader
        active: win.introOn
        anchors.fill: parent
        z: 100
        sourceComponent: Intro2D {
            plan: win.introPlan
            hw: backend.hardwareLayout
            live: Clock.dash && Clock.dash.yp ? Clock.dash.yp : null
            shown: win.shown
            targetRect: function () { var it = content.item; return it && it.schematicRect ? it.schematicRect() : null }
            appReady: content.status === Loader.Ready && !!Clock.dash && Clock.dash.ready === true
            onAppEntrance: win.introHandoff()
            onIntroDone: { backend.introPlayed(win.introPlan.mode); win.introOn = false }
            Component.onCompleted: forceActiveFocus()
        }
    }
    // while an intro covers the whole window the app behind it is not drawn at all (it is still
    // laid out, so the intro can find Home's stage)
    readonly property bool introCover: intro2dLoader.item !== null && intro2dLoader.item.covering === true
    // a mandatory update (1.28.1): above everything, nothing behind it can be used
    Loader {                                    // 1.45.0: made when there is one
        id: must; z: 300
        active: backend.update.mandatory === true; visible: item !== null; focus: visible
        width: win.width / win.zoom; height: win.height / win.zoom
        transform: Scale { xScale: win.zoom; yScale: win.zoom }
        sourceComponent: MandatoryUpdate { u: backend.update; live: win.shown && !win.away && !backend.covered }
    }
    // closing the window while a mandatory update waits closes Lmonitor (not just to the tray)
    onClosing: function (close) { if (backend.update.mandatory === true) backend.quitApp() }
    // light / dark and the accent: every colour changes together, under a still picture of the window
    LookSwap {
        id: lookSwap
        z: 53; width: stage.width; height: stage.height; transform: stage.transform
        stage: stage; colors: backend.ui; calm: win.calm; fresh: !win.shown || win.introCover || content.status !== Loader.Ready
    }
    // ---- the guided tour (components/Tour.qml, 1.42.0): the welcome of a new install, "What's new" after an update.
    // It never comes by itself in the tray, under the intro, or while a game runs: it waits for the window.
    property var tourNews: backend.whatsNew      // {version, items} not seen yet
    readonly property bool tourWaits: backend.onboardPending || !!tourNews.items
    readonly property bool tourMay: shown && !introHolding && !covered && !gaming && !backend.covered && content.status === Loader.Ready
                                    && !!Clock.dash && Clock.dash.ready === true
    readonly property bool tourOpen: tourLoader.active
    readonly property bool tourReady: content.status === Loader.Ready && content.opacity > 0.3
    readonly property Item pageScroller: content.item && content.item.scroller ? content.item.scroller : null
    property string tourKind: ""
    property var tourInfo: ({})
    property bool tourAuto: false                // it came by itself
    property var tourFrom: null                  // where the person was: the tour goes back there and leaves no trace in Back
    Timer { interval: 900; running: win.tourMay && win.tourWaits && !win.tourOpen; onTriggered: win.openTour(win.tourNews.items ? "news" : "welcome", win.tourNews, true) }
    onGamingChanged: if (gaming && tourOpen && tourAuto) tourLoader.item.end("wait")
    readonly property bool mustUpdate: backend.update.mandatory === true
    onMustUpdateChanged: if (mustUpdate && tourOpen) tourLoader.item.end("wait")         // it would go on, unseen, behind the update
    function openTour(kind, info, auto) {
        if (tourOpen || blocked) return
        closeTop()
        tourKind = kind; tourInfo = info || ({}); tourAuto = auto === true
        tourFrom = {hist: hist.slice(), place: place()}
        tourLoader.active = true
    }
    function showTour() { openTour("walk") }
    function showWhatsNew() { var n = backend.whatsNewLatest; if (n.items) openTour("news", n) }
    function tourPage(name) { show(indexOfLabel(name), true) }
    function tourClosed(how) {
        if (how !== "wait") { tourNews = ({}); backend.whatsNewDone() }       // shown once, however it ended
        tourLoader.active = false
        returning = tourFrom.place.page === page ? null : tourFrom.place
        show(tourFrom.place.page, true); hist = tourFrom.hist; tourFrom = null
        if (how === "later" && tourAuto) toast("You can see this again any time in About.")
    }
    Loader {                                     // built only while it is open
        id: tourLoader
        z: 59; active: false
        width: win.width / win.zoom; height: win.height / win.zoom
        transform: Scale { xScale: win.zoom; yScale: win.zoom }
        sourceComponent: Tour {
            app: win; kind: win.tourKind === "walk" ? "" : win.tourKind; fresh: win.tourKind === "news"; version: win.tourInfo.version || ""
            steps: win.tourKind === "news" ? win.tourInfo.items : backend.tourSteps.filter(function (s) { return !s.home || (s.home === "classic") === win.classicHome })
            onClosed: function (how) { win.tourClosed(how) }
            Component.onCompleted: if (win.tourKind === "walk") Qt.callLater(walk)
        }
    }
}
