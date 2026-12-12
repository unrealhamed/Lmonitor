import QtQuick
import Lmonitor
import "../components"

// PC check (1.29.0): two questions, both answered by reading only - nothing is changed.
//  1. "Is something slowing my PC right now?" - a few seconds of watching: busy programs,
//     Windows' background work, heat limits, power (engine.SlowdownCheck).
//  2. "Is this PC set up and running well?" - the full scan (Windows' records, drivers, drives,
//     power, startup...) with a health score; "Needs attention" and "Good to know" apart.
// The report of the scan can be saved as HTML / JSON; Windows user names are hidden in it.
Item {
    id: page
    readonly property var d: tools.reports
    readonly property var slow: d.slow || ({})
    readonly property bool busy: d.busy === true
    readonly property bool scanning: busy || (tools.diag && tools.diag.running === true)
    readonly property bool hasScore: d.built === true && d.score !== null && d.score !== undefined
    readonly property int g: Tokens.gap
    readonly property var all: (tools.diag && tools.diag.issues) ? tools.diag.issues : []
    readonly property var needs: all.filter(function (i) { return i.sev === "warn" || i.sev === "notice" || i.sev === "unknown" })
    readonly property var info: all.filter(function (i) { return i.sev === "info" })

    Flickable {
        id: flick
        anchors.fill: parent
        contentHeight: col.height + 32; boundsBehavior: Flickable.StopAtBounds
        Column {
            id: col
            width: flick.width; spacing: 14
            ResultBanner { id: banner; width: parent.width; result: page.d.last; onDismissed: tools.repDismiss() }
            Row {
                width: parent.width; spacing: 14
                readonly property real w: (width - 14) / 2
                Card {                                      // ---- is something slowing the PC right now
                    width: parent.w; height: nowCol.height + 34
                    Column {
                        id: nowCol
                        x: 18; y: 17; width: parent.width - 36; spacing: 10
                        Row { spacing: 8
                              Icon { name: "motion"; color: Tokens.text; anchors.verticalCenter: parent.verticalCenter }
                              Text { text: Tr.t("Is something slowing your PC right now?"); color: Tokens.text
                                     font.family: Tokens.font; font.pointSize: 10; font.weight: Font.DemiBold } }
                        Text { width: parent.width; wrapMode: Text.Wrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.9; lineHeight: 1.15
                               text: Tr.t("Lmonitor watches your PC for a few seconds: which programs keep the processor, memory and drives busy, Windows' own background work, heat limits and the power state.") }
                        Flow {
                            visible: page.slow.has === true && !page.slow.busy
                            width: parent.width; spacing: 6
                            Repeater {
                                model: page.slow.summary || []
                                Rectangle {
                                    height: 24; width: chip.implicitWidth + 18; radius: 12; color: Tokens.well
                                    Text { id: chip; anchors.centerIn: parent; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.3
                                           text: Tr.line(Tr.t(modelData[0]) + "  " + modelData[1]) }
                                }
                            }
                        }
                        Text { visible: page.slow.busy === true; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.9
                               text: Tr.t("Measuring - keep using the PC as you were.") }
                        Row {
                            visible: page.slow.has === true && !page.slow.busy && page.slow.ok === true
                            spacing: 8
                            Icon { name: "ok"; color: Tokens.good; anchors.verticalCenter: parent.verticalCenter }
                            Text { color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.4; font.weight: Font.DemiBold
                                   text: Tr.t("Nothing is slowing your PC right now.") }
                        }
                        Text { visible: page.slow.error === true && !page.slow.busy; color: Tokens.warn
                               font.family: Tokens.font; font.pointSize: 8.9; text: Tr.t("The check could not finish. Try again in a moment.") }
                        Repeater {
                            model: page.slow.busy ? [] : (page.slow.findings || [])
                            Finding { width: nowCol.width; sev: modelData.sev; title: modelData.title; explain: modelData.explain; fix: modelData.fix
                                      items: modelData.items || []; first: index === 0 }
                        }
                        Item { width: 1; height: 2 }
                        Pill { primary: true
                               label: page.slow.busy ? Tr.t("Watching…") : page.slow.has ? Tr.t("Check again") : Tr.t("Check now")
                               onClicked: if (!page.slow.busy) tools.slowCheck() }
                    }
                }
                Card {                                      // ---- full scan and the health score
                    width: parent.w; height: scanCol.height + 34
                    Column {
                        id: scanCol
                        x: 18; y: 17; width: parent.width - 36; spacing: 12
                        Item { width: parent.width; height: 18
                               Row { spacing: 8
                                     Icon { name: "shield"; color: Tokens.text; anchors.verticalCenter: parent.verticalCenter }
                                     Text { text: Tr.t("Full scan"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 10; font.weight: Font.DemiBold } }
                               Text { anchors.right: parent.right; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.4
                                      text: Tr.line(Tr.t("Last scan: ") + (page.d.built && page.d.scan_time ? page.d.scan_time : Tr.t("none yet"))) } }
                        Item {
                            width: parent.width; height: 96
                            Item {                          // the score ring
                                id: ring; width: 96; height: 96
                                readonly property real f: page.hasScore ? Math.max(0, Math.min(1, page.d.score / 100)) : 0
                                Rectangle { anchors.fill: parent; radius: width / 2; color: "transparent"; border.width: 9; border.color: Tokens.well }
                                Canvas {
                                    anchors.fill: parent; visible: page.hasScore
                                    transform: Scale { origin.x: 48; xScale: Tr.rtl ? -1 : 1 }
                                    property real f: ring.f
                                    property color c: page.d.score >= 80 ? Tokens.good : page.d.score >= 60 ? Tokens.warn : Tokens.danger
                                    onFChanged: requestPaint()
                                    onCChanged: requestPaint()
                                    onPaint: { var x = getContext("2d"); x.reset(); x.lineWidth = 9; x.lineCap = "round"; x.strokeStyle = c
                                               x.beginPath(); x.arc(width / 2, height / 2, width / 2 - 4.5, -Math.PI / 2, -Math.PI / 2 + 2 * Math.PI * f); x.stroke() }
                                }
                                Text { anchors.centerIn: parent; text: page.hasScore ? page.d.score : "–"; color: Tokens.text
                                       font.family: Tokens.fontDisplay; font.pixelSize: page.hasScore ? 25 : 16; font.weight: Font.DemiBold }
                            }
                            Column {
                                x: 114; width: parent.width - x; anchors.verticalCenter: parent.verticalCenter; spacing: 3
                                Text { text: Tr.t("Health score"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.8; font.weight: Font.DemiBold }
                                Text { width: parent.width; wrapMode: Text.Wrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.9; lineHeight: 1.1
                                       text: page.hasScore ? Tr.line(Tr.t("out of 100 - ") + page.d.covered + Tr.t(" of ") + page.d.total + Tr.t(" checks answered"))
                                                           : Tr.t("Windows' error records, drivers, drives, power settings, startup programs and more. About a minute.") }
                                Text { visible: page.hasScore; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.9
                                       text: Tr.line(Tr.t("Needs attention") + " " + page.d.issues + " · " + Tr.t("Good to know") + " " + (page.d.info_count || 0) + " · " + Tr.t("Fine") + " " + page.d.ok_count) }
                                Text { visible: page.scanning; color: Tokens.accent; font.family: Tokens.font; font.pointSize: 8.6
                                       text: Tr.t(tools.diag && tools.diag.progress ? tools.diag.progress : "Working…") }
                            }
                        }
                        Flow { width: parent.width; spacing: 8
                               Pill { primary: true; label: page.scanning ? Tr.t("Scanning…") : Tr.t("Scan PC"); onClicked: if (!page.scanning) tools.repScan() }
                               Pill { visible: page.hasScore; icon: "export"; label: Tr.t("Save report"); onClicked: if (!page.busy) tools.repSave("html") }
                               Pill { visible: page.hasScore; label: "JSON"; onClicked: if (!page.busy) tools.repSave("json") }
                               Pill { visible: page.hasScore; icon: "folder"; label: ""; onClicked: tools.repOpen() } }
                    }
                }
            }

            Card {                                          // ---- what the scan found
                width: parent.width; height: page.all.length === 0 ? 164 : found.height + 36
                Column {                                    // nothing yet: a quiet empty state
                    visible: page.all.length === 0
                    anchors.centerIn: parent; spacing: 6; width: parent.width - 60
                    Icon { anchors.horizontalCenter: parent.horizontalCenter; name: "shield"; size: 34; stroke: 1.3; color: Tokens.dim }
                    Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; color: Tokens.text; font.family: Tokens.font; font.pointSize: 10.3; font.weight: Font.DemiBold
                           text: page.scanning ? Tr.t("Scanning…") : Tr.t("No scan yet") }
                    Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.6
                           text: Tr.t("Press Scan PC. The scan only reads - it changes nothing.") }
                }
                Column {
                    id: found
                    visible: page.all.length > 0
                    x: 18; y: 16; width: parent.width - 36; spacing: 12
                    Text { text: Tr.t("What the scan found"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 10; font.weight: Font.DemiBold }
                    Row {
                        visible: page.all.length > 0 && page.needs.length === 0
                        spacing: 8
                        Icon { name: "ok"; color: Tokens.good; anchors.verticalCenter: parent.verticalCenter }
                        Text { color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.4; font.weight: Font.DemiBold
                               text: Tr.t("Nothing needs your attention.") }
                    }
                    Text { visible: page.needs.length > 0; text: Tr.t("Needs attention"); color: Tokens.warn
                           font.family: Tokens.font; font.pointSize: 8.6; font.weight: Font.DemiBold }
                    Repeater {
                        model: page.needs
                        Finding { width: found.width; sev: modelData.sev; title: modelData.title; explain: modelData.explain
                                  fix: modelData.fix; items: modelData.evidence; area: modelData.area
                                  openText: modelData.open_text; openTarget: modelData.open; first: index === 0 }
                    }
                    Text { visible: page.info.length > 0; text: Tr.t("Good to know"); color: Tokens.accent
                           font.family: Tokens.font; font.pointSize: 8.6; font.weight: Font.DemiBold }
                    Repeater {
                        model: page.info
                        Finding { width: found.width; sev: modelData.sev; title: modelData.title; explain: modelData.explain
                                  fix: modelData.fix; items: modelData.evidence; area: modelData.area
                                  openText: modelData.open_text; openTarget: modelData.open; first: index === 0 }
                    }
                }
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
        Row { spacing: 8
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
