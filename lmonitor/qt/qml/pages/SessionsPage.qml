import QtQuick
import QtQuick.Window
import Lmonitor
import "../Lmonitor/terms.js" as Terms
import "../components"

// Games are noticed automatically (a program drawing frames in front, seen by
// PresentMon); sessions of a minute or longer are saved on this PC.
// Left (1.41.1): the game picker on top, under it only that game's sessions by day, each with its frame rate drawn
// small and coloured against the game's usual (the legend under the list says how).
// Right (around the engine's SessionSmart), every fact in one place: its name with Compare / Share / more, one
// sentence for the game, the key numbers, the chart (FPS / frame time / temperatures) with what limited the game as
// a band behind it, then - only where they add something - the limits (two or more), the drops with their causes, what
// would help and what else was noticed, and "All numbers" as cards, closed until asked for. Old sessions
// without the analysis show what they have.
Item {
    id: page
    readonly property Item scroller: flick       // Back returns to the same place (Main.qml)
    readonly property var d: tools.sessions
    readonly property var items: d.items || []
    readonly property int g: Tokens.gap
    property int sel: -1
    // not kept: comparing, picking to delete, open menus
    function keep() { return {sel: sel, details: details, chart: chartKind} }
    function restore(k) {
        if (!items.some(function (s) { return s.id === k.sel })) return
        sel = k.sel; details = k.details; chartKind = k.chart
    }
    property var rep: ({})
    property bool details: false
    property bool comparing: false         // picking the second session in the list
    property int other: -1
    property var cmp: ({})
    property string saved: ""
    property string savedKind: "picture"        // what the box above the report talks about: picture / ai
    property bool renaming: false
    property int suggested: -1              // the session Lmonitor picked to compare with (another click changes it)
    property bool noting: false             // writing the note of this session
    function startNote() { noteEdit.text = rep.note || ""; noting = true; noteEdit.forceActiveFocus() }
    function saveNote() { noting = false; tools.sessionNote(sel, noteEdit.text) }
    function toggleCompare() {
        comparing = !comparing
        suggested = comparing ? tools.sessionSuggest(sel) : -1
        other = suggested
        reload(); flick.contentY = 0
    }
    // the name belongs to the program: every session of it, now and later, shows it
    function saveName() { tools.programRename(page.rep.exe || "", nameEdit.text); page.renaming = false }

    onItemsChanged: {
        var ok = false, ok2 = false
        for (var i = 0; i < items.length; ++i) { if (items[i].id === sel) ok = true; if (items[i].id === other) ok2 = true }
        if (!ok) { sel = items.length ? items[0].id : -1 }
        if (!ok2) other = -1
        reload()
    }
    onSelChanged: { details = false; menuOpen = false; saved = ""; renaming = false; noting = false; reload() }
    onOtherChanged: reload()
    function reload() {
        rep = sel >= 0 ? tools.sessionReport(sel) : ({})
        cmp = (comparing && other >= 0 && other !== sel) ? tools.sessionCompare(sel, other) : ({})
    }
    function pick(id) {
        if (comparing && id !== sel) other = id
        else if (!comparing) sel = id
    }
    function savePicture() {
        page.saved = ""                      // the box above the report goes away for the picture
        flick.contentY = 0
        Qt.callLater(function () {
            var a = report.mapToItem(null, 0, 0), b = report.mapToItem(null, report.width, report.height)
            var path = tools.sessionImagePath(page.rep.game || "session")
            // The whole window content is drawn into a picture by Qt itself (exactly what is shown,
            // also in Persian), then the report part is cut out of it. (Before, Python asked
            // Windows for the window, and the installed program got an object that cannot draw
            // itself: "The picture could not be saved.")
            var root = page.Window.window ? page.Window.window.contentItem : null
            var ok = root && root.grabToImage(function (res) {
                var tmp = tools.tempImagePath()
                var good = res.saveToFile(tmp) && tools.cropImage(tmp, a.x, a.y, b.x, b.y, root.width, path)
                page.saved = good ? path : "!"           // then it says at the top where the picture is
                flick.contentY = 0
            })
            if (!ok) page.saved = "!"
        })
    }

    property bool selecting: false          // "Select" mode: pick sessions to delete
    property var picked: ({})               // session id -> true
    property string chartKind: "fps"        // the report's chart: fps / ft / temp
    property bool menuOpen: false
    readonly property color toneColor: rep.tone === "warn" ? Tokens.warn : rep.tone === "notice" ? Tokens.accent : rep.tone === "good" ? Tokens.good : Tokens.sub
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
    readonly property color cpuTone: Tokens.cyan
    readonly property color gpuTone: Tokens.violet
    readonly property var stateColors: ({cap: Tokens.accent, gpu: gpuTone, cpu: cpuTone, power: Tokens.hot, thermal: Tokens.danger,
                                         loading: Tokens.dim, menu: Tokens.dim, pause: Tokens.dim, other: Tokens.lineStrong})
    readonly property var stateNames: ({cap: "FPS lock", gpu: "Graphics card", cpu: "Processor", power: "Power limit", thermal: "Heat",
                                        loading: "Loading", menu: "Menu", pause: "The game was behind another window", other: "Different reasons"})
    // a card's width in a list of n, at most `most` in a row: 5 -> 3 + 2, 6 -> 3 + 3; two in a row -> the last odd one takes the width
    function cardWidth(i, n, most, w) {
        var rows = Math.ceil(n / most), base = Math.floor(n / rows), more = n % rows
        if (most === 2) { base = 2; more = 0 }
        var c = i < more * (base + 1) ? base + 1 : base
        if (most === 2 && n % 2 && i === n - 1) c = 1
        return Math.floor((w - 10 * (c - 1)) / c)
    }
    function leftOut(k) { return k === "loading" || k === "menu" || k === "pause" }
    readonly property var stateWhy: ({cap: "The FPS lock held the game at one number.",
                                      gpu: "The graphics card worked at full power. More FPS needs lower graphics settings.",
                                      cpu: "The graphics card had to wait for the processor.",
                                      power: "The PC did not get enough electricity to go faster: on the battery, or at the graphics card's limit.",
                                      thermal: "The processor or the graphics card got hot and slowed down.",
                                      other: "No single reason: a mix, or something Lmonitor cannot see."})
    function mmss(s) { s = Math.max(0, Math.round(s || 0)); var h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60)
                       return (h ? h + ":" + ("0" + m).slice(-2) : m) + ":" + ("0" + s % 60).slice(-2) }
    function fpsTone(t) { return t === "good" ? Tokens.goodText : t === "low" ? Tokens.warnText : Tokens.sub }
    function fpsMark(t) { return t === "good" ? "▲ " : t === "low" ? "▼ " : "" }      // not by colour alone
    function known(v) { return v !== null && v !== undefined && !isNaN(v) }
    function togglePick(id) { var o = Object.assign({}, picked); if (o[id]) delete o[id]; else o[id] = true; picked = o }
    function pickedIds() { return Object.keys(picked).map(function (x) { return parseInt(x) }) }
    function endSelect() { selecting = false; picked = ({}) }
    // the game picker: the list shows the game that holds the opened session
    readonly property var groups: d.groups || []
    readonly property var cur: { for (var i = 0; i < groups.length; ++i) if (holds(groups[i], sel)) return groups[i]; return groups.length ? groups[0] : null }
    property bool gamesOpen: false
    function holds(gr, id) { for (var i = 0; i < gr.sessions.length; ++i) if (gr.sessions[i].id === id) return true; return false }
    function pickGame(gr) { gamesOpen = false; if (!holds(gr, sel) && gr.sessions.length) sel = gr.sessions[0].id }       // its newest session
    function allPicked(gr) { for (var i = 0; i < gr.sessions.length; ++i) if (!picked[gr.sessions[i].id]) return false; return gr.sessions.length > 0 }
    function pickGroup(gr) {
        var all = allPicked(gr), o = Object.assign({}, picked)
        for (var i = 0; i < gr.sessions.length; ++i) { if (all) delete o[gr.sessions[i].id]; else o[gr.sessions[i].id] = true }
        picked = o
    }
    readonly property bool toned: !!cur && cur.sessions.some(function (x) { return x.tone === "good" || x.tone === "low" })      // a colour is in the list: its legend is shown

    property Component acts: Component {
        Row { spacing: 8
              // one minute of the game in front, recorded the same way every time: easy to compare
              Pill { icon: page.d.bench ? "stop" : "play"; label: page.d.bench ? "Cancel measuring" : "Measure FPS (1 minute)"
                     hint: page.d.bench ? "" : "Records the FPS of your game for one minute, always the same way. Good for comparing, for example before and after you change a setting. Click it, then go back to your game: it starts by itself."
                     danger: !!page.d.bench
                     onClicked: page.d.bench ? tools.benchStop() : tools.benchStart() }
              Pill { visible: page.items.length > 0; label: page.selecting ? Tr.t("Cancel") : Tr.t("Select sessions")
                     onClicked: { page.comparing = false; page.selecting ? page.endSelect() : (page.selecting = true) } }
              Rectangle {                           // recording games: on / off
                  width: recRow.width + 26; height: 30; radius: 9; color: recMa.containsMouse ? Qt.tint(Tokens.cardHi, Tokens.fg(0.06)) : Tokens.cardHi
                  border.width: 1; border.color: Tokens.line
                  Row { id: recRow; anchors.centerIn: parent; spacing: 7
                        Rectangle { width: 8; height: 8; radius: 4; anchors.verticalCenter: parent.verticalCenter
                                    color: page.d.enabled !== true ? Tokens.dim : page.d.off ? Tokens.warn : Tokens.good }        // on is fine: green, not a red "live" dot
                        Text { text: page.d.enabled !== true ? Tr.t("Not recording") : page.d.off ? Tr.t("Cannot record now") : Tr.t("Records your games"); color: Tokens.text
                               font.family: Tokens.font; font.pointSize: 8.9; font.weight: Font.DemiBold } }
                  MouseArea { id: recMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                              onClicked: tools.sessionsOn(page.d.enabled !== true) }
              } }
    }

    Column {                                                 // ---- over the list: recording off / how the frame counter is
        id: notice
        width: parent.width; spacing: 14
        Card {                                               // 1.42.0: what this page is, in one line, until it is closed
            objectName: "sessionsIntro"
            visible: backend.settings.ses_intro !== false
            width: parent.width; height: visible ? Math.max(46, introT.height + 24) : 0
            Icon { x: 18; anchors.verticalCenter: parent.verticalCenter; name: "info"; color: Tokens.accent; size: 17 }
            Text { id: introT; x: 48; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 48 - 52; wrapMode: Text.WordWrap; color: Tokens.text
                   text: Tr.t("Every time you play, Lmonitor records it by itself and tells you how smooth the game was, and why.")
                   font.family: Tokens.font; font.pointSize: 9.2 }
            Item { objectName: "introClose"; anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter; width: 28; height: 28
                   activeFocusOnTab: true
                   Accessible.role: Accessible.Button; Accessible.name: Tr.t("Close")
                   Keys.onSpacePressed: backend.setSetting("ses_intro", false)
                   Keys.onReturnPressed: backend.setSetting("ses_intro", false)
                   FocusRing { gap: 0; radius: 8 }
                   Rectangle { anchors.fill: parent; radius: 8; color: introMa.containsMouse ? Tokens.fg(0.10) : "transparent" }
                   Icon { anchors.centerIn: parent; name: "x"; size: 13; color: introMa.containsMouse ? Tokens.text : Tokens.sub }
                   HintArea { id: introMa; text: "Close"; onClicked: backend.setSetting("ses_intro", false) } }
        }
        Card {                                               // the one-minute measurement: what to do now
            objectName: "benchNote"
            visible: !!page.d.bench
            width: parent.width; height: visible ? 52 : 0
            Icon { x: 18; anchors.verticalCenter: parent.verticalCenter; name: "play"; color: Tokens.accent; size: 17 }
            Text { x: 48; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 66; elide: Text.ElideRight; color: Tokens.text
                   text: Tr.t(page.d.bench === "running" ? "Measuring FPS. It takes one minute." : "FPS measurement: go back to your game. It starts by itself.")
                   font.family: Tokens.font; font.pointSize: 9.2; font.weight: Font.DemiBold }
        }
        Card {                                               // 1.42.0: recording is on, but the frame counter does not run: what, why, what to do
            id: offCard
            objectName: "fpsOff"
            readonly property string why: page.d.off || ""
            visible: why !== ""
            width: parent.width; height: visible ? Math.max(66, offCol.height + 28) : 0
            Icon { x: 18; anchors.verticalCenter: parent.verticalCenter; name: "alert"; color: Tokens.warn; size: 20 }
            Column { id: offCol; x: 52; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 52 - offFix.width - 36; spacing: 3
                     Text { width: parent.width; wrapMode: Text.WordWrap; text: Tr.t("New games are not recorded right now"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.6; font.weight: Font.DemiBold }
                     Text { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8
                            text: Tr.t(({admin: "To count FPS, Lmonitor must be opened as administrator. Without FPS it cannot record your games.",
                                         presentmon: "The part that counts FPS (PresentMon) is not running. Without it, Lmonitor cannot record your games.",
                                         presentmon_file: "The part that counts FPS (PresentMon) is missing. Install Lmonitor again to put it back."})[offCard.why] || "") } }
            Pill { id: offFix; anchors.right: parent.right; anchors.rightMargin: 18; anchors.verticalCenter: parent.verticalCenter; primary: true; small: true
                   label: Tr.t(({admin: "Open again as administrator", presentmon: "Start the FPS counter again"})[offCard.why] || "Open the download page")
                   onClicked: offCard.why === "presentmon_file" ? backend.openUpdatePage() : backend.fixMissing(offCard.why) }
        }
        Card {
            visible: page.d.enabled === false && page.items.length > 0
            width: parent.width; height: visible ? 66 : 0
            Icon { x: 18; anchors.verticalCenter: parent.verticalCenter; name: "alert"; color: Tokens.warn; size: 20 }
            Column { x: 52; anchors.verticalCenter: parent.verticalCenter; spacing: 2
                     Text { text: Tr.t("Recording is off"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.6; font.weight: Font.DemiBold }
                     Text { text: Tr.t("New games are not saved. Turn it on, then play for at least a minute."); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.5 } }
            Pill { anchors.right: parent.right; anchors.rightMargin: 18; anchors.verticalCenter: parent.verticalCenter; primary: true; small: true
                   label: Tr.t("Turn on recording"); onClicked: tools.sessionsOn(true) }
        }
    }
    readonly property real listY: notice.height > 0 ? notice.height + 14 : 0

    Card {                                                   // nothing recorded yet
        visible: page.d.enabled !== undefined && page.items.length === 0      // not before the list was read
        y: page.listY; width: parent.width; height: emptyCol.height + 72
        Column {
            id: emptyCol
            anchors.centerIn: parent; width: Math.min(560, parent.width - 40); spacing: 8
            Icon { anchors.horizontalCenter: parent.horizontalCenter; name: "game"; size: 34; color: Tokens.dim; stroke: 1.3 }
            Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; color: Tokens.text
                   text: page.d.enabled === true ? Tr.t("No sessions yet") : Tr.t("Recording is off")
                   font.family: Tokens.font; font.pointSize: 10.3; font.weight: Font.DemiBold }
            Text { width: parent.width; wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter
                   color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.4; lineHeight: 1.15
                   text: page.d.enabled === true
                         ? Tr.t("Play a game for at least a minute while Lmonitor is open. Here you then see how smooth it was, and why.")
                         : Tr.t("Turn it on and play for at least a minute. The report then shows here.") }
            Text { visible: page.d.enabled === true && !page.d.off && !!page.d.status; width: parent.width; horizontalAlignment: Text.AlignHCenter; text: Tr.t(page.d.status || ""); color: Tokens.dim
                   font.family: Tokens.font; font.pointSize: 8.4 }
            Item { width: 1; height: 2; visible: page.d.enabled !== true }
            Pill { visible: page.d.enabled !== true; anchors.horizontalCenter: parent.horizontalCenter; primary: true
                   label: Tr.t("Turn on recording"); onClicked: tools.sessionsOn(true) }
        }
    }

    // ---- the list: the game on top, its sessions under it
    Column {
        id: listCol
        visible: page.items.length > 0
        z: 5
        y: page.listY; width: Math.round(Math.max(300, Math.min(420, page.width * 0.31))); spacing: 10
        readonly property real room: page.height - page.listY - 20 - pickBox.height - 10 - (hintT.visible ? hintT.height + 10 : 0)
                                     - (delBar.visible ? 40 : 0) - (toneKey.visible ? toneKey.height + 10 : 0)
        Card {                                               // ---- the game picker
            id: pickBox
            objectName: "gamePicker"
            width: parent.width; height: 72
            activeFocusOnTab: true
            property int mark: 0                             // the keyboard's place in the open list of games
            function press() { if (page.gamesOpen) page.pickGame(page.groups[mark]); else { mark = Math.max(0, page.groups.indexOf(page.cur)); page.gamesOpen = true } }
            Keys.onSpacePressed: press()
            Keys.onReturnPressed: press()
            Keys.onUpPressed: if (page.gamesOpen) mark = Math.max(0, mark - 1)
            Keys.onDownPressed: if (page.gamesOpen) mark = Math.min(page.groups.length - 1, mark + 1)
            onActiveFocusChanged: if (!activeFocus) page.gamesOpen = false
            Keys.onEscapePressed: page.gamesOpen = false
            Rectangle {                                      // 1.41.1: it looks like the control it is: filled, with an edge
                readonly property bool hot: pma.containsMouse || page.gamesOpen || pickBox.activeFocus
                anchors.fill: parent; radius: Tokens.radiusCard; color: hot ? Qt.tint(Tokens.cardHi, Tokens.accentA(0.10)) : Tokens.cardHi
                border.width: pickBox.activeFocus ? 2 : 1; border.color: hot ? Tokens.accentA(0.7) : Tokens.lineStrong
                Behavior on color { ColorAnimation { duration: 90 } }
            }
            GameLine { gr: page.cur || ({}); big: true; width: parent.width - 52; height: parent.height }
            Rectangle { anchors.right: parent.right; anchors.rightMargin: 14; anchors.verticalCenter: parent.verticalCenter; width: 30; height: 30; radius: 9
                        color: Tokens.accentA(pma.containsMouse || page.gamesOpen ? 0.26 : 0.15)
                        Icon { anchors.centerIn: parent; name: "down"; size: 16; color: Tokens.accent
                               rotation: page.gamesOpen ? 180 : 0; Behavior on rotation { NumberAnimation { duration: 160 } } } }
            MouseArea { id: pma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: page.gamesOpen = !page.gamesOpen }
        }
        Text { id: hintT; visible: page.comparing; x: 6; width: parent.width - 12; wrapMode: Text.WordWrap; text: Tr.t(page.other >= 0 ? "Pick another one to change it." : "Pick the session to compare with."); color: Tokens.accent
               font.family: Tokens.font; font.pointSize: 8.6; font.weight: Font.DemiBold }
        Card {
            id: listCard
            width: parent.width; height: Math.min(listCol.room, gcol.height)
            // the keyboard (1.42.0): Tab reaches the list, Up / Down move, Space / Enter choose what a click would
            property int mark: 0
            readonly property var all: page.cur ? page.cur.sessions : []
            activeFocusOnTab: true
            onActiveFocusChanged: if (activeFocus) { mark = Math.max(0, all.findIndex(function (s) { return s.id === page.sel })); see() }
            function move(d) { mark = Math.max(0, Math.min(all.length - 1, mark + d)); see() }
            function see() {
                var it = sesRep.itemAt(mark)
                if (it) lv.contentY = Math.max(0, Math.min(Math.max(it.y + it.height - lv.height, Math.min(lv.contentY, it.y)), lv.contentHeight - lv.height))
            }
            function press() { var s = all[mark]; if (s) page.selecting ? page.togglePick(s.id) : page.pick(s.id) }
            Keys.onUpPressed: move(-1)
            Keys.onDownPressed: move(1)
            Keys.onSpacePressed: press()
            Keys.onReturnPressed: press()
            Flickable {
                id: lv
                anchors.fill: parent; clip: true; contentHeight: gcol.height; boundsBehavior: Flickable.StopAtBounds
                Column {
                    id: gcol; width: lv.width; bottomPadding: 8
                    Item {                                   // while picking sessions to delete: all of this game at once
                        visible: page.selecting; width: parent.width; height: visible ? 38 : 0
                        Check { x: 18; anchors.verticalCenter: parent.verticalCenter; checked: page.selecting && !!page.cur && page.allPicked(page.cur)
                                onToggled: page.pickGroup(page.cur) }
                        Text { x: 46; anchors.verticalCenter: parent.verticalCenter; text: Tr.t("All sessions of this game"); color: Tokens.text
                               font.family: Tokens.font; font.pointSize: 8.8; font.weight: Font.DemiBold }
                        MouseArea { anchors.fill: parent; z: -1; cursorShape: Qt.PointingHandCursor; onClicked: page.pickGroup(page.cur) }
                    }
                    Repeater {                               // its sessions, the newest first
                        id: sesRep
                        model: page.cur ? page.cur.sessions : []
                        delegate: Item {
                            id: row
                            readonly property var se: modelData
                            readonly property bool isSel: !page.selecting && se.id === page.sel
                            readonly property bool isOther: page.comparing && se.id === page.other
                            // a day header above the first session of each day
                            readonly property bool newDay: index === 0 || page.cur.sessions[index - 1].day !== se.day
                            readonly property real dayH: newDay ? 26 : 0
                            readonly property real rowH: 44 + (se.note ? 16 : 0)
                            width: gcol.width; height: rowH + 2 + dayH
                            Text { visible: row.newDay; x: 20; y: 9; text: Tr.lang === "fa" && row.se.day_fa ? Tr.t(row.se.day_fa) : Tr.t(row.se.day || ""); color: Tokens.sub
                                   font.family: Tokens.font; font.pointSize: 8.2; font.weight: Font.DemiBold }
                            Rectangle { x: 8; y: row.dayH + 1; width: parent.width - 16; height: row.rowH; radius: 11
                                        border.width: listCard.activeFocus && listCard.mark === index ? 2 : 0; border.color: Tokens.accent
                                        color: row.isSel || row.isOther ? Tokens.accentA(row.isOther ? 0.18 : 0.10) : rma.containsMouse ? Tokens.well : "transparent" }
                            Check { id: ck; activeFocusOnTab: false; visible: page.selecting; x: 18; y: row.dayH + row.rowH / 2 - height / 2; checked: !!page.picked[row.se.id]
                                    onToggled: page.togglePick(row.se.id) }
                            Column {
                                x: page.selecting ? 46 : 20; y: row.dayH + row.rowH / 2 - height / 2; spacing: 2
                                width: parent.width - x - 18 - (spark.visible ? spark.width + 10 : 0)
                                Text { width: parent.width; elide: Text.ElideRight; color: Tokens.text; font.family: Tokens.font; font.pointSize: 8.8; font.weight: Font.DemiBold
                                       text: Tr.line((row.se.bench ? Tr.t("FPS measurement") + " · " : "") + (row.se.time || "") + (row.se.end ? (Tr.rtl ? " تا " : "–") + row.se.end : "")
                                                     + " · " + Tr.t(row.se.dur || row.se.duration || "")) }
                                Row {
                                    Text { color: page.fpsTone(row.se.tone); font.family: Tokens.font; font.pointSize: 8
                                           font.weight: row.se.tone === "good" || row.se.tone === "low" ? Font.DemiBold : Font.Normal
                                           text: Tr.line(page.fpsMark(row.se.tone) + (row.se.live ? Tr.t("recording now") + " · " : "")
                                                         + (page.known(row.se.avg_fps) ? Math.round(row.se.avg_fps) + Tr.t(" FPS avg") : Tr.t("FPS not measured"))) }
                                    Text { visible: page.known(row.se.low1); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8; text: "  ·  " }
                                    Text { color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8
                                           text: page.known(row.se.low1) ? Tr.line("1% Low " + Math.round(row.se.low1)) : "" }
                                }
                                Text { visible: !!row.se.note; width: parent.width; elide: Text.ElideRight; text: row.se.note; textFormat: Text.PlainText
                                       color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.2 }
                            }
                            Canvas {                          // its frame rate, small (finished sessions only)
                                id: spark
                                readonly property var v: row.se.spark || []
                                readonly property color tone: row.se.tone === "good" ? Tokens.good : row.se.tone === "low" ? Tokens.warn : Tokens.blue
                                visible: v.length > 1 && !page.selecting
                                x: parent.width - width - 18; y: row.dayH + 12; width: 56; height: 20
                                transform: Scale { origin.x: 28; xScale: Tr.rtl ? -1 : 1 }      // time runs left to right in Persian too
                                onVChanged: requestPaint()
                                onToneChanged: requestPaint()
                                onPaint: {
                                    var c = getContext("2d"); c.reset()
                                    var a = v.filter(function (x) { return x !== null })
                                    if (a.length < 2) return
                                    var lo = Math.min.apply(null, a), hi = Math.max.apply(null, a)
                                    var span = Math.max(1, hi - lo), dx = width / (v.length - 1), on = false
                                    c.lineWidth = 1.5; c.lineJoin = "round"; c.strokeStyle = tone
                                    c.beginPath()
                                    for (var i = 0; i < v.length; ++i) {
                                        if (v[i] === null) { on = false; continue }
                                        var yy = height - 2 - (v[i] - lo) / span * (height - 4)
                                        if (on) c.lineTo(i * dx, yy); else { c.moveTo(i * dx, yy); on = true }
                                    }
                                    c.stroke()
                                }
                            }
                            MouseArea { id: rma; anchors.fill: parent; z: -1; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                        onClicked: page.selecting ? page.togglePick(row.se.id) : page.pick(row.se.id) }
                        }
                    }
                }
            }
        }
        Flow {                                               // what the colours of the frame rates say
            id: toneKey
            objectName: "toneLegend"
            visible: page.toned && !page.selecting
            x: 6; width: parent.width - 12; spacing: 12
            Repeater {
                model: [["good", "Faster than this game's usual"], ["low", "Slower than usual"], ["", "As usual, or at the FPS lock"]]
                Row { spacing: 6
                      Rectangle { visible: modelData[0] === ""; width: 10; height: 3; radius: 1.5; color: Tokens.blue; anchors.verticalCenter: parent.verticalCenter }
                      Text { visible: modelData[0] !== ""; text: page.fpsMark(modelData[0]).trim(); color: page.fpsTone(modelData[0]); font.family: Tokens.font; font.pointSize: 8.2 }
                      Text { text: Tr.t(modelData[1]); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.2 } }
            }
        }
        Item {                                               // delete what was picked
            id: delBar
            visible: page.selecting
            width: parent.width; height: 30
            readonly property int n: page.pickedIds().length
            Text { x: 6; anchors.verticalCenter: parent.verticalCenter; color: Tokens.sub; font.family: Tokens.font; visible: !delBtn.asking
                   font.pointSize: 8.8; text: delBar.n === 1 ? Tr.t("1 session picked") : Tr.line(delBar.n + Tr.t(" sessions picked")) }
            ConfirmButton { id: delBtn; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; danger: true; small: true; icon: "trash"
                            ready: delBar.n > 0; label: Tr.t("Delete")
                            question: delBar.n === 1 ? Tr.t("Delete 1 session?") : Tr.line(Tr.t("Delete ") + delBar.n + Tr.t(" sessions?"))
                            onConfirmed: { tools.sessionsDelete(page.pickedIds()); page.endSelect() } }
        }
    }

    component GameLine: Item {                               // a game: its tile, its name, how many sessions and how long, and how the newest went
        id: gl
        property var gr: ({})
        property bool big: false                             // the picker itself: a larger name
        GameArt { id: glArt; x: 12; anchors.verticalCenter: parent.verticalCenter; name: gl.gr.name || "" }
        Column {
            x: 58; anchors.verticalCenter: parent.verticalCenter; spacing: 2
            width: parent.width - x - 6 - (chip.visible ? chip.width + 8 : 0)
            Text { width: parent.width; elide: Text.ElideRight; color: Tokens.text; text: gl.gr.name || ""
                   font.family: Tokens.font; font.pointSize: gl.big ? 12 : 9.6; font.weight: Font.DemiBold }
            Text { width: parent.width; elide: Text.ElideRight; color: Tokens.sub; font.family: Tokens.font; font.pointSize: gl.big ? 8.8 : 8
                   text: Tr.line((gl.gr.live ? Tr.t("recording now") + " · " : "")
                                 + (gl.gr.count || 0) + Tr.t(gl.gr.count === 1 ? " session" : " sessions") + " · " + Tr.t(gl.gr.total || "")) }
        }
        Rectangle {
            id: chip
            readonly property color tone: gl.gr.status === "slower than usual" ? Tokens.warnText : gl.gr.status === "faster than usual" ? Tokens.goodText : Tokens.sub
            visible: !!gl.gr.status && gl.gr.status !== "as usual"
            anchors.right: parent.right; anchors.rightMargin: 6; anchors.verticalCenter: parent.verticalCenter
            width: chipT.implicitWidth + 14; height: 20; radius: 6; color: Tokens.tint(tone, 0.13)
            Text { id: chipT; anchors.centerIn: parent; text: Tr.t(gl.gr.status || ""); color: chip.tone
                   font.family: Tokens.font; font.pointSize: 8.2; font.weight: Font.DemiBold }
        }
    }
    MouseArea { visible: page.gamesOpen; z: 8; anchors.fill: parent; onClicked: page.gamesOpen = false; onWheel: function (w) { w.accepted = true } }
    Rectangle {                                              // ---- the picker's list of games
        objectName: "gameList"
        visible: page.gamesOpen
        z: 9; x: listCol.x; y: page.listY + pickBox.height + 6; width: listCol.width; height: Math.min(page.height - y - 20, games.height + 12)
        radius: 14; color: Tokens.menu; border.width: 1; border.color: Tokens.lineStrong
        Flickable {
            anchors.fill: parent; anchors.margins: 6; clip: true; contentHeight: games.height; boundsBehavior: Flickable.StopAtBounds
            Column {
                id: games; width: parent.width
                Repeater {
                    model: page.gamesOpen ? page.groups : []
                    Item {
                        width: games.width; height: 54
                        Rectangle { anchors.fill: parent; radius: 10; color: page.cur && page.cur.exe === modelData.exe ? Tokens.accentA(0.12) : goMa.containsMouse ? Tokens.well : "transparent"
                                    border.width: pickBox.activeFocus && pickBox.mark === index ? 2 : 0; border.color: Tokens.accent }
                        GameLine { anchors.fill: parent; gr: modelData }
                        MouseArea { id: goMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: page.pickGame(modelData) }
                    }
                }
            }
        }
    }

    Flickable {                                              // the report
        id: flick
        visible: page.items.length > 0 && page.sel >= 0
        x: listCol.width + 14; y: page.listY; width: parent.width - x; height: parent.height - y
        contentWidth: width; contentHeight: dcol.height + 32; clip: page.listY > 0      // (never over the intro line)
        boundsBehavior: Flickable.StopAtBounds
        Column {
            id: dcol; width: parent.width; spacing: 14

            Rectangle {                                      // where the picture went
                id: savedBox
                visible: page.saved !== ""; width: dcol.width; height: visible ? savedCol.height + 24 : 0; radius: 10
                color: page.saved === "!" ? Tokens.tint(Tokens.danger, 0.12) : Tokens.accentA(0.10)
                border.width: 1; border.color: page.saved === "!" ? Tokens.danger : Tokens.accent
                Column {
                    id: savedCol; x: 14; y: 12; width: parent.width - 28 - (openPic.visible ? openPic.width + 12 : 0); spacing: 4
                    Text { text: page.savedKind === "ai"
                                 ? (page.saved === "!" ? Tr.t("The file could not be saved.") : Tr.t("The file for an AI is saved here:"))
                                 : (page.saved === "!" ? Tr.t("The picture could not be saved.") : Tr.t("Picture saved here:"))
                           color: page.saved === "!" ? Tokens.danger : Tokens.text
                           font.family: Tokens.font; font.pointSize: 9.4; font.bold: true }
                    TextEdit { visible: page.saved !== "!"; width: parent.width; wrapMode: TextEdit.WrapAnywhere
                               readOnly: true; selectByMouse: true; text: page.saved; color: Tokens.text
                               id: savedPath
                               transform: Scale { origin.x: savedPath.width / 2; xScale: Tr.rtl ? -1 : 1 }
                               horizontalAlignment: Tr.rtl ? TextEdit.AlignRight : TextEdit.AlignLeft
                               selectionColor: Tokens.accentA(0.4); font.family: Tokens.font; font.pointSize: 9.4 }
                }
                Pill { id: openPic; visible: page.saved !== "!"; anchors.right: parent.right; anchors.rightMargin: 12
                       anchors.verticalCenter: parent.verticalCenter; label: Tr.t("Show in folder")
                       onClicked: tools.showFile(page.saved) }
            }
            Card {                                           // ---- main numbers + what was noticed
                id: report
                width: dcol.width; height: rcol.height + 36
                Column {
                    id: rcol; x: 18; y: 18; width: parent.width - 36; spacing: 16
                    Item {                                   // the game: its tile, its name (the pencil gives it your own), when
                        width: parent.width; height: 46
                        GameArt { id: bigArt; width: 44; anchors.verticalCenter: parent.verticalCenter; name: page.rep.game || ""; bench: !!page.rep.bench }
                        Row {                                // ---- actions, at the top (1.41.0)
                            id: headActs
                            visible: !page.renaming
                            anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 8
                            Pill { small: true; height: 32; icon: "compare"; visible: page.comparing || (!!page.cur && page.cur.sessions.length > 1); label: page.comparing ? Tr.t("Stop comparing") : Tr.t("Compare")
                                   onClicked: page.toggleCompare() }
                            Pill { objectName: "shareSession"; small: true; height: 32; icon: "export"; label: Tr.t("Share"); primary: true
                                   visible: !page.rep.live; onClicked: page.Window.window.openShare(page.sel) }
                            Pill { small: true; height: 32; strong: true; icon: "dots"; label: ""; onClicked: page.menuOpen = !page.menuOpen }
                        }
                        Column {
                            visible: !page.renaming
                            x: 56; anchors.verticalCenter: parent.verticalCenter; spacing: 2
                            Row { spacing: 10
                                Text { id: nameText; text: page.rep.game || ""; color: Tokens.text; elide: Text.ElideRight
                                       width: Math.min(implicitWidth, rcol.width - 110 - headActs.width)
                                       font.family: Tokens.fontDisplay; font.pixelSize: 16; font.weight: Font.Bold }
                                Icon { visible: !page.rep.bench; name: "edit"; size: 14; color: Tokens.accent; anchors.verticalCenter: parent.verticalCenter
                                       MouseArea { anchors.fill: parent; anchors.margins: -7; cursorShape: Qt.PointingHandCursor
                                                   onClicked: { page.renaming = true; nameEdit.text = page.rep.game || ""
                                                                nameEdit.selectAll(); nameEdit.forceActiveFocus() } } }
                            }
                            Text { text: Tr.line((page.rep.title ? page.rep.game_name + " · " : "") + Tr.t(page.rep.when || "") + (page.rep.chart && page.rep.chart.mins ? " · " + page.rep.chart.mins + Tr.t(" min") : "")
                                                 + (page.rep.live ? Tr.t("  ·  still recording") : ""))
                                   color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.6 }
                        }
                        Rectangle {
                            visible: page.renaming; x: 56; width: parent.width - 56; height: 36; radius: 9; anchors.verticalCenter: parent.verticalCenter
                            color: Tokens.cardHi; border.width: 1; border.color: Tokens.accent
                            TextInput {
                                id: nameEdit
                                x: 10; width: parent.width - 20 - doneRow.width; anchors.verticalCenter: parent.verticalCenter
                                color: Tokens.text; selectionColor: Tokens.accentA(0.4); maximumLength: 60; clip: true
                                font.family: Tokens.fontDisplay; font.pixelSize: 16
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
                    Text { visible: page.renaming; width: parent.width; wrapMode: Text.WordWrap
                           text: Tr.t("This name is shown for every session of this game. Leave it empty for the game's own name.")
                           color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.6 }
                    Item {                                   // 1.42.0: the user's own words about this session
                        objectName: "sessionNote"
                        visible: !page.renaming && !page.rep.bench || !!page.rep.note
                        width: parent.width; height: page.noting ? 34 : Math.max(22, noteT.height)
                        Rectangle {
                            id: noteShow
                            visible: !page.noting; width: noteT.x + noteT.width + 4; height: parent.height; radius: 6; color: "transparent"
                            activeFocusOnTab: true
                            Accessible.role: Accessible.Button; Accessible.name: Tr.t("Add a note")
                            Keys.onSpacePressed: page.startNote()
                            Keys.onReturnPressed: page.startNote()
                            FocusRing {}
                            Icon { name: "edit"; size: 13; color: Tokens.accent; anchors.verticalCenter: parent.verticalCenter }
                            Text { id: noteT; x: 20; width: Math.min(implicitWidth, rcol.width - 30); anchors.verticalCenter: parent.verticalCenter; wrapMode: Text.WordWrap; textFormat: Text.PlainText
                                   text: page.rep.note || Tr.t("Add a note"); color: page.rep.note ? Tokens.text : Tokens.accent; font.family: Tokens.font; font.pointSize: 9 }
                            HintArea { text: page.rep.note ? "Your own note. Click to change it." : "Write what was different this time, for example: after lowering the shadows. Only you see it."
                                       also: noteShow.activeFocus; onClicked: page.startNote() }
                        }
                        Rectangle {
                            visible: page.noting; anchors.fill: parent; radius: 9; color: Tokens.cardHi; border.width: 1; border.color: Tokens.accent
                            TextInput {
                                id: noteEdit
                                x: 10; width: parent.width - 20 - noteBtns.width; anchors.verticalCenter: parent.verticalCenter
                                color: Tokens.text; selectionColor: Tokens.accentA(0.4); maximumLength: 120; clip: true
                                font.family: Tokens.font; font.pointSize: 9.4
                                transform: Scale { origin.x: noteEdit.width / 2; xScale: Tr.rtl ? -1 : 1 }
                                horizontalAlignment: Tr.rtl ? TextInput.AlignRight : TextInput.AlignLeft
                                onAccepted: page.saveNote()
                                Keys.onEscapePressed: page.noting = false
                            }
                            Text { visible: noteEdit.text === ""; x: 12; anchors.verticalCenter: parent.verticalCenter; text: Tr.t("For example: after lowering the shadows")
                                   color: Tokens.dim; font.family: Tokens.font; font.pointSize: 9.4 }
                            Row { id: noteBtns; anchors.right: parent.right; anchors.rightMargin: 4; anchors.verticalCenter: parent.verticalCenter; spacing: 4
                                Pill { small: true; label: Tr.t("Save"); primary: true; onClicked: page.saveNote() }
                                Pill { small: true; label: Tr.t("Cancel"); onClicked: page.noting = false } }
                        }
                    }
                    Flow {                                   // the rest, behind the dots
                        visible: page.menuOpen
                        width: parent.width; spacing: 8
                        Pill { small: true; icon: "camera"; label: Tr.t("Save as picture"); onClicked: { page.menuOpen = false; page.savedKind = "picture"; page.savePicture() } }
                        Pill { small: true; icon: "file"; label: Tr.t("Save a file for an AI to read")
                               onClicked: { page.menuOpen = false; page.savedKind = "ai"; var p = tools.sessionAiExport(page.sel); page.saved = p !== "" ? p : "!"; flick.contentY = 0 } }
                        ConfirmButton { small: true; danger: true; icon: "trash"; label: Tr.t("Delete this session"); question: Tr.t("Delete it?")
                                        onConfirmed: tools.sessionDelete(page.sel) }
                    }
                    Rectangle {                              // ---- comparison: right under the buttons that start it
                        id: cmpBox
                        visible: page.comparing
                        width: parent.width; height: visible ? cCol.height + 32 : 0; radius: 12
                        color: Tokens.accentA(0.06); border.width: 1; border.color: Tokens.accentA(0.45)
                        Column {
                            id: cCol; x: 18; y: 16; width: parent.width - 36; spacing: 10
                            Text { text: Tr.t("Before and after"); color: Tokens.text; font.family: Tokens.font
                                   font.pointSize: 10.3; font.weight: Font.DemiBold }
                            Text { visible: page.other < 0; width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub
                                   font.family: Tokens.font; font.pointSize: 9.4
                                   text: Tr.t("Pick another session of the same game, for example one from before you cleaned the fans or changed a setting.") }
                            Item {                           // 1.42.0: the session it starts with is only a suggestion
                                objectName: "cmpSuggested"
                                visible: page.other >= 0 && page.other === page.suggested; width: parent.width; height: Math.max(sugT.height, sugB.height)
                                Text { id: sugT; width: parent.width - sugB.width - 12; anchors.verticalCenter: parent.verticalCenter; wrapMode: Text.WordWrap; color: Tokens.sub
                                       font.family: Tokens.font; font.pointSize: 9.4; text: Tr.t("Lmonitor suggests the last session that looks like this one.") }
                                Pill { id: sugB; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; small: true; label: Tr.t("Choose another one")
                                       onClicked: { page.suggested = -1; page.other = -1; listCard.forceActiveFocus() } }
                            }
                            Text { visible: page.other >= 0 && !!page.cmp.note; width: parent.width; wrapMode: Text.WordWrap
                                   color: Tokens.warnText; font.family: Tokens.font; font.pointSize: 9.4; text: Tr.t(page.cmp.note || "") }
                            Text { visible: page.cmp.ok === true; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.6
                                   text: Tr.line(Tr.t("Before: ") + Tr.t(page.cmp.before || "") + " (" + Tr.t(page.cmp.before_dur || "") + ")   ·   " + Tr.t("After: ") + Tr.t(page.cmp.after || "") + " (" + Tr.t(page.cmp.after_dur || "") + ")") }
                            Repeater { model: [["Your note, before: ", page.cmp.before_note], ["Your note, after: ", page.cmp.after_note]].filter(function (x) { return page.cmp.ok === true && !!x[1] })
                                Text { width: cCol.width; wrapMode: Text.WordWrap; textFormat: Text.PlainText; text: Tr.t(modelData[0]) + modelData[1]; color: Tokens.text; font.family: Tokens.font; font.pointSize: 9 } }
                            Column {                         // 1.42.0: the two were not played under the same conditions
                                objectName: "cmpUnfair"
                                visible: (page.cmp.unfair || []).length > 0
                                width: parent.width; spacing: 6
                                Text { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.warnText; font.family: Tokens.font; font.pointSize: 9.8; font.weight: Font.DemiBold
                                       text: Tr.t("This is not a fair comparison.") }
                                Repeater { model: page.cmp.unfair || []
                                    Text { width: cCol.width; wrapMode: Text.WordWrap; text: page.both(modelData); color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.4 } }
                                Text { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.4
                                       text: Tr.t("The numbers are correct, but they do not show if your PC got faster or slower.") }
                            }
                            Repeater {
                                model: page.cmp.ok ? page.cmp.rows : []
                                Item {
                                    width: cCol.width; height: 40
                                    Rectangle { width: parent.width; height: 1; color: Tokens.line }
                                    Text { y: 4; width: parent.width * 0.62; wrapMode: Text.WordWrap; text: Tr.t(modelData.text)
                                           color: modelData.better === true ? Tokens.goodText : modelData.better === false ? Tokens.warnText : Tokens.text
                                           font.family: Tokens.font; font.pointSize: 9.4; font.bold: modelData.better !== null }
                                    Text { y: 24; text: Tr.t(modelData.label); color: Tokens.dim; font.family: Tokens.font; font.pixelSize: 12 }
                                    Text { anchors.right: parent.right; y: 10; text: Tr.rtl ? "\u2067\u2066" + modelData.before_text + "\u2069  ←  \u2066" + modelData.after_text + "\u2069\u2069" : modelData.before_text + "  →  " + modelData.after_text
                                           color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.4 }
                                }
                            }
                            Text { visible: (page.cmp.opts || []).length + (page.cmp.changed || []).length > 0; text: Tr.t("What changed between the two"); color: Tokens.text
                                   font.family: Tokens.font; font.pointSize: 9.4; font.bold: true }
                            Repeater { model: page.cmp.opts || []        // 1.42.0: the game's own settings
                                Text { width: cCol.width; wrapMode: Text.WordWrap; text: Tr.line("•  " + modelData[Tr.lang === "fa" ? 1 : 0]); color: Tokens.text
                                       font.family: Tokens.font; font.pointSize: 9.2 } }
                            Text { objectName: "cmpBecause"; visible: !!page.cmp.because; width: parent.width; wrapMode: Text.WordWrap; color: Tokens.text
                                   font.family: Tokens.font; font.pointSize: 9.4; font.weight: Font.DemiBold; text: page.cmp.because ? page.both(page.cmp.because) : "" }
                            Repeater { model: page.cmp.changed || []
                                Text { width: cCol.width; wrapMode: Text.WordWrap; text: "•  " + Tr.t(modelData); color: Tokens.sub
                                       font.family: Tokens.font; font.pointSize: 8.6 } }
                            Text { visible: page.cmp.ok === true; width: parent.width; wrapMode: Text.WordWrap; color: Tokens.dim
                                   font.family: Tokens.font; font.pixelSize: 12
                                   text: Tr.t("Small differences (under 3% FPS or 2 °C) count as the same, because no two games are exactly alike.") }
                            Text { visible: page.cmp.ok === true; width: parent.width; wrapMode: Text.WordWrap; color: Tokens.dim
                                   font.family: Tokens.font; font.pixelSize: 12
                                   text: page.cmp.seen ? Tr.t((page.cmp.opts || []).length ? "Lmonitor may not see every setting of the game." : "The game settings Lmonitor could read were the same both times.")
                                       : Tr.t("Lmonitor cannot see the game's own settings, such as resolution and graphics quality. Check that they were the same both times.") }
                        }
                    }
                    Rectangle {                              // how it went, in one coloured line
                        id: verdictBox
                        visible: !!page.rep.verdict
                        width: parent.width; height: visible ? Math.max(52, vCol.height + 24) : 0; radius: 12
                        color: Tokens.tint(page.toneColor, 0.10); border.width: 1; border.color: Tokens.tint(page.toneColor, 0.45)
                        Rectangle { x: 12; anchors.verticalCenter: parent.verticalCenter; width: 30; height: 30; radius: 9; color: Tokens.tint(page.toneColor, 0.18)
                                    Icon { anchors.centerIn: parent; size: 17; color: page.toneColor
                                           name: page.rep.tone === "warn" ? "alert" : page.rep.tone === "good" ? "ok" : "info" } }
                        Column { id: vCol; x: 54; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 68; spacing: 3
                        Text { id: vT; width: parent.width; wrapMode: Text.WordWrap
                               text: page.sm && page.sm.verdict ? page.part(page.sm.verdict, true) : Tr.t(page.rep.verdict || "")
                               color: Tokens.text; font.family: Tokens.font; font.pointSize: 11; font.weight: Font.DemiBold }
                        Text { objectName: "verdictWhy"; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; text: page.sm && page.sm.verdict ? page.part(page.sm.verdict, false) : ""
                               color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.4 }
                        // what it means for the user; the measured numbers and how sure are in the "i" only (1.42.0)
                        Item { objectName: "limiterWhy"; visible: !!(page.sm && page.sm.lim); width: parent.width; height: meanT.height
                               Text { id: meanT; width: Math.min(implicitWidth, parent.width - 24); wrapMode: Text.WordWrap
                                      text: page.sm && page.sm.lim ? page.both(page.sm.lim.text) : ""; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.4 }
                               Icon { name: "info"; size: 13; anchors.left: meanT.right; anchors.leftMargin: 7; y: (meanT.height - height) / 2; color: factMa.containsMouse ? Tokens.accent : Tokens.dim
                                      HintArea { id: factMa; objectName: "limiterFacts"; anchors.margins: -6; raw: true; text: page.sm && page.sm.lim ? page.both(page.sm.lim.why) : "" } } } }
                    }
                    Grid {                                   // (a) the key numbers: FPS, 1% Low, hitches, the hottest temperatures
                        id: keyNums
                        objectName: "keyNumbers"
                        width: parent.width; columns: width < 520 ? 2 : 4; columnSpacing: 10; rowSpacing: 10
                        readonly property real tw: (width - columnSpacing * (columns - 1)) / columns
                        function tile(k) { var t = (page.rep.tiles || []).filter(function (x) { return x.key === k })[0]; return t && t.text !== null && t.text !== undefined ? t.text : null }
                        readonly property bool fgen: !!(page.sm && page.sm.fgen && page.sm.play_rfps)
                        Repeater {
                            model: [
                                ["FPS", keyNums.tile("avg_fps"),
                                 keyNums.fgen ? Tr.line(Math.round(page.sm.play_rfps) + " " + Tr.t("drawn by the game")) : Tr.t("average")],
                                ["1% Low", keyNums.tile("low1"), "FPS"],
                                ["Stutter", page.sm && page.known(page.sm.hitches_pm) ? page.sm.hitches_pm.toFixed(1) : null, Tr.t("a minute")],
                                ["Hottest", page.known(page.rep.c_max) || page.known(page.rep.g_max)
                                            ? "\u2066" + [page.known(page.rep.c_max) ? "CPU " + Math.round(page.rep.c_max) + "°" : "", page.known(page.rep.g_max) ? "GPU " + Math.round(page.rep.g_max) + "°" : ""]
                                                         .filter(function (x) { return x !== "" }).join(" · ") + "\u2069" : null,
                                 Tr.t("the highest temperature")]]
                            Rectangle {
                                width: keyNums.tw; height: 78; radius: Tokens.radius; color: Tokens.well
                                InfoDot { term: Terms.of(modelData[0]); anchors.right: parent.right; anchors.rightMargin: 10; y: 10 }
                                Text { x: 14; y: 11; width: parent.width - 44; elide: Text.ElideRight; text: Tr.t(modelData[0]); color: Tokens.sub
                                       font.family: Tokens.font; font.pointSize: 8.2; font.weight: Font.DemiBold }
                                Text { x: 14; y: 28; width: parent.width - 28; elide: Text.ElideRight
                                       text: modelData[1] !== null && modelData[1] !== undefined ? modelData[1] : Tr.t("Not measured")
                                       color: modelData[1] !== null && modelData[1] !== undefined ? Tokens.text : Tokens.dim
                                       font.family: Tokens.fontDisplay; font.weight: Font.Bold
                                       height: 28; verticalAlignment: Text.AlignVCenter
                                       font.pixelSize: modelData[1] === null || modelData[1] === undefined ? 13 : modelData[0] === "Hottest" && keyNums.tw < 210 ? 17 : 24
                                       fontSizeMode: Text.HorizontalFit; minimumPixelSize: 13 }
                                Text { x: 14; y: 56; width: parent.width - 28; elide: Text.ElideRight; text: modelData[2]; color: Tokens.dim
                                       visible: modelData[1] !== null && modelData[1] !== undefined
                                       font.family: Tokens.font; font.pointSize: 8.2 }
                            }
                        }
                    }
                    Item {                                   // 1.42.0: against the last sessions played the same way (at a lock the FPS is always the same: its 1% Low)
                        id: trendLine
                        objectName: "trendLine"
                        readonly property var it: !page.sm || !(page.sm.main === "cap" || !page.sm.usual) ? null
                                                  : (page.rep.trend || []).filter(function (x) { return x.label === (page.sm.main === "cap" ? "1% Low" : "Average FPS") })[0] || null
                        visible: it !== null
                        width: parent.width; height: trendT.height
                        Text { id: trendT; x: 4; width: Math.min(implicitWidth, parent.width - 28); wrapMode: Text.WordWrap; font.family: Tokens.font; font.pointSize: 9.4; font.weight: Font.DemiBold
                               color: !trendLine.it ? Tokens.text : trendLine.it.better === true ? Tokens.goodText : trendLine.it.better === false ? Tokens.warnText : Tokens.text
                               text: trendLine.it ? Tr.line(Tr.t(trendLine.it.label) + ": " + Tr.t(trendLine.it.text) + " · " + Tr.t("compared with your last " + page.rep.trend_n + " sessions like this one")) : "" }
                        Icon { name: "info"; size: 13; anchors.left: trendT.right; anchors.leftMargin: 7; y: (trendT.height - height) / 2; color: trendMa.containsMouse ? Tokens.accent : Tokens.dim }
                        HintArea { id: trendMa; text: "You may have been in another part of the game."; cursorShape: Qt.ArrowCursor; acceptedButtons: Qt.NoButton }
                    }
                    Item {                                   // 1.42.0: the game's own settings, only when they could be read
                        objectName: "gameOptions"
                        visible: !!page.rep.opts
                        width: parent.width; height: optT.height
                        Text { id: optT; x: 4; width: Math.min(implicitWidth, parent.width - 28); wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.2
                               text: page.rep.opts ? Tr.line(Tr.t("Game settings: ") + page.rep.opts[Tr.lang === "fa" ? 1 : 0]) : "" }
                        Icon { name: "info"; size: 13; anchors.left: optT.right; anchors.leftMargin: 7; y: (optT.height - height) / 2; color: optMa.containsMouse ? Tokens.accent : Tokens.dim }
                        HintArea { id: optMa; cursorShape: Qt.ArrowCursor; acceptedButtons: Qt.NoButton
                                   text: "Read from the game's own settings file. DLSS, FSR and XeSS draw a smaller picture and enlarge it, so you get more FPS. Frame generation adds extra frames between the real ones." }
                    }
                    Flow {                                   // what is said nowhere else: time left out, this game's normal, latency, the screen
                        objectName: "smartChips"
                        visible: !!(page.sm && page.sm.play_fps) && chipRep.count > 0
                        width: parent.width; spacing: 8
                        Repeater {
                            id: chipRep
                            model: !page.sm ? [] : [].concat(
                                page.sm.left_out_secs < 30 ? [] : [["clock", Tr.line(Tr.t("Played") + " " + page.mmss(page.sm.play_secs) + "  ·  " + Tr.t("not counted") + " " + page.mmss(page.sm.left_out_secs)),
                                  Tr.t("Loading screens, menus and time outside the game are not counted.")]],
                                // without a cap: the normal of the ones without (with a cap the first tip says what the PC can do)
                                page.sm.usual && page.sm.usual.kind !== "above" ? [["graph", Tr.line(Tr.t("Usual without an FPS lock") + " ~" + Math.round(page.sm.usual.fps) + " FPS"),
                                                  Tr.line(Tr.t("From your other sessions of this game without an FPS lock: ") + page.sm.usual.n
                                                          + (page.sm.usual.capped ? " · " + Tr.t("with a higher FPS lock: ") + page.sm.usual.capped : ""))]] : [],
                                page.known(page.sm.lat_ms) ? [["bolt", Tr.line(Tr.t("Delay until you see it") + " " + Math.round(page.sm.lat_ms) + " ms"),
                                                                Tr.t("How long it takes until your click shows on the screen. The game reports it (NVIDIA Reflex).")]] : [],
                                page.sm.hz ? [["monitor", Tr.line(Tr.t("Screen") + " " + page.sm.hz + " Hz"), Tr.line(Tr.t("Your screen can show up to " + page.sm.hz + " frames a second."))]] : [])
                            Rectangle {
                                width: chipRow.width + 22; height: 30; radius: 9; color: Tokens.well
                                Row { id: chipRow; anchors.centerIn: parent; spacing: 7
                                    Icon { name: modelData[0]; size: 13; color: Tokens.sub; anchors.verticalCenter: parent.verticalCenter }
                                    Text { text: modelData[1]; color: Tokens.text; font.family: Tokens.font; font.pointSize: 8.6; font.weight: Font.DemiBold } }
                                HintArea { text: modelData[2]; raw: true; cursorShape: Qt.ArrowCursor; acceptedButtons: Qt.NoButton }      // its hint in the window's box, never cut (1.42.0)
                            }
                        }
                    }
                    Column {                                 // (b) the chart: FPS, frame time or the temperatures, with what limited the game behind it
                        id: chartBox
                        objectName: "sessionChart"
                        readonly property var ch: page.rep.chart || ({})
                        readonly property bool temps: page.chartKind === "temp"
                        readonly property bool ft: page.chartKind === "ft"
                        readonly property bool med: ft && (ch.ft_med || []).length > 1
                        readonly property var runs: ch.timeline || []
                        // only the states that really happened (at least 1 % of the time: "Mixed 0%" is noise)
                        readonly property var kinds: { var len = {}
                            runs.forEach(function (r) { len[r[0]] = (len[r[0]] || 0) + (r[2] - r[1]) })
                            return ["cap", "gpu", "cpu", "power", "thermal", "other", "loading", "menu", "pause"].filter(function (k) { return (len[k] || 0) >= 0.01 }) }
                        visible: !!ch.fps
                        width: parent.width; spacing: 12
                        Item {
                            width: parent.width; height: Math.max(32, chartKey.y + chartKey.height)
                            Segmented { id: chartSeg; objectName: "chartKind"; model: ["FPS", "Frame time", "Temperatures"]; index: chartBox.temps ? 2 : chartBox.ft ? 1 : 0
                                        onPicked: function (i) { page.chartKind = ["fps", "ft", "temp"][i] } }
                            InfoDot { id: chartDot; term: ({fps: "fps", ft: "ft"})[page.chartKind] || ""; x: chartSeg.width + 8; y: 8 }
                            Flow { id: chartKey; x: chartSeg.width + 34; y: 8; width: parent.width - x; spacing: 14; layoutDirection: Tr.rtl ? Qt.LeftToRight : Qt.RightToLeft
                                  Repeater {
                                      model: chartBox.temps ? [[page.cpuTone, Tr.t("Processor")], [page.gpuTone, Tr.t("Graphics")]]
                                             : chartBox.ft ? [[Tokens.blue, Tr.t("Slowest frames")]].concat(chartBox.med ? [[Tokens.sub, Tr.t("Usual frames")]] : [])
                                             : [[Tokens.blue, Tr.t("This session")]].concat(
                                                                  page.known(page.rep.low1) ? [[Tokens.text, Tr.t("1% Low"), "dash"]] : [],
                                                                  (chartBox.ch.drops || []).length ? [[Tokens.danger, Tr.t("FPS fell suddenly"), "dot"]] : [])
                                      Row { spacing: 6
                                            Rectangle { width: modelData[2] === "dot" ? 8 : 10; height: modelData[2] === "dot" ? 8 : modelData[2] === "dash" ? 2 : 3
                                                        radius: modelData[2] === "dot" ? 4 : 1.5; color: modelData[0]; opacity: modelData[2] === "dash" ? 0.75 : 1
                                                        anchors.verticalCenter: parent.verticalCenter }
                                            Text { text: Tr.line(modelData[1]); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.2 } }
                                  }
                                  Row { visible: (chartBox.ch.heat || []).length > 0; spacing: 6
                                        Rectangle { width: 10; height: 8; radius: 2; color: Tokens.tint(Tokens.orange, 0.35); border.width: 1; border.color: Tokens.orange; anchors.verticalCenter: parent.verticalCenter }
                                        Text { text: Tr.t("Slowed by heat"); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.2 } } }
                        }
                        PlainChart {
                            width: parent.width; height: 216; fill: !chartBox.ft        // the frame time is a line: a filled block said nothing
                            series: chartBox.temps ? [chartBox.ch.c_temp, chartBox.ch.g_temp]
                                    : chartBox.ft ? (chartBox.med ? [chartBox.ch.ft, chartBox.ch.ft_med] : [chartBox.ch.ft]) : [chartBox.ch.fps]
                            colors: chartBox.temps ? [page.cpuTone, page.gpuTone] : [Tokens.blue, Tokens.sub]
                            lo: chartBox.temps ? 40 : 0; hi: chartBox.temps ? 100 : 0
                            unit: chartBox.temps ? "°" : chartBox.ft ? " ms" : " FPS"; minutes: chartBox.ch.mins || 0
                            states: chartBox.runs.map(function (r) { return [r[1], r[2], page.stateColors[r[0]] || Tokens.line, page.leftOut(r[0]) ? 0.45 : 0.9] })
                            bands: chartBox.ch.heat || []
                            drops: chartBox.temps ? [] : (chartBox.ch.drops || [])
                            level: chartBox.temps || chartBox.ft || !page.known(page.rep.low1) ? -1 : page.rep.low1
                        }
                        Flow {                               // the band's colours, with their share of the played time where there is more than one
                            objectName: "timeline"
                            visible: chartBox.kinds.length > 0
                            width: parent.width; spacing: 14
                            Repeater {
                                model: chartBox.kinds
                                Row { spacing: 6
                                      Rectangle { width: 10; height: 10; radius: 3; color: page.stateColors[modelData] || Tokens.line; anchors.verticalCenter: parent.verticalCenter
                                                  opacity: page.leftOut(modelData) ? 0.45 : 0.9 }
                                      Text { text: Tr.t(page.stateNames[modelData] || ""); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.2 } }
                            }
                            Text { visible: chartBox.ft; text: Tr.t("The lower and flatter the line, the smoother the game."); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.2 }
                        }
                    }
                    // two columns on a wide report: what limited the game and its drops / what else was noticed; one alone takes the width
                    Grid {
                        id: twoCol
                        objectName: "reportColumns"
                        readonly property bool wide: width >= 920
                        readonly property bool leftOn: limGroup.limRows.length > 1 || !!(page.sm && (page.sm.drops || []).length)
                        width: parent.width; columns: wide && leftOn && (page.rep.noticed || []).length > 0 ? 2 : 1; columnSpacing: 18; rowSpacing: 16
                        visible: leftOn || (page.rep.noticed || []).length > 0
                        readonly property real cw: (width - columnSpacing * (columns - 1)) / columns
                        Column {
                            visible: twoCol.leftOn
                            width: twoCol.cw; spacing: 16
                            ListGroup {                              // every drop: when, how far, the likely cause, how sure, a tip
                                objectName: "smartDrops"
                                visible: !!(page.sm && (page.sm.drops || []).length)
                                width: twoCol.cw; inset: true; title: "When FPS fell"
                                side: page.sm && page.sm.ref ? Tr.line(Tr.t("under") + " " + Math.round(page.sm.ref * 0.75) + " FPS · "
                                                                       + Tr.t(page.sm.ref_kind === "cap" ? "75% of the FPS lock" : page.sm.ref_kind === "normal" ? "75% of what is usual in this game" : "75% of what was usual in this session")) : ""
                                Repeater {                           // 1.42.0: one row per reason; more than one time: a click shows each
                                    model: page.rep.drop_groups || []
                                    Item {
                                        id: dg
                                        readonly property var items: modelData.items
                                        readonly property bool many: items.length > 1
                                        property bool open: false
                                        function line(d) { return Tr.line((Tr.rtl ? "\u2066" + d.ref + "\u2069 ← \u2066" + d.low + " FPS\u2069" : d.ref + " → " + d.low + " FPS") + "  ·  " + dg.span(d.secs)) }
                                        function span(s) { return s >= 60 ? page.mmss(s) : s + Tr.t(" s") }
                                        width: parent.width; height: dCol.height + 22
                                        activeFocusOnTab: many
                                        Keys.onSpacePressed: open = !open
                                        Keys.onReturnPressed: open = !open
                                        FocusRing { gap: -2; radius: 12 }
                                        Rectangle { visible: index > 0; x: 16; width: parent.width - 16; height: 1; color: Tokens.line }
                                        MouseArea { anchors.fill: parent; enabled: dg.many; cursorShape: Qt.PointingHandCursor; onClicked: dg.open = !dg.open }
                                        Text { x: 16; y: 12; width: 54; text: dg.many ? Tr.line(dg.items.length + "×") : page.mmss(dg.items[0].at); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9; font.weight: Font.DemiBold }
                                        Icon { visible: dg.many; x: parent.width - 30; y: 14; name: "chev"; size: 13; color: Tokens.sub
                                               rotation: dg.open ? 90 : 0; Behavior on rotation { NumberAnimation { duration: 160 } } }
                                        Column {
                                            id: dCol; x: 76; y: 11; width: parent.width - (dg.many ? 116 : 92); spacing: 3
                                            Row { spacing: 8; width: parent.width
                                                Text { text: dg.many ? Tr.line(Tr.t("in total") + " " + dg.span(modelData.secs)) : dg.line(dg.items[0]); color: Tokens.text
                                                       font.family: Tokens.font; font.pointSize: 9.4; font.weight: Font.DemiBold }
                                                Rectangle { readonly property color tone: modelData.conf === "high" ? Tokens.accent : Tokens.sub
                                                            width: confT.implicitWidth + 14; height: 18; radius: 6; color: Tokens.tint(tone, 0.14); anchors.verticalCenter: parent.verticalCenter
                                                            Text { id: confT; anchors.centerIn: parent; color: parent.tone; font.family: Tokens.font; font.pointSize: 8.2; font.weight: Font.DemiBold
                                                                   text: Tr.t(modelData.conf === "high" ? "sure" : modelData.conf === "medium" ? "likely" : "not known") } } }
                                            Text { width: parent.width; wrapMode: Text.WordWrap; text: page.both(modelData.text); color: Tokens.text; font.family: Tokens.font; font.pointSize: 9 }
                                            Text { visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; text: modelData.tip ? page.both(modelData.tip) : ""; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.4 }
                                            Repeater { model: dg.open ? dg.items : []
                                                Text { text: Tr.line(page.mmss(modelData.at) + "   ") + dg.line(modelData); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.6 } }
                                        }
                                    }
                                }
                            }
                            ListGroup {                              // (c) what limited the game: each limit's share of the played time, in plain words
                                id: limGroup
                                objectName: "smartLimits"
                                readonly property var limRows: !page.sm || !page.sm.share ? [] : Object.keys(page.sm.share)
                                    .filter(function (k) { return page.sm.share[k] >= 0.05 })
                                    .sort(function (a, b) { return page.sm.share[b] - page.sm.share[a] })
                                visible: limRows.length > 1              // one limit alone: the sentence on top says it
                                width: twoCol.cw; inset: true; title: "What decided the FPS"
                                side: page.sm ? Tr.line(Tr.t("of the played time") + " " + page.mmss(page.sm.play_secs)) : ""
                                Repeater {
                                    model: limGroup.limRows
                                    Item {
                                        width: parent.width; height: Math.max(58, limCol.height + 22)
                                        Rectangle { visible: index > 0; x: 16; width: parent.width - 16; height: 1; color: Tokens.line }
                                        Rectangle { x: 16; y: 14; width: 28; height: 28; radius: 8; color: Tokens.tint(page.stateColors[modelData] || Tokens.sub, 0.18)
                                                    Rectangle { anchors.centerIn: parent; width: 10; height: 10; radius: 3; color: page.stateColors[modelData] || Tokens.sub } }
                                        Column {
                                            id: limCol; x: 56; y: 11; width: parent.width - 72; spacing: 5
                                            Item { width: parent.width; height: limT.height
                                                Text { id: limT; text: Tr.t(page.stateNames[modelData] || ""); color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.6; font.weight: Font.DemiBold }
                                                Text { anchors.right: parent.right; text: Math.round(page.sm.share[modelData] * 100) + "%"; color: Tokens.text
                                                       font.family: Tokens.font; font.pointSize: 9.6; font.weight: Font.Bold } }
                                            Rectangle { width: parent.width; height: 5; radius: 2.5; color: Tokens.well
                                                Rectangle { width: parent.width * page.sm.share[modelData]; height: 5; radius: 2.5; color: page.stateColors[modelData] || Tokens.sub } }
                                            Text { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.6
                                                   text: Tr.t(page.stateWhy[modelData] || "") }
                                        }
                                    }
                                }
                            }
                        }
                        ListGroup {                              // what was noticed
                            visible: (page.rep.noticed || []).length > 0
                            width: twoCol.cw; title: page.sm && page.sm.play_fps ? "Also noticed" : "What we noticed"; inset: true
                            Repeater {
                                model: page.rep.noticed || []
                                Item {
                                    id: nItem
                                    property bool open: false
                                    width: parent.width; height: Math.max(46, nCol.height + 20)
                                    Rectangle { visible: index > 0; x: 16; width: parent.width - 16; height: 1; color: Tokens.line }
                                    Rectangle { x: 16; y: 9; width: 28; height: 28; radius: 7; readonly property color tone: modelData.sev === "warn" ? Tokens.hot : modelData.sev === "notice" ? Tokens.accent : Tokens.good
                                                color: Tokens.tint(tone, 0.14)
                                                Icon { anchors.centerIn: parent; color: parent.tone
                                                       name: /temp|heat|hot|°/i.test(modelData.text) ? "flame" : /memory|\bram\b/i.test(modelData.text) ? "ram" : /graphics|gpu/i.test(modelData.text) ? "gpu"
                                                             : /processor|cpu/i.test(modelData.text) ? "chip" : modelData.sev === "warn" ? "alert" : "info" } }
                                    MouseArea { anchors.fill: parent; enabled: modelData.more !== ""; cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                                                onClicked: nItem.open = !nItem.open }
                                    Icon { visible: modelData.more !== ""; x: parent.width - 30; y: 16; name: "chev"; size: 13; color: Tokens.sub
                                           rotation: nItem.open ? 90 : 0; Behavior on rotation { NumberAnimation { duration: 160 } } }
                                    Column {
                                        id: nCol; x: 56; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 96; spacing: 3
                                        Text { width: parent.width; wrapMode: Text.WordWrap; text: Tr.t(modelData.text); color: Tokens.text
                                               font.family: Tokens.font; font.pointSize: 9.4 }
                                        Text { visible: modelData.tip !== ""; width: parent.width; wrapMode: Text.WordWrap
                                               text: Tr.t(modelData.tip); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.4 }
                                        Text { visible: nItem.open; width: parent.width; wrapMode: Text.WordWrap; text: Tr.t(modelData.more)
                                               color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.4 }
                                    }
                                }
                            }
                        }
                    }
                    Column {                                 // the whole width (1.41.1)
                        objectName: "tipsBlock"
                        visible: (page.rep.whatif || []).length + (page.rep.tips || []).length > 0
                        width: parent.width; spacing: 10
                        Item {                                   // what would likely help - its own title and an "i"
                            visible: (page.rep.whatif || []).length + (page.rep.tips || []).length > 0
                            width: parent.width; height: visible ? 16 : 0
                            Row { x: 6; spacing: 6
                                Text { text: Tr.t("What you can do"); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.4; font.weight: Font.DemiBold }
                                Icon { name: "info"; size: 13; color: tipMa.containsMouse ? Tokens.accent : Tokens.dim; anchors.verticalCenter: parent.verticalCenter
                                       HintArea { id: tipMa; anchors.margins: -6; text: "These come from what was measured in this session. They are ideas, not promises." } } }
                        }
                        ListGroup {
                            visible: (page.rep.whatif || []).length + (page.rep.tips || []).length > 0
                            width: parent.width; inset: true
                            Repeater {                           // 1.41.0: one tip per cause this session showed (engine SessionSmart)
                                model: page.rep.tips || []
                                Item {
                                    width: parent.width; height: tipLine.implicitHeight + 22
                                    Rectangle { visible: index > 0; x: 16; width: parent.width - 16; height: 1; color: Tokens.line }
                                    Text { id: tipLine; x: 16; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 32; wrapMode: Text.WordWrap
                                           text: page.both(modelData); color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.4 }
                                }
                            }
                            Repeater {                           // what a change would likely do (no promised numbers)
                                model: (page.rep.tips || []).length ? [] : (page.rep.whatif || [])     // the analysis' tips replace the older lines (no duplicates)
                                Item {
                                    width: parent.width; height: Math.max(46, wiT.implicitHeight + 20)
                                    Rectangle { visible: index > 0 || (page.rep.tips || []).length > 0; x: 16; width: parent.width - 16; height: 1; color: Tokens.line }
                                    Rectangle { x: 16; y: 9; width: 28; height: 28; radius: 7; color: Tokens.tint(modelData.sure ? Tokens.good : Tokens.accent, 0.14)
                                                Icon { anchors.centerIn: parent; name: "spark"; color: modelData.sure ? Tokens.good : Tokens.accent } }
                                    Text { id: wiT; x: 56; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 72; wrapMode: Text.WordWrap; text: Tr.t(modelData.text)
                                           color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.4 }
                                }
                            }
                        }
                    }
                    Disclose { id: detailsOpen; objectName: "sessionDetails"; bar: true; icon: "graph"; text: "All numbers" }      // for those who want every number
                    Column {
                        visible: detailsOpen.open
                        width: parent.width; spacing: 16
                        ListGroup {                              // the same game over time
                            visible: (page.rep.trend || []).length > 0
                            width: parent.width; title: "Against your earlier sessions of this game"; inset: true
                            Repeater {
                                model: page.rep.trend || []
                                ListRow { first: index === 0; title: modelData.label; note: modelData.text
                                          noteColor: modelData.better === true ? Tokens.goodText : modelData.better === false ? Tokens.warnText : Tokens.sub }
                            }
                        }
                        Repeater {                           // every measured number, in cards (1.41.1); nothing the report shows on top
                            model: detailsOpen.open ? ((page.rep.details || {}).groups || []) : []
                            Column {
                                id: mg
                                objectName: "measureGroup"
                                readonly property var items: modelData.items || []
                                width: parent.width; spacing: 8
                                Text { x: 6; text: Tr.t(modelData.title); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.4; font.weight: Font.DemiBold }
                                Flow {                       // up to 4 in a row, the rows as even as they can be: never one card alone beside a gap
                                    id: mGrid
                                    readonly property int most: width >= 710 ? 4 : 2
                                    width: parent.width; spacing: 10
                                    Repeater {
                                        model: mg.items
                                        Rectangle {
                                            width: page.cardWidth(index, mg.items.length, mGrid.most, mGrid.width); height: 84; radius: Tokens.radius; color: Tokens.well
                                            InfoDot { term: Terms.of(modelData.label); anchors.right: parent.right; anchors.rightMargin: 10; y: 10 }
                                            Text { x: 14; y: 11; width: parent.width - 44; elide: Text.ElideRight; text: Tr.t(modelData.label); color: Tokens.sub
                                                   font.family: Tokens.font; font.pointSize: 8.2; font.weight: Font.DemiBold }
                                            Text { x: 14; y: 30; width: parent.width - 28; elide: Text.ElideRight; text: Tr.t(modelData.value); color: Tokens.text
                                                   font.family: Tokens.fontDisplay; font.pixelSize: modelData.value.length > 14 ? 14 : 19; font.weight: Font.Bold }
                                            Text { x: 14; y: 57; width: parent.width - 28; elide: Text.ElideRight; text: Tr.t(modelData.note); color: Tokens.dim
                                                   font.family: Tokens.font; font.pointSize: 8.2 }
                                            Rectangle { visible: modelData.frac !== null && modelData.frac !== undefined; x: 14; y: 76; width: parent.width - 28; height: 3; radius: 1.5; color: Tokens.track
                                                        Rectangle { height: 3; radius: 1.5; color: Tokens.accent; width: parent.width * (modelData.frac || 0) } }
                                        }
                                    }
                                }
                            }
                        }
                        Column {                             // what the sensors prove, one card each
                            objectName: "measureChecks"
                            visible: ((page.rep.details || {}).checks || []).length > 0
                            width: parent.width; spacing: 8
                            Text { x: 6; text: Tr.t("What Lmonitor checked"); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.4; font.weight: Font.DemiBold }
                            Flow {
                                id: ckGrid
                                readonly property int most: width >= 720 ? 2 : 1
                                width: parent.width; spacing: 10
                                Repeater {
                                    model: detailsOpen.open ? ((page.rep.details || {}).checks || []) : []
                                    Rectangle {
                                        width: page.cardWidth(index, ((page.rep.details || {}).checks || []).length, ckGrid.most, ckGrid.width); height: Math.max(74, ckT.y + ckT.height + 12); radius: Tokens.radius; color: Tokens.well
                                        Text { x: 14; y: 13; width: parent.width - 28 - ckTag.width - 8; elide: Text.ElideRight; text: Tr.t(modelData.title); color: Tokens.text
                                               font.family: Tokens.font; font.pointSize: 9.2; font.weight: Font.DemiBold }
                                        Tag { id: ckTag; anchors.right: parent.right; anchors.rightMargin: 12; y: 11; text: Tr.t(modelData.word)
                                              tone: modelData.sev === "warn" ? Tokens.warn : modelData.sev === "notice" ? Tokens.accent : modelData.sev === "ok" ? Tokens.good : Tokens.sub }
                                        Text { id: ckT; x: 14; y: 37; width: parent.width - 28; wrapMode: Text.WordWrap; text: Tr.t(modelData.text); color: Tokens.sub
                                               font.family: Tokens.font; font.pointSize: 8.6 }
                                    }
                                }
                            }
                        }
                        ListGroup {                          // the programs that really pressured the PC
                            visible: ((page.rep.details || {}).apps || []).length > 0
                            width: parent.width; title: "Programs that were busy during the game"; inset: true
                            Repeater { model: detailsOpen.open ? ((page.rep.details || {}).apps || []) : []
                                       ListRow { first: index === 0; title: modelData.name; value: "CPU " + modelData.cpu + "  ·  RAM " + modelData.ram } }
                        }
                    }
                }
            }
        }
    }
}
