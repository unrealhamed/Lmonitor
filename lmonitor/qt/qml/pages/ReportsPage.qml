import QtQuick
import QtQuick.Window
import Lmonitor
import "../components"

// PC check (1.41.0 redesign; reads only - nothing is changed):
//  - on top the two questions people come with, side by side (1.42.0): "Is your PC healthy?" (the worst grade in one sentence, with
//    "Full check" and the last check's time under it) and "Is it slow right now?" with its own button; its answer opens right under them. The scan also runs by itself once a day and
//    after an update (backend.auto_scan_tick, never during a game); its findings go into the matching part card,
//    the rest into "Good to know" under the cards. No 0-100 score any more: it contradicted the part grades.
//  - one sentence on top that follows the worst grade;
//  - "PC cooling": the verdict, a chart month by month (week by week at first) or, while it is still
//    learning, how many of the days it needs are there; the cooling test buttons;
//  - "Part by part": the cards worst first (C highlighted), each with its grade, why (B / C) and one action where
//    it helps, plain lines and a labelled trend (engine PartGrades, rules in FEATURES.md); the grade legend in the
//    header's corner. Grade letters stay A / B / C in Latin in both languages.
Item {
    id: page
    readonly property Item scroller: flick       // Back returns to the same place (Main.qml)
    readonly property var d: tools.reports
    readonly property var slow: d.slow || ({})
    readonly property bool busy: d.busy === true
    readonly property bool scanning: d.scanning === true || busy
    readonly property int g: Tokens.gap
    readonly property var cool: d.cooling || null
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
    function coolValue(p) { return !p || !p.status || p.status === "none" ? "" : p.status === "learning" ? Tr.t("Learning")
                                   : p.status === "same" ? Tr.t("As before") : (p.diff > 0 ? "+" : "−") + Math.abs(Math.round(p.diff)) + "°" }

    Flickable {
        id: flick
        anchors.fill: parent
        contentHeight: col.height + 32; boundsBehavior: Flickable.StopAtBounds
        Column {
            id: col
            width: flick.width; spacing: 14
            ResultBanner { id: banner; width: parent.width; result: page.d.last; onDismissed: tools.repDismiss() }

            Grid {                                          // ---- the page's two questions, side by side, each with its own button (1.42.0)
                id: hero
                Spot { name: "pc.check" }
                width: parent.width; columns: width >= 820 ? 2 : 1; columnSpacing: 14; rowSpacing: 14
                readonly property real cw: (width - columnSpacing * (columns - 1)) / columns
                readonly property real tall: columns > 1 ? Math.max(healthCol.height, slowCol.height) + 36 : 0
                Rectangle {                                 // 1: is the PC healthy? the worst grade; "Full check" makes this answer new
                    objectName: "pcVerdict"
                    width: hero.cw; height: Math.max(hero.tall, healthCol.height + 36); radius: Tokens.radiusCard
                    readonly property color tone: page.worst === "" ? Tokens.sub : page.gradeColor(page.worst)
                    color: Tokens.tint(tone, 0.10); border.width: 1; border.color: Tokens.tint(tone, 0.45)
                    Rectangle { x: 18; y: 18; width: 44; height: 44; radius: 22; color: Tokens.tint(parent.tone, 0.18)
                                Text { anchors.centerIn: parent; text: page.worst || "–"; color: parent.parent.tone
                                       font.family: Tokens.fontDisplay; font.pixelSize: 21; font.weight: Font.Bold } }
                    Column {
                        id: healthCol
                        x: 76; y: 18; width: parent.width - x - 18; spacing: 4
                        Text { text: Tr.t("Is your PC healthy?"); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8; font.weight: Font.DemiBold }
                        Text { width: parent.width; wrapMode: Text.WordWrap
                               text: page.d.verdict ? page.both(page.d.verdict) : Tr.t("Working…"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 10.6; font.weight: Font.DemiBold }
                        Item { width: 1; height: 6 }
                        Item { width: parent.width; height: 32
                            // it runs by itself once a day, so it is the quiet button - until the first check
                            Pill { id: fullB; objectName: "fullScan"; height: 32; icon: "shield"; primary: page.d.has_scan === false; enabled: !page.scanning
                                   label: page.scanning ? Tr.t("Checking…") : Tr.t("Full check"); onClicked: tools.repScan() }
                            Text { x: fullB.width + 12; width: parent.width - x; anchors.verticalCenter: parent.verticalCenter; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.4
                                   text: page.scanning ? Tr.t(tools.diag && tools.diag.progress ? tools.diag.progress : "Working…")
                                         : Tr.line(Tr.t("Last check: ") + (page.d.scan_t ? Tr.date(page.d.scan_t, true, true) : Tr.t("none yet"))) } }
                    }
                }
                Card {                                      // 2: is it slow right now?
                    objectName: "slowCard"
                    width: hero.cw; height: Math.max(hero.tall, slowCol.height + 36)
                    Rectangle { x: 18; y: 18; width: 44; height: 44; radius: 22; color: Tokens.accentA(0.14)
                                Icon { anchors.centerIn: parent; name: "motion"; size: 20; color: Tokens.accent } }
                    Column {
                        id: slowCol
                        x: 76; y: 18; width: parent.width - x - 18; spacing: 4
                        Text { text: Tr.t("Is it slow right now?"); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8; font.weight: Font.DemiBold }
                        Text { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.text; font.family: Tokens.font; font.pointSize: 10.6; font.weight: Font.DemiBold
                               text: page.slow.busy ? Tr.t("Checking. Keep using the PC as before.") : page.slow.error === true ? Tr.t("The check could not finish. Try again in a moment.")
                                     : page.slow.has !== true ? Tr.t("Find out in a few seconds what is slowing it down.") : page.slow.ok === true ? Tr.t("Nothing is slowing your PC down right now.") : Tr.t("This is what slows it down:") }
                        Item { width: 1; height: 6 }
                        Item { width: parent.width; height: 32
                            Pill { id: slowB; objectName: "slowCheck"; height: 32; primary: true; icon: page.slow.has && !page.slow.busy ? "refresh" : "search"; enabled: !page.slow.busy
                                   label: page.slow.busy ? Tr.t("Watching…") : page.slow.has ? Tr.t("Check again") : Tr.t("Check now")
                                   onClicked: tools.slowCheck() }
                            Text { x: slowB.width + 12; width: parent.width - x; anchors.verticalCenter: parent.verticalCenter; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.4
                                   // after a check: what it saw, in place of what it looks at
                                   text: page.slow.has === true && !page.slow.busy
                                         ? (page.slow.summary || []).filter(function (x) { return x[1] && x[1] !== "--" }).map(function (x) { return Tr.line(Tr.t(x[0]) + " \u2066" + x[1] + "\u2069") }).join(" · ")
                                         : Tr.t("Looks at programs, Windows, heat and the battery.") } }
                    }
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

            Card {                                          // ---- cooling over time: verdict, month by month, the test
                id: coolCard
                objectName: "pcCooling"
                visible: !!page.cool
                width: parent.width; height: visible ? coolCol.height + 36 : 0
                readonly property color tone: !page.cool ? Tokens.sub : page.cool.key === "clean" ? Tokens.hot : page.cool.key === "warm" ? Tokens.orange
                                              : page.cool.key === "good" ? Tokens.good : Tokens.sub
                Column {
                    id: coolCol
                    x: 18; y: 18; width: parent.width - 36; spacing: 12
                    Item { width: parent.width; height: Math.max(coolHead.height, coolBtns.height)
                        Row { id: coolHead; spacing: 12; width: parent.width - coolBtns.width - 16
                            Rectangle { width: 40; height: 40; radius: Tokens.radius; color: Tokens.tint(coolCard.tone, 0.16)
                                        Icon { anchors.centerIn: parent; name: "fan"; size: 20; color: coolCard.tone } }
                            Column { width: parent.width - 52; spacing: 3; anchors.verticalCenter: parent.verticalCenter
                                Text { text: Tr.t("PC cooling"); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.4; font.weight: Font.DemiBold }
                                Text { width: parent.width; wrapMode: Text.WordWrap; text: page.cool ? Tr.t(page.cool.title) : ""; color: Tokens.text
                                       font.family: Tokens.font; font.pointSize: 11; font.weight: Font.DemiBold }
                                Text { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8
                                       text: !page.cool ? "" : page.cool.key === "learning"
                                             ? Tr.line(Tr.t("A good comparison needs about 8 days of games: ") + page.cool.days + Tr.t(" days so far"))
                                             : Tr.t(page.cool.note || "") } } }
                        Flow { id: coolBtns; anchors.right: parent.right; spacing: 8; width: Math.min(implicitWidth, 360)
                            Pill { objectName: "pcCoolTest"; small: true; primary: true; icon: "thermo"; label: Tr.t("Cooling test")
                                   onClicked: page.Window.window.goTo("Cooling test") }
                            Pill { objectName: "pcCoolCompare"; small: true; icon: "compare"; label: Tr.t("Compare before and after cleaning")
                                   onClicked: page.Window.window.goTo("Cooling test") } }
                    }
                    Row {                                   // each part's change against its first week
                        spacing: 18
                        Repeater {
                            model: page.cool ? [["cpu", "Processor", Tokens.cpu], ["gpu", "Graphics card", Tokens.gpu]].filter(function (x) { return page.coolValue(page.cool.parts[x[0]]) !== "" }) : []
                            Row { spacing: 6
                                readonly property var part: page.cool ? page.cool.parts[modelData[0]] || ({}) : ({})
                                // still learning: first the days it needs, then the 4 sessions it compares
                                readonly property bool learning: part.status === "learning"
                                readonly property int needDays: page.cool ? page.cool.need_days || 8 : 8
                                readonly property bool byDays: (part.days || 0) < needDays
                                readonly property real done: Math.min(1, byDays ? (part.days || 0) / needDays : (part.matched || 0) / 4)
                                Rectangle { width: 10; height: 3; radius: 1.5; color: modelData[2]; anchors.verticalCenter: parent.verticalCenter }
                                Text { text: Tr.t(modelData[1]); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.6 }
                                Rectangle { objectName: "coolPartProgress"; visible: parent.learning; anchors.verticalCenter: parent.verticalCenter
                                            width: 90; height: 6; radius: 3; color: Tokens.track
                                            Rectangle { height: 6; radius: 3; width: parent.width * parent.parent.done; color: Tokens.accent } }
                                Text { visible: parent.learning; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.6
                                       text: Tr.line(parent.byDays ? (parent.part.days || 0) + " " + Tr.t("of") + " " + parent.needDays + " " + Tr.t("days")
                                                                   : (parent.part.matched || 0) + Tr.t(" of 4 recent sessions")) }
                                Text { text: page.coolValue(page.cool.parts[modelData[0]]); color: Tokens.text; font.family: Tokens.font; font.pointSize: 8.6; font.weight: Font.Bold } }
                        }
                    }
                    Column {                                // still learning: how many of the days it needs are there
                        objectName: "coolProgress"
                        visible: !!page.cool && page.cool.key === "none"          // learning: each part has its own bar above
                        width: parent.width; spacing: 6
                        readonly property int days: page.cool ? Math.min(page.cool.days || 0, page.cool.need_days || 8) : 0
                        Rectangle { width: parent.width; height: 8; radius: 4; color: Tokens.well
                            Rectangle { height: 8; radius: 4; color: Tokens.accent
                                        width: parent.width * (page.cool ? parent.parent.days / Math.max(1, page.cool.need_days || 8) : 0) } }
                        Text { color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.6
                               text: page.cool ? Tr.line(parent.days + " " + Tr.t("of") + " " + (page.cool.need_days || 8) + " " + Tr.t("days")) : "" }
                    }
                    PlainChart {
                        visible: !!page.cool && page.cool.key !== "learning" && page.cool.key !== "none" && (page.cool.cpu || []).length > 1
                        width: parent.width; height: visible ? 120 : 0; lo: 20; hi: 100; unit: "°"
                        series: page.cool ? [page.cool.cpu || [], page.cool.gpu || []] : []
                        colors: [Tokens.cpu, Tokens.gpu]; labels: page.cool ? page.cool.labels || [] : []
                    }
                    Text { visible: !!page.cool && page.cool.key !== "learning" && page.cool.key !== "none" && (page.cool.cpu || []).length > 1
                           color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8
                           text: page.cool && page.cool.by === "month" ? Tr.t("The usual temperature of each month, in games of 10 minutes or more.")
                                                                        : Tr.t("The usual temperature of each week, in games of 10 minutes or more. After the first month you see it month by month.") }
                    Text { visible: !!page.cool && page.cool.key !== "learning" && page.cool.key !== "none" && (page.cool.cpu || []).length <= 1
                           width: parent.width; wrapMode: Text.WordWrap
                           color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.6
                           text: Tr.t("The graph grows as you play: every game of 10 minutes or more adds a point.") }
                }
            }

            Column {                                        // ---- part by part, each with a grade
                objectName: "pcParts"
                Spot { name: "pc.parts" }
                visible: page.parts.length > 0
                width: parent.width; spacing: 10
                Item { width: parent.width; height: 18
                    Text { x: 6; text: Tr.t("Part by part"); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.6; font.weight: Font.DemiBold }
                    Text { anchors.right: parent.right; anchors.rightMargin: 6; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.2
                           text: Tr.t("A = fine · B = keep an eye on it · C = needs attention · – = not enough data yet") } }
                Grid {
                    id: partGrid
                    // 1.41.1: as many columns as fit (a card is at least ~360 wide); each card as tall as what it says
                    width: parent.width; columns: { var fit = Math.max(1, Math.min(4, Math.floor((width + 14) / 374))), n = page.parts.length
                                                  for (var c = fit; c > 1; --c) if (n % c === 0 || n % c === c - 1) return c     // no card alone in its row
                                                  return fit } columnSpacing: 14; rowSpacing: 14
                    readonly property real cw: (width - columnSpacing * (columns - 1)) / columns
                    // 1.41.1: the cards of one row are equally tall (as tall as the longest of them)
                    property int made: 0
                    function rowH(i) {
                        var n = made, h = 0, first = i - i % columns
                        for (var k = first; k < first + columns; ++k) { var it = partRep.itemAt(k); if (it) h = Math.max(h, it.need) }
                        return h
                    }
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
                            // the drives have no chart: their free space hardly moves, a flat line said nothing
                            readonly property bool hasTrend: modelData.key !== "storage" && (modelData.trend || []).length > 1
                            readonly property real need: pcCol.height + 32 + (pcEnd.visible ? pcEnd.height + 10 : 0)
                            width: partGrid.cw; height: Math.max(need, partGrid.rowH(index))
                            Rectangle {                     // C: highlighted with the grade's colour
                                visible: modelData.grade === "C"
                                anchors.fill: parent; radius: Tokens.radiusCard; color: Tokens.tint(Tokens.danger, 0.06)
                                border.width: 1.5; border.color: Tokens.tint(Tokens.danger, 0.55)
                            }
                            Column {
                                id: pcCol
                                x: 16; y: 16; width: parent.width - 32; spacing: 10
                                Item {                      // the part and its grade (A / B / C in Latin in both languages)
                                    width: parent.width; height: 38
                                    Row { spacing: 10; anchors.verticalCenter: parent.verticalCenter
                                        Rectangle { width: 32; height: 32; radius: 9; color: Tokens.tint(pc.inf[2], 0.16)
                                                    Icon { anchors.centerIn: parent; name: pc.inf[0]; size: 16; color: pc.inf[2] } }
                                        Text { anchors.verticalCenter: parent.verticalCenter; text: Tr.t(pc.inf[1]); color: Tokens.text
                                               font.family: Tokens.font; font.pointSize: 10; font.weight: Font.DemiBold } }
                                    Rectangle {
                                        anchors.right: parent.right; width: 38; height: 38; radius: 19
                                        color: Tokens.tint(pc.tone, modelData.grade ? 0.16 : 0.10)
                                        border.width: 1.5; border.color: Tokens.tint(pc.tone, 0.55)
                                        Text { anchors.centerIn: parent; text: modelData.grade || "–"; color: pc.tone
                                               font.family: Tokens.fontDisplay; font.pixelSize: 18; font.weight: Font.Bold }
                                    }
                                }
                                Text { visible: !modelData.grade && !(modelData.lines || []).some(function (l) { return String(l[0]).indexOf("Not enough data") === 0 })     // the line under it says so already
                                       text: Tr.t("Not enough data yet"); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.6; font.weight: Font.DemiBold }
                                Item {                      // B / C: why, in plain words, and one action
                                    visible: pc.bad && !!modelData.why
                                    width: parent.width; height: visible ? Math.max(whyT.implicitHeight, actBtn.visible ? actBtn.height : 0) : 0
                                    Text { id: whyT; width: parent.width - (actBtn.visible ? actBtn.width + 10 : 0); wrapMode: Text.WordWrap
                                           anchors.verticalCenter: parent.verticalCenter
                                           text: page.both(modelData.why); color: pc.tone; font.family: Tokens.font; font.pointSize: 9; font.weight: Font.DemiBold }
                                    Pill { id: actBtn; small: true; visible: page.actionLabel(modelData.action) !== ""; anchors.right: parent.right
                                           anchors.verticalCenter: parent.verticalCenter
                                           label: Tr.t(page.actionLabel(modelData.action)); onClicked: page.act(modelData.action) }
                                }
                                Repeater { model: (modelData.lines || []).filter(function (l) { return !modelData.why || l[0] !== modelData.why[0] }).slice(0, 3)
                                    Text { width: pcCol.width; wrapMode: Text.WordWrap
                                           text: page.both(modelData); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9 } }
                                Column {                    // 1.41.1: every drive's free room
                                    objectName: "driveBars"
                                    readonly property var bars: modelData.bars || []
                                    visible: bars.length > 0
                                    width: parent.width; spacing: 9; topPadding: 2
                                    Repeater { model: parent.bars
                                        Item { width: pcCol.width; height: 27
                                            Text { text: modelData.name; color: Tokens.text; font.family: Tokens.font; font.pointSize: 8.8; font.weight: Font.DemiBold }
                                            Text { anchors.right: parent.right; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.6
                                                   text: Tr.line(Math.round(modelData.free_gb) + Tr.t(" GB free of ") + Math.round(modelData.total_gb) + " GB") }
                                            Rectangle { y: 20; width: parent.width; height: 6; radius: 3; color: Tokens.track
                                                Rectangle { height: 6; radius: 3; width: parent.width * Math.max(0.01, 1 - modelData.free_pct / 100)
                                                            color: modelData.free_pct < 10 ? Tokens.danger : modelData.free_pct < 20 ? Tokens.warn : Tokens.accent } } } }
                                }
                                Column {                    // 1.41.1: what the battery holds now and held when new
                                    objectName: "batteryWh"
                                    readonly property var wh: modelData.wh || null
                                    visible: wh !== null
                                    width: parent.width; spacing: 9; topPadding: 2
                                    Repeater { model: parent.wh ? [["Now", parent.wh[0], pc.tone], ["When new", parent.wh[1], Tokens.sub]] : []
                                        Item { width: pcCol.width; height: 27
                                            Text { text: Tr.t(modelData[0]); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.6 }
                                            Text { anchors.right: parent.right; text: "\u200E" + modelData[1] + " Wh"; color: Tokens.text; font.family: Tokens.font; font.pointSize: 8.8; font.weight: Font.DemiBold }
                                            Rectangle { y: 20; width: parent.width; height: 6; radius: 3; color: Tokens.track
                                                Rectangle { height: 6; radius: 3; color: modelData[2]; width: parent.width * Math.min(1, modelData[1] / Math.max(1, parent.parent.parent.wh[0], parent.parent.parent.wh[1])) } } } }
                                }
                            }
                            Item {                          // along the bottom, on one line with the row's other cards
                                id: pcEnd
                                visible: pc.hasTrend || (!!modelData.grade && modelData.key !== "storage")
                                x: 16; width: parent.width - 32; height: pc.hasTrend ? trendCol.height : trendNote.height
                                anchors.bottom: parent.bottom; anchors.bottomMargin: 16
                                Column {                    // its trend, with what it shows (a card without one stays compact)
                                    id: trendCol
                                    visible: pc.hasTrend
                                    width: parent.width; spacing: 3
                                    Text { text: page.both(modelData.chart); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8 }
                                    PlainChart {
                                        width: parent.width; height: 40
                                        series: [modelData.trend || []]; colors: [pc.inf[2]]; unit: modelData.unit || ""; bare: true
                                        // the line around its own values (a scale from 0 would flatten it)
                                        lo: (modelData.trend || []).length ? Math.max(0, Math.floor(Math.min.apply(null, modelData.trend) / 10) * 10 - 10) : 0
                                        labels: (modelData.trend || []).map(function (x, i) { return "" + (i + 1) })
                                    }
                                }
                                Text { id: trendNote; visible: !pc.hasTrend; width: parent.width; wrapMode: Text.WordWrap
                                       color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.2
                                       text: Tr.t(modelData.key === "battery" ? "The graph grows day by day."
                                                  : "The graph grows as you play.") }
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
            ListGroup {                                     // ---- the full scan's other findings
                objectName: "goodToKnow"
                width: parent.width; inset: true; title: "Good to know"
                side: page.d.has_scan ? "" : Tr.t("The full check runs by itself once a day.")
                Item {
                    visible: page.extra.length === 0
                    width: parent.width; height: visible ? 46 : 0
                    Text { x: 16; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 32; wrapMode: Text.WordWrap
                           color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8
                           text: page.scanning ? Tr.t("Checking…") : page.d.has_scan ? Tr.t("Nothing else needs your attention.")
                                                                                     : Tr.t("No full check yet. It runs by itself, or press \"Full check\" at the top.") }
                }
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
            Row {                                           // the saved report (HTML / JSON) and its folder
                visible: page.d.has_scan === true
                spacing: 8
                Pill { small: true; icon: "export"; label: Tr.t("Save report"); onClicked: if (!page.busy) tools.repSave("html") }
                Pill { small: true; label: "JSON"; onClicked: if (!page.busy) tools.repSave("json") }
                Pill { small: true; icon: "folder"; label: ""; onClicked: tools.repOpen() }
            }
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
