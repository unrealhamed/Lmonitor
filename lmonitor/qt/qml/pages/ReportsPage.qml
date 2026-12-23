import QtQuick
import QtQuick.Window
import Lmonitor
import "../components"

// PC check (1.41.0 redesign; reads only - nothing is changed):
//  - on top the two questions people come with, each one row (1.42.0): is the PC healthy (the worst grade in one sentence, the
//    last check's time, "Full check") and is it slow right now, with its own button; its answer opens right under them. The scan
//    also runs by itself once a day and after an update (backend.auto_scan_tick, never during a game); its findings go into the
//    matching part card, the rest into "Good to know" under the cards. No 0-100 score: it contradicted the part grades.
//  - PC cooling and the cooling test have a page of their own (1.42.0), so they are not here;
//  - "Part by part": the cards worst first (C highlighted). All are built the same way (1.42.0): the grade, one big number and
//    what it is, one or two sentences (for B / C the reason, with one action where it helps), then a picture that takes the
//    room left: a column for each game, or bars (drives, battery, fans). Rules: engine PartGrades, FEATURES.md. In a tall
//    window the pictures grow, so the page is not half empty. Grade letters stay A / B / C in Latin in both languages.
Item {
    id: page
    readonly property Item scroller: flick       // Back returns to the same place (Main.qml)
    readonly property var d: tools.reports
    readonly property var slow: d.slow || ({})
    readonly property bool busy: d.busy === true
    readonly property bool scanning: d.scanning === true || busy
    readonly property int g: Tokens.gap
    readonly property var parts: d.parts || []
    readonly property var extra: (d.extra || []).filter(function (i) { return i.sev !== "ok" })
    readonly property string worst: { var w = ""; for (var i = 0; i < parts.length; ++i) { var x = parts[i].grade
                                       if (x === "C" || (x === "B" && w !== "C") || (x === "A" && w === "")) w = x } return w }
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
                      else if (a === "slow_check") { tools.slowCheck(); flick.contentY = 0 }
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
    // one question of the page: its mark, the answer in one sentence, a quiet line, the button at the end
    component Ask: Card {
        id: ask
        property color tone: Tokens.accent
        property string letter: ""                  // a grade instead of an icon
        property string icon: ""
        property string title: ""
        property string note: ""
        default property alias action: end.data
        readonly property real need: Math.max(44, said.height) + 32
        width: hero.cw; height: Math.max(need, hero.tall)
        Rectangle { x: 18; anchors.verticalCenter: parent.verticalCenter; width: 44; height: 44; radius: 22; color: Tokens.tint(ask.tone, 0.16)
                    Text { visible: ask.letter !== ""; anchors.centerIn: parent; text: ask.letter; color: ask.tone; font.family: Tokens.fontDisplay; font.pixelSize: 21; font.weight: Font.Bold }
                    Icon { visible: ask.letter === ""; anchors.centerIn: parent; name: ask.icon; size: 20; color: ask.tone } }
        Column {
            id: said
            x: 76; anchors.verticalCenter: parent.verticalCenter; width: parent.width - x - end.width - 18 - 20; spacing: 3
            Text { width: parent.width; wrapMode: Text.WordWrap; text: ask.title; color: Tokens.text; font.family: Tokens.font; font.pointSize: 10.6; font.weight: Font.DemiBold }
            Text { width: parent.width; wrapMode: Text.WordWrap; text: ask.note; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8 }
        }
        Item { id: end; anchors.right: parent.right; anchors.rightMargin: 18; anchors.verticalCenter: parent.verticalCenter; width: childrenRect.width; height: childrenRect.height }
    }

    Flickable {
        id: flick
        anchors.fill: parent
        contentHeight: col.height + 32; boundsBehavior: Flickable.StopAtBounds
        Column {
            id: col
            width: flick.width; spacing: 14
            ResultBanner { id: banner; width: parent.width; result: page.d.last; onDismissed: tools.repDismiss() }

            Grid {                                          // ---- the page's two questions, each a row: how it stands, and its button at the end
                id: hero
                Spot { name: "pc.check" }
                width: parent.width; columns: width >= 860 ? 2 : 1; columnSpacing: 14; rowSpacing: 14
                readonly property real cw: (width - columnSpacing * (columns - 1)) / columns
                readonly property real tall: columns > 1 ? Math.max(health.need, slowNow.need) : 0
                Ask {                                       // 1: is the PC healthy? the worst grade; "Full check" makes this answer new
                    id: health
                    objectName: "pcVerdict"
                    tone: page.worst === "" ? Tokens.sub : page.gradeColor(page.worst)
                    letter: page.worst || "–"
                    title: page.d.verdict ? page.both(page.d.verdict) : Tr.t("Working…")
                    note: page.scanning ? Tr.t(tools.diag && tools.diag.progress ? tools.diag.progress : "Working…")
                          : Tr.line(Tr.t("Last check: ") + (page.d.scan_t ? Tr.date(page.d.scan_t, true, true) : Tr.t("none yet")))
                    // it runs by itself once a day, so it is the quiet button - until the first check
                    Pill { objectName: "fullScan"; height: 36; icon: "shield"; primary: page.d.has_scan === false; enabled: !page.scanning
                           label: page.scanning ? Tr.t("Checking…") : Tr.t("Full check"); onClicked: tools.repScan() }
                }
                Ask {                                       // 2: is it slow right now?
                    id: slowNow
                    objectName: "slowCard"
                    readonly property bool done: page.slow.has === true && !page.slow.busy
                    tone: done && page.slow.ok === true ? Tokens.good : Tokens.accent
                    icon: done && page.slow.ok === true ? "check" : "motion"
                    title: page.slow.busy ? Tr.t("Checking. Keep using the PC as before.") : page.slow.error === true ? Tr.t("The check could not finish. Try again in a moment.")
                           : !done ? Tr.t("Is it slow right now?") : page.slow.ok === true ? Tr.t("Nothing is slowing your PC down right now.") : Tr.t("This is what slows it down:")
                    // after a check: what it saw, in place of what it does
                    note: done ? (page.slow.summary || []).filter(function (x) { return x[1] && x[1] !== "--" }).map(function (x) { return Tr.line(Tr.t(x[0]) + " \u2066" + x[1] + "\u2069") }).join(" · ")
                               : page.slow.busy ? Tr.t("Looks at programs, Windows, heat and the battery.") : Tr.t("Find out in a few seconds what is slowing it down.")
                    Pill { objectName: "slowCheck"; height: 36; primary: true; icon: page.slow.has && !page.slow.busy ? "refresh" : "search"; enabled: !page.slow.busy
                           label: page.slow.busy ? Tr.t("Watching…") : page.slow.has ? Tr.t("Check again") : Tr.t("Check now")
                           onClicked: tools.slowCheck() }
                }
            }
            Card {                                          // the answer to the second question, right under it
                id: slowAnswer
                objectName: "slowAnswer"
                visible: page.slow.has === true && !page.slow.busy && (page.slow.findings || []).length > 0
                width: parent.width; height: visible ? nowCol.height + 32 : 0
                Column {
                    id: nowCol
                    x: 18; y: 16; width: parent.width - 36; spacing: 10
                    Repeater {
                        model: page.slow.busy ? [] : (page.slow.findings || [])
                        Finding { width: nowCol.width; sev: modelData.sev; title: modelData.title; explain: modelData.explain; fix: modelData.fix
                                  items: modelData.items || []; first: index === 0 }
                    }
                }
            }

            Column {                                        // ---- part by part, each with a grade
                objectName: "pcParts"
                Spot { name: "pc.parts" }
                visible: page.parts.length > 0
                width: parent.width; spacing: 10
                Item { width: parent.width; height: 18
                    Text { id: partsT; x: 6; text: Tr.t("Part by part"); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.6; font.weight: Font.DemiBold }
                    Text { x: partsT.x + partsT.width + 16; width: parent.width - x; elide: Text.ElideRight; anchors.baseline: partsT.baseline; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.2
                           text: Tr.t("A = fine · B = keep an eye on it · C = needs attention · – = not enough data yet") } }
                Item {
                    id: partGrid
                    // as many columns as fit (a card is at least ~275 wide); the cards of the last row share its whole width
                    readonly property int n: page.parts.length
                    readonly property int columns: { var fit = Math.max(1, Math.min(4, Math.floor((width + 14) / 290)))
                                                     for (var c = fit; c > 1; --c) if (n % c === 0 || n % c === c - 1) return c     // no card alone in its row
                                                     return fit }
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
                    readonly property real around: hero.height + 14 + 28 + 14 + foot.height + 36
                                                   + (page.extra.length ? page.extra.length * 40 + 66 : 0) + (banner.visible ? banner.height + 14 : 0)
                    readonly property real more: Math.max(0, Math.min(170, Math.floor((flick.height - around - needAll) / Math.max(1, rows))))
                    width: parent.width; height: needAll + more * rows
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
                            readonly property real need: pcCol.height + 32 + (games ? 78 : bars.length ? bars.length * 42 : 0)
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
                            }
                            Item {                          // the picture of it: takes all the room that is left
                                x: 16; y: pcCol.y + pcCol.height + 12; width: parent.width - 32; height: Math.max(0, parent.height - y - 16)
                                Games { visible: pc.games; anchors.fill: parent; values: pc.games ? modelData.trend : []; color: pc.inf[2]; unit: modelData.unit || "" }
                                Item {                      // a tall window: how it went, day by day (or test by test), under the bars
                                    id: dayTrend
                                    readonly property real room: parent.height - pc.bars.length * 46 - 14
                                    visible: !pc.games && !!modelData.chart && (modelData.trend || []).length > 1 && room >= 80
                                    anchors.bottom: parent.bottom; width: parent.width; height: Math.min(130, room)
                                    Text { id: dtT; width: parent.width; elide: Text.ElideRight; text: page.both(modelData.chart); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 7.8 }
                                    PlainChart { y: dtT.height + 6; width: parent.width; height: parent.height - y; bare: true; unit: modelData.unit || ""
                                                 series: dayTrend.visible ? [modelData.trend] : []; colors: [pc.inf[2]] }
                                }
                                Column {
                                    objectName: "partBars"
                                    readonly property real each: pc.bars.length ? Math.min(72, (parent.height - (dayTrend.visible ? dayTrend.height + 14 : 0)) / pc.bars.length) : 0
                                    visible: !pc.games && pc.bars.length > 0
                                    width: parent.width; y: dayTrend.visible ? 0 : (parent.height - height) / 2
                                    Repeater { model: pc.bars
                                        Item { width: parent.width; height: parent.each
                                            readonly property real thick: Math.max(7, Math.min(14, height * 0.2))
                                            Item { width: parent.width; height: 18 + parent.thick + 5; anchors.verticalCenter: parent.verticalCenter
                                                Text { text: Tr.t(modelData.name); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8 }
                                                Text { anchors.right: parent.right; text: modelData.text; color: Tokens.text; font.family: Tokens.font; font.pointSize: 8.8; font.weight: Font.DemiBold }
                                                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: parent.parent.thick; radius: height / 2; color: Tokens.track
                                                    Rectangle { visible: modelData.part > 0; height: parent.height; radius: height / 2; width: Math.max(height, parent.width * Math.min(1, modelData.part)); color: modelData.color } } } } }
                                }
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
            ListGroup {                                     // ---- the full scan's other findings (only when there are any)
                id: goodToKnow
                objectName: "goodToKnow"
                visible: page.extra.length > 0
                width: parent.width; inset: true; title: "Good to know"
                Column {
                    visible: page.extra.length > 0
                    x: 16; width: parent.width - 32; topPadding: 12; bottomPadding: 12; spacing: 8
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
                                      fix: modelData.fix || ""; items: modelData.evidence || []; area: ""
                                      openText: modelData.open_text || ""; openTarget: modelData.open || ""; first: true } }
                        }
                    }
                }
            }
            Item {                                          // the last line: is there anything else, and the saved report
                id: foot
                width: parent.width; height: Math.max(footT.visible ? footT.height : 0, footB.visible ? footB.height : 0)
                Row { id: footT; visible: page.extra.length === 0; x: 6; anchors.verticalCenter: parent.verticalCenter; spacing: 8
                    Icon { anchors.verticalCenter: parent.verticalCenter; name: page.d.has_scan && !page.scanning ? "check" : "clock"; size: 14; color: page.d.has_scan && !page.scanning ? Tokens.good : Tokens.sub }
                    Text { width: Math.min(implicitWidth, foot.width - footB.width - 50); wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8
                           text: page.scanning ? Tr.t("Checking…") : page.d.has_scan ? Tr.t("Nothing else needs your attention.")
                                                                                     : Tr.t("No full check yet. It runs by itself, or press \"Full check\" at the top.") } }
                Row { id: footB; anchors.right: parent.right; visible: page.d.has_scan === true; spacing: 8      // the report (HTML / JSON) and its folder
                    Pill { small: true; icon: "export"; label: Tr.t("Save report"); onClicked: if (!page.busy) tools.repSave("html") }
                    Pill { small: true; label: "JSON"; onClicked: if (!page.busy) tools.repSave("json") }
                    Pill { small: true; icon: "folder"; label: ""; onClicked: tools.repOpen() } }
            }
        }
    }

    // the last games, one column each with its number; the newest at the right, in Persian too (like every chart)
    component Games: Item {
        id: gm
        property var values: []
        property color color: Tokens.accent
        property string unit: ""
        readonly property bool none: values.length < 2       // no games yet: the empty places of the columns to come
        readonly property real step: width / Math.max(1, none ? 10 : values.length)
        Repeater {
            model: gm.none ? 0 : gm.values
            Item {
                readonly property bool last: index === gm.values.length - 1
                x: (Tr.rtl ? gm.values.length - 1 - index : index) * gm.step; width: gm.step; height: gm.height - 18
                Rectangle { id: colR; anchors.bottom: parent.bottom; anchors.horizontalCenter: parent.horizontalCenter; width: Math.min(40, parent.width - 5); radius: Math.min(5, width / 3)
                            height: Math.max(3, (parent.height - 16) * Math.min(100, modelData) / 100); color: parent.last ? gm.color : Tokens.tint(gm.color, 0.38) }
                Text { anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: colR.top; anchors.bottomMargin: 2; text: modelData + (parent.width > 34 ? gm.unit : "")
                       color: parent.last ? Tokens.text : Tokens.dim; font.family: Tokens.font; font.pointSize: 7.8; font.weight: parent.last ? Font.DemiBold : Font.Normal }
            }
        }
        Text { anchors.bottom: parent.bottom; width: parent.width; elide: Text.ElideRight; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 7.8
               text: gm.none ? Tr.t("The graph grows as you play.") : Tr.t("Each column is one game, the newest at the right.") }
        Repeater {
            model: gm.none ? 10 : 0
            Rectangle { x: index * gm.step + (gm.step - width) / 2; y: gm.height - 18 - height; width: Math.min(40, gm.step - 5); height: Math.max(3, (gm.height - 34) * 0.6); radius: Math.min(5, width / 3)
                        color: Tokens.track; opacity: 0.5 }
        }
    }

    component Finding: Column {
        property string sev: ""
        property string title: ""
        property string explain: ""
        property string fix: ""
        property string area: ""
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
            Text { visible: parent.parent.area !== ""; text: Tr.t(parent.parent.area); color: Tokens.dim
                   font.family: Tokens.font; font.pointSize: 8.6; anchors.verticalCenter: parent.verticalCenter }
        }
        Repeater { model: parent.items
            Text { width: parent.width; wrapMode: Text.Wrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.6
                   text: "•  " + (Array.isArray(modelData) ? Tr.line(Tr.t(modelData[0]) + "   " + modelData[1]) : Tr.t(modelData)) } }
        Text { width: parent.width; wrapMode: Text.Wrap; text: Tr.t(parent.explain); color: Tokens.sub
               font.family: Tokens.font; font.pointSize: 8.9 }
        Text { visible: parent.sev !== "ok" && parent.fix !== ""; width: parent.width; wrapMode: Text.Wrap
               text: Tr.t(parent.fix); color: Tokens.text; font.family: Tokens.font; font.pointSize: 8.9 }
        Pill { small: true; visible: parent.openText !== ""; label: Tr.t(parent.openText); onClicked: tools.diagOpen(parent.openTarget) }
    }
}
