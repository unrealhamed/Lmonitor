import QtQuick
import Lmonitor
import "../components"

// Tools > Cooling test (1.41.0, engine/coolingtest.py): five minutes of full load on the processor, the
// graphics card or both, then how hot each got, whether its speed held, a score and a verdict. While it
// runs: a ring with the time left, the three phases (warming up / holding / last minute), each loaded
// part live (temperature, hottest so far, power, clock and how much it fell, load) and the temperatures
// over the five minutes. The result is compared with the last test of the same kind by itself; named
// results can be compared by hand. A warning comes first; it stops at 95 °C (processor) / 90 °C (graphics
// card) or on any error. It only reads: no fan, clock or power setting is touched.
Item {
    id: page
    readonly property var d: tools.cooling
    readonly property bool running: d.state === "running"
    readonly property var res: d.result || null
    readonly property var lv: d.live || ({})
    property bool warned: false                  // the warning was read and accepted
    property string kind: "cpu"                  // what to test: cpu / gpu / both
    property var pickA: null                     // two saved tests to compare (their "when")
    property var pickB: null
    property bool selecting: false               // "Select" mode: pick saved tests to delete (like Sessions)
    property var picked: ({})                    // "when" -> true
    readonly property string runKind: running ? (d.kind || "cpu") : (res ? (res.kind || "cpu") : kind)
    readonly property bool cpuOn: runKind !== "gpu"
    readonly property bool gpuOn: runKind !== "cpu"
    function can(k) { return k === "cpu" ? d.has_temp !== false : k === "gpu" ? d.has_gpu_temp !== false : (d.has_temp !== false || d.has_gpu_temp !== false) }
    function togglePick(w) { var o = Object.assign({}, picked); if (o[w]) delete o[w]; else o[w] = true; picked = o }
    function pickedList() { return Object.keys(picked).map(function (x) { return parseFloat(x) }) }
    function endSelect() { selecting = false; picked = ({}) }
    function known(v) { return v !== null && v !== undefined && !isNaN(v) }
    function deg(v) { return known(v) ? Math.round(v) + " °C" : "—" }
    function mhz(v) { return known(v) ? Math.round(v) + " MHz" : "—" }
    function watt(v) { return known(v) ? Math.round(v) + " W" : "—" }
    function sgn(v, u) { return known(v) ? (v > 0 ? "+" : "") + Math.round(v) + u : "—" }
    function clock(s) { s = Math.max(0, Math.round(s)); return Math.floor(s / 60) + ":" + ("0" + s % 60).slice(-2) }
    function heat(v) { return !known(v) ? Tokens.sub : v >= 90 ? Tokens.danger : v >= 80 ? Tokens.warn : v >= 65 ? Tokens.orange : Tokens.good }
    function scoreColor(s) { return !known(s) ? Tokens.dim : s >= 80 ? Tokens.good : s >= 60 ? Tokens.accent : s >= 40 ? Tokens.warn : Tokens.danger }
    function kindName(k) { return k === "gpu" ? Tr.t("Graphics card") : k === "both" ? Tr.t("Processor + graphics card") : Tr.t("Processor") }
    // the five minutes drawn left to right as they pass (the rest of the width waits)
    function padded(a) { var o = (a || []).slice(0, 300); while (o.length < 300) o.push(null); return o }
    readonly property int secs: d.secs || 0
    readonly property int phase: secs < 60 ? 0 : secs < 240 ? 1 : 2
    readonly property var cmp: pickA !== null && pickB !== null ? tools.coolingCompare(pickA, pickB) : ({})

    // a ring: the part of a circle that is done (time, a score)
    component Ring: Canvas {
        id: ring
        property real value: 0
        property color color: Tokens.accent
        property real thick: 10
        onValueChanged: requestPaint()
        onColorChanged: requestPaint()
        onPaint: {
            var c = getContext("2d"); c.reset()
            var r = Math.min(width, height) / 2 - thick / 2, cx = width / 2, cy = height / 2
            c.lineWidth = thick; c.lineCap = "round"
            c.strokeStyle = Tokens.well; c.beginPath(); c.arc(cx, cy, r, 0, Math.PI * 2); c.stroke()
            if (value > 0) { c.strokeStyle = color; c.beginPath(); c.arc(cx, cy, r, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * Math.min(1, value)); c.stroke() }
        }
    }
    // one loaded part while it runs
    component LivePart: Rectangle {
        id: lp
        property string title: ""
        property string sub: ""
        property var temp: null
        property var hot: null
        property var pow: null
        property var clk: null
        property var fall: null
        property var use: null
        property color tone: Tokens.accent
        height: 176; radius: 14; color: Tokens.well
        Rectangle { x: 14; y: 16; width: 4; height: 34; radius: 2; color: lp.tone }
        Column { x: 28; y: 12; width: parent.width - 42; spacing: 1
            Text { text: lp.title; color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.6; font.weight: Font.DemiBold }
            Text { width: parent.width; elide: Text.ElideRight; text: lp.sub; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8 } }
        Row { x: 16; y: 60; spacing: 4; layoutDirection: Qt.LeftToRight
            Text { id: big; text: page.known(lp.temp) ? Math.round(lp.temp) : "—"; color: page.heat(lp.temp)
                   font.family: Tokens.fontDisplay; font.pixelSize: 40; font.weight: Font.Bold
                   Behavior on color { ColorAnimation { duration: 400 } } }
            Text { anchors.baseline: big.baseline; text: "°C"; color: Tokens.sub; font.family: Tokens.font; font.pixelSize: 15 } }
        Text { anchors.right: parent.right; anchors.rightMargin: 16; y: 74
               text: Tr.t("Hottest") + " " + page.deg(lp.hot); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.6 }
        Grid {
            x: 16; y: 116; width: parent.width - 32; columns: 3; columnSpacing: 10; rowSpacing: 2
            Repeater {
                model: [["Power", page.watt(lp.pow)],
                        ["Speed", page.mhz(lp.clk) + (page.known(lp.fall) ? "  " + (lp.fall >= 1 ? "-" + Math.round(lp.fall) + "%" : "✓") : "")],
                        ["Load", page.known(lp.use) ? Math.round(lp.use) + "%" : "—"]]
                Column { width: (parent.width - 20) / 3; spacing: 2
                    Text { text: Tr.t(modelData[0]); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8 }
                    Text { width: parent.width; elide: Text.ElideRight; text: modelData[1]; color: Tokens.text; font.family: Tokens.font; font.pointSize: 10; font.weight: Font.Bold } }
            }
        }
    }

    Flickable {
        id: flick
        anchors.fill: parent
        contentWidth: width; contentHeight: body.height + 32
        boundsBehavior: Flickable.StopAtBounds
        Column {
            id: body; width: parent.width; spacing: 18

            Card {                                       // ---- choose and start / running
                width: parent.width; height: main.height + 40
                Column {
                    id: main
                    x: 22; y: 20; width: parent.width - 44; spacing: 16
                    Row { spacing: 10
                          Icon { name: "thermo"; size: 22; color: Tokens.accent; anchors.verticalCenter: parent.verticalCenter }
                          Text { text: Tr.t("5-minute cooling test"); color: Tokens.text; font.family: Tokens.font; font.pixelSize: 20; font.bold: true
                                 anchors.verticalCenter: parent.verticalCenter } }
                    Text { visible: !page.running; width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.2; lineHeight: 1.15
                           text: Tr.t("Puts a full load on your processor, your graphics card or both for five minutes and watches how hot they get and whether they keep their speed. Run it before and after cleaning to see the difference.") }

                    // ---- what to test
                    Row {
                        objectName: "coolKinds"
                        visible: !page.running
                        width: parent.width; spacing: 10
                        Repeater {
                            model: [{k: "cpu", icon: "chip", t: "Processor", n: page.d.heavy === false ? "Every core busy" : "Heavy math on every core, at full power"},
                                    {k: "gpu", icon: "gpu", t: "Graphics card", n: "A moving picture drawn as fast as your card can, in a small window"},
                                    {k: "both", icon: "flame", t: "Both", n: "The hardest: like a demanding game"}]
                            Rectangle {
                                readonly property bool on: page.kind === modelData.k
                                readonly property bool ok: page.can(modelData.k)
                                width: (parent.width - 20) / 3; height: 104; radius: 14
                                color: on ? Tokens.accentA(0.12) : kma.containsMouse && ok ? Qt.tint(Tokens.well, Tokens.fg(0.04)) : Tokens.well
                                border.width: on ? 1.5 : 1; border.color: on ? Tokens.accent : Tokens.line
                                opacity: ok ? 1 : 0.5
                                Rectangle { x: 14; y: 14; width: 32; height: 32; radius: 9; color: parent.on ? Tokens.accentA(0.2) : Tokens.cardHi
                                            Icon { anchors.centerIn: parent; name: modelData.icon; size: 17; color: parent.parent.on ? Tokens.accent : Tokens.sub } }
                                Column { x: 14; y: 54; width: parent.width - 28; spacing: 2
                                    Text { text: Tr.t(modelData.t); color: parent.parent.on ? Tokens.accent : Tokens.text; font.family: Tokens.font; font.pointSize: 9.8; font.weight: Font.DemiBold }
                                    Text { width: parent.width; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8
                                           text: parent.parent.ok ? Tr.t(modelData.n)
                                                 : modelData.k === "gpu" ? Tr.t("No graphics card temperature") : Tr.t("Needs the processor's temperature (run as administrator)") } }
                                MouseArea { id: kma; anchors.fill: parent; hoverEnabled: true; enabled: parent.ok; cursorShape: Qt.PointingHandCursor
                                            onClicked: page.kind = modelData.k }
                            }
                        }
                    }
                    Rectangle {                          // a laptop on its battery cannot show its full power
                        objectName: "coolBattery"
                        visible: !page.running && page.d.battery === true
                        width: parent.width; height: visible ? 44 : 0; radius: 10; color: Tokens.tint(Tokens.orange, 0.12)
                        Icon { x: 12; anchors.verticalCenter: parent.verticalCenter; name: "battery"; size: 17; color: Tokens.orange }
                        Text { x: 40; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 54; wrapMode: Text.WordWrap
                               color: Tokens.text; font.family: Tokens.font; font.pointSize: 8.8
                               text: Tr.t("Your laptop runs on its battery, so Windows holds its power back. Plug it in for a real result.") }
                    }

                    // the warning before the start
                    Rectangle {
                        objectName: "coolWarning"
                        visible: !page.running && !page.warned && page.can(page.kind)
                        width: parent.width; height: visible ? warnCol.height + 28 : 0; radius: 12
                        color: Tokens.tint(Tokens.orange, 0.12); border.width: 1; border.color: Tokens.tint(Tokens.orange, 0.4)
                        Column {
                            id: warnCol
                            x: 14; y: 14; width: parent.width - 28; spacing: 10
                            Text { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.4; font.weight: Font.DemiBold
                                   text: Tr.t("Before you start") }
                            Text { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8; lineHeight: 1.15
                                   text: Tr.t("Your PC will get warm and the fans loud - that is the point. Plug a laptop in, close games and heavy programs, and keep the air vents free. The test stops by itself at 95 °C (processor) or 90 °C (graphics card), and you can stop it any time. It never changes a fan, clock or power setting. The graphics card's test draws in a small window at the bottom of the screen.") }
                            Pill { objectName: "coolAccept"; primary: true; small: true; label: Tr.t("I understand"); onClicked: page.warned = true }
                        }
                    }
                    // name + start
                    Row {
                        visible: !page.running && page.warned && page.can(page.kind)
                        spacing: 10
                        Rectangle {
                            width: 260; height: 36; radius: 10; color: Tokens.well; border.width: 1; border.color: Tokens.line
                            TextInput {
                                id: nameIn
                                objectName: "coolName"
                                x: 10; width: parent.width - 20; anchors.verticalCenter: parent.verticalCenter
                                color: Tokens.text; selectionColor: Tokens.accentA(0.4); maximumLength: 40; clip: true
                                font.family: Tokens.font; font.pixelSize: 14
                                transform: Scale { origin.x: nameIn.width / 2; xScale: Tr.rtl ? -1 : 1 }
                                horizontalAlignment: Tr.rtl ? TextInput.AlignRight : TextInput.AlignLeft
                                Text { visible: nameIn.text === "" && !nameIn.activeFocus; anchors.fill: parent; verticalAlignment: Text.AlignVCenter
                                       horizontalAlignment: Tr.rtl ? Text.AlignRight : Text.AlignLeft
                                       // 1.41.0 fix: no flip of its own - the field around it is already flipped back
                                       // (two flips drew the Persian hint mirrored)
                                       text: Tr.t("Name, e.g. Before cleaning"); color: Tokens.dim; font: nameIn.font }
                            }
                        }
                        Pill { objectName: "coolStart"; primary: true; icon: "play"; label: Tr.t("Start the test")
                               onClicked: { tools.coolingStart(nameIn.text, page.kind); flick.contentY = 0 } }
                    }

                    // ---- while it runs
                    Column {
                        visible: page.running
                        width: parent.width; spacing: 16
                        Row {
                            width: parent.width; spacing: 18
                            Item {                       // the time left, in a ring
                                width: 176; height: 176
                                Ring { anchors.fill: parent; thick: 12; value: page.secs / (page.d.total || 300); color: Tokens.accent }
                                Column { anchors.centerIn: parent; spacing: 0
                                    Text { anchors.horizontalCenter: parent.horizontalCenter; text: page.clock((page.d.total || 300) - page.secs)
                                           color: Tokens.text; font.family: Tokens.fontDisplay; font.pixelSize: 34; font.weight: Font.Bold }
                                    Text { anchors.horizontalCenter: parent.horizontalCenter; text: Tr.t("left"); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.6 } }
                            }
                            Row {                        // each loaded part, live
                                width: parent.width - 194; spacing: 12
                                // both parts side by side; the one not under load is drawn lighter (it warms up too)
                                LivePart { width: (parent.width - 12) / 2; opacity: page.cpuOn ? 1 : 0.6
                                           title: Tr.t("Processor") + (page.cpuOn ? "" : "  ·  " + Tr.t("not under load")); sub: page.d.cpu_name || ""; tone: Tokens.cpu
                                           temp: page.lv.c_temp; hot: page.lv.c_hot; pow: page.lv.c_pow; clk: page.lv.c_clk; fall: page.lv.c_fall; use: page.lv.c_use }
                                LivePart { width: (parent.width - 12) / 2; opacity: page.gpuOn ? 1 : 0.6
                                           title: Tr.t("Graphics card") + (page.gpuOn ? "" : "  ·  " + Tr.t("not under load")); sub: page.d.gpu_name || ""; tone: Tokens.gpu
                                           temp: page.lv.g_temp; hot: page.lv.g_hot; pow: page.lv.g_pow; clk: page.lv.g_clk; fall: page.lv.g_fall; use: page.lv.g_use }
                            }
                        }
                        Row {                            // the three phases
                            objectName: "coolPhases"
                            width: parent.width; spacing: 6
                            Repeater {
                                model: [["Warming up", 60], ["Holding the load", 180], ["Last minute", 60]]
                                Column { width: (parent.width - 12) * modelData[1] / 300; spacing: 6
                                    Rectangle { width: parent.width; height: 6; radius: 3; color: Tokens.well
                                        Rectangle { height: 6; radius: 3; color: index === page.phase ? Tokens.accent : Tokens.accentA(0.55)
                                                    width: parent.width * Math.max(0, Math.min(1, (page.secs - [0, 60, 240][index]) / modelData[1])) } }
                                    Text { text: Tr.t(modelData[0]); color: index === page.phase ? Tokens.text : Tokens.dim
                                           font.family: Tokens.font; font.pointSize: 8.4; font.weight: index === page.phase ? Font.DemiBold : Font.Normal } }
                            }
                        }
                        Text { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9
                               text: Tr.t(["Temperatures climb fast in the first minute - that is normal.",
                                           "Now it shows whether your cooling keeps up and the speed holds.",
                                           "The last minute counts for the score."][page.phase]) }
                        Item {
                            width: parent.width; height: 196
                            Row { anchors.right: parent.right; spacing: 14; z: 1
                                  Repeater { model: [[page.cpuOn, Tokens.cpu, "Processor"], [page.gpuOn, Tokens.gpu, "Graphics card"]]
                                             Row { visible: modelData[0]; spacing: 6
                                                   Rectangle { width: 10; height: 3; radius: 1.5; color: modelData[1]; anchors.verticalCenter: parent.verticalCenter }
                                                   Text { text: Tr.t(modelData[2]); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.2 } } } }
                            PlainChart { y: 24; width: parent.width; height: 168; lo: 20; hi: 100; unit: "°"; minutes: 5
                                         series: page.cpuOn && page.gpuOn ? [page.padded(page.d.line), page.padded(page.d.gline)] : page.cpuOn ? [page.padded(page.d.line)] : [page.padded(page.d.gline)]
                                         colors: page.cpuOn ? [Tokens.cpu, Tokens.gpu] : [Tokens.gpu] }
                        }
                        Row { spacing: 12
                            Pill { objectName: "coolStop"; danger: true; icon: "stop"; label: Tr.t("Stop"); onClicked: tools.coolingStop() }
                            Text { anchors.verticalCenter: parent.verticalCenter; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.4
                                   text: page.known(page.lv.fan) ? Tr.line(Tr.t("Fans") + " " + Math.round(page.lv.fan) + " rpm") : "" } }
                    }
                }
            }

            Card {                                       // ---- the result
                objectName: "coolResult"
                visible: !page.running && page.res !== null
                width: parent.width; height: visible ? resCol.height + 40 : 0
                Column {
                    id: resCol
                    x: 22; y: 20; width: parent.width - 44; spacing: 14
                    Row {
                        spacing: 18
                        Repeater {                       // a score ring for each loaded part
                            model: page.res ? [[page.res.kind !== "gpu", page.res.kind === "gpu" ? null : (page.res.cpu_score !== undefined ? page.res.cpu_score : page.res.score), "Processor"],
                                               [page.res.kind === "gpu" || page.res.kind === "both", page.res.gpu_score, "Graphics card"]] : []
                            Column {
                                visible: modelData[0]; spacing: 6
                                Item { width: 104; height: 104; anchors.horizontalCenter: parent.horizontalCenter
                                    Ring { anchors.fill: parent; thick: 9; value: page.known(modelData[1]) ? modelData[1] / 100 : 0; color: page.scoreColor(modelData[1]) }
                                    Text { anchors.centerIn: parent; text: page.known(modelData[1]) ? modelData[1] : "—"; color: page.scoreColor(modelData[1])
                                           font.family: Tokens.fontDisplay; font.pixelSize: 32; font.weight: Font.Bold } }
                                Text { anchors.horizontalCenter: parent.horizontalCenter; text: Tr.t(modelData[2]); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.6 }
                            }
                        }
                        Column { anchors.verticalCenter: parent.verticalCenter; spacing: 4; width: resCol.width - 300
                            Text { width: parent.width; wrapMode: Text.WordWrap; text: Tr.t(page.d.title || ""); color: Tokens.text; font.family: Tokens.font; font.pointSize: 12; font.weight: Font.DemiBold }
                            Text { width: parent.width; wrapMode: Text.WordWrap; text: Tr.t(page.d.text || ""); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9 }
                            Text { text: page.res ? Tr.line(page.res.name + "  ·  " + page.kindName(page.res.kind || "cpu")) : ""; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.4 } }
                    }
                    Rectangle {                          // against the last test of the same kind (by itself)
                        objectName: "coolVsLast"
                        visible: !!page.d.vs
                        width: parent.width; height: visible ? vsCol.height + 24 : 0; radius: 12; color: Tokens.accentA(0.07); border.width: 1; border.color: Tokens.accentA(0.3)
                        Column { id: vsCol; x: 14; y: 12; width: parent.width - 28; spacing: 8
                            Text { text: page.d.prev ? Tr.line(Tr.t("Against your last test") + " (" + page.d.prev.name + ")") : ""; color: Tokens.text
                                   font.family: Tokens.font; font.pointSize: 9.2; font.weight: Font.DemiBold }
                            Flow { width: parent.width; spacing: 22
                                Repeater {
                                    model: page.d.vs ? [["Score", page.d.vs.score, "", 1], ["Processor, last minute", page.d.vs.cpu_end, " °C", -1],
                                                        ["Graphics card, last minute", page.d.vs.gpu_end, " °C", -1], ["Processor speed at the end", page.d.vs.clk_end, " MHz", 1],
                                                        ["Graphics speed at the end", page.d.vs.gclk_end, " MHz", 1]].filter(function (x) { return page.known(x[1]) }) : []
                                    Column { spacing: 2
                                        Text { text: Tr.t(modelData[0]); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.2 }
                                        Text { text: page.sgn(modelData[1], modelData[2]); font.family: Tokens.font; font.pointSize: 10.4; font.weight: Font.Bold
                                               color: Math.abs(modelData[1]) < 1 ? Tokens.text : modelData[1] * modelData[3] > 0 ? Tokens.good : Tokens.warn } } } } }
                    }
                    Grid {                               // the numbers of each part
                        width: parent.width; columns: 5; columnSpacing: 18; rowSpacing: 12
                        Repeater {
                            model: !page.res ? [] : [].concat(
                                page.res.kind !== "gpu" ? [["Processor, hottest", page.deg(page.res.cpu_max)], ["Last minute", page.deg(page.res.cpu_end)],
                                                           ["Speed at the start", page.mhz(page.res.clk_start)], ["Speed at the end", page.mhz(page.res.clk_end)],
                                                           ["Power", page.watt(page.res.pow_avg)]] : [],
                                page.res.kind === "gpu" || page.res.kind === "both" ? [["Graphics card, hottest", page.deg(page.res.gpu_max)], ["Last minute", page.deg(page.res.gpu_end)],
                                                           ["Speed at the start", page.mhz(page.res.gclk_start)], ["Speed at the end", page.mhz(page.res.gclk_end)],
                                                           ["Power", page.watt(page.res.gpow_avg)]] : [])
                            Column { width: (resCol.width - 72) / 5; spacing: 2
                                Text { width: parent.width; elide: Text.ElideRight; text: Tr.t(modelData[0]); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.2 }
                                Text { text: modelData[1]; color: Tokens.text; font.family: Tokens.font; font.pointSize: 10.4; font.weight: Font.Bold } }
                        }
                    }
                    PlainChart { visible: (page.d.line || []).length > 1; width: parent.width; height: visible ? 150 : 0; lo: 20; hi: 100; unit: "°"; minutes: 5
                                 series: page.cpuOn && page.gpuOn ? [page.padded(page.d.line), page.padded(page.d.gline)] : page.cpuOn ? [page.padded(page.d.line)] : [page.padded(page.d.gline)]; colors: page.cpuOn ? [Tokens.cpu, Tokens.gpu] : [Tokens.gpu] }
                    Text { visible: !!(page.res && page.known(page.res.score)); width: parent.width; wrapMode: Text.WordWrap
                           color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.2
                           text: Tr.t("The score is a simple scale from what was measured: the temperature in the last minute and how much the speed fell. 100 = the processor stayed under 70 °C (the graphics card under 75 °C) and kept its speed.") }
                }
            }

            Card {                                       // ---- saved results, compare two
                visible: (page.d.saved || []).length > 0
                width: parent.width; height: visible ? savedCol.height + 40 : 0
                Column {
                    id: savedCol
                    x: 22; y: 20; width: parent.width - 44; spacing: 10
                    Item { width: parent.width; height: 30
                           Text { anchors.verticalCenter: parent.verticalCenter; text: Tr.t("Saved tests"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 10.3; font.weight: Font.DemiBold }
                           Pill { objectName: "coolSelect"; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; small: true
                                  label: page.selecting ? Tr.t("Cancel") : Tr.t("Select")
                                  onClicked: { if (page.selecting) page.endSelect(); else { page.selecting = true; page.pickA = null; page.pickB = null } } } }
                    Text { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.4
                           text: page.selecting ? Tr.t("Pick the tests to delete.") : Tr.t("Pick two to compare them (for example before and after cleaning).") }
                    Repeater {
                        model: page.d.saved || []
                        Rectangle {
                            readonly property bool on: page.selecting ? !!page.picked[modelData.when] : (modelData.when === page.pickA || modelData.when === page.pickB)
                            readonly property real dx: page.selecting ? 30 : 0
                            width: savedCol.width; height: 48; radius: 10
                            color: on ? Tokens.accentA(0.12) : Tokens.well; border.width: on ? 1 : 0; border.color: Tokens.accent
                            Check { visible: page.selecting; x: 12; anchors.verticalCenter: parent.verticalCenter; checked: parent.on }
                            Rectangle { x: 14 + parent.dx; anchors.verticalCenter: parent.verticalCenter; width: kindT.implicitWidth + 14; height: 20; radius: 6
                                        color: Tokens.tint(modelData.kind === "gpu" ? Tokens.gpu : modelData.kind === "both" ? Tokens.orange : Tokens.cpu, 0.16)
                                        Text { id: kindT; anchors.centerIn: parent; text: page.kindName(modelData.kind || "cpu"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 7.6; font.weight: Font.DemiBold } }
                            Text { x: 14 + parent.dx + kindT.implicitWidth + 26; anchors.verticalCenter: parent.verticalCenter; text: modelData.name; color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.6; font.weight: Font.DemiBold }
                            Text { x: 330 + parent.dx; anchors.verticalCenter: parent.verticalCenter; text: Tr.line(modelData.date || ""); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.6 }
                            Text { anchors.right: parent.right; anchors.rightMargin: 14; anchors.verticalCenter: parent.verticalCenter
                                   text: (page.known(modelData.score) ? Tr.t("Score") + " " + modelData.score + "  ·  " : "")
                                         + (modelData.kind === "gpu" ? page.deg(modelData.gpu_end) : page.deg(modelData.cpu_end))
                                   color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.4; font.weight: Font.Bold }
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                        onClicked: { var w = modelData.when
                                                     if (page.selecting) { page.togglePick(w); return }
                                                     if (w === page.pickA) page.pickA = null
                                                     else if (w === page.pickB) page.pickB = null
                                                     else if (page.pickA === null) page.pickA = w
                                                     else page.pickB = w } }
                        }
                    }
                    Item {                               // delete what was picked
                        id: delBar
                        visible: page.selecting
                        width: parent.width; height: 30
                        readonly property int n: page.pickedList().length
                        Text { x: 4; anchors.verticalCenter: parent.verticalCenter; color: Tokens.sub; font.family: Tokens.font; visible: !delBtn.asking
                               font.pointSize: 8.8; text: Tr.line(delBar.n + Tr.t(" test(s) picked")) }
                        ConfirmButton { id: delBtn; objectName: "coolDelete"; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                                        danger: true; small: true; icon: "trash"; ready: delBar.n > 0; label: Tr.t("Delete")
                                        question: Tr.line(Tr.t("Delete ") + delBar.n + Tr.t(" test(s)?"))
                                        onConfirmed: { tools.coolingDeleteMany(page.pickedList()); page.endSelect() } }
                    }
                    Rectangle {
                        objectName: "coolCompare"
                        visible: !page.selecting && page.pickA !== null && page.pickB !== null
                        width: parent.width; height: visible ? cmpRow.height + 24 : 0; radius: 10; color: Tokens.tint(Tokens.accent, 0.08)
                        Flow { id: cmpRow; x: 14; y: 12; width: parent.width - 28; spacing: 22
                               Repeater { model: [["Score", page.sgn(page.cmp.score, "")], ["Processor, last minute", page.sgn(page.cmp.cpu_end, " °C")],
                                                  ["Graphics card, last minute", page.sgn(page.cmp.gpu_end, " °C")],
                                                  ["Processor speed at the end", page.sgn(page.cmp.clk_end, " MHz")], ["Graphics speed at the end", page.sgn(page.cmp.gclk_end, " MHz")]]
                                          Column { spacing: 2
                                                   Text { text: Tr.t(modelData[0]); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.2 }
                                                   Text { text: modelData[1]; color: Tokens.text; font.family: Tokens.font; font.pointSize: 10.4; font.weight: Font.Bold } } } }
                    }
                }
            }
        }
    }
}
