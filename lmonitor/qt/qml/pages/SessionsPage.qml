import QtQuick
import QtQuick.Window
import Lmonitor
import "../Lmonitor/terms.js" as Terms
import "../components"

// Games are noticed automatically (a program drawing frames in front, seen by
// PresentMon); sessions of a minute or longer are saved on this PC.
// Left: the game picker on top, under it only that game's sessions by day: when it was and its frame rate.
// Right (1.42.0, docs/design/sessions): one card that answers in this order - was it good, how much, how it went over
// time, what to do - and under it closed lines whose short answer is always seen: why, against the usual, heat and
// power, the game's settings, all numbers. The rarer actions are behind the three dots. Three text sizes only.
Item {
    id: page
    readonly property Item scroller: flick       // Back returns to the same place (Main.qml)
    readonly property var d: tools.sessions
    readonly property var items: d.items || []
    readonly property int g: Tokens.gap
    property int sel: -1
    // not kept: comparing, picking to delete, open menus
    function keep() { return {sel: sel, rows: rows} }
    function restore(k) {
        if (!items.some(function (s) { return s.id === k.sel })) return
        sel = k.sel; rows = k.rows || ({})
    }
    property var rep: ({})
    property var rows: ({})                // the lines that are open: they stay open from session to session
    function setRow(k, on) { if (!!rows[k] === on) return; var o = Object.assign({}, rows); o[k] = on; rows = o }
    property bool moreTips: false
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
    function startName() { renaming = true; nameEdit.text = rep.game || ""; nameEdit.selectAll(); nameEdit.forceActiveFocus() }
    function toggleCompare() {
        comparing = !comparing
        suggested = comparing ? tools.sessionSuggest(sel) : -1
        other = suggested
        reload(); flick.contentY = 0; bodyIn.restart()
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
    onSelChanged: { sesMenu.close(false); moreTips = false; bodyIn.restart(); saved = ""; renaming = false; noting = false; reload() }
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
    function mmss(s) { s = Math.max(0, Math.round(s || 0)); var h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60)
                       return (h ? h + ":" + ("0" + m).slice(-2) : m) + ":" + ("0" + s % 60).slice(-2) }
    function fpsTone(t) { return t === "good" ? Tokens.goodText : t === "low" ? Tokens.warnText : Tokens.sub }
    function fpsMark(t) { return t === "good" ? "▲ " : t === "low" ? "▼ " : "" }      // not by colour alone
    function tile(k) { var t = (rep.tiles || []).filter(function (x) { return x.key === k })[0]; return t && t.text !== null && t.text !== undefined ? t.text : null }
    readonly property bool cmpOlder: { var o = items.filter(function (x) { return x.id === other })[0], m = items.filter(function (x) { return x.id === sel })[0]; return !o || !m || items.indexOf(o) > items.indexOf(m) }
    function known(v) { return v !== null && v !== undefined && !isNaN(v) }
    function togglePick(id) { var o = Object.assign({}, picked); if (o[id]) delete o[id]; else o[id] = true; picked = o }
    function pickedIds() { return Object.keys(picked).map(function (x) { return parseInt(x) }) }
    function endSelect() { selecting = false; picked = ({}) }
    // the game picker: the list shows the game that holds the opened session
    readonly property var groups: d.groups || []
    readonly property var cur: { for (var i = 0; i < groups.length; ++i) if (holds(groups[i], sel)) return groups[i]; return groups.length ? groups[0] : null }
    function holds(gr, id) { for (var i = 0; i < gr.sessions.length; ++i) if (gr.sessions[i].id === id) return true; return false }
    function pickGame(gr) { if (!holds(gr, sel) && gr.sessions.length) sel = gr.sessions[0].id }       // its newest session
    function allPicked(gr) { for (var i = 0; i < gr.sessions.length; ++i) if (!picked[gr.sessions[i].id]) return false; return gr.sessions.length > 0 }
    function pickGroup(gr) {
        var all = allPicked(gr), o = Object.assign({}, picked)
        for (var i = 0; i < gr.sessions.length; ++i) { if (all) delete o[gr.sessions[i].id]; else o[gr.sessions[i].id] = true }
        picked = o
    }

    property Component acts: Component {
        Row { spacing: 8
              Pill { visible: page.selecting; label: "Cancel"; onClicked: page.endSelect() }
              Rectangle {                           // recording games: on / off
                  id: rec
                  width: recRow.width + 26; height: 32; radius: 9; color: recMa.containsMouse ? Qt.tint(Tokens.cardHi, Tokens.fg(0.06)) : Tokens.cardHi
                  border.width: 1; border.color: Tokens.line
                  activeFocusOnTab: true
                  Accessible.role: Accessible.CheckBox; Accessible.name: recT.text; Accessible.checked: page.d.enabled === true
                  Keys.onSpacePressed: tools.sessionsOn(page.d.enabled !== true)
                  Keys.onReturnPressed: tools.sessionsOn(page.d.enabled !== true)
                  FocusRing {}
                  Row { id: recRow; anchors.centerIn: parent; spacing: 7
                        Rectangle { width: 8; height: 8; radius: 4; anchors.verticalCenter: parent.verticalCenter
                                    color: page.d.enabled !== true ? Tokens.dim : page.d.off ? Tokens.warn : Tokens.good }        // on is fine: green, not a red "live" dot
                        Text { id: recT; text: page.d.enabled !== true ? Tr.t("Not recording") : page.d.off ? Tr.t("Cannot record now") : Tr.t("Records your games"); color: Tokens.text
                               font.family: Tokens.font; font.pointSize: 8.9; font.weight: Font.DemiBold } }
                  HintArea { id: recMa; text: page.d.enabled === true ? "Click to stop recording your games." : "Click to record your games again."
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
            Text { x: 48; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 66 - benchStop.width - 20; elide: Text.ElideRight; color: Tokens.text
                   text: Tr.t(page.d.bench === "running" ? "Measuring FPS. It takes one minute." : "FPS measurement: go back to your game. It starts by itself.")
                   font.family: Tokens.font; font.pointSize: 9.2; font.weight: Font.DemiBold }
            Pill { id: benchStop; objectName: "benchStop"; anchors.right: parent.right; anchors.rightMargin: 14; anchors.verticalCenter: parent.verticalCenter; small: true; label: "Cancel measuring"; onClicked: tools.benchStop() }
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
            Pill { visible: page.d.enabled === true && !page.d.bench; anchors.horizontalCenter: parent.horizontalCenter; icon: "play"; label: "Measure FPS (1 minute)"; onClicked: tools.benchStart() }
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
        GameArt { id: glArt; x: 12; anchors.verticalCenter: parent.verticalCenter; name: gl.gr.name || "" }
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
        y: page.listY; width: Math.round(Math.max(260, Math.min(330, page.width * 0.24))); spacing: 10
        readonly property real room: page.height - page.listY - 20 - pickBox.height - 10 - (hintT.visible ? hintT.height + 10 : 0) - (delBar.visible ? delBar.height + 10 : 0)
        Card {                                               // ---- the game picker
            id: pickBox
            objectName: "gamePicker"
            width: parent.width; height: 64
            activeFocusOnTab: true
            Accessible.role: Accessible.ComboBox; Accessible.name: page.cur ? page.cur.name : ""
            Keys.onSpacePressed: gameMenu.show()
            Keys.onReturnPressed: gameMenu.show()
            Rectangle { anchors.fill: parent; radius: Tokens.radiusCard; color: pma.containsMouse || gameMenu.open ? Tokens.accentA(0.08) : "transparent"
                        Behavior on color { ColorAnimation { duration: Motion.ms(110) } } }
            FocusRing {}
            GameLine { gr: page.cur || ({}); width: parent.width - 48; height: parent.height }
            Rectangle { anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter; width: 28; height: 28; radius: 8
                        color: Tokens.accentA(pma.containsMouse || gameMenu.open ? 0.26 : 0.15)
                        Icon { anchors.centerIn: parent; name: "chev"; size: 14; color: Tokens.accent
                               rotation: gameMenu.open ? 270 : 90; Behavior on rotation { NumberAnimation { duration: Motion.ms(220); easing.type: Easing.OutCubic } } } }
            MouseArea { id: pma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: gameMenu.show() }
        }
        Txt { id: hintT; visible: page.comparing; x: 6; width: parent.width - 12; wrapMode: Text.WordWrap; color: Tokens.accent
              text: Tr.t(page.other >= 0 ? "Pick another one to change it." : "Pick the session to compare with.") }
        Card {
            id: listCard
            width: parent.width; height: Math.min(listCol.room, gcol.height + 16)
            // the keyboard (1.42.0): Tab reaches the list, Up / Down move, Space / Enter choose what a click would
            property int mark: 0
            readonly property var all: page.cur ? page.cur.sessions : []
            activeFocusOnTab: true
            onActiveFocusChanged: if (activeFocus) { mark = Math.max(0, all.findIndex(function (s) { return s.id === page.sel })); see() }
            function move(d) { Motion.keys = true; mark = Math.max(0, Math.min(all.length - 1, mark + d)); see() }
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
                        model: page.cur ? page.cur.sessions : []
                        delegate: Item {
                            id: row
                            readonly property var se: modelData
                            readonly property bool isSel: !page.selecting && se.id === page.sel
                            readonly property bool isOther: page.comparing && se.id === page.other
                            // a day header above the first session of each day
                            readonly property bool newDay: index === 0 || page.cur.sessions[index - 1].day !== se.day
                            readonly property real dayH: newDay ? (index === 0 ? 28 : 38) : 0
                            readonly property real rowH: se.note ? 56 : 38
                            width: gcol.width; height: rowH + 2 + dayH
                            Txt { visible: row.newDay; x: 10; y: row.dayH - 25; text: Tr.lang === "fa" && row.se.day_fa ? Tr.t(row.se.day_fa) : Tr.t(row.se.day || ""); color: Tokens.sub }
                            Rectangle { y: row.dayH; width: parent.width; height: row.rowH; radius: 10
                                        readonly property bool marked: listCard.activeFocus && Motion.keys && listCard.mark === index
                                        border.width: marked ? 2 : row.isOther ? 1 : 0; border.color: marked ? Tokens.accent : Tokens.accentA(0.55)
                                        color: row.isSel ? Tokens.accentA(0.14) : rma.containsMouse ? Tokens.well : "transparent"
                                        Behavior on color { ColorAnimation { duration: Motion.ms(110) } } }
                            Check { id: ck; activeFocusOnTab: false; visible: page.selecting; x: 10; y: row.dayH + 19 - height / 2; checked: !!page.picked[row.se.id]
                                    onToggled: page.togglePick(row.se.id) }
                            Icon { id: benchI; visible: !!row.se.bench; name: "play"; size: 12; color: Tokens.sub; x: page.selecting ? 38 : 10; y: row.dayH + 13 }
                            Txt { x: (page.selecting ? 38 : 10) + (benchI.visible ? 18 : 0); y: row.dayH + 19 - height / 2; text: Tr.line(row.se.time || ""); font.weight: row.isSel ? Font.DemiBold : Font.Normal }
                            Txt { anchors.right: parent.right; anchors.rightMargin: 10; y: row.dayH + 19 - height / 2; font.weight: row.isSel ? Font.DemiBold : Font.Normal
                                  color: row.se.live ? Tokens.accent : row.se.tone === "good" || row.se.tone === "low" ? page.fpsTone(row.se.tone) : row.isSel ? Tokens.text : Tokens.sub
                                  text: row.se.live ? Tr.t("recording now") : page.known(row.se.avg_fps) ? Tr.line(page.fpsMark(row.se.tone) + "\u2066" + Math.round(row.se.avg_fps) + " FPS\u2069") : Tr.t("FPS not measured") }
                            Txt { visible: !!row.se.note; x: 10; y: row.dayH + 30; width: parent.width - 20; elide: Text.ElideRight; text: row.se.note || ""; textFormat: Text.PlainText; color: Tokens.sub }
                            HintArea { id: rma; objectName: "sessionRow"; anchors.topMargin: row.dayH; z: -1
                                       text: row.se.tone === "good" ? "Faster than this game's usual" : row.se.tone === "low" ? "Slower than this game's usual" : ""
                                       onClicked: page.selecting ? page.togglePick(row.se.id) : page.pick(row.se.id) }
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
                Keys.onSpacePressed: press()
                Keys.onReturnPressed: press()
                Rectangle { anchors.fill: parent; radius: 10; color: goMa.containsMouse || (go.activeFocus && Motion.keys) ? Tokens.accentA(0.14) : go.on ? Tokens.accentA(0.10) : "transparent" }
                FocusRing { gap: -1; radius: 10 }
                GameLine { anchors.fill: parent; gr: modelData }
                MouseArea { id: goMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: go.press() }
            }
        }
    }
    PopMenu {                                                // ---- the rest, behind the three dots
        id: sesMenu
        objectName: "sessionMenu"
        owner: dotsBtn; width: 256
        function place() { var p = dotsBtn.mapToItem(page, dotsBtn.width, dotsBtn.height); x = p.x - width; y = p.y + 8; room = page.height - y - 12 }
        function pick(f) { close(Motion.keys); f() }
        PopRow { icon: "edit"; text: page.rep.note ? "Change the note" : "Add a note"; visible: !page.rep.bench; height: visible ? 36 : 0; onClicked: sesMenu.pick(page.startNote) }
        PopRow { objectName: "shareSession"; icon: "export"; text: "Share as a picture"; visible: !page.rep.live; height: visible ? 36 : 0
                 onClicked: sesMenu.pick(function () { page.Window.window.openShare(page.sel) }) }
        PopRow { icon: "tag"; text: "Change the game's name"; visible: !page.rep.bench; height: visible ? 36 : 0; onClicked: sesMenu.pick(page.startName) }
        PopRow { icon: "camera"; text: "Save as picture"; onClicked: sesMenu.pick(function () { page.savedKind = "picture"; page.savePicture() }) }
        PopRow { icon: "file"; text: "Save a file for an AI to read"
                 onClicked: sesMenu.pick(function () { page.savedKind = "ai"; var p = tools.sessionAiExport(page.sel); page.saved = p !== "" ? p : "!"; flick.contentY = 0 }) }
        PopRow { icon: "play"; text: "Measure FPS (1 minute)"; visible: !page.d.bench; height: visible ? 36 : 0; onClicked: sesMenu.pick(tools.benchStart) }
        PopRow { icon: "ok"; text: "Select several sessions"; onClicked: sesMenu.pick(function () { page.comparing = false; page.selecting = true }) }
        Item { width: parent.width; height: 9; Rectangle { x: 8; y: 4; width: parent.width - 16; height: 1; color: Tokens.line } }
        PopRow { objectName: "deleteSession"; icon: "trash"; danger: true; text: "Delete this session"; ask: "Delete it? Click again"; onClicked: sesMenu.pick(function () { tools.sessionDelete(page.sel) }) }
    }

    Flickable {                                              // the report
        id: flick
        visible: page.items.length > 0 && page.sel >= 0
        x: listCol.width + 14; y: page.listY; width: parent.width - x; height: parent.height - y
        contentWidth: width; contentHeight: dcol.height + 32; clip: page.listY > 0      // (never over the intro line)
        boundsBehavior: Flickable.StopAtBounds
        onContentYChanged: sesMenu.close(false)
        Column {
            id: dcol; width: parent.width; spacing: 14

            Card {                                           // where the picture went
                id: savedBox
                visible: page.saved !== ""; width: dcol.width; height: visible ? savedCol.height + 28 : 0
                Column {
                    id: savedCol; x: 18; y: 14; width: parent.width - 36 - (openPic.visible ? openPic.width + 12 : 0); spacing: 4
                    Txt { text: page.savedKind === "ai"
                                ? (page.saved === "!" ? Tr.t("The file could not be saved.") : Tr.t("The file for an AI is saved here:"))
                                : (page.saved === "!" ? Tr.t("The picture could not be saved.") : Tr.t("Picture saved here:"))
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
                Column {
                    id: rcol; x: 22; y: 18; width: parent.width - 44
                    Item {                                   // ---- the game, when, and its two buttons
                        width: parent.width; height: 46
                        GameArt { id: bigArt; width: 44; anchors.verticalCenter: parent.verticalCenter; name: page.rep.game || ""; bench: !!page.rep.bench }
                        Row {
                            id: headActs
                            visible: !page.renaming
                            anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 8
                            Pill { height: 32; icon: "compare"; visible: page.comparing || (!!page.cur && page.cur.sessions.length > 1); label: page.comparing ? Tr.t("Stop comparing") : Tr.t("Compare")
                                   onClicked: page.toggleCompare() }
                            Pill { id: dotsBtn; objectName: "sessionDots"; strong: true; icon: "dots"; label: ""; Accessible.name: Tr.t("More"); onClicked: { sesMenu.place(); sesMenu.show() } }
                        }
                        Column {
                            visible: !page.renaming
                            x: 56; anchors.verticalCenter: parent.verticalCenter; width: rcol.width - x - headActs.width - 16
                            Txt { width: parent.width; elide: Text.ElideRight; text: page.rep.game || ""; font.weight: Font.Bold }
                            Txt { width: parent.width; elide: Text.ElideRight; color: Tokens.sub
                                  text: Tr.line((page.rep.title ? page.rep.game_name + " · " : "") + Tr.t(page.rep.when || "") + (page.rep.chart && page.rep.chart.mins ? " · " + page.rep.chart.mins + Tr.t(" min") : "")
                                                + (page.rep.live ? Tr.t("  ·  still recording") : "")) }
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
                          text: Tr.t("This name is shown for every session of this game. Leave it empty for the game's own name.") }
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
                                   text: page.other < 0 ? Tr.t("Which session should it be compared with?") : page.cmp.ok ? Tr.line(Tr.t("Compared with ") + Tr.t((page.cmpOlder ? page.cmp.before : page.cmp.after) || "")) : Tr.t("These two cannot be compared") }
                            Txt { visible: page.other < 0; width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub
                                  text: Tr.t("Pick one from the list. For example, one from before you cleaned the fans or changed a setting.") }
                            Txt { visible: page.other >= 0 && page.cmp.ok === true; width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub
                                  text: Tr.t(page.cmpOlder ? "The first number is from that session, the second one is from this one." : "The first number is from this session, the second one is from that one.") }
                            Item {                           // 1.42.0: the session it starts with is only a suggestion
                                objectName: "cmpSuggested"
                                visible: page.other >= 0 && page.other === page.suggested; width: parent.width; height: Math.max(sugT.height, sugB.height)
                                Txt { id: sugT; width: parent.width - sugB.width - 12; anchors.verticalCenter: parent.verticalCenter; wrapMode: Text.WordWrap; color: Tokens.sub
                                      text: Tr.t("Lmonitor suggests the last session that looks like this one.") }
                                Pill { id: sugB; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; small: true; label: Tr.t("Choose another one")
                                       onClicked: { page.suggested = -1; page.other = -1; listCard.forceActiveFocus() } }
                            }
                            Txt { visible: page.other >= 0 && !!page.cmp.note; width: parent.width; wrapMode: Text.WordWrap; color: Tokens.warnText; text: Tr.t(page.cmp.note || "") }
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
                                        Txt { id: crW; anchors.right: parent.right; anchors.rightMargin: 170; anchors.verticalCenter: parent.verticalCenter; font.weight: modelData.better !== null ? Font.DemiBold : Font.Normal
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
                            Text { id: vT; objectName: "verdict"; width: parent.width; wrapMode: Text.WordWrap; visible: text !== ""; color: Tokens.text; font.family: Tokens.font; font.pixelSize: 18; font.weight: Font.Bold
                                   text: page.sm && page.sm.verdict ? page.part(page.sm.verdict, true) : Tr.t(page.rep.verdict || "") }
                            Txt { objectName: "verdictWhy"; visible: text !== ""; topPadding: 2; width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub
                                  text: page.sm && page.sm.verdict ? page.part(page.sm.verdict, false) : "" }
                            Row {                            // the three numbers
                                id: keyNums
                                objectName: "keyNumbers"
                                width: parent.width; spacing: 14; topPadding: 16; bottomPadding: 14
                                readonly property bool fgen: !!(page.sm && page.sm.fgen && page.sm.play_rfps)
                                readonly property bool cHot: page.known(page.rep.c_max) && (!page.known(page.rep.g_max) || page.rep.c_max >= page.rep.g_max)
                                readonly property var hot: cHot ? page.rep.c_max : page.rep.g_max
                                Repeater {
                                    model: [["FPS", page.tile("avg_fps"), keyNums.fgen ? Tr.line("FPS · " + Math.round(page.sm.play_rfps) + " " + Tr.t("drawn by the game")) : "FPS", "fps", Tokens.text],
                                            ["1% Low", page.tile("low1"), "1% Low", "low1", Tokens.text],
                                            ["Hottest", page.known(keyNums.hot) ? Math.round(keyNums.hot) + "°" : null, Tr.line(Tr.t("Hottest") + (page.known(keyNums.hot) ? " (" + (keyNums.cHot ? "CPU" : "GPU") + ")" : "")), "",
                                             page.known(keyNums.hot) && Tokens.ypTemp(keyNums.hot, keyNums.cHot ? "cpu" : "gpu") !== Tokens.ypText ? Tokens.warnText : Tokens.text]]
                                    Item {
                                        width: (keyNums.width - 28) / 3; height: 58
                                        Text { width: parent.width; elide: Text.ElideRight; readonly property bool has: modelData[1] !== null; text: has ? modelData[1] : "—"; color: has ? modelData[4] : Tokens.dim
                                               font.family: Tokens.fontDisplay; font.pixelSize: 30; font.weight: Font.Bold }
                                        Txt { id: kL; y: 38; width: Math.min(implicitWidth, parent.width - 24); elide: Text.ElideRight; color: Tokens.sub; text: modelData[1] === null ? Tr.line(modelData[2] + " · " + Tr.t("not measured")) : modelData[2] }
                                        InfoDot { term: modelData[3]; x: kL.width + 7; y: 39 }
                                    }
                                }
                            }
                            Column {                         // FPS over the time that was played
                                id: chartBox
                                objectName: "sessionChart"
                                readonly property var ch: page.rep.chart || ({})
                                visible: !!ch.fps; width: parent.width; spacing: 4
                                PlainChart { width: parent.width; height: 190; series: [chartBox.ch.fps]; colors: [Tokens.blue]; unit: " FPS"; minutes: chartBox.ch.mins || 0; drops: chartBox.ch.drops || [] }
                                Item {
                                    x: Tr.rtl ? 34 : 0; width: parent.width - 34; height: 20
                                    Txt { x: Tr.rtl ? parent.width - width : 0; text: "0:00"; color: Tokens.dim }
                                    Dot { visible: (chartBox.ch.drops || []).length > 0; anchors.horizontalCenter: parent.horizontalCenter; tone: Tokens.danger; label: Tr.t("FPS fell suddenly") }
                                    Txt { x: Tr.rtl ? 0 : parent.width - width; text: (chartBox.ch.mins || 0) + ":00"; color: Tokens.dim }
                                }
                            }
                            Item {                           // what to do: one suggestion, the others one click away
                                id: tipsBox
                                objectName: "tipsBlock"
                                readonly property var all: (page.rep.tips || []).length ? page.rep.tips.map(function (x) { return page.both(x) }) : (page.rep.whatif || []).map(function (x) { return Tr.t(x.text) })
                                visible: all.length > 0; width: parent.width; height: visible ? tipCard.height + 24 : 0
                                Rectangle {
                                    id: tipCard
                                    y: 14; width: parent.width; height: tipCol.height + 26; radius: 12; color: Tokens.accentA(0.10); border.width: 1; border.color: Tokens.accentA(0.4)
                                    Icon { x: 14; y: 15; name: "spark"; color: Tokens.accent }
                                    Column {
                                        id: tipCol; x: 42; y: 13; width: parent.width - 56; spacing: 6
                                        Repeater { model: page.moreTips ? tipsBox.all : tipsBox.all.slice(0, 1)
                                            Txt { width: tipCol.width; wrapMode: Text.WordWrap; text: modelData } }
                                        Txt { id: moreT; visible: !page.moreTips && tipsBox.all.length > 1; color: Tokens.accent; font.weight: Font.DemiBold; text: Tr.t(tipsBox.all.length === 2 ? "One more suggestion" : "More suggestions")
                                              activeFocusOnTab: visible; Accessible.role: Accessible.Button
                                              Keys.onSpacePressed: page.moreTips = true
                                              Keys.onReturnPressed: page.moreTips = true
                                              FocusRing { radius: 6 }
                                              MouseArea { anchors.fill: parent; anchors.margins: -5; cursorShape: Qt.PointingHandCursor; onClicked: page.moreTips = true } }
                                    }
                                }
                            }
                            FoldRow {                        // ---- why
                                id: whyRow
                                objectName: "whyRow"
                                first: true
                                // only what really happened (5 % of the played time or more)
                                readonly property var kinds: !page.sm || !page.sm.share ? [] : Object.keys(page.sm.share).filter(function (k) { return page.sm.share[k] >= 0.02 })
                                                                 .sort(function (a, b) { return page.sm.share[b] - page.sm.share[a] })
                                readonly property var ft: chartBox.ch.ft || []
                                visible: kinds.length > 0 || (page.rep.noticed || []).length > 0 || ft.length > 1
                                title: "Why was it like this?"
                                side: kinds.length ? Tr.t(page.stateNames[kinds[0]] || "") : ""; sideColor: kinds[0] === "thermal" || kinds[0] === "power" ? Tokens.warnText : Tokens.sub
                                open: !!page.rows.why; onOpenChanged: page.setRow("why", open)
                                Column {
                                    width: parent.width; spacing: 12
                                    Item { objectName: "limiterWhy"; visible: !!(page.sm && page.sm.lim); width: parent.width; height: meanT.height      // what it means; the measured numbers and how sure are in the "i"
                                           Txt { id: meanT; width: Math.min(implicitWidth, parent.width - 24); wrapMode: Text.WordWrap; text: page.sm && page.sm.lim ? page.both(page.sm.lim.text) : "" }
                                           Icon { name: "info"; size: 13; x: meanT.width + 7; y: (meanT.height - height) / 2; color: factMa.containsMouse ? Tokens.accent : Tokens.dim
                                                  HintArea { id: factMa; objectName: "limiterFacts"; anchors.margins: -6; raw: true; text: page.sm && page.sm.lim ? page.both(page.sm.lim.why) : "" } } }
                                    Column {                 // what decided the FPS: its shares of the played time
                                        objectName: "smartLimits"
                                        visible: whyRow.kinds.length > 0; width: parent.width; spacing: 9
                                        Row { id: bar; width: parent.width; height: 8; spacing: 2
                                              readonly property real sum: whyRow.kinds.reduce(function (a, k) { return a + page.sm.share[k] }, 0)
                                              Repeater { model: whyRow.kinds
                                                         Rectangle { width: (bar.width - 2 * (whyRow.kinds.length - 1)) * page.sm.share[modelData] / Math.max(0.01, bar.sum); height: 8; radius: 3; color: page.stateColors[modelData] || Tokens.sub } } }
                                        Flow { width: parent.width; spacing: 18
                                               Repeater { model: whyRow.kinds
                                                          Dot { tone: page.stateColors[modelData] || Tokens.sub; label: Tr.line(Tr.t(page.stateNames[modelData] || "") + " " + Math.round(page.sm.share[modelData] * 100) + "%") } } }
                                    }
                                    Column {                 // every drop: when, how far, the likely cause, how sure, a tip; one line per reason
                                        objectName: "smartDrops"
                                        visible: (page.rep.drop_groups || []).length > 0
                                        width: parent.width; spacing: 8
                                        Txt { text: Tr.t("When FPS fell"); font.weight: Font.DemiBold }
                                        Repeater {
                                            model: page.rep.drop_groups || []
                                            Column {
                                                id: dg
                                                readonly property var items: modelData.items
                                                function span(s) { return s >= 60 ? page.mmss(s) : s + Tr.t(" s") }
                                                function line(d) { return Tr.line(page.mmss(d.at) + "  ·  " + (Tr.rtl ? "\u2066" + d.ref + "\u2069 ← \u2066" + d.low + " FPS\u2069" : d.ref + " → " + d.low + " FPS") + "  ·  " + span(d.secs)) }
                                                width: parent.width; spacing: 2
                                                Txt { width: parent.width; wrapMode: Text.WordWrap; text: Tr.line(page.both(modelData.text) + (modelData.conf === "high" ? "" : " (" + Tr.t(modelData.conf === "medium" ? "likely" : "not known") + ")")) }
                                                Repeater { model: dg.items.slice(0, 4)
                                                           Txt { text: dg.line(modelData); color: Tokens.sub } }
                                                Txt { visible: dg.items.length > 4; color: Tokens.sub; text: Tr.line(Tr.t("and more: ") + (dg.items.length - 4)) }
                                                Txt { visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; text: modelData.tip ? page.both(modelData.tip) : ""; color: Tokens.sub }
                                            }
                                        }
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
                                        PlainChart { width: parent.width; height: 84; fill: false; series: whyRow.built ? [whyRow.ft] : []; colors: [Tokens.blue]; unit: " ms"; minutes: chartBox.ch.mins || 0 }
                                        Txt { topPadding: 4; text: Tr.t("The lower and flatter the line, the smoother the game."); color: Tokens.dim }
                                    }
                                }
                            }
                            FoldRow {                        // ---- against the last sessions played the same way
                                id: trendRow
                                objectName: "trendLine"
                                readonly property var it: !page.sm || !(page.sm.main === "cap" || !page.sm.usual) ? (page.rep.trend || [])[0] || null
                                                          : (page.rep.trend || []).filter(function (x) { return x.label === (page.sm.main === "cap" ? "1% Low" : "Average FPS") })[0] || (page.rep.trend || [])[0] || null
                                visible: it !== null
                                title: "Compared with usual"
                                side: !it ? "" : it.better === null ? Tr.t("As usual") : Tr.line((it.label === "Average FPS" ? "FPS" : it.label) + ": " + Tr.t(it.text))
                                sideColor: !it || it.better === null ? Tokens.sub : it.better ? Tokens.goodText : Tokens.warnText
                                open: !!page.rows.trend; onOpenChanged: page.setRow("trend", open)
                                Column {
                                    width: parent.width; spacing: 4
                                    Txt { width: parent.width; wrapMode: Text.WordWrap; bottomPadding: 4; text: Tr.line(Tr.t("compared with your last " + page.rep.trend_n + " sessions like this one")) }
                                    Repeater { model: page.rep.trend || []
                                               Fact { name: modelData.label; value: Tr.t(modelData.text) } }
                                    Txt { width: parent.width; wrapMode: Text.WordWrap; topPadding: 4; color: Tokens.sub; text: Tr.t("You may have been in another part of the game.") }
                                }
                            }
                            FoldRow {                        // ---- temperatures and power
                                id: heatRow
                                objectName: "heatRow"
                                readonly property var c: chartBox.ch.c_temp || []
                                readonly property var gt: chartBox.ch.g_temp || []
                                visible: page.known(page.rep.c_max) || page.known(page.rep.g_max)
                                title: "Heat and power"
                                side: "\u2066" + [page.known(page.rep.c_max) ? "CPU " + Math.round(page.rep.c_max) + "°" : "", page.known(page.rep.g_max) ? "GPU " + Math.round(page.rep.g_max) + "°" : ""].filter(function (x) { return x !== "" }).join("  ·  ") + "\u2069"
                                open: !!page.rows.heat; onOpenChanged: page.setRow("heat", open)
                                Column {
                                    width: parent.width; spacing: 8
                                    PlainChart { visible: heatRow.c.length + heatRow.gt.length > 2; width: parent.width; height: 116; series: heatRow.built ? [heatRow.c, heatRow.gt] : []; colors: [page.cpuTone, page.gpuTone]; lo: 40; hi: 100; unit: "°"; minutes: chartBox.ch.mins || 0; bands: chartBox.ch.heat || [] }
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
                                title: "Game settings"
                                side: { var p = its.filter(function (r) { return r[0][0] === "Graphics quality" })[0] || its[0]; return p ? Tr.line(p[1][Tr.lang === "fa" ? 1 : 0]) : "" }
                                open: !!page.rows.set; onOpenChanged: page.setRow("set", open)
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
                                title: "All numbers"
                                open: !!page.rows.all; onOpenChanged: page.setRow("all", open)
                                Column {
                                    width: parent.width; spacing: 16
                                    Column {                 // what is said nowhere else: time left out, this game's normal, latency
                                        objectName: "smartChips"
                                        width: parent.width; visible: !!(page.sm && page.sm.play_fps)
                                        Repeater {
                                            model: !page.sm || !allRow.built ? [] : [].concat(
                                                page.sm.left_out_secs < 30 ? [] : [["Played", page.mmss(page.sm.play_secs)], ["Not counted: loading, menus, outside the game", page.mmss(page.sm.left_out_secs)]],
                                                page.sm.usual && page.sm.usual.kind !== "above" ? [["Usual without an FPS lock", "\u2066~" + Math.round(page.sm.usual.fps) + " FPS\u2069"]] : [],
                                                page.known(page.sm.lat_ms) ? [["Delay until you see your click", "\u2066" + Math.round(page.sm.lat_ms) + " ms\u2069"]] : [],
                                                page.sm.hz && !(page.rep.opts_rows || []).length ? [["Screen", "\u2066" + page.sm.hz + " Hz\u2069"]] : [])
                                            Fact { name: modelData[0]; value: modelData[1] }
                                        }
                                    }
                                    Repeater {               // every measured number; nothing the report shows on top
                                        model: allRow.built ? ((page.rep.details || {}).groups || []) : []
                                        Column {
                                            objectName: "measureGroup"
                                            width: parent.width
                                            Txt { text: Tr.t(modelData.title); font.weight: Font.DemiBold; bottomPadding: 3 }
                                            Repeater { model: modelData.items || []
                                                       Fact { name: modelData.label; term: Terms.of(modelData.label); value: Tr.line(Tr.t(modelData.value) + (modelData.note ? "  ·  " + Tr.t(modelData.note) : "")) } }
                                        }
                                    }
                                    Column {                 // what the sensors prove
                                        objectName: "measureChecks"
                                        visible: ((page.rep.details || {}).checks || []).length > 0
                                        width: parent.width; spacing: 8
                                        Txt { text: Tr.t("What Lmonitor checked"); font.weight: Font.DemiBold }
                                        Repeater {
                                            model: allRow.built ? ((page.rep.details || {}).checks || []) : []
                                            Column { width: parent.width; spacing: 1
                                                     Txt { width: parent.width; wrapMode: Text.WordWrap; text: Tr.line(Tr.t(modelData.title) + ": " + Tr.t(modelData.word)); color: modelData.sev === "warn" ? Tokens.warnText : Tokens.text }
                                                     Txt { width: parent.width; wrapMode: Text.WordWrap; text: Tr.t(modelData.text); color: Tokens.sub } }
                                        }
                                    }
                                    Column {                 // the programs that really pressured the PC
                                        visible: ((page.rep.details || {}).apps || []).length > 0
                                        width: parent.width
                                        Txt { text: Tr.t("Programs that were busy during the game"); font.weight: Font.DemiBold; bottomPadding: 3 }
                                        Repeater { model: allRow.built ? ((page.rep.details || {}).apps || []) : []
                                                   Fact { name: modelData.name; value: "\u2066CPU " + modelData.cpu + "  ·  RAM " + modelData.ram + "\u2069" } }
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
