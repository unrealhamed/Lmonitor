import QtQuick
import QtQuick.Window
import Lmonitor
import "../components"

// Games are noticed automatically (a program drawing frames in front, seen by
// PresentMon); sessions of a minute or longer are saved on this PC.
// Right side: the report of the chosen session - the main numbers, what was noticed in
// plain words, and (on request) every detail; or two sessions compared.
Item {
    id: page
    readonly property var d: tools.sessions
    readonly property var items: d.items || []
    readonly property int g: Tokens.gap
    property int sel: -1
    property var rep: ({})
    property bool details: false
    property bool comparing: false         // picking the second session in the list
    property int other: -1
    property var cmp: ({})
    property string saved: ""
    property string savedKind: "picture"        // what the box above the report talks about: picture / ai
    property bool renaming: false
    // the name belongs to the program: every session of it, now and later, shows it
    function saveName() { tools.programRename(page.rep.exe || "", nameEdit.text); page.renaming = false }

    onItemsChanged: {
        var ok = false, ok2 = false
        for (var i = 0; i < items.length; ++i) { if (items[i].id === sel) ok = true; if (items[i].id === other) ok2 = true }
        if (!ok) { sel = items.length ? items[0].id : -1 }
        if (!ok2) other = -1
        var gs = d.groups || []
        if (Object.keys(open).length === 0 && gs.length) { var o = {}; o[keyOf(gs[0])] = true; open = o }     // the newest game starts opened
        reload()
    }
    onSelChanged: { details = false; menuOpen = false; saved = ""; renaming = false; reload() }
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
    property string chartKind: "fps"        // the report's chart: fps / temp
    property bool menuOpen: false
    function known(v) { return v !== null && v !== undefined && !isNaN(v) }
    function togglePick(id) { var o = Object.assign({}, picked); if (o[id]) delete o[id]; else o[id] = true; picked = o }
    function pickedIds() { return Object.keys(picked).map(function (x) { return parseInt(x) }) }
    function endSelect() { selecting = false; picked = ({}) }
    // one row per game; it opens and closes the list of its sessions
    readonly property var groups: d.groups || []
    property var open: ({})                 // game file (lower case) -> true while opened
    function keyOf(g) { return (g.exe || "").toLowerCase() }
    property bool moving: false            // only a click moves the list, not new data
    Timer { id: moveT; interval: 260; onTriggered: page.moving = false }
    function toggleOpen(gr) { moving = true; moveT.restart(); var o = Object.assign({}, open); o[keyOf(gr)] = !o[keyOf(gr)]; open = o }
    function allPicked(gr) { for (var i = 0; i < gr.sessions.length; ++i) if (!picked[gr.sessions[i].id]) return false; return gr.sessions.length > 0 }
    function pickGroup(gr) {
        var all = allPicked(gr), o = Object.assign({}, picked)
        for (var i = 0; i < gr.sessions.length; ++i) { if (all) delete o[gr.sessions[i].id]; else o[gr.sessions[i].id] = true }
        picked = o
    }
    function holdsSel(gr) { for (var i = 0; i < gr.sessions.length; ++i) if (gr.sessions[i].id === sel) return true; return false }
    function headClicked(gr) {
        if (selecting) { pickGroup(gr); return }
        var opening = !open[keyOf(gr)]
        toggleOpen(gr)
        if (opening && !comparing && gr.sessions.length) pick(gr.sessions[0].id)      // its newest session
    }

    property Component acts: Component {
        Row { spacing: 8
              // one minute of the game in front, recorded the same way every time: easy to compare
              Pill { icon: page.d.bench ? "stop" : "play"; label: page.d.bench ? Tr.t("Cancel benchmark") : Tr.t("Run a benchmark")
                     danger: !!page.d.bench
                     onClicked: page.d.bench ? tools.benchStop() : tools.benchStart() }
              Pill { visible: page.items.length > 0; label: page.selecting ? Tr.t("Cancel") : Tr.t("Select")
                     onClicked: { page.comparing = false; page.selecting ? page.endSelect() : (page.selecting = true) } }
              Rectangle {                           // recording games: on / off
                  width: recRow.width + 26; height: 30; radius: 9; color: recMa.containsMouse ? Qt.tint(Tokens.cardHi, Tokens.fg(0.06)) : Tokens.cardHi
                  border.width: 1; border.color: Tokens.line
                  Row { id: recRow; anchors.centerIn: parent; spacing: 7
                        Rectangle { width: 8; height: 8; radius: 4; anchors.verticalCenter: parent.verticalCenter
                                    color: page.d.enabled === true ? Tokens.danger : Tokens.dim }
                        Text { text: page.d.enabled === true ? Tr.t("Records games") : Tr.t("Not recording"); color: Tokens.text
                               font.family: Tokens.font; font.pointSize: 8.9; font.weight: Font.DemiBold } }
                  MouseArea { id: recMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                              onClicked: tools.sessionsOn(page.d.enabled !== true) }
              } }
    }

    Column {                                                 // ---- over the list: recording off / how the frame counter is
        id: notice
        width: parent.width; spacing: 14
        Card {
            visible: page.d.enabled !== true && page.items.length > 0
            width: parent.width; height: visible ? 66 : 0
            Icon { x: 18; anchors.verticalCenter: parent.verticalCenter; name: "alert"; color: Tokens.warn; size: 20 }
            Column { x: 52; anchors.verticalCenter: parent.verticalCenter; spacing: 2
                     Text { text: Tr.t("Recording is off"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.6; font.weight: Font.DemiBold }
                     Text { text: Tr.t("New games are not saved. Turn it on and play for a minute or longer."); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.5 } }
            Pill { anchors.right: parent.right; anchors.rightMargin: 18; anchors.verticalCenter: parent.verticalCenter; primary: true; small: true
                   label: Tr.t("Turn on recording"); onClicked: tools.sessionsOn(true) }
        }
    }
    readonly property real listY: notice.height > 0 ? notice.height + 14 : 0

    Card {                                                   // nothing recorded yet
        visible: page.items.length === 0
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
                         ? Tr.t("Play a game while Lmonitor runs. Sessions of one minute or longer are saved here with FPS, 1% lows, temperatures and what slowed the game down.")
                         : Tr.t("Turn it on and play a game for a minute or longer - its report then appears here.") }
            Text { visible: page.d.enabled === true && !!page.d.status; width: parent.width; horizontalAlignment: Text.AlignHCenter; text: Tr.t(page.d.status || ""); color: Tokens.dim
                   font.family: Tokens.font; font.pointSize: 8.4 }
            Item { width: 1; height: 2; visible: page.d.enabled !== true }
            Pill { visible: page.d.enabled !== true; anchors.horizontalCenter: parent.horizontalCenter; primary: true
                   label: Tr.t("Turn on recording"); onClicked: tools.sessionsOn(true) }
        }
    }

    // ---- the list: one row per game, its sessions open and close under it
    Column {
        id: listCol
        visible: page.items.length > 0
        y: page.listY; width: 340; spacing: 10
        readonly property real room: page.height - page.listY - 20 - (hintT.visible ? hintT.height + 10 : 0) - (delBar.visible ? 40 : 0)
        Text { id: hintT; visible: page.comparing; x: 6; width: parent.width - 12; wrapMode: Text.WordWrap; text: Tr.t("Pick the session to compare with."); color: Tokens.accent
               font.family: Tokens.font; font.pointSize: 8.6; font.weight: Font.DemiBold }
        Card {
            id: listCard
            width: parent.width; height: Math.min(listCol.room, gcol.height)
            Flickable {
                id: lv
                anchors.fill: parent; clip: true; contentHeight: gcol.height; boundsBehavior: Flickable.StopAtBounds
                Column {
                    id: gcol; width: lv.width
                    Repeater {
                        model: page.groups
                        delegate: Column {
                            id: grp
                            readonly property var gr: modelData
                            readonly property bool opened: !!page.open[page.keyOf(gr)]
                            readonly property int nr: index
                            width: gcol.width
                            Item {                           // the game: arrow, name, how many sessions, total time, how it plays compared with its usual
                                width: parent.width; height: 57
                                Rectangle { anchors.fill: parent; anchors.margins: 2; radius: 14
                                            color: !grp.opened && !page.selecting && page.holdsSel(grp.gr) ? Tokens.accentA(0.10) : gma.containsMouse ? Tokens.well : "transparent" }
                                Rectangle { visible: grp.nr > 0; x: 14; width: parent.width - 14; height: 1; color: Tokens.line }
                                Check { visible: page.selecting; x: 14; anchors.verticalCenter: parent.verticalCenter; checked: page.selecting && page.allPicked(grp.gr)
                                        onToggled: page.pickGroup(grp.gr) }
                                Item {                       // the arrow also works while picking sessions to delete
                                    id: arrow; x: page.selecting ? 38 : 8; width: 26; height: parent.height
                                    Icon { anchors.centerIn: parent; name: "chev"; size: 13; color: ama.containsMouse ? Tokens.text : Tokens.sub
                                           rotation: grp.opened ? 90 : 0; Behavior on rotation { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } } }
                                    MouseArea { id: ama; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                                onClicked: page.selecting ? page.toggleOpen(grp.gr) : page.headClicked(grp.gr) }
                                }
                                GameArt { id: art; x: arrow.x + 28; anchors.verticalCenter: parent.verticalCenter; name: grp.gr.name || "" }
                                Column {
                                    x: art.x + 44; anchors.verticalCenter: parent.verticalCenter; spacing: 2
                                    width: parent.width - x - 14 - (chip.visible ? chip.width + 8 : 0)
                                    Text { width: parent.width; elide: Text.ElideRight; color: Tokens.text; text: grp.gr.name || ""
                                           font.family: Tokens.font; font.pointSize: 9.3; font.weight: Font.DemiBold }
                                    Text { width: parent.width; elide: Text.ElideRight; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8
                                           text: Tr.line((grp.gr.live ? Tr.t("recording now") + " · " : "")
                                                         + grp.gr.count + Tr.t(grp.gr.count === 1 ? " session" : " sessions") + " · " + Tr.t(grp.gr.total || "")) }
                                }
                                Rectangle {
                                    id: chip
                                    readonly property color tone: grp.gr.status === "slower than usual" ? Tokens.warn : grp.gr.status === "faster than usual" ? Tokens.accent : Tokens.sub
                                    visible: !!grp.gr.status && !page.selecting
                                    anchors.right: parent.right; anchors.rightMargin: 14; anchors.verticalCenter: parent.verticalCenter
                                    width: chipT.implicitWidth + 14; height: 20; radius: 6; color: Tokens.tint(tone, 0.13)
                                    Text { id: chipT; anchors.centerIn: parent; text: Tr.t(grp.gr.status || ""); color: chip.tone
                                           font.family: Tokens.font; font.pointSize: 7.6; font.weight: Font.DemiBold }
                                }
                                MouseArea { id: gma; anchors.fill: parent; z: -1; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                            onClicked: page.headClicked(grp.gr) }
                            }
                            Item {                           // its sessions, the newest first
                                width: parent.width; clip: true
                                height: grp.opened ? scol.height : 0
                                visible: height > 0
                                Behavior on height { enabled: page.moving; NumberAnimation { duration: Motion.reduced ? 0 : 180; easing.type: Easing.OutCubic } }
                                Column {
                                    id: scol; width: parent.width; bottomPadding: 6
                                    Repeater {
                                        model: grp.gr.sessions
                                        delegate: Item {
                                            id: row
                                            readonly property var se: modelData
                                            readonly property bool isSel: !page.selecting && se.id === page.sel
                                            readonly property bool isOther: page.comparing && se.id === page.other
                                            width: scol.width; height: 46
                                            Rectangle { x: 28; y: 1; width: parent.width - 34; height: parent.height - 2; radius: 11
                                                        color: row.isSel || row.isOther ? Tokens.accentA(row.isOther ? 0.18 : 0.10) : rma.containsMouse ? Tokens.well : "transparent" }
                                            Check { id: ck; visible: page.selecting; x: 38; anchors.verticalCenter: parent.verticalCenter; checked: !!page.picked[row.se.id]
                                                    onToggled: page.togglePick(row.se.id) }
                                            Column {
                                                x: page.selecting ? 66 : 40; anchors.verticalCenter: parent.verticalCenter; width: parent.width - x - 18; spacing: 2
                                                Text { width: parent.width; elide: Text.ElideRight; color: Tokens.text; font.family: Tokens.font; font.pointSize: 8.8; font.weight: Font.DemiBold
                                                       text: Tr.line((row.se.bench ? Tr.t("Benchmark") + " · " : "") + Tr.t(row.se.when || "") + " · " + Tr.t(row.se.duration || "")) }
                                                Text { width: parent.width; elide: Text.ElideRight; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8
                                                       text: Tr.line((row.se.live ? Tr.t("recording now") + " · " : "")
                                                                     + (page.known(row.se.avg_fps) ? Math.round(row.se.avg_fps) + Tr.t(" FPS avg") : Tr.t("FPS n/a"))
                                                                     + (page.known(row.se.low1) ? Tr.t("  ·  1% low ") + Math.round(row.se.low1) : "")) }
                                            }
                                            MouseArea { id: rma; anchors.fill: parent; z: -1; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                                        onClicked: page.selecting ? page.togglePick(row.se.id) : page.pick(row.se.id) }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
        Item {                                               // delete what was picked
            id: delBar
            visible: page.selecting
            width: parent.width; height: 30
            readonly property int n: page.pickedIds().length
            Text { x: 6; anchors.verticalCenter: parent.verticalCenter; color: Tokens.sub; font.family: Tokens.font; visible: !delBtn.asking
                   font.pointSize: 8.8; text: Tr.line(delBar.n + Tr.t(" session(s) picked")) }
            ConfirmButton { id: delBtn; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; danger: true; small: true; icon: "trash"
                            ready: delBar.n > 0; label: Tr.t("Delete")
                            question: Tr.line(Tr.t("Delete ") + delBar.n + Tr.t(" session(s)?"))
                            onConfirmed: { tools.sessionsDelete(page.pickedIds()); page.endSelect() } }
        }
    }

    Flickable {                                              // the report
        id: flick
        visible: page.items.length > 0 && page.sel >= 0
        x: 354; y: page.listY; width: parent.width - x; height: parent.height - y
        contentWidth: width; contentHeight: dcol.height + 32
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
                                 ? (page.saved === "!" ? Tr.t("The file could not be saved.") : Tr.t("File for AI analysis saved here:"))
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
                        Column {
                            visible: !page.renaming
                            x: 56; anchors.verticalCenter: parent.verticalCenter; spacing: 2
                            Row { spacing: 10
                                Text { id: nameText; text: page.rep.game || ""; color: Tokens.text; elide: Text.ElideRight
                                       width: Math.min(implicitWidth, rcol.width - 110)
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
                           text: Tr.t("This name is used for every session of this game, now and later. Leave it empty for the game's own name.")
                           color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.6 }
                    Row {                                    // the four main numbers
                        id: tiles; width: parent.width; spacing: 10
                        readonly property real tw: (width - 30) / 4
                        function tile(k) { var t = (page.rep.tiles || []).filter(function (x) { return x.key === k })[0]; return t && t.text !== null && t.text !== undefined ? t.text : null }
                        Repeater {
                            model: [["Average", tiles.tile("avg_fps"), "FPS"], ["1% low", tiles.tile("low1"), "FPS"],
                                    ["0.1% low", tiles.tile("low01"), "FPS"],
                                    ["Frame time", page.rep.ft && page.known(page.rep.ft[0]) ? String(page.rep.ft[0]) : null, "ms"]]
                            Rectangle {
                                width: tiles.tw; height: 60; radius: 10; color: Tokens.well
                                Text { x: 12; y: 10; width: parent.width - 24; elide: Text.ElideRight; text: Tr.t(modelData[0]); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 7.8 }
                                Row { x: 12; y: 28; spacing: 3; layoutDirection: Tr.rtl ? Qt.RightToLeft : Qt.LeftToRight
                                    Text { id: tv; text: modelData[1] !== null ? modelData[1] : Tr.t("Not measured"); color: modelData[1] !== null ? Tokens.text : Tokens.dim
                                           font.family: Tokens.fontDisplay; font.weight: Font.DemiBold; font.pixelSize: modelData[1] !== null ? 18 : 12 }
                                    Text { visible: modelData[1] !== null; anchors.baseline: tv.baseline; text: modelData[2]; color: Tokens.sub
                                           font.family: Tokens.font; font.pixelSize: 10 } }
                            }
                        }
                    }
                    Item {                                   // the chart: FPS or the temperatures
                        id: chartBox
                        readonly property var ch: page.rep.chart || ({})
                        readonly property bool temps: page.chartKind === "temp"
                        visible: !!ch.fps
                        width: parent.width; height: visible ? 250 : 0
                        Segmented { model: ["FPS", "Temperatures"]; index: chartBox.temps ? 1 : 0; onPicked: function (i) { page.chartKind = i ? "temp" : "fps" } }
                        Row { anchors.right: parent.right; y: 8; spacing: 14
                              Repeater {
                                  model: chartBox.temps ? [[Tokens.cpu, Tr.t("Processor") + (page.known(chartBox.ch.c_max) ? " · " + Tr.t("max") + " " + Math.round(chartBox.ch.c_max) + "°" : "")],
                                                           [Tokens.gpu, Tr.t("Graphics") + (page.known(chartBox.ch.g_max) ? " · " + Tr.t("max") + " " + Math.round(chartBox.ch.g_max) + "°" : "")]]
                                                        : [[Tokens.blue, Tr.t("This session")]]
                                  Row { spacing: 6
                                        Rectangle { width: 10; height: 3; radius: 1.5; color: modelData[0]; anchors.verticalCenter: parent.verticalCenter }
                                        Text { text: Tr.line(modelData[1]); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.2 } }
                              } }
                        PlainChart {
                            y: 48; width: parent.width; height: 196
                            series: chartBox.temps ? [chartBox.ch.c_temp, chartBox.ch.g_temp] : [chartBox.ch.fps]
                            colors: chartBox.temps ? [Tokens.cpu, Tokens.gpu] : [Tokens.blue]
                            lo: chartBox.temps ? 40 : 0; hi: chartBox.temps ? 100 : 0
                            unit: chartBox.temps ? "°" : " FPS"; minutes: chartBox.ch.mins || 0
                        }
                    }
                    Text { width: parent.width; wrapMode: Text.WordWrap; text: Tr.t(page.rep.verdict || ""); visible: text !== ""
                           color: Tokens.text; font.family: Tokens.font; font.pointSize: 10; font.weight: Font.DemiBold }
                    ListGroup {                              // what was noticed, then what would likely help
                        visible: (page.rep.noticed || []).length + (page.rep.whatif || []).length > 0
                        width: parent.width; title: "What we noticed"; inset: true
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
                                Column {
                                    id: nCol; x: 56; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 72; spacing: 3
                                    Text { width: parent.width; wrapMode: Text.WordWrap; text: Tr.t(modelData.text); color: Tokens.text
                                           font.family: Tokens.font; font.pointSize: 9.4 }
                                    Text { visible: modelData.tip !== ""; width: parent.width; wrapMode: Text.WordWrap
                                           text: Tr.t(modelData.tip); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.4 }
                                    Text { visible: modelData.more !== ""; text: nItem.open ? Tr.t("Hide the measurements") : Tr.t("Show the measurements")
                                           color: Tokens.accent; font.family: Tokens.font; font.pointSize: 8.4
                                           MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: nItem.open = !nItem.open } }
                                    Text { visible: nItem.open; width: parent.width; wrapMode: Text.WordWrap; text: Tr.t(modelData.more)
                                           color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.4 }
                                }
                            }
                        }
                        Repeater {                           // what a change would likely do (no promised numbers)
                            model: page.rep.whatif || []
                            Item {
                                width: parent.width; height: Math.max(46, wiT.implicitHeight + 20)
                                Rectangle { x: 16; width: parent.width - 16; height: 1; color: Tokens.line }
                                Rectangle { x: 16; y: 9; width: 28; height: 28; radius: 7; color: Tokens.tint(modelData.sure ? Tokens.good : Tokens.accent, 0.14)
                                            Icon { anchors.centerIn: parent; name: "spark"; color: modelData.sure ? Tokens.good : Tokens.accent } }
                                Text { id: wiT; x: 56; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 72; wrapMode: Text.WordWrap; text: Tr.t(modelData.text)
                                       color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.4 }
                            }
                        }
                    }
                    ListGroup {                              // the same game over time
                        visible: (page.rep.trend || []).length > 0
                        width: parent.width; title: "Compared with your earlier sessions of this game"; inset: true
                        Repeater {
                            model: page.rep.trend || []
                            ListRow { first: index === 0; title: modelData.label; note: modelData.text
                                      noteColor: modelData.better === true ? Tokens.good : modelData.better === false ? Tokens.warn : Tokens.sub }
                        }
                    }
                    Text { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.dim
                           font.family: Tokens.font; font.pointSize: 8.3; lineHeight: 1.1
                           text: Tr.t("Worked out from what this session measured. These are directions, not promises - Lmonitor never guesses exact FPS.") }
                    Row {                                    // ---- actions
                        spacing: 8
                        Pill { small: true; height: 32; icon: "compare"; label: page.comparing ? Tr.t("Stop comparing") : Tr.t("Compare with another session")
                               onClicked: { page.comparing = !page.comparing; page.other = -1; page.reload() } }
                        Pill { objectName: "shareSession"; small: true; height: 32; icon: "export"; label: Tr.t("Share")
                               visible: !page.rep.live; onClicked: page.Window.window.openShare(page.sel) }
                        Pill { small: true; strong: true; icon: "dots"; label: ""; onClicked: page.menuOpen = !page.menuOpen }
                    }
                    Flow {                                   // the rest, behind the dots
                        visible: page.menuOpen
                        width: parent.width; spacing: 8
                        Pill { small: true; icon: "camera"; label: Tr.t("Save as picture"); onClicked: { page.menuOpen = false; page.savedKind = "picture"; page.savePicture() } }
                        Pill { small: true; icon: "export"; label: Tr.t("Export for AI analysis")
                               onClicked: { page.savedKind = "ai"; var p = tools.sessionAiExport(page.sel); page.saved = p !== "" ? p : "!"; flick.contentY = 0 } }
                        Pill { small: true; icon: "info"; label: page.details ? Tr.t("Hide details") : Tr.t("Show all details"); onClicked: page.details = !page.details }
                        ConfirmButton { small: true; danger: true; icon: "trash"; label: Tr.t("Delete this session"); question: Tr.t("Delete it?")
                                        onConfirmed: tools.sessionDelete(page.sel) }
                    }
                }
            }

            Card {                                           // ---- comparison
                visible: page.comparing
                width: dcol.width; height: cCol.height + 36
                Column {
                    id: cCol; x: 20; y: 18; width: parent.width - 40; spacing: 10
                    Text { text: Tr.t("Before and after"); color: Tokens.text; font.family: Tokens.font
                           font.pointSize: 10.3; font.weight: Font.DemiBold }
                    Text { visible: page.other < 0; width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub
                           font.family: Tokens.font; font.pointSize: 9.4
                           text: Tr.t("Pick a second session of the same game in the list - for example one from before you changed something (a new driver, cleaned fans, another power plan or other game settings).") }
                    Text { visible: page.other >= 0 && !!page.cmp.note; width: parent.width; wrapMode: Text.WordWrap
                           color: Tokens.warn; font.family: Tokens.font; font.pointSize: 9.4; text: Tr.t(page.cmp.note || "") }
                    Text { visible: page.cmp.ok === true; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.6
                           text: Tr.line(Tr.t("Before: ") + (page.cmp.before || "") + "   ·   " + Tr.t("After: ") + (page.cmp.after || "")) }
                    Repeater {
                        model: page.cmp.ok ? page.cmp.rows : []
                        Item {
                            width: cCol.width; height: 40
                            Rectangle { width: parent.width; height: 1; color: Tokens.line }
                            Text { y: 4; width: parent.width * 0.62; wrapMode: Text.WordWrap; text: Tr.t(modelData.text)
                                   color: modelData.better === true ? Tokens.accent : modelData.better === false ? Tokens.warn : Tokens.text
                                   font.family: Tokens.font; font.pointSize: 9.4; font.bold: modelData.better !== null }
                            Text { y: 24; text: Tr.t(modelData.label); color: Tokens.dim; font.family: Tokens.font; font.pixelSize: 12 }
                            Text { anchors.right: parent.right; y: 10; text: modelData.before_text + "  →  " + modelData.after_text
                                   color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.4 }
                        }
                    }
                    Text { visible: (page.cmp.changed || []).length > 0; text: Tr.t("What changed in between"); color: Tokens.text
                           font.family: Tokens.font; font.pointSize: 9.4; font.bold: true }
                    Repeater { model: page.cmp.changed || []
                        Text { width: cCol.width; wrapMode: Text.WordWrap; text: "•  " + Tr.t(modelData); color: Tokens.sub
                               font.family: Tokens.font; font.pointSize: 8.6 } }
                    Text { visible: page.cmp.ok === true; width: parent.width; wrapMode: Text.WordWrap; color: Tokens.dim
                           font.family: Tokens.font; font.pixelSize: 12
                           text: Tr.t("Small differences (under 3% FPS or 2 °C) count as the same: two plays of a game are never exactly alike.") }
                }
            }

            Repeater {                                       // ---- every detail (on request)
                model: page.details ? (page.rep.details || []) : []
                RowsCard { width: dcol.width; title: modelData.title; rows: modelData.rows }
            }
        }
    }
}
