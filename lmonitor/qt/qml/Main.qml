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

    Repeater {                              // light / dark mode + accent drive the shared tokens
        model: ["bg0", "bg1", "card", "cardHi", "raised", "line", "lineStrong", "text", "sub", "dim",
                "accent", "accentHover", "accentText", "warn", "danger", "info", "light"]
        Item { Binding { target: Tokens; property: modelData
                         value: backend.ui[modelData]
                         when: backend.ui[modelData] !== undefined } }
    }
    // 1.40.0: the sidebar has a few groups; a group with more than one page shows them as tabs in
    // the toolbar. Page names stay the keys other code uses (backend.pageRequested, goTo).
    readonly property bool classicHome: backend.settings.home_style === "classic"
    readonly property var pages: [
        {label: "Your PC", src: "yourpc/YourPcPage.qml", group: "home", live: true},
        {label: "Classic", src: "pages/Dashboard.qml", group: "home", live: true},
        // 1.41.0: Hardware -> Sessions -> Overlay (Your PC / Classic stay 0 / 1: the Home pages are found by index)
        {label: "Hardware", src: "pages/HardwarePage.qml", group: "hw", live: true},
        {label: "Sessions", src: "pages/SessionsPage.qml", group: "ses", tool: "sessions"},
        {label: "Overlay", src: "pages/OverlayPage.qml", group: "ovl"},
        {label: "Graphs", src: "pages/GraphsPage.qml", group: "graphs", live: true},
        {label: "Network usage", src: "pages/NetUsagePage.qml", group: "graphs", live: true},
        {label: "Optimizer", src: "pages/OptimizerPage.qml", group: "tools", tool: "opt"},
        {label: "Storage", src: "pages/StoragePage.qml", group: "tools", tool: "storage"},
        {label: "PC check", src: "pages/ReportsPage.qml", group: "tools", tool: "reports"},
        {label: "Cooling test", src: "pages/CoolingTestPage.qml", group: "tools", tool: "cooling"},
        {label: "Settings", src: "pages/PersonalizePage.qml", group: "set"},
        {label: "About", src: "pages/About.qml", group: "set"}
    ]
    readonly property var groups: [
        {key: "home", label: "Home", icon: "home"},
        {key: "hw", label: "Hardware", icon: "chip"},
        {key: "ses", label: "Sessions", icon: "game"},
        {key: "ovl", label: "Overlay", icon: "overlay"},
        {key: "graphs", label: "Graphs", icon: "graph"},
        {key: "tools", label: "Tools", icon: "sliders"}
    ]
    readonly property var footGroup: ({key: "set", label: "Settings", icon: "gear"})
    // 1.41.0: Home is one page - Your PC, or Classic when Settings > Home style says so. The other
    // one is not offered as a tab or in the search.
    readonly property int homePage: classicHome ? 1 : 0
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
                     "Graph overlay": "Overlay"}       // 1.41.0: its settings are under Overlay > Advanced
        name = alias[name] || name
        for (var i = 0; i < pages.length; ++i) if (pages[i].label === name) return i
        return -1
    }
    property int page: classicHome ? 1 : 0
    // Back (the button, Alt + Left, the mouse's back button): the places before, {page, y, keep}. 1.42.0: a page
    // comes back scrolled where it was left (`scroller`) and with what it wants to keep (`keep` / `restore`).
    property var hist: []
    function show(i, back) {
        if (i < 0 || i === page) return
        if (!back) { var h = hist.slice(); h.push(place()); if (h.length > 40) h.shift(); hist = h }
        page = i
        var l = Object.assign({}, lastIn); l[groupOf(i)] = i; lastIn = l
    }
    function openGroup(key) {
        var i = key === "home" ? homePage : lastIn[key] !== undefined ? lastIn[key] : groupPages(key)[0]
        show(i, false)
    }
    function goBack() {
        if (covered) return closeTop()                              // a box over the page: only that one closes
        if (partOpen && !partDirect) return closeTop()              // an opened part of the drawing first
        if (!hist.length) return closeTop()
        var h = hist.slice(); var was = h.pop(); hist = h
        returning = was
        show(was.page, true)
        returning = null
        return true
    }
    function place() {
        var it = content.item
        return {page: page, y: it && it.scroller ? it.scroller.contentY : 0, keep: it && it.keep ? it.keep() : null}
    }
    property var returning: null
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
    onActiveFocusItemChanged: {
        var it = activeFocusItem
        if (!it || !it.activeFocusOnTab) { lastFocus = it; return }
        if (covered && inside(it, stage)) {
            var box = wnOpen ? whatsNew : obOpen ? obLoader : palette.open ? palette : shareSid >= 0 ? shareLoader : why.visible ? why : errReport.visible ? errReport : null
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
    readonly property bool blocked: introOn || wnOpen || obOpen || backend.update.mandatory === true      // they have buttons of their own
    readonly property bool covered: blocked || palette.open || why.visible || shareSid >= 0 || errReport.visible
    readonly property bool partOpen: !!content.item && content.item.objectName === "ypPage" && content.item.openPart !== ""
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
    Shortcut { sequence: "Ctrl+K"; onActivated: palette.toggle() }
    Shortcut { sequence: "Ctrl+F"; onActivated: palette.toggle() }
    onPageChanged: {
        if (page !== 0) { partTimer.stop(); wantPart = ""; partDirect = false }
        why.close(); hint.owner = null                              // an open explanation belongs to the page that was left
        tools.setPage(pages[page].tool || "")
        backend.setGraphFast(pages[page].live === true)              // 4 readings a second for the live charts
    }

    // Nothing is prepared or animated while the window is hidden or minimized,
    // and the per-frame clock only runs on a page with moving charts.
    readonly property bool shown: visible && visibility !== Window.Minimized && visibility !== Window.Hidden
    onShownChanged: backend.setUiVisible(shown)
    Binding { target: Tr; property: "lang"; value: backend.settings.language || "en" }
    // a full-screen game in front: no animation at all (the window can't be seen anyway)
    Binding { target: Clock; property: "live"; value: backend.live || ({}) }
    Component.onCompleted: backend.setGraphFast(pages[page].live === true)
    Binding { target: Clock; property: "active"; value: win.shown && !backend.covered && win.pages[win.page].live === true }
    // the Your PC home page: its fans, air and heat move only while it is on screen
    Binding { target: Motion; property: "lowEnd"; value: backend.lowEnd === true }
    Binding { target: Clock; property: "lowEnd"; value: backend.lowEnd === true }
    Binding { target: Motion; property: "active"
              value: win.shown && !backend.covered && win.page === 0 }

    // Persian: the whole window is drawn mirrored (sidebar on the right, rows from the
    // right); every Text turns itself back (components/Text.qml), charts keep time
    // running left to right.
    // "What's new": once after an update that added something; again from About
    property var wnInfo: backend.whatsNew
    property bool wnDone: false
    readonly property bool wnOpen: shown && !wnDone && !!wnInfo.slides && wnInfo.slides.length > 0 && !introOn && backend.update.mandatory !== true

    // ---- the launch intro (intro2d/Intro2D.qml): over the window while the app loads behind it;
    // Home waits with its own entrance until the handoff (introHolding)
    readonly property var introPlan: backend.introPlan
    property bool introOn: introPlan.mode === "full" || introPlan.mode === "short"
    readonly property bool gaming: !!(backend.dashboard && backend.dashboard.now && backend.dashboard.now.game)
    property bool introHolding: introOn
    property real sideIn: introOn ? 0 : 1           // the sidebar slides in at the handoff
    NumberAnimation { id: sideAnim; target: win; property: "sideIn"; from: 0; to: 1; duration: 650
                      easing.type: Easing.BezierSpline; easing.bezierCurve: [0.2, 0.85, 0.25, 1, 1, 1] }
    function introHandoff() {
        introHolding = false
        sideAnim.restart()
        if (content.item && content.item.handoffEntrance) content.item.handoffEntrance()
    }
    function showWhatsNew() { wnInfo = backend.whatsNewLatest; wnDone = false }

    Item {
    id: stage
    opacity: win.introCover ? 0 : 1
    width: win.width / win.zoom; height: win.height / win.zoom
    // the window goes out of focus (blurred) behind the What's new box; not with the
    // software renderer, which cannot draw effects
    property real blurAmount: win.wnOpen || win.obOpen || win.shareSid >= 0 ? 1 : 0
    Behavior on blurAmount { NumberAnimation { duration: 260 } }
    layer.enabled: blurAmount > 0 && GraphicsInfo.api !== GraphicsInfo.Software
    layer.effect: MultiEffect { blurEnabled: true; blurMax: 40; blur: stage.blurAmount }
    transform: [Scale { origin.x: stage.width / 2; xScale: Tr.rtl ? -1 : 1 },
                Scale { xScale: win.zoom; yScale: win.zoom }]

    Rectangle { anchors.fill: parent; color: Tokens.bg0 }
    Wallpaper { anchors.fill: parent }        // still soft colors behind the glass (drawn once)

    Rectangle {                         // the sidebar: a floating glass panel
        id: side
        transform: Translate { x: -(side.width + 24) * (1 - win.sideIn) }
        x: 12; y: 12; width: 224; height: parent.height - 24
        radius: 20; color: Tokens.bg1
        border.width: 1; border.color: Tokens.line
        Rectangle { x: 14; y: 1; width: parent.width - 28; height: 1; color: Tokens.glassHi }
        Row {                           // the Lmonitor logo
            x: 16; y: 16; spacing: 9
            Image { width: 24; height: 24; source: "Lmonitor/logo_small.png"; sourceSize.width: 48; sourceSize.height: 48
                    transform: Scale { origin.x: 12; xScale: Tr.rtl ? -1 : 1 }          // the sidebar is mirrored in Persian; the logo is not
                    smooth: true; mipmap: true }
            Text { anchors.verticalCenter: parent.verticalCenter; text: "Lmonitor"; color: Tokens.text
                   font.family: Tokens.fontDisplay; font.pixelSize: 16; font.weight: Font.DemiBold }
        }
        Rectangle {                     // search (Ctrl+K): every page by name
            id: searchBtn
            x: 10; y: 54; width: parent.width - 20; height: 32; radius: 10
            activeFocusOnTab: true
            Accessible.role: Accessible.Button; Accessible.name: Tr.t("Search")
            Keys.onSpacePressed: palette.toggle()
            Keys.onReturnPressed: palette.toggle()
            FocusRing {}
            color: searchMa.containsMouse ? Qt.tint(Tokens.well, Tokens.fg(0.04)) : Tokens.well
            Icon { x: 10; anchors.verticalCenter: parent.verticalCenter; name: "search"; color: Tokens.dim }
            Text { x: 35; anchors.verticalCenter: parent.verticalCenter; text: Tr.t("Search"); color: Tokens.dim
                   font.family: Tokens.font; font.pixelSize: 13 }
            Rectangle { anchors.right: parent.right; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter
                        width: kbd.implicitWidth + 10; height: 18; radius: 4; color: "transparent"
                        border.width: 1; border.color: Tokens.lineStrong
                        Text { id: kbd; anchors.centerIn: parent; text: "Ctrl K"; color: Tokens.dim
                               font.family: Tokens.font; font.pixelSize: 10; font.weight: Font.DemiBold } }
            MouseArea { id: searchMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                        onClicked: palette.toggle() }
        }
        Column {
            x: 10; y: 98; width: parent.width - 20; spacing: 2
            Repeater {
                model: win.groups
                SideButton { width: parent.width
                             label: modelData.label; icon: modelData.icon
                             badge: modelData.key === "ovl" && backend.overlayOn ? Tr.t("On") : ""
                             active: win.groupOf(win.page) === modelData.key
                             onClicked: win.openGroup(modelData.key) }
            }
        }
        Column {                        // foot: Settings, then the game in front
            x: 10; width: parent.width - 20; spacing: 6
            anchors.bottom: parent.bottom; anchors.bottomMargin: 12
            Rectangle { width: parent.width; height: 1; color: Tokens.line }
            SideButton { width: parent.width; label: win.footGroup.label; icon: win.footGroup.icon
                         dot: backend.update.state === "available"
                         active: win.groupOf(win.page) === "set"
                         onClicked: win.openGroup("set") }
            Item {                      // the game in front (real: the frame-rate reader sees it)
                readonly property var g: backend.dashboard && backend.dashboard.now ? backend.dashboard.now.game : null
                width: parent.width; height: gameCol.height + 14
                Rectangle { id: led; x: 10; anchors.verticalCenter: parent.verticalCenter; width: 8; height: 8; radius: 4
                            color: parent.g ? Tokens.good : Tokens.lineStrong
                            Rectangle { anchors.centerIn: parent; width: 14; height: 14; radius: 7; z: -1
                                        visible: !!parent.parent.g; color: Tokens.tint(Tokens.good, 0.22) } }
                Column {
                    id: gameCol; x: 28; width: parent.width - 34; anchors.verticalCenter: parent.verticalCenter; spacing: 1
                    Text { width: parent.width; elide: Text.ElideRight; color: Tokens.text
                           text: parent.parent.g ? parent.parent.g.name : Tr.t("No game is open")
                           font.family: Tokens.font; font.pixelSize: 13; font.weight: Font.DemiBold }
                    Text { width: parent.width; elide: Text.ElideRight; color: Tokens.sub
                           text: parent.parent.g ? Tr.line(parent.parent.g.fps + " FPS")
                                                 : (backend.overlayOn ? Tr.t("The overlay is ready") : Tr.t("The overlay is off"))
                           font.family: Tokens.font; font.pixelSize: 12 }
                }
            }
        }
    }

    Item {                              // toolbar: Back, the group's name, its pages as tabs
        id: toolbar
        opacity: win.sideIn                  // after the start animation it comes in with the sidebar
        x: side.x + side.width + 28; y: 12
        width: parent.width - x - 28; height: 50; z: 3
        Rectangle {
            id: backBtn
            visible: win.hist.length > 0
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
        Text {
            id: tbTitle
            x: backBtn.width + (backBtn.visible ? 12 : 0); anchors.verticalCenter: parent.verticalCenter
            anchors.verticalCenterOffset: subT.visible ? -9 : 0
            readonly property string g: win.groupOf(win.page)
            text: Tr.t(g === "set" ? "Settings" : (win.groups.filter(function (x) { return x.key === g })[0] || {label: ""}).label)
            color: Tokens.text; font.family: Tokens.fontDisplay; font.pixelSize: 22; font.weight: Font.Bold
        }
        Text {                          // a short line under the name (the page's `subtitle`)
            id: subT
            visible: text !== ""; x: tbTitle.x; y: tbTitle.y + tbTitle.height - 1
            text: content.item && content.item.subtitle ? content.item.subtitle : ""
            color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.9
        }
        Rectangle {                     // the group's pages
            id: tabs
            readonly property var idx: win.groupPages(win.groupOf(win.page))
            visible: idx.length > 1
            x: tbTitle.x + Math.max(tbTitle.width, subT.visible ? subT.width : 0) + 18; anchors.verticalCenter: parent.verticalCenter
            width: tabRow.width + 6; height: 34; radius: 11; color: Tokens.well
            Rectangle {                 // the chosen tab: a raised tile that slides
                id: tabTile
                objectName: "tabTile"           // the reference pictures wait until it has arrived
                property Item at: null
                visible: at !== null
                x: at ? at.x + 3 : 3; y: 3; width: at ? at.width : 0; height: 28; radius: 8
                color: Tokens.raised; border.width: 1; border.color: Tokens.line
                Behavior on x { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
                Behavior on width { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
            }
            Row {
                id: tabRow; x: 3; y: 3
                Repeater {
                    model: tabs.idx
                    Item {
                        readonly property bool on: modelData === win.page
                        onOnChanged: if (on) tabTile.at = this
                        Component.onCompleted: if (on) tabTile.at = this
                        width: tabTxt.implicitWidth + 30; height: 28
                        activeFocusOnTab: true
                        Accessible.role: Accessible.PageTab; Accessible.name: tabTxt.text
                        Keys.onSpacePressed: win.show(modelData, false)
                        Keys.onReturnPressed: win.show(modelData, false)
                        FocusRing { gap: 0; radius: 8 }
                        Text { id: tabTxt; anchors.centerIn: parent; text: Tr.t(win.pages[modelData].label)
                               color: parent.on || tabMa.containsMouse ? Tokens.text : Tokens.sub
                               font.family: Tokens.font; font.pointSize: 9; font.weight: Font.DemiBold; opacity: parent.on || tabMa.containsMouse ? 1 : 0.85 }
                        MouseArea { id: tabMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                    onClicked: win.show(modelData, false) }
                    }
                }
            }
        }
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
    Loader {
        id: content
        // a page grows with the window up to 1560 wide (1.41.1: was 1120 - a wide window kept a third of it empty),
        // in the middle; pages lay out in more columns when wide. The drawing of the PC takes all.
        width: win.page === 0 ? toolbar.width : Math.min(1560, toolbar.width)
        x: (parent.width - width) / 2; y: 8; height: parent.height - y - (win.page === 0 ? 14 : 0)
        source: win.pages[win.page].src
        opacity: 0
        onLoaded: {
            opacity = 0; fadeIn.restart()
            var was = win.returning
            if (was && was.keep && item.restore) item.restore(was.keep)
            scrollBack.begin(was ? was.y : 0)
        }
        NumberAnimation { id: fadeIn; target: content; property: "opacity"; from: 0; to: 1; duration: Motion.reduced ? 0 : 180; easing.type: Easing.OutCubic }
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
        Connections { target: backend; function onUpdateChanged() { if (["downloading", "verifying"].indexOf(backend.update.state) >= 0) stage.laterFail = false } }
        visible: on || failed
        z: 10
        x: toolbar.x; y: stage.height - height - 16
        width: toolbar.width; height: 56; radius: Tokens.radius
        color: Tokens.menu; border.width: 1; border.color: Tokens.accentA(0.6)
        Rectangle { x: 18; anchors.verticalCenter: parent.verticalCenter; width: 10; height: 10; radius: 5; color: Tokens.accent }
        Text { x: 40; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 330; elide: Text.ElideRight
               text: updBar.failed ? Tr.t("The download did not work. Your current version is still there.") : Tr.line(Tr.t("A new version is available: ") + (backend.update.version || ""))
               color: Tokens.text; font.family: Tokens.font; font.pixelSize: 14; font.bold: true }
        Row {
            anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter; spacing: 8
            Pill { primary: true; label: Tr.t(updBar.failed ? "Try again" : "Install now"); onClicked: backend.installUpdate() }
            Pill { label: Tr.t("Later"); onClicked: { if (updBar.failed) stage.laterFail = true; else stage.laterVersion = backend.update.version } }
        }
    }
    Rectangle {                              // while it downloads (1.31.2: the real progress, size and speed)
        id: updLoad
        visible: !backend.update.mandatory && ["downloading", "verifying", "ready"].indexOf(backend.update.state) >= 0
        z: 10; x: toolbar.x; y: stage.height - height - 16
        width: toolbar.width; height: upg.implicitHeight + 32; radius: Tokens.radius
        color: Tokens.menu; border.width: 1; border.color: Tokens.accentA(0.6)
        UpdateProgress { id: upg; x: 22; y: 16; width: parent.width - 44; u: backend.update; visible: parent.visible }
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
    function openShare(sid) { shareCool = 0; shareSid = sid }
    property real shareCool: 0                  // 1.41.1: or a cooling test (its "when")
    function openCoolShare(when) { shareCool = when; shareSid = 0 }
    ErrorReport {                               // 1.41.0: a new error can be reported (never by itself)
        id: errReport
        z: 54
        visible: win.shown && !win.introOn && (offered || reading)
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
            live: backend.dashboard && backend.dashboard.yp ? backend.dashboard.yp : null
            shown: win.shown
            targetRect: function () { var it = content.item; return it && it.schematicRect ? it.schematicRect() : null }
            appReady: content.status === Loader.Ready && !!backend.dashboard && backend.dashboard.ready === true
            onAppEntrance: win.introHandoff()
            onIntroDone: { backend.introPlayed(win.introPlan.mode); win.introOn = false }
            Component.onCompleted: forceActiveFocus()
        }
    }
    // while an intro covers the whole window the app behind it is not drawn at all (it is still
    // laid out, so the intro can find Home's stage)
    readonly property bool introCover: intro2dLoader.item !== null && intro2dLoader.item.covering === true
    // a mandatory update (1.28.1): above everything, nothing behind it can be used
    MandatoryUpdate {
        z: 300
        width: win.width / win.zoom; height: win.height / win.zoom
        transform: Scale { xScale: win.zoom; yScale: win.zoom }
        u: backend.update
    }
    // closing the window while a mandatory update waits closes Lmonitor (not just to the tray)
    onClosing: function (close) { if (backend.update.mandatory === true) backend.quitApp() }
    WhatsNew {
        id: whatsNew
        z: 50
        width: win.width / win.zoom; height: win.height / win.zoom
        transform: Scale { xScale: win.zoom; yScale: win.zoom }
        info: win.wnInfo
        open: win.wnOpen
        onClosed: { win.wnDone = true; backend.whatsNewDone() }
    }
    // the first-run screens (1.41.0): a new install only, after the intro (components/Onboarding.qml)
    property bool obDone: false
    readonly property bool obOpen: shown && !obDone && backend.onboardPending && !introOn && !wnOpen && backend.update.mandatory !== true
    Loader {
        id: obLoader                            // the first-run screens: built only on a new install, while open
        z: 51
        active: win.obOpen
        width: win.width / win.zoom; height: win.height / win.zoom
        transform: Scale { xScale: win.zoom; yScale: win.zoom }
        sourceComponent: Onboarding {
            open: true
            onClosed: { win.obDone = true; backend.onboardDone() }
        }
    }
}
