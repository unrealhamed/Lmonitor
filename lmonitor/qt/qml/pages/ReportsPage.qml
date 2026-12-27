import QtQuick
import QtQuick.Window
import Lmonitor
import "../components"

// PC check (1.41.0 redesign; reads only - nothing is changed):
//  - a narrow column holds the PC as a whole (1.42.0): is it healthy (the worst grade in one sentence, the last check's time)
//    and what slows it down right now (how busy it is; after a check the answer in the same place), with ONE button that
//    checks both (tools.pcCheck). Under it "Good to know", what the letters mean and the saved report. The scan also runs by
//    itself once a day and after an update (backend.auto_scan_tick, never during a game); its findings go into the matching
//    part card, the rest into "Good to know". No 0-100 score.
//  - PC cooling and the cooling test have a page of their own (1.42.0), so they are not here;
//  - beside it a card for each part, worst first (C highlighted). All are built the same way (1.42.0): the grade, one big number and
//    what it is, one or two sentences (for B / C the reason, with one action where it helps), then a picture that takes the
//    room left: a column for each game, or bars (drives, battery, fans). Rules: engine PartGrades, FEATURES.md. In a tall
//    window the pictures grow, so the page is not half empty. Grade letters stay A / B / C in Latin in both languages.
Item {
    id: page
    readonly property Item scroller: flick       // Back returns to the same place (Main.qml)
    readonly property var d: tools.reports
    readonly property var slow: d.slow || ({})
    readonly property bool busy: d.busy === true                  // (also while a report is saved: that is no check)
    readonly property bool scanning: d.scanning === true || d.checking === true
    // the parts and "Good to know" are taken only when the engine worked them out anew: while a check runs, every step of its
    // progress built all the cards and their charts again (1.44.0)
    property var parts: []
    property var extra: []
    property int partsRev: -1
    function take() {
        if (d.parts_rev === undefined || d.parts_rev === partsRev) return
        partsRev = d.parts_rev; parts = d.parts || []; extra = (d.extra || []).filter(function (i) { return i.sev !== "ok" })
    }
    onDChanged: take()
    Component.onCompleted: take()
    readonly property string worst: { var w = ""; for (var i = 0; i < parts.length; ++i) { var x = parts[i].grade
                                       if (x === "C" || (x === "B" && w !== "C") || (x === "A" && w === "")) w = x } return w }
    readonly property bool slowDone: slow.has === true && !slow.busy
    readonly property bool checking: scanning || slow.busy === true
    function gradeColor(g) { return g === "A" ? Tokens.good : g === "B" ? Tokens.warn : g === "C" ? Tokens.danger : Tokens.dim }
    // engine texts carry both languages; a scan finding's title comes in English only (its Persian is in fa.js)
    function both(pair) { return !pair ? "" : pair[1] ? (Tr.lang === "fa" ? Tr.line(pair[1]) : pair[0]) : Tr.t(pair[0]) }
    readonly property var partInfo: ({cpu: ["chip", "Processor", Tokens.cpu], gpu: ["gpu", "Graphics card", Tokens.gpu],
                                      ram: ["ram", "Memory (RAM)", Tokens.ram], storage: ["disk", "Storage", Tokens.disk],
                                      fans: ["fan", "Fans", Tokens.cyan], battery: ["battery", "Battery", Tokens.green]})
    // the one action of a B / C card
    function actionLabel(a) { return a === "cooling_test" ? "Take the cooling test" : a === "slow_check" ? "See what uses RAM"
                                     : a === "storage" ? "Free up space" : a && a.indexOf("open:") === 0 ? "Open settings" : "" }
    function act(a) { if (a === "cooling_test") page.Window.window.goTo("Cooling test")
                      else if (a === "slow_check") { if (!checking) tools.pcCheck(); flick.contentY = 0 }
                      else if (a === "storage") page.Window.window.goTo("Storage")
                      else if (a && a.indexOf("open:") === 0) tools.diagOpen(a.slice(5)) }
    // what a card draws as bars: [{name, text, part (0..1), color}]
    function barsOf(p, tone) {
        if (p.key === "storage") return (p.bars || []).map(function (b) {
            return {name: b.name, text: Tr.line(Math.round(b.free_gb) + Tr.t(" GB free of ") + Math.round(b.total_gb) + " GB"), part: 1 - b.free_pct / 100,
                    color: b.free_pct < 10 ? Tokens.danger : b.free_pct < 20 ? Tokens.warn : Tokens.accent} })
        if (p.key === "battery" && p.wh) { var top = Math.max(1, p.wh[0], p.wh[1])
            return [["Now", p.wh[0], tone], ["When new", p.wh[1], Tokens.sub]].map(function (x) { return {name: x[0], text: "\u200E" + x[1] + " Wh", part: x[1] / top, color: x[2]} }) }
        if (p.key === "fans") return (p.fans || []).map(function (f) { return {name: f.name, text: "\u200E" + f.rpm + " rpm", part: f.part, color: Tokens.cyan} })
        return []
    }
    component Line: Rectangle { width: parent ? parent.width : 0; height: 1; color: Tokens.line }

    Flickable {
        id: flick
        anchors.fill: parent
        contentHeight: col.height + 32; boundsBehavior: Flickable.StopAtBounds
        Column {
            id: col
            width: flick.width; spacing: 14
            ResultBanner { id: banner; width: parent.width; result: page.d.last; onDismissed: tools.repDismiss() }

            Item {
                id: body
                readonly property bool two: width >= 740
                width: parent.width; height: two ? Math.max(rest.y + rest.height, partGrid.height) : partGrid.y + partGrid.height
            Card {                                          // ---- the PC as a whole: one narrow panel beside the parts (1.42.0)
                id: side
                Spot { name: "pc.check" }
                width: body.two ? Math.round(Math.max(290, Math.min(372, body.width * 0.25))) : body.width
                // as tall as the rows of parts beside it, without the last one: there stands "Good to know"
                height: Math.max(need, body.two ? partGrid.height - partGrid.lastH - 14 : 0)
                readonly property real base: 36 + verdictBox.height + 1 + ask.height + go.height + 4 * 14
                readonly property real calm: base + 95                      // with the bars: opening an answer does not stretch the parts
                readonly property real need: slowAnswer.visible ? base + slowAnswer.height : calm
                readonly property real free: slowAnswer.visible ? 0 : height - need       // shared by the gaps and the bars
                readonly property real gapUp: Math.min(16, free / 12)
                Column {
                    x: 18; y: 18; width: parent.width - 36; spacing: 14 + side.gapUp
                    Item {                                  // 1: is the PC healthy? the worst grade in one sentence
                        id: verdictBox
                        objectName: "pcVerdict"
                        readonly property color tone: page.worst === "" ? Tokens.sub : page.gradeColor(page.worst)
                        width: parent.width; height: Math.max(56, said.height)
                        Rectangle { width: 56; height: 56; radius: 28; anchors.verticalCenter: parent.verticalCenter; color: Tokens.tint(parent.tone, 0.16); border.width: 2; border.color: Tokens.tint(parent.tone, 0.55)
                                    Text { anchors.centerIn: parent; text: page.worst || "–"; color: parent.parent.tone; font.family: Tokens.fontDisplay; font.pixelSize: 27; font.weight: Font.Bold } }
                        Column { id: said; x: 70; width: parent.width - x; anchors.verticalCenter: parent.verticalCenter; spacing: 4
                            Text { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.text; font.family: Tokens.font; font.pointSize: 10.6; font.weight: Font.DemiBold
                                   text: page.d.verdict ? page.both(page.d.verdict) : Tr.t("Working…") }
                            Text { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.6
                                   text: page.slow.busy ? Tr.t("Looks at programs, Windows, heat and the battery.") : page.scanning ? Tr.t(tools.diag && tools.diag.progress ? tools.diag.progress : "Working…")
                                         : Tr.line(Tr.t("Last check: ") + (page.d.scan_t ? Tr.date(page.d.scan_t, true, true) : Tr.t("none yet"))) } }
                    }
                    Line {}
                    Column {                                // 2: what slows it down right now? how busy the PC is, and after a check the answer
                        id: ask
                        objectName: "slowCard"
                        width: parent.width; spacing: 4
                        Row { spacing: 8; width: parent.width
                            Icon { id: okI; visible: page.slowDone && page.slow.ok === true; name: "check"; size: 16; color: Tokens.good; y: 2 }
                            Text { width: parent.width - (okI.visible ? 24 : 0); wrapMode: Text.WordWrap; color: Tokens.text; font.family: Tokens.font; font.pointSize: 10.6; font.weight: Font.DemiBold
                                   text: page.slow.error === true && !page.slow.busy ? Tr.t("The check could not finish. Try again in a moment.")
                                         : !page.slowDone ? Tr.t("Right now") : page.slow.ok === true ? Tr.t("Nothing is slowing your PC down right now.") : Tr.t("This is what slows it down:") } }
                    }
                    Column {                                // the answer, in place of the bars
                        id: slowAnswer
                        objectName: "slowAnswer"
                        visible: page.slowDone && (page.slow.findings || []).length > 0
                        width: parent.width; spacing: 10
                        Repeater {
                            model: page.slow.busy ? [] : (page.slow.findings || [])
                            Finding { width: slowAnswer.width; sev: modelData.sev; title: modelData.title; explain: modelData.explain; fix: modelData.fix
                                      items: modelData.items || []; first: index === 0 }
                        }
                    }
                    Column {                                // how busy it is this moment (the numbers every page shows)
                        id: nowBars
                        objectName: "nowBars"
                        visible: !slowAnswer.visible
                        readonly property real grow: Math.max(0, side.free - 4 * side.gapUp) / 3
                        width: parent.width; spacing: 10 + Math.min(34, grow * 0.6)
                        Repeater { model: [["Processor", "c_use", Tokens.cpu], ["Graphics card", "g_use", Tokens.gpu], ["RAM", "r_use", Tokens.ram]]
                            Item { width: nowBars.width; height: 25 + thick - 6
                                readonly property real thick: Math.round(6 + Math.min(8, nowBars.grow * 0.2))
                                readonly property var v: (Clock.live.now || ({}))[modelData[1]]
                                readonly property bool known: v !== null && v !== undefined
                                Text { text: Tr.t(modelData[0]); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8 }
                                Text { anchors.right: parent.right; text: parent.known ? "\u200E" + Math.round(parent.v) + "%" : "--"; color: Tokens.text; font.family: Tokens.font; font.pointSize: 8.8; font.weight: Font.DemiBold }
                                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: parent.thick; radius: height / 2; color: Tokens.track
                                    Rectangle { visible: parent.parent.known && parent.parent.v > 0; height: parent.height; radius: height / 2; color: modelData[2]; width: Math.max(height, parent.width * Math.min(100, parent.parent.v || 0) / 100) } } } }
                    }
                }
                Column {                                    // the one check: what slows it down now, then every part (tools.pcCheck)
                    id: go
                    x: 18; width: parent.width - 36; anchors.bottom: parent.bottom; anchors.bottomMargin: 18; spacing: 8
                    Pill { objectName: "pcCheck"; width: parent.width; height: 38; primary: true; icon: page.d.has_scan ? "refresh" : "search"; enabled: !page.checking
                           label: page.checking ? Tr.t("Checking…") : page.d.has_scan ? Tr.t("Check again") : Tr.t("Check now"); onClicked: tools.pcCheck() }
                    Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.2
                           text: page.checking ? Tr.t("Keep using the PC as before.") : Tr.t("The check takes less than a minute and changes nothing.") }
                }
            }
            Card {                                          // ---- under it: what else the full check found, what the letters mean, the saved report
                id: rest
                objectName: "goodToKnow"
                y: side.height + 14; width: side.width
                height: Math.max(need, body.two ? partGrid.height - y : 0)
                readonly property real need: restCol.height + restEnd.height + 18 + 14 + 18
                readonly property real calm: restEnd.height + 80 + page.extra.length * 48       // with every "More" closed
                Column {
                    id: restCol
                    x: 18; y: 18; width: parent.width - 36; spacing: 8
                    Text { text: Tr.t("Good to know"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 10; font.weight: Font.DemiBold }
                    Row { visible: page.extra.length === 0; spacing: 8; width: parent.width
                        Icon { anchors.verticalCenter: parent.verticalCenter; name: page.d.has_scan && !page.scanning ? "check" : "clock"; size: 14; color: page.d.has_scan && !page.scanning ? Tokens.good : Tokens.sub }
                        Text { width: parent.width - 22; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8
                               text: page.scanning ? Tr.t("Checking…") : page.d.has_scan ? Tr.t("Nothing else needs your attention.")
                                                                                         : Tr.t("Not checked yet. It runs by itself once a day, or press \"Check now\".") } }
                    Repeater {                      // 1.41.1: one plain line each; the technical lines behind "More"
                        model: page.extra
                        Column {
                            id: gk
                            property bool open: false
                            width: parent.width; spacing: 6
                            Rectangle { visible: index > 0; width: parent.width; height: 1; color: Tokens.line }
                            Item {
                                width: parent.width; height: Math.max(30, gkT.implicitHeight + 6)
                                Rectangle { width: 8; height: 8; radius: 4; anchors.verticalCenter: parent.verticalCenter; color: Tokens.sevColor(modelData.sev) }
                                Text { id: gkT; x: 18; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 18 - moreBtn.width - 10; wrapMode: Text.WordWrap
                                       text: modelData.plain ? page.both(modelData.plain) : Tr.t(modelData.title || ""); color: Tokens.text
                                       font.family: Tokens.font; font.pointSize: 9.4 }
                                Disclose { id: moreBtn; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                                           text: gk.open ? "Less" : "More"; open: gk.open; onOpenChanged: gk.open = open }
                            }
                            Fold { open: gk.open
                            Finding { width: parent.width; sev: modelData.sev; title: modelData.plain ? modelData.title || "" : ""; explain: modelData.explain || ""
                                      fix: modelData.fix || ""; items: modelData.evidence || []
                                      openText: modelData.open_text || ""; openTarget: modelData.open || ""; first: true } }
                        }
                    }
                }
                Column {
                    id: restEnd
                    x: 18; width: parent.width - 36; anchors.bottom: parent.bottom; anchors.bottomMargin: 18; spacing: 12
                    Line {}
                    Grid { width: parent.width; columns: 2; rowSpacing: 5; columnSpacing: 10
                        Repeater { model: Tr.t("A = fine · B = keep an eye on it · C = needs attention · – = not enough data yet").split(" · ")
                            Text { width: (restEnd.width - 10) / 2; wrapMode: Text.WordWrap; text: modelData; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.2 } } }
                    Row { visible: page.d.has_scan === true; spacing: 8      // the report (HTML / JSON) and its folder
                        Pill { small: true; icon: "export"; label: Tr.t("Save report"); onClicked: if (!page.busy) tools.repSave("html") }
                        Pill { small: true; label: "JSON"; onClicked: if (!page.busy) tools.repSave("json") }
                        Pill { small: true; icon: "folder"; label: ""; onClicked: tools.repOpen() } }
                }
            }

                Item {
                    id: partGrid                            // ---- part by part, each with a grade
                    objectName: "pcParts"
                    Spot { name: "pc.parts" }
                    visible: page.parts.length > 0
                    x: body.two ? side.width + 14 : 0; y: body.two ? 0 : rest.y + rest.height + 14
                    readonly property real lastH: rows > 1 ? rowH(rows - 1) + more : 0
                    // two in a row (a card is at least ~275 wide); three where that leaves no card alone; the last row shares its whole width
                    readonly property int n: page.parts.length
                    readonly property int fit: Math.max(1, Math.floor((width + 14) / 290))
                    readonly property int columns: fit < 2 ? 1 : n % 2 === 1 && fit > 2 && n % 3 !== 1 ? 3 : 2
                    readonly property int rows: Math.ceil(n / columns)
                    property int made: 0
                    // a row is as tall as its fullest card needs; the charts take up what the others leave
                    function rowH(r) {
                        var m = made, h = 0
                        for (var k = r * columns; k < Math.min(n, (r + 1) * columns); ++k) { var it = partRep.itemAt(k); if (it) h = Math.max(h, it.need) }
                        return h
                    }
                    readonly property real needAll: { var h = 14 * Math.max(0, rows - 1); for (var r = 0; r < rows; ++r) h += rowH(r); return h }
                    // a tall window: its free room goes to the charts, up to a point (what opens later, an answer or "More", does not shrink them)
                    readonly property real around: 32 + (banner.visible ? banner.height + 14 : 0)
                    // ... and never shorter than the two panels beside it
                    readonly property real more: Math.max(0, Math.min(170, Math.floor((flick.height - around - needAll) / Math.max(1, rows))),
                                                          body.two ? Math.ceil((side.calm + 14 + rest.calm - needAll) / Math.max(1, rows)) : 0)
                    width: body.two ? body.width - x : body.width; height: needAll + more * rows
                    Repeater {
                        id: partRep
                        model: page.parts
                        onItemAdded: partGrid.made++
                        onItemRemoved: partGrid.made++
                        Card {
                            id: pc
                            objectName: "part_" + modelData.key
                            readonly property var inf: page.partInfo[modelData.key] || ["info", modelData.key, Tokens.sub]
                            readonly property color tone: page.gradeColor(modelData.grade)
                            readonly property bool bad: modelData.grade === "B" || modelData.grade === "C"
                            readonly property var fig: modelData.fig || null
                            // one column for each game (temperature, RAM); bars for what is full or turning (drives, battery, fans)
                            readonly property bool games: ["cpu", "gpu", "ram"].indexOf(modelData.key) >= 0
                            readonly property var bars: page.barsOf(modelData, tone)
                            readonly property int row: Math.floor(index / partGrid.columns)
                            readonly property int inRow: Math.min(partGrid.columns, partGrid.n - row * partGrid.columns)
                            readonly property real need: pcCol.height + 32 + (games ? 78 : bars.length ? bars.length * 42 + (modelData.fan_scale ? 18 : 0) : 0)
                            width: (partGrid.width - 14 * (inRow - 1)) / inRow; height: partGrid.rowH(row) + partGrid.more
                            x: (index - row * partGrid.columns) * (width + 14)
                            y: { var t = 0; for (var r = 0; r < row; ++r) t += partGrid.rowH(r) + partGrid.more + 14; return t }
                            Rectangle {                     // C: highlighted with the grade's colour
                                visible: modelData.grade === "C"
                                anchors.fill: parent; radius: Tokens.radiusCard; color: Tokens.tint(Tokens.danger, 0.06)
                                border.width: 1.5; border.color: Tokens.tint(Tokens.danger, 0.55)
                            }
                            Column {
                                id: pcCol
                                x: 16; y: 16; width: parent.width - 32; spacing: 8
                                Item {                      // the part and its grade (A / B / C in Latin in both languages)
                                    width: parent.width; height: 36
                                    Row { spacing: 10; anchors.verticalCenter: parent.verticalCenter
                                        Rectangle { width: 32; height: 32; radius: 9; color: Tokens.tint(pc.inf[2], 0.16)
                                                    Icon { anchors.centerIn: parent; name: pc.inf[0]; size: 16; color: pc.inf[2] } }
                                        Text { anchors.verticalCenter: parent.verticalCenter; text: Tr.t(pc.inf[1]); color: Tokens.text
                                               font.family: Tokens.font; font.pointSize: 10; font.weight: Font.DemiBold } }
                                    Rectangle {
                                        anchors.right: parent.right; width: 36; height: 36; radius: 18
                                        color: Tokens.tint(pc.tone, modelData.grade ? 0.16 : 0.10)
                                        border.width: 1.5; border.color: Tokens.tint(pc.tone, 0.55)
                                        Text { anchors.centerIn: parent; text: modelData.grade || "–"; color: pc.tone
                                               font.family: Tokens.fontDisplay; font.pixelSize: 17; font.weight: Font.Bold }
                                    }
                                }
                                Item {                      // the one number that matters, and what it is
                                    visible: pc.fig !== null
                                    width: parent.width; height: visible ? Math.max(figV.height, figL.height) : 0
                                    Text { id: figV; anchors.verticalCenter: parent.verticalCenter; text: pc.fig ? "\u2066" + pc.fig.v + "\u2069" : ""; color: pc.fig && pc.fig.worst ? pc.tone : Tokens.text
                                           font.family: Tokens.fontDisplay; font.pixelSize: pc.fig && pc.fig.v.length > 6 ? 21 : 32; font.weight: Font.Bold }
                                    Text { id: figL; x: figV.width + 12; width: parent.width - x; anchors.verticalCenter: parent.verticalCenter; wrapMode: Text.WordWrap
                                           text: pc.fig ? page.both(pc.fig.label) : ""; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8 }
                                }
                                Item {                      // in words; for B / C the reason comes first, with the one thing to do
                                    width: parent.width; height: Math.max(sayCol.height, actBtn.visible ? actBtn.height : 0)
                                    Column {
                                        id: sayCol
                                        width: parent.width - (actBtn.visible ? actBtn.width + 10 : 0); anchors.verticalCenter: parent.verticalCenter; spacing: 3
                                        Repeater { model: modelData.say || []
                                            Text { width: sayCol.width; wrapMode: Text.WordWrap; text: page.both(modelData); font.family: Tokens.font; font.pointSize: 9
                                                   color: pc.bad && index === 0 ? pc.tone : Tokens.sub; font.weight: pc.bad && index === 0 ? Font.DemiBold : Font.Normal } }
                                    }
                                    Pill { id: actBtn; small: true
                                           // the cooling test is offered once, on the fans: hot parts all have the same cause
                                           visible: pc.bad && page.actionLabel(modelData.action) !== "" && (modelData.action !== "cooling_test" || modelData.key === "fans")
                                           anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                                           label: Tr.t(page.actionLabel(modelData.action)); onClicked: page.act(modelData.action) }
                                }
                                Flow {                      // 1.43.0: where it comes from and how old that is; a click opens it
                                    objectName: "partSource"
                                    visible: (modelData.source || []).length > 0; width: parent.width; spacing: 14
                                    Repeater { model: modelData.source || []
                                        Item { id: src
                                            objectName: "source_" + modelData.k
                                            width: srcT.implicitWidth; height: 18; activeFocusOnTab: true
                                            Accessible.role: Accessible.Link; Accessible.name: srcT.text
                                            function press() { var w = page.Window.window; if (modelData.k === "test") w.openTest(modelData.when); else if (modelData.id !== null && modelData.id !== undefined) w.openSession(modelData.id) }
                                            Keys.onReturnPressed: press()
                                            Keys.onSpacePressed: press()
                                            FocusRing { gap: 3; radius: 6 }
                                            Text { id: srcT; anchors.verticalCenter: parent.verticalCenter; color: srcMa.containsMouse ? Tokens.accent : Tokens.sub; font.family: Tokens.font; font.pointSize: 8.2; font.underline: srcMa.containsMouse
                                                   text: Tr.line(Tr.t(modelData.k === "test" ? "Last test: " : "Last game: ") + Tr.date(modelData.when, false) + (modelData.old ? Tr.t(" · old") : "")) }
                                            MouseArea { id: srcMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: src.press() } } }
                                }
                            }
                            Item {                          // the picture of it: takes all the room that is left
                                x: 16; y: pcCol.y + pcCol.height + 12; width: parent.width - 32; height: Math.max(0, parent.height - y - 16)
                                Games { visible: pc.games; anchors.fill: parent; values: pc.games ? modelData.trend : []; refs: pc.games ? modelData.refs || [] : []; color: pc.inf[2]; unit: modelData.unit || "" }
                                Item {                      // a tall window: how it went, day by day (or test by test), under the bars
                                    id: dayTrend
                                    readonly property real room: parent.height - pc.bars.length * 46 - 14 - scaleT.height
                                    visible: !pc.games && !!modelData.chart && (modelData.trend || []).length > 1 && room >= 80
                                    anchors.bottom: parent.bottom; width: parent.width; height: Math.min(130, room)
                                    Text { id: dtT; width: parent.width; elide: Text.ElideRight; text: page.both(modelData.chart); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 7.8 }
                                    PlainChart { y: dtT.height + 6; width: parent.width; height: parent.height - y; bare: true; unit: modelData.unit || ""; hi: modelData.fan_scale || 0
                                                 series: dayTrend.visible ? [modelData.trend] : []; colors: [pc.inf[2]] }
                                }
                                Column {
                                    id: barCol; objectName: "partBars"
                                    readonly property real each: pc.bars.length ? Math.min(72, (parent.height - scaleT.height - (dayTrend.visible ? dayTrend.height + 14 : 0)) / pc.bars.length) : 0
                                    visible: !pc.games && pc.bars.length > 0
                                    width: parent.width; y: dayTrend.visible ? 0 : (parent.height - scaleT.height - height) / 2
                                    Repeater { model: pc.bars
                                        Item { width: parent.width; height: parent.each
                                            readonly property real thick: Math.max(7, Math.min(14, height * 0.2))
                                            Item { width: parent.width; height: 18 + parent.thick + 5; anchors.verticalCenter: parent.verticalCenter
                                                Text { text: Tr.t(modelData.name); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8 }
                                                Text { anchors.right: parent.right; text: modelData.text; color: Tokens.text; font.family: Tokens.font; font.pointSize: 8.8; font.weight: Font.DemiBold }
                                                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: parent.parent.thick; radius: height / 2; color: Tokens.track
                                                    Rectangle { visible: modelData.part > 0; height: parent.height; radius: height / 2; width: Math.max(height, parent.width * Math.min(1, modelData.part)); color: modelData.color } } } } }
                                }
                                Text { id: scaleT; objectName: "fanScale"; visible: pc.bars.length > 0 && !!modelData.fan_scale; height: visible ? implicitHeight + 4 : 0      // the maker does not tell the top speed: say what the bar means
                                       y: barCol.y + barCol.height; width: parent.width; elide: Text.ElideRight; verticalAlignment: Text.AlignBottom; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 7.8
                                       text: modelData.fan_scale ? Tr.line(Tr.t("A full bar is") + " \u2066" + modelData.fan_scale + " rpm\u2069" + Tr.t(modelData.fan_usual ? ", a usual full speed for fans." : ", about the fastest these fans were seen.")) : "" }
                            }
                        }
                    }
                }
            }
            Text {                                          // Windows never reported this laptop's battery capacity
                objectName: "batteryNote"
                visible: page.d.battery_note === true
                x: 6; width: parent.width - 12; wrapMode: Text.WordWrap; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.4
                text: Tr.t("Battery: Windows does not say how healthy this battery is, so it has no grade.")
            }
        }
    }

    // the last games, one column each with its number; the newest at the right, in Persian too (like every chart). A column can be
    // picked: with the mouse on it (or the arrow keys) it stands out in every card and says its game; a click opens that session
    property int gameSel: -1                // the session of the picked column
    function keep() { return {game: gameSel} }      // still marked after Back
    function restore(k) { gameSel = k.game }
    property int gameAt: -1                 // the one under the mouse or the keyboard
    component Games: Item {
        id: gm
        property var values: []
        property var refs: []                // [{id, name, when}], one for each value
        property color color: Tokens.accent
        property string unit: ""
        readonly property bool none: values.length < 2       // no games yet: the empty places of the columns to come
        readonly property int places: Math.max(10, values.length)      // always as many: two games stand side by side at the right, not each in the middle of half the card
        readonly property int empty: none ? places : places - values.length
        readonly property real step: width / places
        function ref(i) { return i >= 0 && refs[i] ? refs[i] : null }
        readonly property int lit: page.gameAt >= 0 ? page.gameAt : page.gameSel
        readonly property var litRef: { for (var i = 0; i < refs.length; ++i) if (refs[i] && refs[i].id === lit) return refs[i]; return null }
        property int key: -1
        function open(i) { var r = ref(i); if (!r || go.running) return; page.gameSel = r.id; go.sid = r.id; if (Motion.still) go.triggered(); else go.start() }
        Timer { id: go; property int sid: -1; interval: 170; onTriggered: { page.gameAt = -1; page.Window.window.openSession(sid) } }      // the press is seen first
        activeFocusOnTab: !none && refs.length > 0
        Accessible.role: Accessible.List; Accessible.name: Tr.t("Your last games")
        onActiveFocusChanged: { key = activeFocus && Motion.keys ? values.length - 1 : -1; page.gameAt = key >= 0 && ref(key) ? ref(key).id : -1 }
        function move(d) { key = Math.max(0, Math.min(values.length - 1, (key < 0 ? values.length - 1 : key) + (Tr.rtl ? -d : d))); if (ref(key)) page.gameAt = ref(key).id }
        Keys.onLeftPressed: move(-1)
        Keys.onRightPressed: move(1)
        Keys.onReturnPressed: open(key)
        Keys.onSpacePressed: open(key)
        FocusRing { gap: 4; radius: 8 }
        Repeater {
            model: gm.none ? 0 : gm.values
            Item {
                id: gcol
                objectName: "gameColumn"
                readonly property bool last: index === gm.values.length - 1
                readonly property var ref: gm.ref(index)
                readonly property bool on: !!ref && ref.id === gm.lit
                readonly property bool strong: gm.litRef ? on : last      // one column at a time carries the full colour
                x: (Tr.rtl ? gm.values.length - 1 - index : gm.empty + index) * gm.step; width: gm.step; height: gm.height - 18
                Rectangle { id: colR; anchors.bottom: parent.bottom; anchors.horizontalCenter: parent.horizontalCenter; radius: Math.min(5, width / 3)
                            width: Math.min(40, parent.width - 5) + (gcol.on ? Math.min(6, parent.width - 1 - Math.min(40, parent.width - 5)) : 0)
                            height: Math.max(3, (parent.height - 16) * Math.min(100, modelData) / 100)
                            color: gcol.strong ? gm.color : Tokens.tint(gm.color, 0.38)
                            border.width: gcol.on ? 1 : 0; border.color: Tokens.tint(Tokens.text, 0.55)
                            transformOrigin: Item.Bottom; scale: gcMa.pressed ? 0.93 : 1
                            Behavior on width { NumberAnimation { duration: Motion.ms(160); easing.type: Easing.OutCubic } }
                            Behavior on scale { NumberAnimation { duration: Motion.ms(140); easing.type: Easing.OutCubic } }
                            Behavior on color { ColorAnimation { duration: Motion.ms(160) } } }
                Text { anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: colR.top; anchors.bottomMargin: 2; text: modelData + (parent.width > 34 ? gm.unit : "")
                       color: gcol.strong ? Tokens.text : Tokens.dim; font.family: Tokens.font; font.pointSize: 7.8; font.weight: gcol.strong ? Font.DemiBold : Font.Normal }
                MouseArea { id: gcMa; anchors.fill: parent; enabled: !!gcol.ref; hoverEnabled: enabled; cursorShape: Qt.PointingHandCursor
                            onContainsMouseChanged: { if (containsMouse) page.gameAt = gcol.ref.id; else if (gcol.ref && page.gameAt === gcol.ref.id) page.gameAt = -1 }
                            onClicked: gm.open(index) }
            }
        }
        Text { objectName: "gamesNote"; anchors.bottom: parent.bottom; width: parent.width; elide: Text.ElideRight; color: gm.litRef ? Tokens.sub : Tokens.dim; font.family: Tokens.font; font.pointSize: 7.8
               text: gm.none ? Tr.t("The graph grows as you play.") : gm.litRef ? Tr.line("\u2068" + gm.litRef.name + "\u2069  ·  " + Tr.t(gm.litRef.when)) : Tr.t("Each column is one game. Click one to open it.") }
        Repeater {
            model: gm.empty
            Rectangle { x: (Tr.rtl ? gm.places - 1 - index : index) * gm.step + (gm.step - width) / 2; y: gm.height - 18 - height; width: Math.min(40, gm.step - 5); height: Math.max(3, (gm.height - 34) * 0.6); radius: Math.min(5, width / 3)
                        color: Tokens.track; opacity: 0.5 }
        }
    }

    component Finding: Column {
        property string sev: ""
        property string title: ""
        property string explain: ""
        property string fix: ""
        property var items: []
        property string openText: ""
        property string openTarget: ""
        property bool first: false
        spacing: 3
        Rectangle { visible: !parent.first; width: parent.width; height: 1; color: Tokens.line }
        Item { width: 1; height: parent.first ? 0 : 6 }
        Row { spacing: 8; visible: parent.title !== ""          // (no title: shown under its own line, "More")
            Rectangle { width: 8; height: 8; radius: 4; anchors.verticalCenter: parent.verticalCenter; color: Tokens.sevColor(parent.parent.sev) }
            Text { text: Tr.t(parent.parent.title); color: Tokens.text; font.family: Tokens.font; font.pixelSize: 13; font.weight: Font.DemiBold }
        }
        Repeater { model: parent.items
            Text { width: parent.width; wrapMode: Text.Wrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.6
                   // a program and what it uses: [name, numbers] (a list from Python is no JS array, so it is told by its type)
                   text: (Tr.rtl ? "\u200F" : "") + "•  " + (typeof modelData !== "string" ? "\u2068" + Tr.t(modelData[0]) + "\u2069   \u2066" + modelData[1] + "\u2069" : Tr.t(modelData)) } }
        Text { width: parent.width; wrapMode: Text.Wrap; text: Tr.t(parent.explain); color: Tokens.sub
               font.family: Tokens.font; font.pointSize: 8.9 }
        Text { visible: parent.sev !== "ok" && parent.fix !== ""; width: parent.width; wrapMode: Text.Wrap
               text: Tr.t(parent.fix); color: Tokens.text; font.family: Tokens.font; font.pointSize: 8.9 }
        Pill { small: true; visible: parent.openText !== ""; label: Tr.t(parent.openText); onClicked: tools.diagOpen(parent.openTarget) }
    }
}
