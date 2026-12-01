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

    PageHeader { id: head; width: parent.width; kicker: Tr.t("Read-only checks - nothing is changed"); title: Tr.t("PC check") }
    ResultBanner { id: banner; y: head.height + 8; width: parent.width
                   result: page.d.last; onDismissed: tools.repDismiss() }

    Flickable {
        id: flick
        y: head.height + 8 + (banner.visible ? banner.height + page.g : 0)
        width: parent.width; height: parent.height - y
        contentHeight: col.height; clip: true; boundsBehavior: Flickable.StopAtBounds
        Column {
            id: col
            width: flick.width; spacing: page.g

            // ---- 1. right now
            Card {
                id: now
                width: parent.width; height: nowCol.height + 40
                Column {
                    id: nowCol
                    x: 22; y: 20; width: parent.width - 44; spacing: 12
                    Item {
                        width: parent.width; height: Math.max(nowTitle.height, nowBtn.height)
                        Column {
                            id: nowTitle; width: parent.width - nowBtn.width - 16; spacing: 4
                            Text { text: Tr.t("Is something slowing your PC right now?"); color: Tokens.text
                                   font.family: Tokens.font; font.pixelSize: 16; font.bold: true }
                            Text { width: parent.width; wrapMode: Text.Wrap; color: Tokens.dim
                                   font.family: Tokens.font; font.pixelSize: Tokens.fsSmall
                                   text: Tr.t("Lmonitor watches your PC for a few seconds: which programs keep the processor, memory and drives busy, Windows' own background work, heat limits and the power state.") }
                        }
                        Pill { id: nowBtn; anchors.right: parent.right; primary: true
                               label: page.slow.busy ? Tr.t("Watching…") : page.slow.has ? Tr.t("Check again") : Tr.t("Check now")
                               onClicked: if (!page.slow.busy) tools.slowCheck() }
                    }
                    // the numbers it measured
                    Flow {
                        visible: page.slow.has === true && !page.slow.busy
                        width: parent.width; spacing: 8
                        Repeater {
                            model: page.slow.summary || []
                            Rectangle {
                                height: 30; width: chip.implicitWidth + 22; radius: 8; color: Tokens.raised
                                Text { id: chip; anchors.centerIn: parent; color: Tokens.sub; font.family: Tokens.font; font.pixelSize: Tokens.fsSmall
                                       text: Tr.line(Tr.t(modelData[0]) + "  " + modelData[1]) }
                            }
                        }
                    }
                    Text {
                        visible: page.slow.busy === true
                        color: Tokens.sub; font.family: Tokens.font; font.pixelSize: Tokens.fsBody
                        text: Tr.t("Measuring - keep using the PC as you were.")
                    }
                    Row {
                        visible: page.slow.has === true && !page.slow.busy && page.slow.ok === true
                        spacing: 10
                        Rectangle { width: 10; height: 10; radius: 5; color: Tokens.accent; anchors.verticalCenter: parent.verticalCenter }
                        Text { color: Tokens.text; font.family: Tokens.font; font.pixelSize: Tokens.fsBody; font.bold: true
                               text: Tr.t("Nothing is slowing your PC right now.") }
                    }
                    Text {
                        visible: page.slow.error === true && !page.slow.busy
                        color: Tokens.warn; font.family: Tokens.font; font.pixelSize: Tokens.fsBody
                        text: Tr.t("The check could not finish. Try again in a moment.")
                    }
                    Repeater {
                        model: page.slow.busy ? [] : (page.slow.findings || [])
                        Finding {
                            width: nowCol.width
                            sev: modelData.sev; title: modelData.title; explain: modelData.explain; fix: modelData.fix
                            items: modelData.items || []; first: index === 0
                        }
                    }
                }
            }

            // ---- 2. the full scan
            Row {
                width: parent.width; spacing: page.g
                Card {                                               // score
                    width: 300; height: 210; tint: true
                    Text { x: 22; y: 18; text: Tr.t("Health score"); color: Tokens.sub; font.family: Tokens.font; font.pixelSize: Tokens.fsBody }
                    Text { x: 22; y: 42; text: page.hasScore ? page.d.score : "--"
                           color: Tokens.text; font.family: Tokens.font; font.pixelSize: 60; font.bold: true }
                    Text { x: 22; y: 122; width: parent.width - 44; wrapMode: Text.Wrap; color: Tokens.dim
                           text: page.hasScore
                                 ? Tr.line(Tr.t("out of 100 - ") + page.d.covered + Tr.t(" of ") + page.d.total + Tr.t(" checks answered"))
                                 : Tr.t("Press Scan PC. The scan only reads - it changes nothing.")
                           font.family: Tokens.font; font.pixelSize: Tokens.fsSmall }
                }
                Card {
                    width: parent.width - 300 - page.g; height: 210
                    Text { x: 22; y: 18; text: Tr.t("Full scan"); color: Tokens.text; font.family: Tokens.font; font.pixelSize: 16; font.bold: true }
                    Text { x: 22; y: 42; width: parent.width - 44; wrapMode: Text.Wrap; color: Tokens.dim
                           font.family: Tokens.font; font.pixelSize: Tokens.fsSmall
                           text: Tr.t("Windows' error records, drivers, drives, power settings, startup programs and more. About a minute.") }
                    Row {
                        x: 22; y: 80; spacing: 28
                        Repeater {
                            model: [[Tr.t("Last scan"), page.d.built && page.d.scan_time ? page.d.scan_time : Tr.t("none yet"), Tokens.text],
                                    [Tr.t("Needs attention"), page.d.built ? String(page.d.issues) : "--", page.d.issues > 0 ? Tokens.warn : Tokens.text],
                                    [Tr.t("Good to know"), page.d.built ? String(page.d.info_count || 0) : "--", Tokens.text],
                                    [Tr.t("Fine"), page.d.built ? String(page.d.ok_count) : "--", Tokens.text]]
                            Column { spacing: 2
                                Text { text: modelData[0]; color: Tokens.dim; font.family: Tokens.font; font.pixelSize: Tokens.fsSmall }
                                Text { text: modelData[1]; color: modelData[2]; font.family: Tokens.font; font.pixelSize: 17; font.bold: true } }
                        }
                    }
                    Text { x: 22; y: 132; color: Tokens.dim; font.family: Tokens.font; font.pixelSize: Tokens.fsSmall
                           visible: page.scanning; text: Tr.t(tools.diag && tools.diag.progress ? tools.diag.progress : "Working…") }
                    Row { x: 22; y: parent.height - 56; spacing: 10
                        Pill { primary: true; label: page.scanning ? Tr.t("Scanning…") : Tr.t("Scan PC"); onClicked: if (!page.scanning) tools.repScan() }
                        Pill { label: Tr.t("Save HTML report"); enabled: page.d.built === true; opacity: enabled ? 1 : 0.5
                               onClicked: if (!page.busy) tools.repSave("html") }
                        Pill { label: Tr.t("Save JSON"); enabled: page.d.built === true; opacity: enabled ? 1 : 0.5
                               onClicked: if (!page.busy) tools.repSave("json") }
                        Pill { label: Tr.t("Open folder"); onClicked: tools.repOpen() }
                    }
                }
            }

            // ---- what the scan found: what to look at first, then what is good to know
            Card {
                width: parent.width; height: found.height + 40
                Column {
                    id: found
                    x: 22; y: 18; width: parent.width - 44; spacing: 12
                    Text { text: Tr.t("What the scan found"); color: Tokens.text; font.family: Tokens.font; font.pixelSize: 16; font.bold: true }
                    Text { visible: page.all.length === 0; color: Tokens.dim; font.family: Tokens.font; font.pixelSize: Tokens.fsBody
                           text: page.scanning ? Tr.t("Scanning…") : Tr.t("Nothing to show yet. Press Scan PC.") }
                    Row {
                        visible: page.all.length > 0 && page.needs.length === 0
                        spacing: 10
                        Rectangle { width: 10; height: 10; radius: 5; color: Tokens.accent; anchors.verticalCenter: parent.verticalCenter }
                        Text { color: Tokens.text; font.family: Tokens.font; font.pixelSize: Tokens.fsBody; font.bold: true
                               text: Tr.t("Nothing needs your attention.") }
                    }
                    Text { visible: page.needs.length > 0; text: Tr.t("Needs attention"); color: Tokens.warn
                           font.family: Tokens.font; font.pixelSize: Tokens.fsSmall; font.bold: true }
                    Repeater {
                        model: page.needs
                        Finding { width: found.width; sev: modelData.sev; title: modelData.title; explain: modelData.explain
                                  fix: modelData.fix; items: modelData.evidence; area: modelData.area
                                  openText: modelData.open_text; openTarget: modelData.open; first: index === 0 }
                    }
                    Text { visible: page.info.length > 0; text: Tr.t("Good to know"); color: Tokens.info
                           font.family: Tokens.font; font.pixelSize: Tokens.fsSmall; font.bold: true }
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

    // one finding: a dot in its severity's color, the title, the evidence, why it matters and what to do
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
            Text { text: Tr.t(parent.parent.title); color: Tokens.text; font.family: Tokens.font; font.pixelSize: 14; font.bold: true }
            Text { visible: parent.parent.area !== ""; text: Tr.t(parent.parent.area); color: Tokens.dim
                   font.family: Tokens.font; font.pixelSize: Tokens.fsSmall; anchors.verticalCenter: parent.verticalCenter }
        }
        Repeater { model: parent.items
            Text { width: parent.width; wrapMode: Text.Wrap; color: Tokens.sub; font.family: Tokens.font; font.pixelSize: Tokens.fsSmall
                   text: "•  " + (Array.isArray(modelData) ? Tr.line(Tr.t(modelData[0]) + "   " + modelData[1]) : Tr.t(modelData)) } }
        Text { width: parent.width; wrapMode: Text.Wrap; text: Tr.t(parent.explain); color: Tokens.sub
               font.family: Tokens.font; font.pixelSize: Tokens.fsBody }
        Text { visible: parent.sev !== "ok" && parent.fix !== ""; width: parent.width; wrapMode: Text.Wrap
               text: Tr.t(parent.fix); color: Tokens.text; font.family: Tokens.font; font.pixelSize: Tokens.fsBody }
        Pill { visible: parent.openText !== ""; label: Tr.t(parent.openText); onClicked: tools.diagOpen(parent.openTarget) }
    }
}
