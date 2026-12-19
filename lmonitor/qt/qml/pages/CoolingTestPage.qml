import QtQuick
import Lmonitor
import "../components"

// Tools > Cooling test (1.41.0, engine/coolingtest.py): five minutes of full load on the processor,
// then how hot it got, whether its speed held, a score and a verdict. Named results can be compared
// ("before cleaning" / "after"). A warning comes first; it stops at 95 °C (processor) / 87 °C
// (graphics card) or on any error. It only reads: no fan, clock or power setting is touched.
Item {
    id: page
    readonly property var d: tools.cooling
    readonly property bool running: d.state === "running"
    readonly property var res: d.result || null
    property bool warned: false                  // the warning was read and accepted
    property var pickA: null                     // two saved tests to compare (their "when")
    property var pickB: null
    property bool selecting: false               // "Select" mode: pick saved tests to delete (like Sessions)
    property var picked: ({})                    // "when" -> true
    function togglePick(w) { var o = Object.assign({}, picked); if (o[w]) delete o[w]; else o[w] = true; picked = o }
    function pickedList() { return Object.keys(picked).map(function (x) { return parseFloat(x) }) }
    function endSelect() { selecting = false; picked = ({}) }
    function deg(v) { return v === null || v === undefined ? "—" : Math.round(v) + " °C" }
    function mhz(v) { return v === null || v === undefined ? "—" : Math.round(v) + " MHz" }
    function sgn(v, u) { return v === null || v === undefined ? "—" : (v > 0 ? "+" : "") + Math.round(v) + u }
    function clock(s) { s = Math.max(0, Math.round(s)); return Math.floor(s / 60) + ":" + ("0" + s % 60).slice(-2) }
    readonly property var cmp: pickA !== null && pickB !== null ? tools.coolingCompare(pickA, pickB) : ({})

    Flickable {
        anchors.fill: parent
        contentWidth: width; contentHeight: body.height + 32
        boundsBehavior: Flickable.StopAtBounds
        Column {
            id: body; width: parent.width; spacing: 18

            Card {                                       // ---- start / running / result
                width: parent.width; height: main.height + 40
                Column {
                    id: main
                    x: 22; y: 20; width: parent.width - 44; spacing: 14
                    Row { spacing: 10
                          Icon { name: "thermo"; size: 22; color: Tokens.accent; anchors.verticalCenter: parent.verticalCenter }
                          Text { text: Tr.t("5-minute cooling test"); color: Tokens.text; font.family: Tokens.font; font.pixelSize: 20; font.bold: true
                                 anchors.verticalCenter: parent.verticalCenter } }
                    Text { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.2; lineHeight: 1.15
                           text: Tr.t("Keeps every processor core busy for five minutes and watches the temperature, the speed, the power and the fans. Run it before and after cleaning to see the difference.") }

                    // not possible without the processor's temperature
                    Text { visible: !page.running && page.d.has_temp === false; width: parent.width; wrapMode: Text.WordWrap
                           color: Tokens.orange; font.family: Tokens.font; font.pointSize: 9
                           text: Tr.t("Lmonitor needs the processor's temperature for this test: run it as administrator (with the PawnIO driver).") }

                    // the warning before the start
                    Rectangle {
                        objectName: "coolWarning"
                        visible: !page.running && !page.warned && page.d.has_temp !== false
                        width: parent.width; height: warnCol.height + 28; radius: 12
                        color: Tokens.tint(Tokens.orange, 0.12); border.width: 1; border.color: Tokens.tint(Tokens.orange, 0.4)
                        Column {
                            id: warnCol
                            x: 14; y: 14; width: parent.width - 28; spacing: 10
                            Text { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.4; font.weight: Font.DemiBold
                                   text: Tr.t("Before you start") }
                            Text { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8; lineHeight: 1.15
                                   text: Tr.t("Your PC will get warm and the fans loud - that is the point. Plug a laptop in, close games and heavy programs, and keep the air vents free. The test stops by itself at 95 °C (processor) or 87 °C (graphics card), and you can stop it any time. It never changes a fan, clock or power setting. The graphics card is not loaded: this tests the processor's cooling.") }
                            Pill { objectName: "coolAccept"; primary: true; small: true; label: Tr.t("I understand"); onClicked: page.warned = true }
                        }
                    }
                    // name + start
                    Row {
                        visible: !page.running && page.warned && page.d.has_temp !== false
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
                        Pill { objectName: "coolStart"; primary: true; icon: "play"; label: Tr.t("Start the test"); onClicked: tools.coolingStart(nameIn.text) }
                    }

                    // while it runs
                    Column {
                        visible: page.running
                        width: parent.width; spacing: 12
                        Row { spacing: 14
                              Text { text: page.clock(page.d.secs) + " / " + page.clock(page.d.total); color: Tokens.text; font.family: Tokens.fontDisplay
                                     font.pixelSize: 28; font.weight: Font.Bold; anchors.verticalCenter: parent.verticalCenter }
                              Pill { objectName: "coolStop"; danger: true; icon: "stop"; label: Tr.t("Stop"); anchors.verticalCenter: parent.verticalCenter; onClicked: tools.coolingStop() } }
                        Rectangle { width: parent.width; height: 8; radius: 4; color: Tokens.well
                                    Rectangle { height: 8; radius: 4; color: Tokens.accent; width: parent.width * Math.min(1, (page.d.secs || 0) / (page.d.total || 300)) } }
                        Flow { width: parent.width; spacing: 10
                               Repeater { model: [["Processor", page.deg(page.d.live ? page.d.live.c_temp : null)], ["Speed", page.mhz(page.d.live ? page.d.live.c_clk : null)],
                                                  ["Power", page.d.live && page.d.live.c_pow !== null ? Math.round(page.d.live.c_pow) + " W" : "—"],
                                                  ["Load", page.d.live && page.d.live.c_use !== null ? Math.round(page.d.live.c_use) + "%" : "—"],
                                                  ["Fans", page.d.live && page.d.live.fan !== null ? Math.round(page.d.live.fan) + " rpm" : "—"],
                                                  ["Graphics card", page.deg(page.d.live ? page.d.live.g_temp : null)]]
                                          Rectangle { width: 150; height: 58; radius: 12; color: Tokens.well
                                                      Text { x: 12; y: 8; text: Tr.t(modelData[0]); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.2 }
                                                      Text { x: 12; y: 26; text: modelData[1]; color: Tokens.text; font.family: Tokens.font; font.pointSize: 11; font.weight: Font.Bold } } } }
                        PlainChart { width: parent.width; height: 150; series: [page.d.line || []]; colors: [Tokens.orange]; unit: "°C"; minutes: 5 }
                    }

                    // the result
                    Rectangle {
                        objectName: "coolResult"
                        visible: !page.running && page.res !== null
                        width: parent.width; height: visible ? resCol.height + 28 : 0; radius: 12; color: Tokens.well
                        Column {
                            id: resCol
                            x: 16; y: 14; width: parent.width - 32; spacing: 8
                            Row { spacing: 14
                                  Text { visible: page.res && page.res.score !== null && page.res.score !== undefined
                                         text: page.res ? String(page.res.score) : ""; color: Tokens.accent; font.family: Tokens.fontDisplay; font.pixelSize: 40; font.weight: Font.Bold }
                                  Column { anchors.verticalCenter: parent.verticalCenter; spacing: 2
                                           Text { text: Tr.t(page.d.title || ""); color: Tokens.text; font.family: Tokens.font; font.pointSize: 11; font.weight: Font.DemiBold }
                                           Text { text: page.res ? page.res.name : ""; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.6 } } }
                            Text { width: parent.width; wrapMode: Text.WordWrap; text: Tr.t(page.d.text || ""); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9 }
                            Flow { width: parent.width; spacing: 18
                                   Repeater { model: page.res ? [["Hottest", page.deg(page.res.cpu_max)], ["Last minute", page.deg(page.res.cpu_end)],
                                                                 ["Speed at the start", page.mhz(page.res.clk_start)], ["Speed at the end", page.mhz(page.res.clk_end)],
                                                                 ["Fans, fastest", page.res.fan_max ? Math.round(page.res.fan_max) + " rpm" : "—"]] : []
                                              Column { spacing: 2
                                                       Text { text: Tr.t(modelData[0]); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.2 }
                                                       Text { text: modelData[1]; color: Tokens.text; font.family: Tokens.font; font.pointSize: 10; font.weight: Font.Bold } } } }
                            Text { visible: !!(page.res && page.res.score !== null && page.res.score !== undefined); width: parent.width; wrapMode: Text.WordWrap
                                   color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.2
                                   text: Tr.t("The score is a simple scale from what was measured: the temperature in the last minute and how much the speed fell. 100 = it stayed under 70 °C and kept its speed.") }
                        }
                    }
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
                            Text { x: 14 + parent.dx; anchors.verticalCenter: parent.verticalCenter; text: modelData.name; color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.6; font.weight: Font.DemiBold }
                            Text { x: 220 + parent.dx; anchors.verticalCenter: parent.verticalCenter; text: Tr.line(modelData.date || ""); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.6 }
                            Text { anchors.right: parent.right; anchors.rightMargin: 14; anchors.verticalCenter: parent.verticalCenter
                                   text: (modelData.score !== null && modelData.score !== undefined ? Tr.t("Score") + " " + modelData.score + "  ·  " : "") + page.deg(modelData.cpu_end)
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
                               Repeater { model: [["Last minute", page.sgn(page.cmp.cpu_end, " °C")], ["Hottest", page.sgn(page.cmp.cpu_max, " °C")],
                                                  ["Speed at the end", page.sgn(page.cmp.clk_end, " MHz")], ["Score", page.sgn(page.cmp.score, "")]]
                                          Column { spacing: 2
                                                   Text { text: Tr.t(modelData[0]); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.2 }
                                                   Text { text: modelData[1]; color: Tokens.text; font.family: Tokens.font; font.pointSize: 10.4; font.weight: Font.Bold } } } }
                    }
                }
            }
        }
    }
}
