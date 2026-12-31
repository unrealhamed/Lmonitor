import QtQuick
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

// The sidebar (1.42.0): every page of the app in one place. A group with more than one page opens under its name - one
// group at a time - with a small tree of lines; the line to the page you are on is drawn in the accent. The Overlay group
// also carries a switch for each overlay (F9 switches them all). As tall as what is in it, never more; in a small window it is narrow (icons only)
// and a group opens beside it (`fly`). Drawn left to right; in Persian the whole window is mirrored (Main.qml).
Item {
    id: nav
    property var app                             // Main.qml's window: pages, groups, page, show(), openGroup()
    property bool narrow: false
    property real maxHeight: 700
    property Item flyHome: nav.parent            // where the narrow sidebar's list is drawn (above the page)
    property string openKey: ""                  // the group that is open
    readonly property string at: app.groupOf(app.page)
    signal search()
    function subsOf(key) { return key === "ovl" || app.groupPages(key).length > 1 }
    function sync() { openKey = subsOf(at) ? at : "" }
    onAtChanged: { fly.close(false); sync() }
    Component.onCompleted: sync()
    function click(key, row) {
        if (narrow && subsOf(key)) { fly.key === key && fly.open ? fly.close(true) : fly.openFor(key, row); return }
        if (key === at && subsOf(key)) { openKey = openKey === key ? "" : key; return }
        app.openGroup(key)
    }
    function move(fwd) {                         // Up / Down go through the names
        var it = nav.Window.activeFocusItem, to = it ? it.nextItemInFocusChain(fwd) : null
        for (var p = to; p; p = p.parent) if (p === nav) { Motion.keys = true; to.forceActiveFocus(); return }
    }
    Keys.onUpPressed: move(false)
    Keys.onDownPressed: move(true)
    // the overlay's switches. The bar and the dashboard are never on together: the app says so
    readonly property var parts: backend.overlayParts
    function setPart(key, v) {
        var was = parts
        backend.setOverlayPart(key, v)
        if (v && key === "bar" && was.dash) app.toast("Bar is on. Dashboard is off: only one of the two can show.")
        else if (v && key === "dash" && was.bar) app.toast("Dashboard is on. Bar is off: only one of the two can show.")
    }
    readonly property var switches: [{key: "bar", label: "Bar"}, {key: "dash", label: "Dashboard"}, {key: "graph", label: "Graph"}]

    width: narrow ? 70 : 228
    Behavior on width { NumberAnimation { duration: Motion.ms(420); easing.type: Easing.OutExpo } }
    height: Math.min(maxHeight, sheet.height + 26)

    component Mini: Rectangle {                  // the small switch of the sidebar
        id: mini
        property bool on: false
        width: 30; height: 17; radius: 8.5; color: on ? Tokens.accent : Tokens.lineStrong
        Behavior on color { ColorAnimation { duration: Motion.ms(200) } }
        Rectangle { y: 2; x: mini.on ? parent.width - width - 2 : 2; width: 13; height: 13; radius: 6.5; color: "white"
                    Behavior on x { NumberAnimation { duration: Motion.ms(300); easing.type: Easing.OutBack; easing.overshoot: 1.2 } } }
    }

    // ---- the names of one part of the sidebar (above, and Settings at the foot): the ghost under the mouse, the pill
    component Part: Item {
        id: part
        property var groups: []
        width: parent.width; height: col.height
        property Item target: null               // the row the pill lies on; none while the page is in an open group
        property Item hot: null
        property Item lastHot: null              // the ghost fades out where it was, it never runs back to the top
        onHotChanged: if (hot) lastHot = hot
        property real slide: 0                   // how far the pill still is from its new place
        function retarget() {
            var to = null
            for (var i = 0; i < rep.count; ++i) {
                var g = rep.itemAt(i)
                if (g && g.here && (!g.subs || nav.narrow)) to = g
            }
            if (to === target) return
            if (to && target) { slide = target.y - to.y; slideAnim.restart() } else { slideAnim.stop(); slide = 0 }
            if (to) lastY.target = to
            target = to
        }
        QtObject { id: lastY; property Item target: null }
        NumberAnimation { id: slideAnim; target: part; property: "slide"; to: 0; duration: Motion.ms(550); easing.type: Easing.OutBack; easing.overshoot: 1.1 }
        Rectangle {                              // under the mouse: it glides between the names, and appears right on the first one
            id: ghost
            objectName: "navGhost"
            width: parent.width; height: 40; radius: 11; color: Tokens.well
            y: part.lastHot ? part.lastHot.y : 0; opacity: part.hot && part.hot !== part.target ? 1 : 0
            Behavior on y { enabled: ghost.opacity > 0.05; NumberAnimation { duration: Motion.ms(320); easing.type: Easing.OutExpo } }
            Behavior on opacity { NumberAnimation { duration: Motion.ms(200) } }
        }
        Item {                                   // the pill under the page's name
            objectName: "sideTile"               // the reference pictures wait until it has arrived
            y: (lastY.target ? lastY.target.y : 0) + part.slide; width: parent.width; height: 40
            opacity: part.target ? 1 : 0; scale: part.target ? 1 : 0.96
            Behavior on opacity { NumberAnimation { duration: Motion.ms(250) } }
            Behavior on scale { NumberAnimation { duration: Motion.ms(300); easing.type: Easing.OutBack } }
            Rectangle { anchors.fill: parent; radius: 11
                        gradient: Gradient { GradientStop { position: 0; color: Tokens.accentA(Tokens.light ? 0.24 : 0.32) }
                                             GradientStop { position: 1; color: Tokens.accentA(Tokens.light ? 0.13 : 0.16) } } }
            Rectangle { x: 10; y: 1; width: parent.width - 20; height: 1; color: Tokens.glassHi }
            Rectangle { x: -2; y: 7; width: 7; height: 26; radius: 3.5; color: Tokens.accentA(0.22); visible: !Tokens.solid }
            Rectangle { x: 0; y: 10; width: 3; height: 20; radius: 1.5; color: Tokens.accent }
        }
        Column {
            id: col
            width: parent.width; spacing: 2
            Repeater {
                id: rep
                model: part.groups
                onItemAdded: Qt.callLater(part.retarget)
                Item {
                    id: g
                    readonly property string key: modelData.key
                    readonly property bool subs: nav.subsOf(key)
                    readonly property bool here: nav.at === key
                    readonly property bool open: subs && !nav.narrow && nav.openKey === key
                    onHereChanged: { Qt.callLater(part.retarget); if (here) pop.restart() }
                    Connections { target: nav; function onNarrowChanged() { part.retarget() } }
                    width: col.width; height: row.height + fold.height
                    Spot { name: "nav." + g.key }
                    Item {                       // ---- the group's name
                        id: row
                        width: parent.width; height: 40
                        activeFocusOnTab: true
                        Accessible.role: Accessible.Button; Accessible.name: Tr.t(modelData.label)
                        Keys.onSpacePressed: nav.click(g.key, row)
                        Keys.onReturnPressed: nav.click(g.key, row)
                        Keys.onEnterPressed: nav.click(g.key, row)
                        FocusRing { gap: -1; radius: 11 }
                        scale: rowMa.pressed ? 0.985 : 1
                        Behavior on scale { NumberAnimation { duration: Motion.ms(120) } }
                        Rectangle { anchors.fill: parent; radius: 11; color: Tokens.accentA(0.10); opacity: rowMa.pressed ? 1 : 0
                                    Behavior on opacity { NumberAnimation { duration: Motion.ms(rowMa.pressed ? 40 : 320) } } }
                        Icon { id: ic; x: nav.narrow ? (parent.width - width) / 2 : 11; anchors.verticalCenter: parent.verticalCenter; name: modelData.icon; size: 18
                               color: g.here ? Tokens.accent : rowMa.containsMouse ? Tokens.text : Tokens.sub
                               SequentialAnimation { id: pop
                                   NumberAnimation { target: ic; property: "scale"; to: Motion.still ? 1 : 1.18; duration: Motion.ms(110); easing.type: Easing.OutCubic }
                                   NumberAnimation { target: ic; property: "scale"; to: 1; duration: Motion.ms(300); easing.type: Easing.OutBack } } }
                        Text { visible: !nav.narrow; x: 40; anchors.verticalCenter: parent.verticalCenter; width: parent.width - x - tail.width - 14; elide: Text.ElideRight
                               text: Tr.t(modelData.label); color: g.here || rowMa.containsMouse ? Tokens.text : Tokens.sub
                               font.family: Tokens.font; font.pixelSize: 14; font.weight: g.here ? Font.DemiBold : Font.Normal }
                        MouseArea { id: rowMa; width: parent.width; height: parent.height + (g.open ? 0 : col.spacing); hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                    onContainsMouseChanged: { if (containsMouse) { part.hot = g; nav.app.warm(nav.app.groupPage(g.key)) } else if (part.hot === g) part.hot = null }
                                    onClicked: nav.click(g.key, row) }
                        Row {
                            id: tail
                            visible: !nav.narrow; anchors.right: parent.right; anchors.rightMargin: 11; anchors.verticalCenter: parent.verticalCenter; spacing: 9
                            Rectangle { visible: g.key === "set" && backend.update.state === "available"; width: 7; height: 7; radius: 3.5; color: Tokens.accent; anchors.verticalCenter: parent.verticalCenter }
                            Icon { visible: g.subs; name: "chev"; size: 14; color: Tokens.sub; opacity: g.open ? 0.9 : 0.55; anchors.verticalCenter: parent.verticalCenter
                                   rotation: g.open ? 90 : 0
                                   Behavior on rotation { NumberAnimation { duration: Motion.ms(450); easing.type: Easing.OutBack; easing.overshoot: 1.2 } } }
                        }
                        Rectangle { visible: nav.narrow && (g.key === "set" && backend.update.state === "available" || g.key === "ovl" && backend.overlayOn)
                                    x: parent.width - 13; y: 8; width: 7; height: 7; radius: 3.5; color: Tokens.accent }
                    }
                    Item {                       // ---- its pages, with the tree of lines
                        id: fold
                        y: row.height; width: parent.width
                        property real k: g.open ? 1 : 0
                        Behavior on k { NumberAnimation { duration: Motion.ms(420); easing.type: Easing.OutExpo } }
                        height: Math.round(list.height * k); clip: true; visible: k > 0
                        readonly property var pageList: g.subs ? nav.app.groupPages(g.key) : []
                        readonly property bool ovl: g.key === "ovl"
                        readonly property int activeAt: pageList.indexOf(nav.app.page)
                        Item {
                            id: list
                            readonly property int nPages: fold.pageList.length
                            width: parent.width; height: 2 + nPages * 36 + (fold.ovl ? 22 + 3 * 36 : 0) + 6
                            function cy(i) { return 2 + i * 36 + 18 }                       // the middle of page i
                            function sy(i) { return 2 + nPages * 36 + 22 + i * 36 + 18 }    // ... of switch i
                            Canvas {
                                id: tree
                                anchors.fill: parent
                                property real base: 0       // how much of each line is drawn, 0..1
                                property real act: 0
                                property real p0: g.open && nav.parts.bar ? 1 : 0
                                property real p1: g.open && nav.parts.dash ? 1 : 0
                                property real p2: g.open && nav.parts.graph ? 1 : 0
                                readonly property color cLine: Tokens.lineStrong
                                onBaseChanged: requestPaint()
                                onActChanged: requestPaint()
                                onP0Changed: requestPaint()
                                onP1Changed: requestPaint()
                                onP2Changed: requestPaint()
                                onCLineChanged: requestPaint()
                                readonly property color cAcc: Tokens.accent
                                onCAccChanged: requestPaint()
                                // from the rail (x 20) with a round corner to the name (x 35)
                                function trace(ctx, y0, y, p) {
                                    var r = 9, a = Math.max(0, y - r - y0), b = r * Math.PI / 2, c = 6, left = (a + b + c) * p
                                    ctx.beginPath(); ctx.moveTo(20, y0); ctx.lineTo(20, y0 + Math.min(a, left)); left -= a
                                    if (left > 0) { ctx.arc(29, y - r, r, Math.PI, Math.PI - Math.min(1, left / b) * Math.PI / 2, true); left -= b }
                                    if (left > 0) ctx.lineTo(29 + Math.min(c, left), y)
                                    ctx.stroke()
                                }
                                function lit(ctx, y0, y, p, r) {
                                    if (p <= 0) return
                                    var gr = ctx.createLinearGradient(0, y0, 0, y)
                                    gr.addColorStop(0, Tokens.accentA(0.35)); gr.addColorStop(1, Tokens.accent)
                                    if (!Tokens.solid) { ctx.strokeStyle = Tokens.accentA(0.16); ctx.lineWidth = 6; trace(ctx, y0, y, p) }
                                    ctx.strokeStyle = gr; ctx.lineWidth = 2; trace(ctx, y0, y, p)
                                    var d = Math.max(0, (p - 0.86) / 0.14)             // the dot at its end, once the line is there
                                    if (d <= 0) return
                                    if (!Tokens.solid) { ctx.fillStyle = Tokens.accentA(0.24 * d); ctx.beginPath(); ctx.arc(35, y, r + 3.4, 0, 7); ctx.fill() }
                                    ctx.fillStyle = Tokens.accentA(d); ctx.beginPath(); ctx.arc(35, y, r, 0, 7); ctx.fill()
                                }
                                onPaint: {
                                    var ctx = getContext("2d"); ctx.reset(); ctx.lineCap = "round"; ctx.lineJoin = "round"
                                    ctx.strokeStyle = cLine; ctx.lineWidth = 1.5
                                    var i, n = list.nPages, m = fold.ovl ? 3 : 0
                                    if (base > 0) for (i = 0; i < n + m; ++i) {
                                        var y = i < n ? list.cy(i) : list.sy(i - n), from = i === 0 ? 0 : i <= n ? list.cy(i - 1) : list.sy(i - n - 1)
                                        trace(ctx, from, y, Math.max(0, Math.min(1, base * 1.6 - 0.6 * i / (n + m))))
                                    }
                                    if (m) { var ps = [p0, p1, p2], y0 = list.sy(0) - 34; for (i = 0; i < 3; ++i) lit(ctx, y0, list.sy(i), ps[i], 2.6) }
                                    if (fold.activeAt >= 0) lit(ctx, 0, list.cy(fold.activeAt), act, 3)
                                }
                                SequentialAnimation { id: drawBase; PauseAnimation { duration: Motion.ms(80) }
                                    NumberAnimation { target: tree; property: "base"; from: 0; to: 1; duration: Motion.ms(640); easing.type: Easing.OutCubic } }
                                SequentialAnimation { id: drawAct; property int wait: 0; property int time: 520
                                    PropertyAction { target: tree; property: "act"; value: 0 }
                                    PauseAnimation { duration: Motion.ms(drawAct.wait) }
                                    NumberAnimation { target: tree; property: "act"; to: 1; duration: Motion.ms(drawAct.time); easing.type: Easing.OutCubic } }
                                function start(wait, time) { drawAct.wait = wait; drawAct.time = time; drawAct.restart() }
                                Connections { target: g; function onOpenChanged() { if (g.open) { drawBase.restart(); if (fold.activeAt >= 0) tree.start(200, 720) } } }
                                Connections { target: fold; function onActiveAtChanged() { if (fold.activeAt >= 0 && g.open) tree.start(0, 520); else tree.requestPaint() } }
                                Component.onCompleted: if (g.open) { base = 1; act = 1 }
                                Behavior on p0 { NumberAnimation { duration: Motion.ms(nav.parts.bar ? 560 : 380); easing.type: nav.parts.bar ? Easing.OutCubic : Easing.InCubic } }
                                Behavior on p1 { NumberAnimation { duration: Motion.ms(nav.parts.dash ? 560 : 380); easing.type: nav.parts.dash ? Easing.OutCubic : Easing.InCubic } }
                                Behavior on p2 { NumberAnimation { duration: Motion.ms(nav.parts.graph ? 560 : 380); easing.type: nav.parts.graph ? Easing.OutCubic : Easing.InCubic } }
                            }
                            Repeater {           // the pages
                                model: fold.pageList
                                Item {
                                    id: si
                                    readonly property bool on: modelData === nav.app.page
                                    readonly property string label: nav.app.pages[modelData].name || nav.app.pages[modelData].label
                                    x: 38 - 8 * (1 - inK); y: 3 + index * 36; width: list.width - 38; height: 34
                                    property real inK: g.open ? 1 : 0          // they come in one after the other
                                    Behavior on inK { SequentialAnimation { PauseAnimation { duration: Motion.ms(g.open ? 70 + index * 45 : 0) }
                                                                            NumberAnimation { duration: Motion.ms(g.open ? 360 : 160); easing.type: Easing.OutCubic } } }
                                    opacity: inK
                                    activeFocusOnTab: g.open
                                    Accessible.role: Accessible.PageTab; Accessible.name: Tr.t(label)
                                    Keys.onSpacePressed: nav.app.show(modelData, false)
                                    Keys.onReturnPressed: nav.app.show(modelData, false)
                                    Keys.onEnterPressed: nav.app.show(modelData, false)
                                    FocusRing { gap: -1; radius: 10 }
                                    Rectangle { anchors.fill: parent; radius: 10; color: si.on ? Tokens.accentA(Tokens.light ? 0.13 : 0.16) : siMa.containsMouse ? Tokens.well : "transparent"
                                                Behavior on color { ColorAnimation { duration: Motion.ms(200) } } }
                                    Text { x: 12; width: parent.width - 20; elide: Text.ElideRight; anchors.verticalCenter: parent.verticalCenter; text: Tr.t(si.label)
                                           color: si.on || siMa.containsMouse ? Tokens.text : Tokens.sub; font.family: Tokens.font; font.pixelSize: 13; font.weight: si.on ? Font.DemiBold : Font.Normal }
                                    MouseArea { id: siMa; anchors.fill: parent; enabled: g.open; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                                onContainsMouseChanged: if (containsMouse) nav.app.warm(modelData)
                                                onClicked: nav.app.show(modelData, false) }
                                }
                            }
                            Item { visible: fold.ovl; x: 34; y: list.sy(0) - 40; width: parent.width - x; height: 3 * 36 + 24; Spot { name: "nav.switches" } }
                            Text { visible: fold.ovl; x: 50; y: list.sy(0) - 38; height: 18; verticalAlignment: Text.AlignVCenter; opacity: fold.k
                                   text: Tr.t("On the game screen"); color: Tokens.dim; font.family: Tokens.font; font.pixelSize: 11 }
                            Repeater {           // the overlay's own switches
                                model: fold.ovl ? nav.switches : []
                                Item {
                                    id: sw
                                    objectName: "nav_" + modelData.key
                                    readonly property bool on: nav.parts[modelData.key] === true
                                    x: 38 - 8 * (1 - inK); y: list.sy(index) - 17; width: list.width - 38; height: 34
                                    property real inK: g.open ? 1 : 0
                                    Behavior on inK { SequentialAnimation { PauseAnimation { duration: Motion.ms(g.open ? 115 + index * 45 : 0) }
                                                                            NumberAnimation { duration: Motion.ms(g.open ? 360 : 160); easing.type: Easing.OutCubic } } }
                                    opacity: inK
                                    activeFocusOnTab: g.open
                                    Accessible.role: Accessible.CheckBox; Accessible.checked: on; Accessible.name: Tr.t(modelData.label)
                                    function flip() { nav.setPart(modelData.key, !on) }
                                    Keys.onSpacePressed: flip()
                                    Keys.onReturnPressed: flip()
                                    Keys.onEnterPressed: flip()
                                    FocusRing { gap: -1; radius: 10 }
                                    Rectangle { anchors.fill: parent; radius: 10; color: swMa.containsMouse ? Tokens.well : "transparent" }
                                    Text { x: 12; width: parent.width - 60; elide: Text.ElideRight; anchors.verticalCenter: parent.verticalCenter; text: Tr.t(modelData.label)
                                           color: sw.on || swMa.containsMouse ? Tokens.text : Tokens.sub; font.family: Tokens.font; font.pixelSize: 13 }
                                    Mini { anchors.right: parent.right; anchors.rightMargin: 11; anchors.verticalCenter: parent.verticalCenter; on: sw.on }
                                    MouseArea { id: swMa; anchors.fill: parent; enabled: g.open; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: sw.flip() }
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    Card { anchors.fill: parent; radius: 20 }
    Spot { name: "nav" }
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.LeftButton | Qt.RightButton }
    Flickable {
        id: fl
        x: 10; y: 13; width: parent.width - 20; height: parent.height - 26
        contentWidth: width; contentHeight: sheet.height; boundsBehavior: Flickable.StopAtBounds
        interactive: contentHeight > height + 1; clip: interactive
        Column {
            id: sheet
            width: fl.width
            Item {                               // the Lmonitor logo
                width: parent.width; height: 38
                Image { id: logo; x: nav.narrow ? (parent.width - width) / 2 : 6; y: 3; width: 24; height: 24; source: "../Lmonitor/logo_small.png"; sourceSize.width: 48; sourceSize.height: 48
                        transform: Scale { origin.x: 12; xScale: Tr.rtl ? -1 : 1 }          // the sidebar is mirrored in Persian; the logo is not
                        smooth: true; mipmap: true }
                Text { id: brand; visible: !nav.narrow; x: 39; anchors.verticalCenter: logo.verticalCenter; text: "Lmonitor"; color: Tokens.text
                       font.family: Tokens.fontDisplay; font.pixelSize: 16; font.weight: Font.DemiBold }
                BetaBadge { visible: !nav.narrow; anchors.left: brand.right; anchors.leftMargin: 8; anchors.verticalCenter: logo.verticalCenter }
            }
            Rectangle {                          // search (Ctrl+K): every page by name
                Spot { name: "search" }
                width: parent.width; height: 34; radius: 10
                activeFocusOnTab: true
                Accessible.role: Accessible.Button; Accessible.name: Tr.t("Search")
                Keys.onSpacePressed: nav.search()
                Keys.onReturnPressed: nav.search()
                FocusRing { gap: -1 }
                color: searchMa.containsMouse ? Qt.tint(Tokens.well, Tokens.fg(0.04)) : Tokens.well
                Icon { x: nav.narrow ? (parent.width - width) / 2 : 11; anchors.verticalCenter: parent.verticalCenter; name: "search"; color: Tokens.dim }
                Text { visible: !nav.narrow; x: 40; anchors.verticalCenter: parent.verticalCenter; text: Tr.t("Search"); color: Tokens.dim
                       font.family: Tokens.font; font.pixelSize: 13 }
                Rectangle { visible: !nav.narrow; anchors.right: parent.right; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter
                            width: kbd.implicitWidth + 10; height: 18; radius: 4; color: "transparent"
                            border.width: 1; border.color: Tokens.lineStrong
                            Text { id: kbd; anchors.centerIn: parent; text: "Ctrl K"; color: Tokens.dim
                                   font.family: Tokens.font; font.pixelSize: 10; font.weight: Font.DemiBold } }
                MouseArea { id: searchMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: nav.search() }
            }
            Item { width: 1; height: 10 }
            Part { groups: nav.app.groups }
            Item { width: parent.width; height: 17; Rectangle { y: 8; width: parent.width; height: 1; color: Tokens.line } }
            Part { groups: [nav.app.footGroup] }
            Item {                               // the game in front (real: the frame-rate reader sees it)
                id: stat
                readonly property var g: Clock.dash && Clock.dash.now ? Clock.dash.now.game : null
                readonly property bool behind: !g && !!Clock.dash && !!Clock.dash.now && Clock.dash.now.recording === true      // left with Alt+Tab: it still runs
                width: parent.width; height: 48
                Rectangle { x: nav.narrow ? (parent.width - width) / 2 : 16; anchors.verticalCenter: parent.verticalCenter; width: 8; height: 8; radius: 4
                            color: stat.g || stat.behind ? Tokens.good : Tokens.lineStrong
                            Rectangle { anchors.centerIn: parent; width: 14; height: 14; radius: 7; z: -1; visible: !!stat.g; color: Tokens.tint(Tokens.good, 0.22) } }
                Column {
                    visible: !nav.narrow; x: 40; width: parent.width - 46; anchors.verticalCenter: parent.verticalCenter; spacing: 1
                    Text { width: parent.width; elide: Text.ElideRight; color: Tokens.text
                           text: stat.g ? stat.g.name : Tr.t(stat.behind ? "Game in the background" : "No game is open")
                           font.family: Tokens.font; font.pixelSize: 13; font.weight: Font.DemiBold }
                    Text { width: parent.width; elide: Text.ElideRight; color: Tokens.sub
                           text: stat.g ? Tr.line(stat.g.fps + " FPS") : (backend.overlayOn ? Tr.t("The overlay is ready") : Tr.t("The overlay is off"))
                           font.family: Tokens.font; font.pixelSize: 12 }
                }
            }
        }
    }

    PopMenu {                                    // ---- narrow: the group's pages beside the sidebar
        id: fly
        objectName: "navFly"
        parent: nav.flyHome; z: 70
        property string key: ""
        width: 216
        x: nav.x + nav.width + 10
        function openFor(k, row) {
            key = k; owner = row
            y = Math.max(12, Math.min(row.mapToItem(nav.flyHome, 0, 0).y - 8, nav.flyHome.height - height - 12))
            show()
        }
        onHeightChanged: if (open) y = Math.max(12, Math.min(y, nav.flyHome.height - height - 12))
        readonly property bool ovl: key === "ovl"
        Text { x: 12; height: 26; verticalAlignment: Text.AlignVCenter; color: Tokens.dim; font.family: Tokens.font; font.pixelSize: 12; font.weight: Font.DemiBold
               text: { var all = nav.app.groups.concat([nav.app.footGroup]); for (var i = 0; i < all.length; ++i) if (all[i].key === fly.key) return Tr.t(all[i].label); return "" } }
        Repeater { model: fly.key !== "" ? nav.app.groupPages(fly.key) : []
                   PopRow { text: nav.app.pages[modelData].name || nav.app.pages[modelData].label; on: modelData === nav.app.page
                            onClicked: { fly.close(false); nav.app.show(modelData, false) } } }
        Text { visible: fly.ovl; x: 12; height: 24; verticalAlignment: Text.AlignVCenter; text: Tr.t("On the game screen"); color: Tokens.dim; font.family: Tokens.font; font.pixelSize: 11 }
        Repeater { model: fly.ovl ? nav.switches : []
                   PopRow { id: fr; text: modelData.label; readonly property bool isOn: nav.parts[modelData.key] === true
                            onClicked: nav.setPart(modelData.key, !isOn); Mini { on: fr.isOn } } }
    }
}
