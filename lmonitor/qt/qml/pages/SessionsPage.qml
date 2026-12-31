import QtQuick
import QtQuick.Window
import Lmonitor
import "../Lmonitor/terms.js" as Terms
import "../components"

// Games are noticed automatically (a program drawing frames in front, seen by
// PresentMon); sessions of a minute or longer are saved on this PC.
// Left: the game picker on top, under it only that game's sessions by day: when, how long it was played, the line of its FPS and
// its average (1.42.0). Games are always recorded; there is no switch.
// Right (1.42.0, docs/design/sessions): one card that answers in this order - was it good, how much, how it went over
// time, what to do - and under it closed lines whose short answer is always seen: why, against the usual, heat and
// power, the game's settings, all numbers. What a session can do is in its right-click menu. Three text sizes only.
Item {
    id: page
    readonly property Item scroller: flick       // Back returns to the same place (Main.qml)
    readonly property var d: tools.sessions
    readonly property var items: d.items || []
    property int sel: -1
    // not kept: comparing, picking to delete, open menus
    function keep() { return {sel: sel, rows: rows} }
    function restore(k) {
        if (!items.some(function (s) { return s.id === k.sel })) return
        sel = k.sel; rows = k.rows || {why: true}
    }
    readonly property bool big: page.Window.visibility === Window.Maximized || page.Window.visibility === Window.FullScreen
    property bool stale: false              // the list changed while nobody saw the page
    // the page stays between visits (Main.qml): each one starts like a new page, with the session that was open
    function enter() {
        endSelect(); comparing = false; others = []; rows = {why: true}; flick.contentY = 0; fresh()
        var s = tools.sessionStart(items.map(function (x) { return x.id }))
        if (s !== sel) sel = s; else { if (stale) reload(); playIn() }
        stale = false
        seeSel.restart()
    }
    Connections { target: tools; function onSessionAsked() { if (page.visible) page.enter() } }      // from another page: enter() comes by itself
    function fresh() { sesMenu.close(false); moreTips = false; moreDrops = false; hot = -1; saved = ""; renaming = false; noting = false }
    property var rep: ({})
    property var rows: ({why: true})       // the lines that are open (1.43.0: "Why" from the start): they stay so from session to session
    function setRow(k, on) { if (!!rows[k] === on) return; var o = Object.assign({}, rows); o[k] = on; rows = o }
    property bool moreTips: false
    property bool moreDrops: false
    property int hot: -1                   // the drop pointed out on the chart
    property bool comparing: false         // ticking sessions in the list to stand beside the opened one
    property var others: []                // their ids: one = the two in detail, more = a table (engine SessionReport.compare_many)
    readonly property int most: 4          // beside the opened one: more columns could not be read
    readonly property int other: others.length ? others[0] : -1
    property var cmp: ({})
    property var many: ({})
    property string saved: ""
    property bool renaming: false
    property int suggested: -1              // the session Lmonitor picked to compare with (another click changes it)
    property bool noting: false             // writing the note of this session
    function startNote() { noteEdit.text = rep.note || ""; noting = true; noteEdit.forceActiveFocus() }
    function saveNote() { noting = false; tools.sessionNote(sel, noteEdit.text) }
    function startName() { renaming = true; nameEdit.text = rep.game || ""; nameEdit.selectAll(); nameEdit.forceActiveFocus() }
    function toggleCompare() {
        comparing = !comparing
        suggested = comparing ? tools.sessionSuggest(sel) : -1
        others = suggested >= 0 ? [suggested] : []
        flick.contentY = 0; bodyIn.restart()
    }
    // the name belongs to the program: every session of it, now and later, shows it
    function saveName() { tools.programRename(page.rep.exe || "", nameEdit.text); page.renaming = false }

    onItemsChanged: {
        var ids = items.map(function (x) { return x.id })
        // the newest one at first; coming back here from another page: the one that was open (tools remembers it)
        if (!page.visible && sel >= 0 && ids.indexOf(sel) >= 0) { stale = true; return }             // enter() chooses and reads
        var was = sel
        if (ids.indexOf(sel) < 0) sel = tools.sessionStart(ids)       // (its report is read by onSelChanged)
        else tools.sessionOpened(sel, ids[0])
        var left = others.filter(function (x) { return x !== sel && ids.indexOf(x) >= 0 })
        if (left.length !== others.length) others = left; else if (sel === was) reload()
    }
    onSelChanged: { if (sel >= 0 && items.length) tools.sessionOpened(sel, items[0].id)
                    fresh(); bodyIn.restart(); reload(); playIn() }
    onOthersChanged: compare()
    function reload() {
        rep = sel >= 0 ? tools.sessionReport(sel) : ({})
        compare()
    }
    // a tick in the list: only the comparison is worked out again, the report stays
    function compare() {
        // others[0], not "other": this runs while others changes, and other may still hold the old one
        cmp = comparing && others.length === 1 && others[0] !== sel ? tools.sessionCompare(sel, others[0]) : ({})
        many = comparing && others.length > 1 ? tools.sessionCompareMany(sel, others) : ({})
    }
    // a newly opened report comes alive once: its numbers count up and its line is drawn from the start to the end
    property real k: 1
    function playIn() { if (Motion.still) k = 1; else kIn.restart() }
    NumberAnimation { id: kIn; target: page; property: "k"; from: 0; to: 1; duration: Motion.ms(900); easing.type: Easing.OutCubic }
    // the right mouse button on a session (1.43.0: the only way to its menu, no buttons over the report): it opens, the menu beside the mouse
    property int menuId: -1                 // the session the menu is about
    function rowMenu(id, it, mx, my) {
        if (id === undefined || id < 0) return
        menuId = id; menuGame = null
        // while sessions are picked it is ticked, while comparing it stays as it is: the menu has the lines of that mode
        if (selecting) { if (!picked[id]) togglePick(id) }
        else if (!comparing) sel = id
        sesMenu.openAt(it, mx, my)
    }
    property var menuGame: null             // ... or the game it is about (the picker, a game in its list): the opened session stays
    function gameRowMenu(gr, it, mx, my) { if (!gr || !gr.sessions || !gr.sessions.length) return; menuGame = gr; sesMenu.openAt(it, mx, my) }
    function pick(id) {
        if (!comparing) { sel = id; return }
        if (id === sel) return
        var o = others.filter(function (x) { return x !== id })
        if (o.length === others.length) {
            if (o.length >= most) { var w = page.Window.window; if (w && w.toast) w.toast("You can compare up to 5 sessions at once."); return }
            o.push(id)
        }
        others = o
    }
    // 1.42.0: a program the person picked is watched (engine/watch.py); when it was stopped here, its report opens
    readonly property var w: d.watch || ({})
    property bool waitWatch: false
    onWChanged: if (waitWatch && !w.on && w.done !== undefined && w.done >= 0) {
        waitWatch = false
        if (w.done > 0) { if (comparing) toggleCompare(); sel = w.done }
        else { var win = page.Window.window; if (win && win.toast) win.toast("That was too short. Nothing was saved.") }
    }
    property bool selecting: false          // "Select" mode: pick sessions to delete
    property var picked: ({})               // session id -> true
    // 1.41.0 (engine SessionSmart): what limited the game moment by moment, its drops with their causes
    readonly property var sm: rep.smart || null
    // engine texts carry both languages; Tr.line keeps a Persian one right-to-left also when it starts with "FPS" or a file name
    function both(pair) { return pair ? (Tr.lang === "fa" ? Tr.line(pair[1]) : pair[0]) : "" }
    // the verdict answers "was it smooth?" in its first sentence; the rest comes under it
    function part(pair, first) {
        var t = pair ? pair[Tr.lang === "fa" ? 1 : 0] || "" : "", m = t.match(/^(.*?[.!?؟])\s+(.*)$/)
        t = m ? m[first ? 1 : 2] : first ? t : ""
        return Tr.lang === "fa" && t !== "" ? Tr.line(t) : t
    }
    // 1.42.0: on this page green = good / faster and yellow = slower, so the reasons and the parts have colours of their own
    // 1.43.0: the parts this session ran on, in their makers' colours; heat steps aside for AMD's red
    readonly property color cpuTone: Tokens.brand((rep.brands || {}).cpu, Tokens.cyan)
    readonly property color gpuTone: Tokens.brand((rep.brands || {}).gpu, Tokens.violet)
    readonly property bool redPart: [cpuTone, gpuTone].some(function (c) { return c.hslSaturation > 0.5 && (c.hslHue < 0.04 || c.hslHue > 0.96) })
    readonly property var stateColors: ({cap: Tokens.accent, gpu: gpuTone, cpu: cpuTone, power: redPart ? Tokens.warn : Tokens.hot, thermal: redPart ? Tokens.hot : Tokens.danger,
                                         loading: Tokens.dim, menu: Tokens.dim, pause: Tokens.dim, other: Tokens.lineStrong})
    readonly property var stateNames: ({cap: "FPS lock", gpu: "Graphics card", cpu: "Processor", power: "Power limit", thermal: "Heat",
                                        loading: "Loading", menu: "Menu", pause: "The game was behind another window", other: "Different reasons"})
    function mmss(s) { s = Math.max(0, Math.round(s || 0)); var h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60)
                       return (h ? h + ":" + ("0" + m).slice(-2) : m) + ":" + ("0" + s % 60).slice(-2) }
    function fpsTone(t) { return t === "good" ? Tokens.goodText : t === "low" ? Tokens.warnText : Tokens.sub }
    function fpsMark(t) { return t === "good" ? "▲ " : t === "low" ? "▼ " : "" }      // not by colour alone
    function tile(k) { var t = (rep.tiles || []).filter(function (x) { return x.key === k })[0]; return t && t.text !== null && t.text !== undefined ? t.text : null }
    readonly property bool cmpOlder: { var o = items.filter(function (x) { return x.id === other })[0], m = items.filter(function (x) { return x.id === sel })[0]; return !o || !m || items.indexOf(o) > items.indexOf(m) }
    // an empty value of the engine (None) arrives as undefined, not as null: ask this, never "=== null"
    function known(v) { return v !== null && v !== undefined && !isNaN(v) }
    function togglePick(id) { var o = Object.assign({}, picked); if (o[id]) delete o[id]; else o[id] = true; picked = o }
    function pickedIds() { return Object.keys(picked).map(function (x) { return parseInt(x) }) }
    function endSelect() { selecting = false; picked = ({}) }
    // the rows of the list, a step after `cur`: no row is ever thrown away (a row on its way out gave errors)
    property var listRows: []
    onCurChanged: Qt.callLater(syncRows)
    ListModel { id: made }
    property var tops: []                   // where each row begins: known before the rows are laid out, so only those in sight are built
    function syncRows() {
        var l = cur ? cur.sessions : [], t = [], y = 0
        for (var i = 0; i < l.length; ++i) { t.push(y); y += rowH(l[i]) + 3 + dayH(l, i) }
        tops = t; listRows = l
        while (made.count < listRows.length) made.append({n: made.count})
    }
    function rowH(se) { return se.note ? 72 : 52 }
    function dayH(l, i) { return i === 0 ? 28 : l[i - 1].day !== l[i].day ? 38 : 0 }      // a day's name above its first session
    // the game picker: the list shows the game that holds the opened session
    readonly property var groups: d.groups || []
    // by its number: another session of the same game leaves the list as it is (every row was worked out again at each click)
    readonly property int curAt: { for (var i = 0; i < groups.length; ++i) if (holds(groups[i], sel)) return i; return groups.length ? 0 : -1 }
    readonly property var cur: groups[curAt] || null
    function holds(gr, id) { for (var i = 0; i < gr.sessions.length; ++i) if (gr.sessions[i].id === id) return true; return false }
    function pickGame(gr) { if (comparing && !holds(gr, sel)) toggleCompare(); if (!holds(gr, sel) && gr.sessions.length) sel = gr.sessions[0].id }       // its newest session
    function allPicked(gr) { for (var i = 0; i < gr.sessions.length; ++i) if (!picked[gr.sessions[i].id]) return false; return gr.sessions.length > 0 }
    function pickGroup(gr) {
        var all = allPicked(gr), o = Object.assign({}, picked)
        for (var i = 0; i < gr.sessions.length; ++i) { if (all) delete o[gr.sessions[i].id]; else o[gr.sessions[i].id] = true }
        picked = o
    }

    // beside the page's name (Main.qml): the frame counter does not run (1.43.0: a small capsule, it was a box over the whole page)
    readonly property string off: page.d.off || ""
    property Component tag: off === "" ? null : offTag
    Component {
        id: offTag
        Rectangle {
            objectName: "fpsOff"
            width: offR.width + 18; height: 32; radius: 16; color: Tokens.tint(Tokens.warn, 0.08); border.width: 1; border.color: Tokens.tint(Tokens.warn, 0.28)
            HintArea { cursorShape: Qt.ArrowCursor; acceptedButtons: Qt.NoButton
                       text: ({admin: "To count FPS, Lmonitor must be opened as administrator. Without FPS it cannot record your games.",
                               presentmon: "The part that counts FPS (PresentMon) is not running. Without it, Lmonitor cannot record your games.",
                               presentmon_file: "The part that counts FPS (PresentMon) is missing. Install Lmonitor again to put it back."})[page.off] || "" }
            Row { id: offR; x: 12; height: parent.height; spacing: 8
                  Icon { name: "alert"; size: 14; color: Tokens.warn; anchors.verticalCenter: parent.verticalCenter }
                  Text { text: Tr.t("New games are not recorded"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 9; anchors.verticalCenter: parent.verticalCenter }
                  Pill { small: true; primary: true; height: 24; radius: 12; anchors.verticalCenter: parent.verticalCenter
                         label: ({admin: "Open as administrator", presentmon: "Start the FPS counter again"})[page.off] || "Open the download page"
                         onClicked: page.off === "presentmon_file" ? backend.openUpdatePage() : backend.fixMissing(page.off) } }
        }
    }
    property Component acts: Component {
        Row { spacing: 8
              Pill { visible: page.selecting; label: "Cancel"; onClicked: page.endSelect() }
              Pill { objectName: "stopCompare"; visible: page.comparing; icon: "compare"; label: "Stop comparing"; onClicked: page.toggleCompare() } }
    }

    Column {                                                 // ---- over the list
        id: notice
        width: parent.width; spacing: 14
        Card {                                               // a program is being watched: which one, since when, and how to end it
            objectName: "watchNote"
            visible: page.w.on === true
            width: parent.width; height: visible ? 56 : 0
            GameArt { x: 14; width: 32; anchors.verticalCenter: parent.verticalCenter; name: page.w.name || ""; exe: page.w.exe || "" }
            Column { x: 60; anchors.verticalCenter: parent.verticalCenter; width: parent.width - x - watchStop.width - 28; spacing: 1
                Text { width: parent.width; elide: Text.ElideRight; color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.6; font.weight: Font.DemiBold
                       text: page.w.on ? Tr.line(Tr.t("Watching: ") + "\u2068" + page.w.name + "\u2069") : "" }
                Text { width: parent.width; elide: Text.ElideRight; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8
                       text: page.w.ending ? Tr.t("Saving…") : Tr.line(Tr.t("Since ") + "\u2066" + (page.w.since || "") + "\u2069. " + Tr.t("It also ends by itself when you close the program.")) } }
            Pill { id: watchStop; objectName: "watchStop"; anchors.right: parent.right; anchors.rightMargin: 14; anchors.verticalCenter: parent.verticalCenter; small: true; primary: true; enabled: !page.w.ending
                   label: "Stop and see the report"; onClicked: { page.waitWatch = true; tools.watchStop() } }
        }
    }
    readonly property real listY: notice.height > 0 ? notice.height + 14 : 0

    Card {                                                   // nothing recorded yet
        Spot { name: "sessions" }
        visible: page.d.groups !== undefined && page.items.length === 0      // not before the list was read
        y: page.listY; width: parent.width; height: emptyCol.height + 72
        Column {
            id: emptyCol
            anchors.centerIn: parent; width: Math.min(560, parent.width - 40); spacing: 8
            Icon { anchors.horizontalCenter: parent.horizontalCenter; name: "game"; size: 34; color: Tokens.dim; stroke: 1.3 }
            Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; color: Tokens.text
                   text: Tr.t("No sessions yet")
                   font.family: Tokens.font; font.pointSize: 10.3; font.weight: Font.DemiBold }
            Text { width: parent.width; wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter
                   color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.4; lineHeight: 1.15
                   text: Tr.t("Play a game for at least a minute while Lmonitor is open. Here you then see how smooth it was, and why.") }
            Text { visible: !page.d.off && !!page.d.status; width: parent.width; horizontalAlignment: Text.AlignHCenter; text: Tr.t(page.d.status || ""); color: Tokens.dim
                   font.family: Tokens.font; font.pointSize: 8.4 }
            Pill { id: emptyWatch; visible: !page.w.on; anchors.horizontalCenter: parent.horizontalCenter; icon: "eye"; label: "Watch a program"; onClicked: watchMenu.openAt(emptyWatch) }
        }
    }

    // the three text sizes of this page: a text, the answer, a big number
    component Txt: Text { color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.6 }
    component Fact: Item {                                   // a name and its value, on one line
        property string name: ""
        property string value: ""
        property string term: ""
        width: parent ? parent.width : 300; height: 26
        Txt { id: factN; anchors.verticalCenter: parent.verticalCenter; width: Math.min(implicitWidth, parent.width * 0.6); elide: Text.ElideRight; text: Tr.t(parent.name); color: Tokens.sub }
        InfoDot { term: parent.term; anchors.verticalCenter: parent.verticalCenter; x: factN.width + 7 }
        Txt { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; text: parent.value }
    }
    component Dot: Row {                                     // a colour and what it means
        property color tone: Tokens.blue
        property string label: ""
        spacing: 7
        Rectangle { width: 10; height: 10; radius: 3; color: parent.tone; anchors.verticalCenter: parent.verticalCenter }
        Txt { text: parent.label; color: Tokens.sub }
    }
    component GameLine: Item {                               // a game: its tile, its name, how many sessions and how long
        id: gl
        property var gr: ({})
        GameArt { x: 12; anchors.verticalCenter: parent.verticalCenter; name: gl.gr.name || ""; exe: gl.gr.exe || "" }
        Column {
            x: 58; anchors.verticalCenter: parent.verticalCenter; width: parent.width - x - 6
            Txt { width: parent.width; elide: Text.ElideRight; text: gl.gr.name || ""; font.weight: Font.DemiBold }
            Txt { width: parent.width; elide: Text.ElideRight; color: Tokens.sub
                  text: Tr.line((gl.gr.live ? Tr.t("recording now") + " · " : "")
                                + (gl.gr.count || 0) + Tr.t(gl.gr.count === 1 ? " session" : " sessions") + " · " + Tr.t((gl.gr.total || "").replace(/^(\d+ h) .*$/, "$1"))) }
        }
    }

    // ---- the list: the game on top, its sessions under it
    Column {
        id: listCol
        visible: page.items.length > 0
        y: page.listY; width: Math.round(Math.max(272, Math.min(340, page.width * 0.25))); spacing: 10
        readonly property real room: page.height - page.listY - 20 - pickBox.height - 10 - (hintT.visible ? hintT.height + 10 : 0) - (delBar.visible ? delBar.height + 10 : 0)
        Card {                                               // ---- the game picker
            id: pickBox
            objectName: "gamePicker"
            Spot { name: "ses.game" }
            width: parent.width; height: 64
            activeFocusOnTab: true
            Accessible.role: Accessible.ComboBox; Accessible.name: page.cur ? page.cur.name : ""
            Keys.onSpacePressed: gameMenu.show()
            Keys.onReturnPressed: gameMenu.show()
            Keys.onMenuPressed: page.gameRowMenu(page.cur, pickBox, 40, height - 14)
            Rectangle { anchors.fill: parent; radius: Tokens.radiusCard; color: pma.containsMouse || gameMenu.open ? Tokens.accentA(0.08) : "transparent"
                        Behavior on color { ColorAnimation { duration: Motion.ms(110) } } }
            FocusRing {}
            GameLine { gr: page.cur || ({}); width: parent.width - 48; height: parent.height }
            Rectangle { anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter; width: 28; height: 28; radius: 8
                        color: Tokens.accentA(pma.containsMouse || gameMenu.open ? 0.26 : 0.15)
                        Icon { anchors.centerIn: parent; name: "chev"; size: 14; color: Tokens.accent
                               rotation: gameMenu.open ? 270 : 90; Behavior on rotation { NumberAnimation { duration: Motion.ms(220); easing.type: Easing.OutCubic } } } }
            MouseArea { id: pma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; acceptedButtons: Qt.LeftButton | Qt.RightButton
                        onClicked: function (m) { if (m.button === Qt.RightButton) page.gameRowMenu(page.cur, pma, m.x, m.y); else gameMenu.show() } }
        }
        Txt { id: hintT; visible: page.comparing; x: 6; width: parent.width - 12; wrapMode: Text.WordWrap; color: Tokens.accent
              text: Tr.t(page.others.length ? "Tick more sessions if you like, up to 5 together." : "Tick the sessions to compare with.") }
        Card {
            id: listCard
            Spot { name: "ses.list" }
            // not longer than the report beside it (a short report left the list hanging far below it), but never under four sessions
            // (not while comparing: then the list is what the person works with, and the report beside it can be two lines)
            readonly property real beside: page.comparing ? listCol.room : Math.max(250, dcol.height - y)
            width: parent.width; height: Math.min(listCol.room, gcol.height + 16, beside)
            // the keyboard (1.42.0): Tab reaches the list, Up / Down move, Space / Enter choose what a click would
            property int mark: 0
            readonly property var all: page.cur ? page.cur.sessions : []
            activeFocusOnTab: true
            onActiveFocusChanged: if (activeFocus) { mark = Math.max(0, all.findIndex(function (s) { return s.id === page.sel })); see() }
            // coming back to an older session: the list shows it, not its top
            Timer { id: seeSel; running: true; interval: 150; onTriggered: { listCard.mark = Math.max(0, listCard.all.findIndex(function (s) { return s.id === page.sel })); listCard.see() } }
            function move(d) { Motion.keys = true; mark = Math.max(0, Math.min(all.length - 1, mark + d)); see() }
            function see() {
                var it = sesRep.itemAt(mark)
                if (it) lv.contentY = Math.max(0, Math.min(Math.max(it.y + it.height - lv.height, Math.min(lv.contentY, it.y)), lv.contentHeight - lv.height))
            }
            function menu() { var s = all[mark], it = sesRep.itemAt(mark); if (s && it) { Motion.keys = true; page.rowMenu(s.id, it, 40, it.height - 14) } }
            Keys.onMenuPressed: menu()
            Keys.onPressed: function (e) { if (e.key === Qt.Key_F10 && (e.modifiers & Qt.ShiftModifier)) { e.accepted = true; menu() } }
            function press() { var s = all[mark]; if (s) page.selecting ? page.togglePick(s.id) : page.pick(s.id) }
            Keys.onUpPressed: move(-1)
            Keys.onDownPressed: move(1)
            Keys.onSpacePressed: press()
            Keys.onReturnPressed: press()
            MouseArea { id: listMa; anchors.fill: parent; acceptedButtons: Qt.RightButton; onClicked: function (m) { page.rowMenu(page.sel, listMa, m.x, m.y) } }      // a day's name, the room under the last one
            Flickable {
                id: lv
                anchors.fill: parent; anchors.margins: 8; clip: true; contentHeight: gcol.height; boundsBehavior: Flickable.StopAtBounds
                Column {
                    id: gcol; width: lv.width
                    Item {                                   // while picking sessions to delete: all of this game at once
                        visible: page.selecting; width: parent.width; height: visible ? 38 : 0
                        Check { x: 10; anchors.verticalCenter: parent.verticalCenter; checked: page.selecting && !!page.cur && page.allPicked(page.cur)
                                onToggled: page.pickGroup(page.cur) }
                        Txt { x: 38; anchors.verticalCenter: parent.verticalCenter; text: Tr.t("All sessions of this game"); font.weight: Font.DemiBold }
                        MouseArea { anchors.fill: parent; z: -1; cursorShape: Qt.PointingHandCursor; onClicked: page.pickGroup(page.cur) }
                    }
                    Repeater {                               // its sessions, the newest first
                        id: sesRep
                        model: made                          // rows are only added: another game fills the same rows; the ones it does not need are hidden
                        delegate: Item {
                            id: row
                            readonly property bool used: index < page.listRows.length
                            visible: used
                            readonly property var se: page.listRows[index] || ({})
                            readonly property bool isSel: !page.selecting && se.id === page.sel
                            readonly property bool isOther: page.comparing && page.others.indexOf(se.id) >= 0
                            readonly property bool ticks: page.selecting || page.comparing
                            readonly property real dayH: used ? page.dayH(page.listRows, index) : 0
                            readonly property bool newDay: dayH > 0
                            readonly property real rowH: page.rowH(se)
                            readonly property real x0: ticks ? 40 : 14
                            readonly property real from: page.tops[index] || 0
                            readonly property bool near: used && from + height > lv.contentY - 200 && from < lv.contentY + lv.height + 200       // only the rows that can be seen are built
                            width: gcol.width; height: rowH + 3 + dayH
                            Loader { anchors.fill: parent; active: row.near; sourceComponent: Item {
                            Txt { visible: row.newDay; x: 10; y: row.dayH - 25; text: Tr.lang === "fa" && row.se.day_fa ? Tr.t(row.se.day_fa) : Tr.t(row.se.day || ""); color: Tokens.sub }
                            Rectangle { y: row.dayH; width: parent.width; height: row.rowH; radius: 12
                                        readonly property bool marked: listCard.activeFocus && Motion.keys && listCard.mark === index
                                        border.width: marked ? 2 : row.isOther ? 1 : 0; border.color: marked ? Tokens.accent : Tokens.accentA(0.55)
                                        color: row.isSel ? Tokens.accentA(0.16) : row.isOther ? Tokens.accentA(0.07) : rma.containsMouse ? Tokens.well : "transparent"
                                        Behavior on color { ColorAnimation { duration: Motion.ms(110) } }
                                        Rectangle { x: 0; anchors.verticalCenter: parent.verticalCenter; width: 3; radius: 1.5; color: Tokens.accent       // the opened one
                                                    height: row.isSel ? 26 : 0; Behavior on height { NumberAnimation { duration: Motion.ms(240); easing.type: Easing.OutCubic } } } }
                            Check { activeFocusOnTab: false; visible: row.ticks; x: 12; y: row.dayH + 26 - height / 2; opacity: page.comparing && row.isSel ? 0.5 : 1
                                    checked: page.selecting ? !!page.picked[row.se.id] : row.isSel || row.isOther
                                    onToggled: page.selecting ? page.togglePick(row.se.id) : page.pick(row.se.id) }
                            Column {                         // when, and under it how long it was played
                                x: row.x0; y: row.dayH + 26 - height / 2; spacing: 1
                                Row { spacing: 5
                                      Icon { visible: !!row.se.bench; name: "play"; size: 12; color: Tokens.sub; anchors.verticalCenter: parent.verticalCenter }
                                      Txt { text: Tr.line(row.se.time || ""); font.weight: Font.DemiBold } }
                                Row { objectName: "playedFor"; spacing: 5
                                      Icon { name: "clock"; size: 12; color: Tokens.dim; anchors.verticalCenter: parent.verticalCenter }
                                      Txt { text: Tr.line(Tr.t(row.se.dur || "")); color: Tokens.sub } }
                            }
                            Loader {                         // how its FPS went; only in a big window (user, 2026-12-23): a small one keeps the number with its arrow
                                x: row.x0 + (Tr.rtl ? 138 : 92); y: row.dayH + 12; width: fpsT.x - x - 26; height: 28      // after the longest "2 h 54 min"
                                active: page.big && row.near && width >= 40 && (row.se.spark || []).length > 3
                                sourceComponent: PlainChart { bare: true; enabled: false; opacity: row.isSel ? 1 : 0.7; series: [row.se.spark]; colors: [row.se.tone === "low" ? Tokens.warn : row.se.tone === "good" ? Tokens.good : Tokens.blue] }
                            }
                            Txt { id: fpsT; anchors.right: parent.right; anchors.rightMargin: 12; y: row.dayH + 26 - height / 2; font.weight: Font.DemiBold
                                  color: row.se.live ? Tokens.accent : row.se.tone === "good" || row.se.tone === "low" ? page.fpsTone(row.se.tone) : row.isSel ? Tokens.text : Tokens.sub
                                  text: row.se.live ? Tr.t("recording now") : page.known(row.se.avg_fps) ? Tr.line(page.fpsMark(row.se.tone) + "\u2066" + Math.round(row.se.avg_fps) + " FPS\u2069") : row.se.use ? "\u2066CPU " + row.se.use + "\u2069" : Tr.t("FPS not measured") }
                            Rectangle { objectName: "roughDot"; visible: !!row.se.rough; anchors.right: fpsT.left; anchors.rightMargin: 8; y: row.dayH + 26 - height / 2; width: 7; height: 7; radius: 3.5; color: Tokens.warn }      // not smooth; the smooth ones have no mark
                            Txt { visible: !!row.se.note; x: row.x0; y: row.dayH + 46; width: parent.width - x - 12; elide: Text.ElideRight; text: row.se.note || ""; textFormat: Text.PlainText; color: Tokens.sub }
                            HintArea { id: rma; objectName: "sessionRow"; anchors.topMargin: row.dayH; z: -1
                                       text: page.comparing && row.isSel ? "This is the session you opened." : row.se.rough ? "The yellow dot: this game was not smooth" : row.se.tone === "good" ? "Faster than this game's usual" : row.se.tone === "low" ? "Slower than this game's usual" : ""
                                       acceptedButtons: Qt.LeftButton | Qt.RightButton
                                       onClicked: function (m) { if (m.button === Qt.RightButton) page.rowMenu(row.se.id, rma, m.x, m.y); else if (page.selecting) page.togglePick(row.se.id); else page.pick(row.se.id) } }
                            } }
                        }
                    }
                }
            }
        }
        Item {                                               // delete what was picked
            id: delBar
            visible: page.selecting
            width: parent.width; height: 32
            readonly property int n: page.pickedIds().length
            Txt { x: 6; anchors.verticalCenter: parent.verticalCenter; color: Tokens.sub; visible: !delBtn.asking
                  text: delBar.n === 1 ? Tr.t("1 session picked") : Tr.line(delBar.n + Tr.t(" sessions picked")) }
            ConfirmButton { id: delBtn; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; danger: true; small: true; icon: "trash"
                            ready: delBar.n > 0; label: Tr.t("Delete")
                            question: delBar.n === 1 ? Tr.t("Delete 1 session?") : Tr.line(Tr.t("Delete ") + delBar.n + Tr.t(" sessions?"))
                            onConfirmed: { tools.sessionsDelete(page.pickedIds()); page.endSelect() } }
        }
    }
    PopMenu {                                                // ---- the picker's list of games
        id: gameMenu
        objectName: "gameList"
        owner: pickBox; x: listCol.x; y: page.listY + pickBox.height + 6; width: listCol.width; room: page.height - y - 20
        Repeater {
            model: gameMenu.built ? page.groups : []
            Item {
                id: go
                readonly property bool on: !!page.cur && page.cur.exe === modelData.exe
                width: parent.width; height: 54
                activeFocusOnTab: true
                Accessible.role: Accessible.MenuItem; Accessible.name: modelData.name || ""
                function press() { gameMenu.close(Motion.keys); page.pickGame(modelData) }
                Keys.onMenuPressed: { Motion.keys = true; page.gameRowMenu(modelData, go, 40, go.height - 14) }
                Keys.onSpacePressed: press()
                Keys.onReturnPressed: press()
                Rectangle { anchors.fill: parent; radius: 10; color: goMa.containsMouse || (sesMenu.open && sesMenu.forGame && page.menuGame.exe === modelData.exe) || (go.activeFocus && Motion.keys) ? Tokens.accentA(0.14) : go.on ? Tokens.accentA(0.10) : "transparent" }
                FocusRing { gap: -1; radius: 10 }
                GameLine { anchors.fill: parent; gr: modelData }
                MouseArea { id: goMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; acceptedButtons: Qt.LeftButton | Qt.RightButton
                            onClicked: function (m) { if (m.button === Qt.RightButton) page.gameRowMenu(modelData, goMa, m.x, m.y); else go.press() } }
            }
        }
    }
    PopMenu {                                                // ---- everything a session can do: the right mouse button on it (list or report), or the Menu key
        id: sesMenu
        objectName: "sessionMenu"
        width: 256; area: page; owner: listCard
        function pick(f) { close(Motion.keys); gameMenu.close(false); f() }
        readonly property bool forGame: page.menuGame !== null
        readonly property bool plain: !forGame && !page.selecting && !page.comparing
        // ---- a game: all its sessions
        function ofGame(f) { var gr = page.menuGame; pick(function () { if (page.comparing) page.toggleCompare(); f(gr) }) }
        PopRow { objectName: "gameOpen"; icon: "game"; text: "Show this game's sessions"; visible: sesMenu.forGame && (!page.cur || page.menuGame.exe !== page.cur.exe); height: visible ? 36 : 0
                 onClicked: sesMenu.ofGame(function (gr) { page.pickGame(gr) }) }
        PopRow { objectName: "gameName"; icon: "tag"; text: "Change the game's name"; visible: sesMenu.forGame && !page.menuGame.sessions[0].bench; height: visible ? 36 : 0
                 onClicked: sesMenu.ofGame(function (gr) { page.endSelect(); page.pickGame(gr); flick.contentY = 0; page.startName() }) }
        PopRow { objectName: "gamePick"; icon: "ok"; text: "Select several sessions"; visible: sesMenu.forGame && !page.selecting; height: visible ? 36 : 0
                 onClicked: sesMenu.ofGame(function (gr) { page.pickGame(gr); page.picked = ({}); page.selecting = true }) }
        Item { visible: sesMenu.forGame; width: parent.width; height: visible ? 9 : 0; Rectangle { x: 8; y: 4; width: parent.width - 16; height: 1; color: Tokens.line } }
        PopRow { objectName: "gameDelete"; icon: "trash"; danger: true; text: "Delete all its sessions"; ask: "Delete all of them? Click again"; visible: sesMenu.forGame; height: visible ? 36 : 0
                 onClicked: sesMenu.ofGame(function (gr) { page.endSelect(); tools.sessionsDelete(gr.sessions.map(function (x) { return x.id })) }) }
        // ---- while comparing
        PopRow { objectName: "cmpToggle"; readonly property bool isIn: page.others.indexOf(page.menuId) >= 0
                 visible: !sesMenu.forGame && page.comparing && page.menuId !== page.sel; height: visible ? 36 : 0; icon: isIn ? "x" : "compare"
                 text: isIn ? "Take it out of the comparison" : "Add it to the comparison"; onClicked: sesMenu.pick(function () { page.pick(page.menuId) }) }
        PopRow { objectName: "cmpOpen"; icon: "file"; text: "Open only this session"; visible: !sesMenu.forGame && page.comparing; height: visible ? 36 : 0
                 onClicked: sesMenu.pick(function () { var id = page.menuId; page.toggleCompare(); page.sel = id }) }
        PopRow { objectName: "cmpStop"; icon: "compare"; text: "Stop comparing"; visible: !sesMenu.forGame && page.comparing; height: visible ? 36 : 0; onClicked: sesMenu.pick(page.toggleCompare) }
        // ---- while picking several
        PopRow { objectName: "pickAll"; icon: "ok"; text: "All sessions of this game"; on: visible && !!page.cur && page.allPicked(page.cur); visible: !sesMenu.forGame && page.selecting; height: visible ? 36 : 0
                 onClicked: sesMenu.pick(function () { page.pickGroup(page.cur) }) }
        PopRow { objectName: "pickStop"; icon: "x"; text: "Cancel"; visible: !sesMenu.forGame && page.selecting; height: visible ? 36 : 0; onClicked: sesMenu.pick(page.endSelect) }
        PopRow { objectName: "pickDelete"; icon: "trash"; danger: true; visible: !sesMenu.forGame && page.selecting && page.pickedIds().length > 0; height: visible ? 36 : 0
                 text: page.pickedIds().length === 1 ? "Delete 1 session" : "Delete the ticked sessions"; ask: "Delete it? Click again"
                 onClicked: sesMenu.pick(function () { tools.sessionsDelete(page.pickedIds()); page.endSelect() }) }
        // ---- one session
        PopRow { objectName: "shareSession"; icon: "image"; text: "Share as a picture"; visible: sesMenu.plain && !page.rep.live && !page.rep.prog; height: visible ? 36 : 0
                 onClicked: sesMenu.pick(function () { page.Window.window.openShare(page.sel) }) }
        PopRow { objectName: "compareSession"; icon: "compare"; text: "Compare with another session"; visible: sesMenu.plain && !!page.cur && page.cur.sessions.length > 1 && !page.rep.prog; height: visible ? 36 : 0
                 onClicked: sesMenu.pick(page.toggleCompare) }
        PopRow { icon: "edit"; text: page.rep.note ? "Change the note" : "Add a note"; visible: sesMenu.plain && !page.rep.bench; height: visible ? 36 : 0; onClicked: sesMenu.pick(page.startNote) }
        PopRow { icon: "tag"; text: page.rep.watch ? "Change the program's name" : "Change the game's name"; visible: sesMenu.plain && !page.rep.bench; height: visible ? 36 : 0; onClicked: sesMenu.pick(page.startName) }
        PopRow { icon: "file"; text: "Save a file for an AI to read"; visible: sesMenu.plain && !page.rep.prog; height: visible ? 36 : 0
                 onClicked: sesMenu.pick(function () { var p = tools.sessionAiExport(page.sel); page.saved = p !== "" ? p : "!"; flick.contentY = 0 }) }
        PopRow { objectName: "watchProgram"; icon: "eye"; text: "Watch a program"; visible: sesMenu.plain && !page.w.on; height: visible ? 36 : 0; onClicked: sesMenu.pick(function () { watchMenu.openBeside(sesMenu) }) }
        PopRow { icon: "ok"; text: "Select several sessions"; visible: sesMenu.plain; height: visible ? 36 : 0; onClicked: sesMenu.pick(function () { var o = {}; o[page.sel] = true; page.picked = o; page.selecting = true }) }
        Item { visible: sesMenu.plain; width: parent.width; height: visible ? 9 : 0; Rectangle { x: 8; y: 4; width: parent.width - 16; height: 1; color: Tokens.line } }
        PopRow { objectName: "deleteSession"; visible: sesMenu.plain; height: visible ? 36 : 0; icon: "trash"; danger: true; text: "Delete this session"; ask: "Delete it? Click again"; onClicked: sesMenu.pick(function () { tools.sessionsDelete([page.sel]) }) }
    }

    PopMenu {                                                // ---- the open programs, to pick the one to watch
        id: watchMenu
        objectName: "watchMenu"
        width: 320
        function openBeside(m) { owner = listCard; tools.watchLook(); x = Math.max(8, Math.min(page.width - width - 8, m.x)); y = Math.max(8, Math.min(m.y, page.height - 320)); room = page.height - y - 12; show() }
        function openAt(it) {
            owner = it; tools.watchLook()
            var p = it.mapToItem(page, it.width, it.height)
            x = Math.max(8, Math.min(page.width - width - 8, p.x - width)); y = p.y + 8; room = Math.max(200, page.height - y - 12); show()
        }
        Text { x: 12; width: parent.width - 24; topPadding: 8; bottomPadding: 8; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8
               text: Tr.t(page.w.safe ? "A game with anti-cheat is open. Until you close it, Lmonitor does not look at other programs."
                          : page.w.looking || !page.w.ready ? "Looking for open programs…"
                          : (page.w.programs || []).length ? "Which open program should Lmonitor watch? It does not have to be a game."
                          : "No open program was found. Open it first, then come back here.") }
        Repeater {
            model: watchMenu.built && !page.w.looking && !page.w.safe ? page.w.programs || [] : []
            PopRow { objectName: "watchPick"; raw: true; text: modelData.name; height: 42; picture: Component { GameArt { width: 28; name: modelData.name; exe: modelData.exe } }
                     onClicked: { watchMenu.close(Motion.keys); page.waitWatch = false; if (tools.watchStart(modelData.pid)) flick.contentY = 0 } }
        }
    }

    Spot { name: "sessions"; part: flick }
    Flickable {                                              // the report
        id: flick
        visible: page.items.length > 0 && page.sel >= 0
        x: listCol.width + 14; y: page.listY; width: parent.width - x; height: parent.height - y
        contentWidth: width; contentHeight: dcol.height + 32; clip: page.listY > 0      // (never over the intro line)
        boundsBehavior: Flickable.StopAtBounds
        onContentYChanged: sesMenu.close(false)
        Column {
            id: dcol; width: parent.width; spacing: 14

            Card {                                           // where the file went
                visible: page.saved !== ""; width: dcol.width; height: visible ? savedCol.height + 28 : 0
                Column {
                    id: savedCol; x: 18; y: 14; width: parent.width - 36 - (openPic.visible ? openPic.width + 12 : 0); spacing: 4
                    Txt { text: page.saved === "!" ? Tr.t("The file could not be saved.") : Tr.t("The file for an AI is saved here:")
                          color: page.saved === "!" ? Tokens.danger : Tokens.text; font.weight: Font.DemiBold }
                    TextEdit { visible: page.saved !== "!"; width: parent.width; wrapMode: TextEdit.WrapAnywhere
                               readOnly: true; selectByMouse: true; text: page.saved; color: Tokens.sub
                               id: savedPath
                               transform: Scale { origin.x: savedPath.width / 2; xScale: Tr.rtl ? -1 : 1 }
                               horizontalAlignment: Tr.rtl ? TextEdit.AlignRight : TextEdit.AlignLeft
                               selectionColor: Tokens.accentA(0.4); font.family: Tokens.font; font.pointSize: 9.6 }
                }
                Pill { id: openPic; visible: page.saved !== "!"; anchors.right: parent.right; anchors.rightMargin: 14
                       anchors.verticalCenter: parent.verticalCenter; small: true; label: Tr.t("Show in folder")
                       onClicked: tools.showFile(page.saved) }
            }
            Card {
                id: report
                width: dcol.width; height: rcol.height + 28
                MouseArea { id: repMa; anchors.fill: parent; acceptedButtons: Qt.RightButton; onClicked: function (m) { page.rowMenu(page.sel, repMa, m.x, m.y) } }
                Column {
                    id: rcol; x: 22; y: 18; width: parent.width - 44
                    Item {                                   // ---- the game and when
                        width: parent.width; height: 46
                        GameArt { id: bigArt; visible: page.renaming; width: 44; anchors.verticalCenter: parent.verticalCenter; name: page.rep.game || ""; exe: page.rep.exe || ""; bench: !!page.rep.bench }
                        Column {
                            visible: !page.renaming
                            x: bigArt.visible ? 56 : 0; anchors.verticalCenter: parent.verticalCenter; width: rcol.width - x; spacing: 1
                            Txt { objectName: "sessionWhen"; width: parent.width; elide: Text.ElideRight; font.pointSize: 11; font.weight: Font.Bold
                                  text: Tr.line(Tr.t(page.rep.when || "") + (page.rep.live ? Tr.t("  ·  still recording") : "")) }
                            Txt { visible: text !== ""; width: parent.width; elide: Text.ElideRight; color: Tokens.sub      // the whole time, only when menus and loading were left out of "Played"
                                  text: Tr.line([page.rep.title ? page.rep.game_name : "", page.rep.dur && page.rep.dur !== page.rep.played ? Tr.t("Whole session: ") + Tr.t(page.rep.dur) : ""].filter(function (x) { return x }).join("  ·  ")) }
                        }
                        Rectangle {
                            visible: page.renaming; x: 56; width: parent.width - 56; height: 36; radius: 9; anchors.verticalCenter: parent.verticalCenter
                            color: Tokens.cardHi; border.width: 1; border.color: Tokens.accent
                            TextInput {
                                id: nameEdit
                                x: 10; width: parent.width - 20 - doneRow.width; anchors.verticalCenter: parent.verticalCenter
                                color: Tokens.text; selectionColor: Tokens.accentA(0.4); maximumLength: 60; clip: true
                                font.family: Tokens.font; font.pointSize: 9.6
                                transform: Scale { origin.x: nameEdit.width / 2; xScale: Tr.rtl ? -1 : 1 }
                                horizontalAlignment: Tr.rtl ? TextInput.AlignRight : TextInput.AlignLeft
                                onAccepted: page.saveName()
                                Keys.onEscapePressed: page.renaming = false
                            }
                            Row { id: doneRow; anchors.right: parent.right; anchors.rightMargin: 5; anchors.verticalCenter: parent.verticalCenter; spacing: 4
                                Pill { small: true; label: Tr.t("Save"); primary: true; onClicked: page.saveName() }
                                Pill { small: true; label: Tr.t("Cancel"); onClicked: page.renaming = false } }
                        }
                    }
                    Txt { visible: page.renaming; topPadding: 10; width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub
                          text: Tr.t(page.rep.watch ? "This name is shown for every session of this program. Leave it empty for the program's own name." : "This name is shown for every session of this game. Leave it empty for the game's own name.") }
                    Item {                                   // 1.42.0: the user's own words about this session (written from the menu)
                        objectName: "sessionNote"
                        visible: page.noting || !!page.rep.note
                        width: parent.width; height: visible ? (page.noting ? 48 : noteT.height + 14) : 0
                        Txt { id: noteT; visible: !page.noting; y: 12; width: parent.width; wrapMode: Text.WordWrap; textFormat: Text.PlainText; text: page.rep.note || ""
                              HintArea { text: "Your own note. Click to change it."; onClicked: page.startNote() } }
                        Rectangle {
                            visible: page.noting; y: 12; width: parent.width; height: 36; radius: 9; color: Tokens.cardHi; border.width: 1; border.color: Tokens.accent
                            TextInput {
                                id: noteEdit
                                x: 10; width: parent.width - 20 - noteBtns.width; anchors.verticalCenter: parent.verticalCenter
                                color: Tokens.text; selectionColor: Tokens.accentA(0.4); maximumLength: 120; clip: true
                                font.family: Tokens.font; font.pointSize: 9.6
                                transform: Scale { origin.x: noteEdit.width / 2; xScale: Tr.rtl ? -1 : 1 }
                                horizontalAlignment: Tr.rtl ? TextInput.AlignRight : TextInput.AlignLeft
                                onAccepted: page.saveNote()
                                Keys.onEscapePressed: page.noting = false
                            }
                            Txt { visible: noteEdit.text === ""; x: 12; anchors.verticalCenter: parent.verticalCenter; text: Tr.t("For example: after lowering the shadows"); color: Tokens.dim }
                            Row { id: noteBtns; anchors.right: parent.right; anchors.rightMargin: 5; anchors.verticalCenter: parent.verticalCenter; spacing: 4
                                Pill { small: true; label: Tr.t("Save"); primary: true; onClicked: page.saveNote() }
                                Pill { small: true; label: Tr.t("Cancel"); onClicked: page.noting = false } }
                        }
                    }
                    Item {
                        id: body
                        width: parent.width; height: page.comparing ? cCol.height : sCol.height
                        NumberAnimation { id: bodyIn; target: body; property: "opacity"; from: 0.15; to: 1; duration: Motion.ms(240); easing.type: Easing.OutCubic }

                        Column {                             // ---- the comparison takes the report's place
                            id: cCol; visible: page.comparing; width: parent.width; topPadding: 18; bottomPadding: 8; spacing: 12
                            Text { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.text; font.family: Tokens.font; font.pixelSize: 18; font.weight: Font.Bold
                                   text: !page.others.length ? Tr.t("Which sessions should it be compared with?") : page.others.length > 1 ? (page.many.ok ? Tr.line((page.others.length + 1) + Tr.t(" sessions side by side")) : Tr.t("These sessions cannot be compared")) : page.cmp.ok ? Tr.line(Tr.t("Compared with ") + Tr.t((page.cmpOlder ? page.cmp.before : page.cmp.after) || "")) : Tr.t("These two cannot be compared") }
                            Txt { visible: !page.others.length; width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub
                                  text: Tr.t("Tick one or more in the list. For example, one from before you cleaned the fans or changed a setting.") }
                            Txt { visible: page.other >= 0 && page.cmp.ok === true; width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub
                                  text: Tr.t(page.cmpOlder ? "The first number is from that session, the second one is from this one." : "The first number is from this session, the second one is from that one.") }
                            Item {                           // 1.42.0: the session it starts with is only a suggestion
                                objectName: "cmpSuggested"
                                visible: page.others.length === 1 && page.other === page.suggested; width: parent.width; height: Math.max(sugT.height, sugB.height)
                                Txt { id: sugT; width: parent.width - sugB.width - 12; anchors.verticalCenter: parent.verticalCenter; wrapMode: Text.WordWrap; color: Tokens.sub
                                      text: Tr.t("Lmonitor suggests the last session that looks like this one.") }
                                Pill { id: sugB; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; small: true; label: Tr.t("Choose another one")
                                       onClicked: { page.suggested = -1; page.others = []; listCard.forceActiveFocus() } }
                            }
                            Txt { visible: page.other >= 0 && !!page.cmp.note; width: parent.width; wrapMode: Text.WordWrap; color: Tokens.warnText; text: Tr.t(page.cmp.note || "") }
                            Txt { visible: page.others.length > 1 && !!page.many.note; width: parent.width; wrapMode: Text.WordWrap; color: Tokens.warnText; text: Tr.t(page.many.note || "") }
                            Column {                         // three or more: a table, one column for each session, the oldest first
                                id: mt
                                objectName: "cmpMany"
                                readonly property var cols: page.many.ok ? page.many.cols : []
                                readonly property real nameW: Math.max(104, Math.min(170, width * 0.17))
                                readonly property real colW: (width - nameW) / Math.max(1, cols.length)
                                visible: cols.length > 0; width: parent.width
                                Item {
                                    id: mtHead
                                    readonly property real tall: mt.colW < 170 ? 94 : 62      // narrow: the date and the length wrap instead of being cut
                                    width: parent.width; height: tall
                                    Repeater { model: mt.cols
                                        Item { x: mt.nameW + index * mt.colW; width: mt.colW; height: mtHead.tall
                                               Rectangle { visible: modelData.base; anchors.fill: parent; anchors.rightMargin: 6; radius: 10; color: Tokens.accentA(0.12) }
                                               Column { x: 10; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 22; spacing: 1
                                                        Txt { width: parent.width; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight; font.weight: Font.DemiBold; color: modelData.base ? Tokens.accent : Tokens.text; text: modelData.base ? Tr.t("This session") : Tr.line(Tr.t(modelData.when)) }
                                                        Txt { width: parent.width; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight; color: Tokens.sub; text: Tr.line((modelData.base ? Tr.t(modelData.when) : Tr.t(modelData.dur))) } } } }
                                }
                                Repeater {
                                    model: page.many.ok ? page.many.rows : []
                                    Item {
                                        id: mr
                                        readonly property var cells: modelData.cells
                                        readonly property string unit: modelData.unit
                                        readonly property bool pct: modelData.pct
                                        readonly property real full: cells.reduce(function (a, c) { return Math.max(a, c.value || 0) }, 1)
                                        width: mt.width; height: 62
                                        Rectangle { width: parent.width; height: 1; color: Tokens.line }
                                        Txt { id: mrT; anchors.verticalCenter: parent.verticalCenter; width: Math.min(implicitWidth, mt.nameW - 26); wrapMode: Text.WordWrap; maximumLineCount: 2; text: Tr.t(modelData.label) }
                                        InfoDot { term: Terms.of(modelData.label); anchors.verticalCenter: parent.verticalCenter; x: mrT.width + 6 }
                                        Repeater { model: mr.cells
                                            Item {
                                                x: mt.nameW + index * mt.colW; width: mt.colW; height: mr.height
                                                readonly property color tone: modelData.better === true ? Tokens.goodText : modelData.better === false ? Tokens.warnText : Tokens.sub
                                                Row { x: 10; y: 10; spacing: 8
                                                      Text { text: !page.known(modelData.value) ? "—" : Math.round(modelData.value) + (mr.unit === "°C" ? "°" : mr.unit ? " " + mr.unit : ""); color: !page.known(modelData.value) ? Tokens.dim : Tokens.text
                                                             font.family: Tokens.fontDisplay; font.pixelSize: 19; font.weight: Font.Bold }
                                                      Icon { visible: modelData.best; name: "check"; size: 13; stroke: 3; color: Tokens.goodText; anchors.verticalCenter: parent.verticalCenter }
                                                      Txt { visible: typeof modelData.diff === "number"; anchors.verticalCenter: parent.verticalCenter; color: parent.parent.tone; font.pointSize: 8.6
                                                            text: typeof modelData.diff !== "number" ? "" : modelData.diff === 0 ? Tr.t("the same") : "\u2066" + (modelData.diff > 0 ? "+" : "−") + Math.abs(modelData.diff) + (mr.pct ? "%" : mr.unit === "°C" ? "°" : "") + "\u2069" } }
                                                Rectangle { x: 10; y: 42; width: parent.width - 26; height: 5; radius: 2.5; color: Tokens.well
                                                            Rectangle { height: 5; radius: 2.5; width: parent.width * (modelData.value || 0) / mr.full * page.k; color: modelData.best ? Tokens.good : mt.cols[index] && mt.cols[index].base ? Tokens.accent : Tokens.accentA(0.5) } }
                                            } }
                                    }
                                }
                                Rectangle { width: parent.width; height: 1; color: Tokens.line }
                                Txt { topPadding: 10; width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub; text: Tr.t("The small numbers show the difference to the session you opened. A tick marks the best one.") }
                                Repeater { model: mt.cols.filter(function (c) { return !c.fair })
                                    Txt { width: mt.width; topPadding: 6; wrapMode: Text.WordWrap; color: Tokens.warnText
                                          text: Tr.line(Tr.t("Not a fair comparison with ") + Tr.t(modelData.when) + ": " + modelData.why.map(function (w) { return page.both(w) }).join(" ")) } }
                            }
                            Repeater { model: [["Your note, before: ", page.cmp.before_note], ["Your note, after: ", page.cmp.after_note]].filter(function (x) { return page.cmp.ok === true && !!x[1] })
                                Txt { width: cCol.width; wrapMode: Text.WordWrap; textFormat: Text.PlainText; text: Tr.t(modelData[0]) + modelData[1] } }
                            Column {                         // 1.42.0: the two were not played under the same conditions
                                objectName: "cmpUnfair"
                                visible: (page.cmp.unfair || []).length > 0
                                width: parent.width; spacing: 4
                                Txt { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.warnText; font.weight: Font.DemiBold; text: Tr.t("This is not a fair comparison.") }
                                Repeater { model: page.cmp.unfair || []
                                    Txt { width: cCol.width; wrapMode: Text.WordWrap; text: page.both(modelData) } }
                                Txt { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub; text: Tr.t("The numbers are correct, but they do not show if your PC got faster or slower.") }
                            }
                            Column {
                                width: parent.width; visible: page.cmp.ok === true
                                Repeater {
                                    model: page.cmp.ok ? page.cmp.rows : []
                                    Item {
                                        id: cr
                                        readonly property bool same: modelData.text.indexOf("about the same") >= 0
                                        width: cCol.width; height: 40
                                        Rectangle { width: parent.width; height: 1; color: Tokens.line }
                                        Txt { id: crL; anchors.verticalCenter: parent.verticalCenter; text: Tr.t(modelData.label) }
                                        InfoDot { term: Terms.of(modelData.label); anchors.verticalCenter: parent.verticalCenter; x: crL.width + 7 }
                                        Txt { anchors.right: parent.right; anchors.rightMargin: 170; anchors.verticalCenter: parent.verticalCenter; font.weight: page.known(modelData.better) ? Font.DemiBold : Font.Normal
                                              color: modelData.better === true ? Tokens.goodText : modelData.better === false ? Tokens.warnText : Tokens.sub
                                              text: Tr.t(cr.same ? "About the same" : modelData.after > modelData.before ? "▲ More" : "▼ Less") }
                                        Txt { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                                              text: Tr.rtl ? "\u2067\u2066" + modelData.before_text + "\u2069  ←  \u2066" + modelData.after_text + "\u2069\u2069" : modelData.before_text + "  →  " + modelData.after_text }
                                    }
                                }
                                Rectangle { width: parent.width; height: 1; color: Tokens.line }
                            }
                            Rectangle {                      // what changed between the two
                                objectName: "cmpChanged"
                                visible: page.cmp.ok === true
                                width: parent.width; height: chCol.height + 26; radius: 12; color: Tokens.accentA(0.10); border.width: 1; border.color: Tokens.accentA(0.4)
                                Icon { x: 14; y: 15; name: "info"; color: Tokens.accent }
                                Column {
                                    id: chCol; x: 42; y: 13; width: parent.width - 56; spacing: 4
                                    readonly property bool any: (page.cmp.opts || []).length + (page.cmp.changed || []).length > 0
                                    Txt { width: parent.width; wrapMode: Text.WordWrap; font.weight: chCol.any ? Font.DemiBold : Font.Normal
                                          text: chCol.any ? Tr.t("What changed between the two?") : page.cmp.seen ? Tr.t("The game settings Lmonitor could read were the same both times.")
                                                : Tr.t("Lmonitor could not read this game's settings. Check that they were the same both times.") }
                                    Repeater { model: page.cmp.opts || []        // 1.42.0: the game's own settings
                                        Txt { width: chCol.width; wrapMode: Text.WordWrap; text: Tr.line(modelData[Tr.lang === "fa" ? 1 : 0]) } }
                                    Repeater { model: page.cmp.changed || []
                                        Txt { width: chCol.width; wrapMode: Text.WordWrap; text: Tr.t(modelData); color: Tokens.sub } }
                                    Txt { objectName: "cmpBecause"; visible: !!page.cmp.because; width: parent.width; wrapMode: Text.WordWrap; font.weight: Font.DemiBold; text: page.cmp.because ? page.both(page.cmp.because) : "" }
                                    Txt { visible: chCol.any && !(page.cmp.opts || []).length && !page.cmp.seen; width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub
                                          text: Tr.t("Lmonitor could not read this game's settings. Check that they were the same both times.") }
                                }
                            }
                            Txt { visible: page.cmp.ok === true; width: parent.width; wrapMode: Text.WordWrap; color: Tokens.dim
                                  text: Tr.t("Small differences (under 3% FPS or 2 °C) count as the same, because no two games are exactly alike.") }
                        }

                        Column {                             // ---- the report
                            id: sCol; visible: !page.comparing; width: parent.width; topPadding: 16
                            Rectangle {                      // the answer first: its colour, its mark, one sentence
                                id: vBox
                                readonly property string tone: page.rep.tone || "none"
                                readonly property color ink: tone === "good" ? Tokens.good : tone === "warn" || tone === "notice" ? Tokens.warn : Tokens.sub
                                visible: vT.text !== ""; width: parent.width; height: visible ? Math.max(64, vCol.height + 26) : 0; radius: 14
                                border.width: 1; border.color: Tokens.tint(ink, 0.30)
                                gradient: Gradient { orientation: Gradient.Horizontal
                                                     GradientStop { position: 0; color: Tokens.tint(vBox.ink, 0.20) }
                                                     GradientStop { position: 1; color: Tokens.tint(vBox.ink, 0.04) } }
                                Rectangle { x: 14; anchors.verticalCenter: parent.verticalCenter; width: 36; height: 36; radius: 18; color: Tokens.tint(vBox.ink, 0.22)
                                            scale: 0.6 + 0.4 * page.k
                                            Icon { anchors.centerIn: parent; size: 18; stroke: 2; color: vBox.ink; name: vBox.tone === "good" ? "check" : vBox.tone === "none" ? "info" : "alert" } }
                                Column { id: vCol; x: 64; anchors.verticalCenter: parent.verticalCenter; width: parent.width - x - 16; spacing: 2
                                    Text { id: vT; objectName: "verdict"; width: parent.width; wrapMode: Text.WordWrap; color: Tokens.text; font.family: Tokens.font; font.pixelSize: 18; font.weight: Font.Bold
                                           text: page.sm && page.sm.verdict ? page.part(page.sm.verdict, true) : page.rep.prog ? page.both(page.rep.prog.text) : Tr.t(page.rep.verdict || "") }
                                    Txt { objectName: "verdictWhy"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub
                                          // how big the slow moments were, then what decided the FPS
                                          text: page.rep.prog ? page.both(page.rep.prog.more) : [page.rep.drop_sum ? page.both(page.rep.drop_sum) : "", page.sm && page.sm.verdict ? page.part(page.sm.verdict, false) : ""].filter(function (x) { return x !== "" }).join(" ") }
                                }
                            }
                            Item {                           // how much, how hot, how it went, when it was slow: under each other, or in two columns
                                id: top
                                readonly property bool two: width >= 980 && dropsBox.groups.length > 0      // (without drops the second column would be empty)
                                readonly property real sideW: two ? Math.round(width * 0.36) : width
                                readonly property real mainW: two ? width - sideW - 28 : width
                                readonly property real sideX: two ? mainW + 28 : 0
                                function end(it) { return it.visible ? it.y + it.height : 0 }
                                width: parent.width; height: Math.max(end(keyNums), end(heatBox), end(chartBox), end(dropsBox)) + 16
                                Row {                            // how smooth, and how long: the three big numbers
                                    id: keyNums
                                    objectName: "keyNumbers"
                                    width: top.mainW; spacing: 14; topPadding: 16; bottomPadding: 6
                                    readonly property bool fgen: !!(page.sm && page.sm.fgen && page.sm.play_rfps)
                                    // 1.43.0: under each number, how it stands to this game's usual (nothing with fewer than three earlier sessions)
                                    readonly property var vs: page.rep.versus || ({})
                                    readonly property bool said: !page.rep.prog && !!(vs.fps || vs.low1 || vs.time)
                                    function words(v) { return !v ? "" : v.diff === 0 ? Tr.t("As usual") : Tr.line(page.fpsMark(v.diff > 0 ? "good" : "low") + Tr.t(Math.abs(v.diff) + (v.diff > 0 ? " more than usual" : " less than usual"))) }
                                    function up(t) { return t === null || page.k >= 1 || isNaN(t) ? t : Math.round(Number(t) * page.k) }
                                    Repeater {
                                        model: page.rep.prog ? [[Tr.line("\u2066" + page.rep.prog.cpu + "\u2069"), Tr.t("Processor, average"), ""], [Tr.line("\u2066" + page.rep.prog.ram_max + "\u2069"), Tr.t("RAM, at most"), ""],
                                                                 [Tr.line(Tr.t(page.rep.played)), Tr.t("Watched"), ""]]
                                             : [[page.tile("avg_fps"), keyNums.fgen ? Tr.line("FPS · " + Math.round(page.sm.play_rfps) + " " + Tr.t("drawn by the game")) : "FPS", "fps", keyNums.words(keyNums.vs.fps), keyNums.vs.fps],
                                                [page.tile("low1"), "1% Low", "low1", keyNums.words(keyNums.vs.low1), keyNums.vs.low1],
                                                [page.rep.played ? Tr.line(Tr.t(page.rep.played)) : null, Tr.t("Played"), "", keyNums.vs.time ? Tr.line(Tr.t("Usually ") + Tr.t(keyNums.vs.time)) : "", null]]
                                        Item {
                                            width: (keyNums.width - 28) / 3; height: keyNums.said ? 82 : 60
                                            Text { width: parent.width; elide: Text.ElideRight; readonly property bool has: modelData[0] !== null; text: has ? keyNums.up(modelData[0]) : "—"; color: has ? Tokens.text : Tokens.dim
                                                   font.family: Tokens.fontDisplay; font.pixelSize: index === 2 ? 24 : 32; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 16; font.weight: Font.Bold; height: 38; verticalAlignment: Text.AlignBottom }
                                            Txt { id: kL; y: 40; width: Math.min(implicitWidth, parent.width - 24); elide: Text.ElideRight; color: Tokens.sub; text: modelData[0] === null ? Tr.line(modelData[1] + " · " + Tr.t("not measured")) : modelData[1] }
                                            InfoDot { term: modelData[2]; x: kL.width + 7; y: 41 }
                                            Txt { objectName: "versusUsual"; visible: !!modelData[3]; y: 62; width: parent.width; elide: Text.ElideRight; font.pointSize: 8.8; text: modelData[3] || ""
                                                  readonly property int d: modelData[4] ? modelData[4].diff : 0
                                                  color: d > 0 ? Tokens.goodText : d < 0 ? Tokens.warnText : Tokens.sub }
                                        }
                                    }
                                }
                                Rectangle {                      // the temperatures: the highest of each part, and all of them together
                                    id: heatBox
                                    objectName: "heatNumbers"
                                    readonly property var h: page.rep.heat || ({})
                                    readonly property var cells: [["CPU", h.cpu, "cpu", "", page.rep.prog ? "The highest temperature of the processor in this time." : "The highest temperature of the processor in this game."],
                                                                  ["GPU", h.gpu, "gpu", "", page.rep.prog ? "The highest temperature of the graphics card in this time." : "The highest temperature of the graphics card in this game."]]
                                        .concat(page.known(h.spot) ? [["Hot spot", h.spot, "hot", "hotspot", ""]] : [])
                                        .concat([["Average of all", h.avg, "", "avgtemp", ""]])
                                    visible: page.known(h.cpu) || page.known(h.gpu)
                                    x: top.sideX; y: top.two ? 16 : keyNums.height
                                    width: top.sideW; height: visible ? 70 * Math.ceil(cells.length / per) : 0; radius: 14; color: Tokens.well
                                    readonly property int per: (width - 28) / cells.length < 105 ? 2 : cells.length      // in a row
                                    readonly property real cw: (width - 28) / per
                                    Repeater {
                                        model: heatBox.cells
                                        Item {
                                            id: hc
                                            readonly property bool has: page.known(modelData[1])
                                            readonly property bool all: modelData[2] === ""
                                            // the overlay's colours: white normal, yellow warm, red hot, dark red at the part's limit
                                            readonly property color tone: has ? Tokens.ypTemp(modelData[1], modelData[2] || "cpu") : Tokens.dim
                                            x: 14 + index % heatBox.per * heatBox.cw; y: Math.floor(index / heatBox.per) * 70; width: heatBox.cw; height: 70
                                            Rectangle { visible: hc.all && index % heatBox.per > 0; x: 0; y: 14; width: 1; height: 42; color: Tokens.line }      // not a "highest" like the others
                                            Item { x: hc.all && index % heatBox.per > 0 ? 16 : 4; y: 12; width: parent.width - x - (hc.all ? 2 : 12); height: 48
                                                Txt { id: hcL; width: Math.min(implicitWidth, parent.width - 20); elide: Text.ElideRight; color: Tokens.sub; text: hc.all ? Tr.t("Average of all") : Tr.line(Tr.t(modelData[0]) + (heatBox.cw > 170 ? " · " + Tr.t("highest") : "")) }
                                                InfoDot { term: modelData[3]; x: hcL.width + 6; y: 1 }
                                                Text { y: 20; visible: hc.has; text: Math.round((modelData[1] || 0) * page.k) + "°"; color: hc.tone; font.family: Tokens.fontDisplay; font.pixelSize: 22; font.weight: Font.Bold }
                                                Txt { visible: !hc.has; y: 24; text: "—"; color: Tokens.dim }
                                                HintArea { text: modelData[4]; enabled: text !== ""; cursorShape: Qt.ArrowCursor; acceptedButtons: Qt.NoButton }
                                            }
                                        }
                                    }
                                }
                                Column {                         // FPS over the time that was played
                                    id: chartBox
                                    objectName: "sessionChart"
                                    readonly property var ch: page.rep.chart || ({})
                                    readonly property var line: page.rep.prog ? ch.p_use || [] : ch.fps || []
                                    visible: line.some(page.known); y: top.two ? keyNums.height + 10 : heatBox.y + heatBox.height + 16; width: top.mainW; spacing: 4
                                    Txt { visible: !!page.rep.prog; text: Tr.t("How much of the processor the program used"); color: Tokens.sub; bottomPadding: 6 }
                                    PlainChart {
                                        width: parent.width; height: (top.two ? 250 : 190) + (page.rep.prog ? 0 : 24)
                                        hot: page.hot; series: [chartBox.line]; colors: [page.rep.prog ? page.cpuTone : Tokens.blue]; unit: page.rep.prog ? "%" : " FPS"; minutes: chartBox.ch.mins || 0; reveal: page.k
                                        xs: chartBox.ch.xs || []; span: chartBox.ch.span || 0; began: chartBox.ch.began || 0; strip: !page.rep.prog
                                        parts: page.rep.prog ? [] : chartBox.ch.parts || []; events: page.rep.prog ? [] : chartBox.ch.events || []
                                        readonly property var usual: (page.rep.versus || {}).fps || null
                                        level: usual && !page.rep.prog ? usual.usual : -1; levelText: usual && !page.rep.prog ? Tr.line(Tr.t("This game's usual: ") + "\u2066" + usual.usual + "\u2069") : ""
                                        drops: page.k >= 1 ? chartBox.ch.drops || [] : []; gaps: page.k >= 1 ? chartBox.ch.gaps || [] : []
                                        onPicked: function (n) { page.hot = page.hot === n ? -1 : n }
                                    }
                                    Item {
                                        x: Tr.rtl ? 34 : 0; width: parent.width - 34; height: 20
                                        Txt { x: Tr.rtl ? parent.width - width : 0; text: "0:00"; color: Tokens.dim }
                                        Txt { visible: (chartBox.ch.span || 0) >= 60; anchors.horizontalCenter: parent.horizontalCenter; text: "\u2066" + page.mmss((chartBox.ch.span || 0) / 2) + "\u2069"; color: Tokens.dim }
                                        Txt { x: Tr.rtl ? 0 : parent.width - width; text: chartBox.ch.end || ""; color: Tokens.dim }
                                    }
                                    Flow {                       // what the icons and the hatched parts mean: only the kinds there are
                                        id: legend
                                        objectName: "chartLegend"
                                        readonly property var ev: chartBox.ch.events || []
                                        readonly property var pt: chartBox.ch.parts || []
                                        visible: !page.rep.prog && ev.length + pt.length > 0; width: parent.width; spacing: 16; topPadding: 4
                                        Repeater { model: [["drop", "FPS fell suddenly"], ["heat", "Slowed by heat"], ["gap", "The game was closed"], ["mark", "Your own mark"]].filter(function (x) { return legend.ev.some(function (e) { return e.kind === x[0] }) })
                                                   Row { spacing: 6; PlainChart.Mark { kind: modelData[0]; anchors.verticalCenter: parent.verticalCenter }
                                                         Txt { text: Tr.t(modelData[1]); color: Tokens.sub; font.pointSize: 8.8 } } }
                                        Repeater { model: { var has = function (k) { return legend.pt.some(function (p) { return p.kind === k }) }, w = has("wait"), z = has("pause")
                                                            return w && z ? ["Loading, menus and pauses (not counted)"] : w ? ["Loading and menus (not counted)"] : z ? ["Paused (not counted)"] : [] }
                                                   Row { spacing: 6
                                                         Rectangle { width: 16; height: 12; radius: 3; clip: true; color: Tokens.tint(Tokens.text, 0.04); border.width: 1; border.color: Tokens.lineStrong; anchors.verticalCenter: parent.verticalCenter
                                                                     Repeater { model: 3; Rectangle { x: 2 + index * 5; y: -3; width: 1; height: 18; rotation: 45; color: Tokens.dim } } }
                                                         Txt { text: Tr.t(modelData); color: Tokens.sub; font.pointSize: 8.8 } } }
                                    }
                                }
                                Column {                         // every slow moment: when, how far, how long, and why; a click shows it on the chart
                                    id: dropsBox
                                    objectName: "smartDrops"
                                    readonly property var groups: page.rep.drop_groups || []
                                    visible: groups.length > 0
                                    x: top.sideX; y: top.two ? heatBox.y + heatBox.height + (heatBox.visible ? 16 : 0) : (chartBox.visible ? chartBox.y + chartBox.height : heatBox.y + heatBox.height) + 14
                                    width: top.sideW; spacing: 12
                                    Repeater {
                                        model: page.moreDrops ? dropsBox.groups : dropsBox.groups.slice(0, 2)
                                        Column {
                                            id: dg
                                            readonly property var items: modelData.items
                                            function span(s) { return Tr.lang === "fa" ? (s < 60 ? s + " ثانیه" : Math.floor(s / 60) + " دقیقه" + (s % 60 ? " و " + s % 60 + " ثانیه" : ""))
                                                                                    : (s < 60 ? s + " s" : Math.floor(s / 60) + " min" + (s % 60 ? " " + s % 60 + " s" : "")) }
                                            width: parent.width; spacing: 7
                                            Txt { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub      // the reason of these moments, and what helps
                                                  text: Tr.line((index ? "" : Tr.t("When FPS fell") + ": ") + page.both(modelData.text) + (modelData.conf === "medium" ? " (" + Tr.t("likely") + ")" : "") + (modelData.tip ? " " + page.both(modelData.tip) : "")) }
                                            Flow { width: parent.width; spacing: 8
                                                Repeater { model: page.moreDrops ? dg.items : dg.items.slice(0, 4)
                                                    Rectangle {
                                                        id: chip
                                                        objectName: "dropChip"
                                                        readonly property bool on: page.hot === modelData.n
                                                        function press() { page.hot = on ? -1 : modelData.n }
                                                        width: chipR.width + 24; height: 32; radius: 9; color: on ? Tokens.tint(Tokens.danger, 0.14) : chipMa.containsMouse ? Tokens.cardHi : Tokens.well
                                                        border.width: 1; border.color: on ? Tokens.tint(Tokens.danger, 0.6) : Tokens.line
                                                        activeFocusOnTab: true; Accessible.role: Accessible.Button; Accessible.name: Tr.t("When FPS fell") + " " + page.mmss(modelData.at)
                                                        Keys.onSpacePressed: press()
                                                        Keys.onReturnPressed: press()
                                                        FocusRing {}
                                                        Row { id: chipR; x: 12; anchors.verticalCenter: parent.verticalCenter; spacing: 9
                                                              Txt { text: "\u2066" + page.mmss(modelData.at) + "\u2069"; font.weight: Font.DemiBold }
                                                              Txt { color: Tokens.sub; text: Tr.rtl ? "\u2066" + modelData.ref + "\u2069 \u2190 \u2066" + modelData.low + " FPS\u2069" : modelData.ref + " \u2192 " + modelData.low + " FPS" }
                                                              Txt { color: Tokens.sub; text: Tr.line(dg.span(modelData.secs)) } }
                                                        HintArea { id: chipMa; text: chip.on ? "" : "Show it on the chart"; onClicked: chip.press() }
                                                    }
                                                }
                                            }
                                        }
                                    }
                                    Txt { readonly property int hid: page.moreDrops ? 0 : dropsBox.groups.reduce(function (a, g, i) { return a + (i < 2 ? Math.max(0, g.items.length - 4) : g.items.length) }, 0)
                                          visible: hid > 0; color: Tokens.accent; font.weight: Font.DemiBold; text: Tr.line(Tr.t("and more: ") + hid)
                                          activeFocusOnTab: visible; Accessible.role: Accessible.Button
                                          Keys.onSpacePressed: page.moreDrops = true
                                          Keys.onReturnPressed: page.moreDrops = true
                                          FocusRing { radius: 6 }
                                          MouseArea { anchors.fill: parent; anchors.margins: -5; cursorShape: Qt.PointingHandCursor; onClicked: page.moreDrops = true } }
                                }
                            }
                            Item {                           // what to do: one suggestion, the others one click away
                                id: tipsBox
                                objectName: "tipsBlock"
                                Spot { name: "tips" }
                                readonly property var all: (page.rep.tips || []).length ? page.rep.tips.map(function (x) { return page.both(x) }) : (page.rep.whatif || []).map(function (x) { return Tr.t(x.text) })
                                visible: all.length > 0; width: parent.width; height: visible ? tipCol.height + 26 : 0
                                Icon { y: 15; name: "spark"; size: 16; color: Tokens.accent }
                                    Column {
                                        id: tipCol; x: 26; y: 13; width: parent.width - x; spacing: 6
                                        Repeater { model: page.moreTips ? tipsBox.all : tipsBox.all.slice(0, 1)
                                            Txt { width: tipCol.width; wrapMode: Text.WordWrap; text: modelData } }
                                        Txt { visible: !page.moreTips && tipsBox.all.length > 1; color: Tokens.accent; font.pointSize: 10.4; font.weight: Font.Bold; text: Tr.t(tipsBox.all.length === 2 ? "One more suggestion" : "More suggestions")
                                              activeFocusOnTab: visible; Accessible.role: Accessible.Button
                                              Keys.onSpacePressed: page.moreTips = true
                                              Keys.onReturnPressed: page.moreTips = true
                                              FocusRing { radius: 6 }
                                              MouseArea { anchors.fill: parent; anchors.margins: -5; cursorShape: Qt.PointingHandCursor; onClicked: page.moreTips = true } }
                                    }
                            }
                            FoldRow {                        // ---- why
                                id: whyRow
                                objectName: "whyRow"
                                first: !tipsBox.visible
                                strong: true
                                // only what really happened (5 % of the played time or more)
                                readonly property var kinds: !page.sm || !page.sm.share ? [] : Object.keys(page.sm.share).filter(function (k) { return page.sm.share[k] >= 0.02 })
                                                                 .sort(function (a, b) { return page.sm.share[b] - page.sm.share[a] })
                                readonly property var bars: kinds.filter(function (k) { return page.sm.share[k] >= 0.05 })       // one cause alone: the sentence above says it, a bar of one colour says nothing
                                readonly property var ft: chartBox.ch.ft || []
                                visible: !page.rep.prog && (kinds.length > 0 || (page.rep.noticed || []).length > 0 || ft.length > 1)
                                icon: "ask"; title: "Why was it like this?"
                                side: kinds.length ? Tr.t(page.stateNames[kinds[0]] || "") : ""; sideColor: kinds[0] === "thermal" || kinds[0] === "power" ? Tokens.warnText : Tokens.sub
                                Binding on open { value: !!page.rows.why }
                                onOpenChanged: page.setRow("why", open)
                                Column {
                                    width: parent.width; spacing: 12
                                    Item { objectName: "limiterWhy"; visible: !!(page.sm && page.sm.lim); width: parent.width; height: meanT.height      // what it means; the measured numbers and how sure are in the "i"
                                           Txt { id: meanT; width: Math.min(implicitWidth, parent.width - 24); wrapMode: Text.WordWrap; text: page.sm && page.sm.lim ? page.both(page.sm.lim.text) : "" }
                                           Icon { name: "info"; size: 13; x: meanT.width + 7; y: (meanT.height - height) / 2; color: factMa.containsMouse ? Tokens.accent : Tokens.dim
                                                  HintArea { id: factMa; objectName: "limiterFacts"; anchors.margins: -6; raw: true; text: page.sm && page.sm.lim ? page.both(page.sm.lim.why) : "" } } }
                                    Column {                 // what decided the FPS: its shares of the played time
                                        objectName: "smartLimits"
                                        visible: whyRow.bars.length > 1; width: parent.width; spacing: 9
                                        Txt { text: Tr.t("What decided the FPS, as a share of the time you played"); color: Tokens.sub }
                                        Row { id: bar; width: parent.width; height: 8; spacing: 2
                                              readonly property real sum: whyRow.bars.reduce(function (a, k) { return a + page.sm.share[k] }, 0)
                                              Repeater { model: whyRow.bars
                                                         Rectangle { width: (bar.width - 2 * (whyRow.bars.length - 1)) * page.sm.share[modelData] / Math.max(0.01, bar.sum); height: 8; radius: 3; color: page.stateColors[modelData] || Tokens.sub } } }
                                        Flow { width: parent.width; spacing: 18
                                               Repeater { model: whyRow.bars
                                                          Dot { tone: page.stateColors[modelData] || Tokens.sub; label: Tr.line(Tr.t(page.stateNames[modelData] || "") + " " + Math.round(page.sm.share[modelData] * 100) + "%") } } }
                                    }
                                    Column {                 // 1.43.0: what is different from the session before, only what was read both times
                                        objectName: "sinceLast"
                                        visible: (page.rep.since || []).length > 0
                                        width: parent.width; spacing: 6
                                        Txt { text: Tr.t("Compared with the session before"); font.weight: Font.DemiBold }
                                        Repeater { model: page.rep.since || []
                                            Item { width: parent.width; height: siT.height
                                                   Rectangle { x: 2; y: 7; width: 7; height: 7; radius: 3.5; color: modelData.likely ? Tokens.warn : Tokens.dim }
                                                   Txt { id: siT; x: 18; width: parent.width - 18; wrapMode: Text.WordWrap; text: page.both(modelData.text) } } }
                                    }
                                    Column {                 // what else was noticed
                                        objectName: "noticed"
                                        visible: (page.rep.noticed || []).length > 0
                                        width: parent.width; spacing: 6
                                        Txt { text: Tr.t(page.sm && page.sm.play_fps ? "Also noticed" : "What we noticed"); font.weight: Font.DemiBold }
                                        Repeater { model: page.rep.noticed || []
                                            Column { width: parent.width; spacing: 1
                                                     Txt { width: parent.width; wrapMode: Text.WordWrap; text: Tr.t(modelData.text)
                                                           HintArea { text: modelData.more || ""; cursorShape: Qt.ArrowCursor; acceptedButtons: Qt.NoButton } }
                                                     Txt { visible: modelData.tip !== ""; width: parent.width; wrapMode: Text.WordWrap; text: Tr.t(modelData.tip); color: Tokens.sub } } }
                                    }
                                    Column {
                                        width: parent.width; visible: whyRow.ft.length > 1
                                        Fact { visible: !!(page.sm && page.known(page.sm.hitches_pm)); height: visible ? 26 : 0; name: "Stutter"; term: "stutter"; value: visible ? Tr.line(page.sm.hitches_pm.toFixed(1) + " " + Tr.t("a minute")) : "" }
                                        Fact { visible: page.known((page.rep.ft || [])[0]); height: visible ? 26 : 0; name: "Frame time"; term: "ft"; value: visible ? Tr.line(page.rep.ft[0] + " ms") : "" }
                                        Item { width: 1; height: 8 }
                                        PlainChart { width: parent.width; height: 84; fill: false; series: whyRow.built ? [whyRow.ft] : []; colors: [Tokens.blue]; unit: " ms"; xs: chartBox.ch.xs || []; span: chartBox.ch.span || 0; began: chartBox.ch.began || 0; parts: chartBox.ch.parts || []; gaps: chartBox.ch.gaps || [] }
                                        Txt { topPadding: 4; text: Tr.t("The lower and flatter the line, the smoother the game."); color: Tokens.dim }
                                    }
                                }
                            }
                            FoldRow {                        // ---- against the last sessions played the same way
                                id: trendRow
                                objectName: "trendLine"
                                readonly property var worse: (page.rep.trend || []).filter(function (x) { return x.better === false })[0] || null
                                readonly property var it: worse ? worse : !page.sm || !(page.sm.main === "cap" || !page.sm.usual) ? (page.rep.trend || [])[0] || null
                                                          : (page.rep.trend || []).filter(function (x) { return x.label === (page.sm.main === "cap" ? "1% Low" : "Average FPS") })[0] || (page.rep.trend || [])[0] || null
                                visible: it !== null || hot !== null
                                strong: true
                                readonly property var hot: page.rep.hotter || null       // 1.43.0: the same game and settings, hotter than it once was: that first
                                icon: "trend"; title: "Compared with usual"
                                side: hot ? page.both(hot.short) : !it ? "" : !page.known(it.better) ? Tr.t("As usual") : Tr.line((it.label === "Average FPS" ? "FPS" : Tr.t(it.label)) + ": " + Tr.t(it.text))
                                sideColor: hot ? Tokens.warnText : !it || !page.known(it.better) ? Tokens.sub : it.better ? Tokens.goodText : Tokens.warnText
                                Binding on open { value: !!page.rows.trend }
                                onOpenChanged: page.setRow("trend", open)
                                Column {
                                    width: parent.width; spacing: 4
                                    Column { objectName: "hotterNow"; visible: trendRow.hot !== null; width: parent.width; spacing: 6; bottomPadding: 10
                                             Txt { width: parent.width; wrapMode: Text.WordWrap; text: trendRow.hot ? page.both(trendRow.hot.text) : "" }
                                             Pill { small: true; icon: "thermo"; label: "Cooling test"; onClicked: page.Window.window.goTo("Cooling test") } }
                                    Txt { visible: trendRow.it !== null; width: parent.width; wrapMode: Text.WordWrap; bottomPadding: 4; text: Tr.line(Tr.t("Compared with your last " + page.rep.trend_n + " sessions like this one")) }
                                    Repeater { model: page.rep.trend || []
                                               Fact { name: modelData.label; value: Tr.t(modelData.text) } }
                                    Txt { width: parent.width; wrapMode: Text.WordWrap; topPadding: 4; visible: trendRow.it !== null; color: Tokens.sub; text: Tr.t("You may have been in another part of the game.") }
                                }
                            }
                            FoldRow {                        // ---- temperatures and power
                                id: heatRow
                                objectName: "heatRow"
                                readonly property var c: chartBox.ch.c_temp || []
                                readonly property var gt: chartBox.ch.g_temp || []
                                // the scale starts under the coolest reading: a light game's 38° graphics card ran along below a fixed 40° (1.44.0)
                                readonly property real low: { var m = 99; [c, gt].forEach(function (a) { a.forEach(function (v) { if (v !== null && v < m) m = v }) }); return m >= 42 ? 40 : m >= 22 ? 20 : 0 }
                                visible: page.known(page.rep.c_max) || page.known(page.rep.g_max)
                                strong: true; first: !!page.rep.prog
                                icon: "thermo"; title: "Heat and power"
                                side: "\u2066" + [page.known(page.rep.c_pow) ? "CPU " + Math.round(page.rep.c_pow) + " W" : "", page.known(page.rep.g_pow) ? "GPU " + Math.round(page.rep.g_pow) + " W" : ""].filter(function (x) { return x !== "" }).join("  ·  ") + "\u2069"
                                Binding on open { value: !!page.rows.heat }
                                onOpenChanged: page.setRow("heat", open)
                                Column {
                                    width: parent.width; spacing: 8
                                    PlainChart { visible: heatRow.c.length + heatRow.gt.length > 2; width: parent.width; height: 116; series: heatRow.built ? [heatRow.c, heatRow.gt] : []; colors: [page.cpuTone, page.gpuTone]; lo: heatRow.low; hi: 100; unit: "°"; xs: chartBox.ch.xs || []; span: chartBox.ch.span || 0; began: chartBox.ch.began || 0; bands: chartBox.ch.heat || []; gaps: chartBox.ch.gaps || [] }
                                    Flow { width: parent.width; spacing: 18
                                           Dot { tone: page.cpuTone; label: "CPU" }
                                           Dot { tone: page.gpuTone; label: "GPU" }
                                           Dot { visible: (chartBox.ch.heat || []).length > 0; tone: Tokens.orange; label: Tr.t("Slowed by heat") } }
                                    Column { width: parent.width
                                             Fact { visible: page.known(page.rep.c_pow); height: visible ? 26 : 0; name: "CPU power (average)"; value: visible ? "\u2066" + Math.round(page.rep.c_pow) + " W\u2069" : "" }
                                             Fact { visible: page.known(page.rep.g_pow); height: visible ? 26 : 0; name: "GPU power (average)"; value: visible ? "\u2066" + Math.round(page.rep.g_pow) + " W\u2069" : "" } }
                                }
                            }
                            FoldRow {                        // ---- the game's own settings, only when they could be read
                                objectName: "gameOptions"
                                readonly property var its: page.rep.opts_rows || []
                                visible: its.length > 0
                                strong: true
                                icon: "sliders"; title: "Game settings"
                                side: { var p = its.filter(function (r) { return r[0][0] === "Graphics quality" })[0] || its[0]; return p ? Tr.line(p[1][Tr.lang === "fa" ? 1 : 0]) : "" }
                                Binding on open { value: !!page.rows.set }
                                onOpenChanged: page.setRow("set", open)
                                Column {
                                    width: parent.width
                                    Repeater { model: page.rep.opts_rows || []
                                               Fact { name: modelData[0][Tr.lang === "fa" ? 1 : 0]; value: Tr.line(modelData[1][Tr.lang === "fa" ? 1 : 0]) } }
                                    Fact { visible: !!(page.sm && page.sm.hz); height: visible ? 26 : 0; name: "Screen"; value: visible ? "\u2066" + page.sm.hz + " Hz\u2069" : "" }
                                    Txt { topPadding: 8; width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub
                                          text: Tr.t("Read from the game's own settings file. DLSS, FSR and XeSS draw a smaller picture and enlarge it, so you get more FPS. Frame generation adds extra frames between the real ones.") }
                                }
                            }
                            FoldRow {                        // ---- for those who want every number
                                id: allRow
                                objectName: "sessionDetails"
                                strong: true
                                icon: "list"; title: "All numbers"
                                Binding on open { value: !!page.rows.all }
                                onOpenChanged: page.setRow("all", open)
                                Row {
                                    id: nums
                                    objectName: "numberPanels"
                                    readonly property bool two: width >= 760
                                    readonly property var det: page.rep.details || ({})
                                    // [{t: title, rows: [[name, value, term]], checks: [...]}]; every measured number, nothing the report shows on top
                                    readonly property var boxes: {
                                        if (!allRow.built) return []
                                        var o = [], a = [], m = page.sm
                                        if (m && m.play_fps) {     // said nowhere else: time left out, this game's normal, latency
                                            if (m.left_out_secs >= 30) a.push(["Played", page.mmss(m.play_secs), ""], ["Not counted: loading, menus, outside the game", page.mmss(m.left_out_secs), ""])
                                            if (m.usual && m.usual.kind !== "above") a.push(["Usual without an FPS lock", "\u2066~" + Math.round(m.usual.fps) + " FPS\u2069", ""])
                                            if (page.known(m.lat_ms)) a.push(["Delay until you see your click", "\u2066" + Math.round(m.lat_ms) + " ms\u2069", ""])
                                            if (m.hz && !(page.rep.opts_rows || []).length) a.push(["Screen", "\u2066" + m.hz + " Hz\u2069", ""])
                                        }
                                        if (a.length) o.push({t: "This session", rows: a})
                                        ;(det.groups || []).forEach(function (g) {
                                            o.push({t: g.title, rows: (g.items || []).map(function (x) { return [x.label, Tr.line(Tr.t(x.value) + (x.note ? "  ·  " + Tr.t(x.note) : "")), Terms.of(x.label)] })}) })
                                        if ((det.checks || []).length) o.push({t: "What Lmonitor checked", rows: [], checks: det.checks})
                                        if ((det.apps || []).length)       // the programs that really pressured the PC
                                            o.push({t: "Programs that were busy during the game", rows: det.apps.map(function (x) { return [x.name, "\u2066CPU " + x.cpu + "  ·  RAM " + x.ram + "\u2069", ""] })})
                                        return o
                                    }
                                    // each panel goes under the shorter column
                                    readonly property var cols: {
                                        if (!two) return [boxes]
                                        var c = [[], []], h = [0, 0]
                                        boxes.forEach(function (b) { var k = h[1] < h[0] ? 1 : 0; c[k].push(b); h[k] += 60 + b.rows.length * 26 + (b.checks ? 30 + 44 * b.checks.filter(function (x) { return x.sev !== "ok" }).length : 0) })
                                        return c
                                    }
                                    width: parent.width; spacing: 14
                                    Repeater {
                                        model: nums.cols
                                        Column {
                                            width: nums.two ? (nums.width - 14) / 2 : nums.width; spacing: 14
                                            Repeater {
                                                model: modelData
                                                Rectangle {
                                                    id: nb
                                                    objectName: "measureGroup"
                                                    readonly property var good: (modelData.checks || []).filter(function (x) { return x.sev === "ok" })
                                                    width: parent.width; height: nbCol.height + 24; radius: 14; color: Tokens.well
                                                    Column {
                                                        id: nbCol; x: 14; y: 12; width: parent.width - 28
                                                        Txt { width: parent.width; elide: Text.ElideRight; text: Tr.t(modelData.t); font.weight: Font.DemiBold; bottomPadding: 3 }
                                                        Repeater { model: modelData.rows
                                                                   Fact { name: modelData[0]; value: modelData[1]; term: modelData[2] } }
                                                        Repeater {      // what the sensors prove: only what is not fine is explained
                                                            objectName: "measureChecks"
                                                            model: (nb.good.length ? [null] : []).concat((modelData.checks || []).filter(function (x) { return x.sev !== "ok" }))
                                                            Column { width: parent.width; spacing: 1; topPadding: index ? 7 : 2
                                                                     Txt { width: parent.width; wrapMode: Text.WordWrap; color: modelData && modelData.sev === "warn" ? Tokens.warnText : Tokens.text
                                                                           text: Tr.line(modelData ? Tr.t(modelData.title) + ": " + Tr.t(modelData.word) : nb.good.map(function (x) { return Tr.t(x.title) }).join(Tr.t(", ")) + ": " + Tr.t(nb.good[0].word)) }
                                                                     Txt { visible: !!modelData; width: parent.width; wrapMode: Text.WordWrap; text: modelData ? Tr.t(modelData.text) : ""; color: Tokens.sub } }
                                                        }
                                                    }
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
