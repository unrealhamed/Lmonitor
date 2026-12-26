import QtQuick
import Lmonitor
import "../components"

// Optimizer (1.40.0): three presets side by side, Windows' game settings and the programs that start
// with Windows as switches, the power plan as one choice. Everything is read from Windows; every
// change is checked after it is made, written to History and can be undone there.
Item {
    id: page
    readonly property Item scroller: flick       // Back returns to the same place (Main.qml)
    readonly property var o: tools.opt
    readonly property bool busy: o.busy === true
    Flickable {
        id: flick
        anchors.fill: parent
        contentWidth: width; contentHeight: body.height + 32
        boundsBehavior: Flickable.StopAtBounds
        Column {
            id: body; width: parent.width; spacing: 22
            ResultBanner { id: banner; width: parent.width; result: page.o.last; onDismissed: tools.optDismiss() }
            Column {
                width: parent.width; spacing: 10
                // read again each time the page opens (tools.setPage); the icon does it now
                SectionTitle { objectName: "optRefresh"; text: "Ready-made choices"; refresh: true; busy: page.busy; onRefreshed: tools.optRefresh(); z: 5 }
                Row {                                        // ---- the presets, side by side
                    id: presets
                    width: parent.width; spacing: 14
                    readonly property int n: Math.max(1, (page.o.presets || []).length)
                    readonly property real w: (width - 14 * (n - 1)) / n
                    readonly property real h: { var m = 0; for (var i = 0; i < children.length; ++i) if (children[i].need) m = Math.max(m, children[i].need); return m }
                    Repeater {
                        model: (page.o.presets || []).length          // by number: a new reading fills the cards, it does not build them again
                        Card {
                            id: pre
                            readonly property var p: (page.o.presets || [])[index] || ({name: "", title: "", steps: [], note: ""})
                            readonly property real need: pc.height + 82
                            width: presets.w; height: Math.max(need, presets.h)
                            Rectangle { x: 18; y: 17; width: 34; height: 34; radius: 10; color: Tokens.accentA(0.12)
                                        Icon { anchors.centerIn: parent; color: Tokens.accent
                                               name: ({gaming: "game", quiet: "leaf", battery: "battery"})[pre.p.name] || "bolt" } }
                            Column {
                                id: pc; x: 18; y: 16; width: parent.width - 36; spacing: 4
                                Column { x: 44; width: parent.width - 44; spacing: 1
                                         Text { text: Tr.t(pre.p.title); color: Tokens.text; font.family: Tokens.font; font.pointSize: 10; font.weight: Font.DemiBold }
                                         Text { width: parent.width; elide: Text.ElideRight; text: Tr.t(pre.p.sub || ""); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.4 } }
                                Item { width: 1; height: 4 }
                                Repeater { model: pre.p.steps
                                    Text { width: pc.width; wrapMode: Text.Wrap; text: Tr.t(modelData); color: Tokens.sub
                                           font.family: Tokens.font; font.pointSize: 8.6 } }
                                Text { visible: pre.p.steps.length === 0 && pre.p.note === ""; text: page.o.refreshed === true ? Tr.t("Everything is already set this way.") : Tr.t("Working…"); color: Tokens.sub
                                       font.family: Tokens.font; font.pointSize: 8.6 }
                                Text { visible: pre.p.note !== ""; width: pc.width; wrapMode: Text.Wrap; text: Tr.t(pre.p.note)
                                       color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.4 }
                            }
                            ConfirmButton { visible: page.o.refreshed === true; x: 18; y: parent.height - 46; primary: pre.p.steps.length > 0
                                            label: pre.p.steps.length ? Tr.line(Tr.t("Apply ") + pre.p.steps.length + Tr.t(pre.p.steps.length === 1 ? " change" : " changes")) : pre.p.note !== "" ? Tr.t("Not available") : Tr.t("Applied")
                                            ready: !page.busy && pre.p.steps.length > 0
                                            question: Tr.line(Tr.t("Apply ") + pre.p.steps.length + Tr.t(pre.p.steps.length === 1 ? " change?" : " changes?"))
                                            onConfirmed: tools.optPreset(pre.p.name) }
                        }
                    }
                }
            }
            Row {
                width: parent.width; spacing: 14
                readonly property real w: (width - 14) / 2
                Column {
                    width: parent.w; spacing: 22
                    ListGroup {
                        width: parent.width; title: "Windows game settings"
                        Repeater {
                            model: (page.o.settings || []).length
                            ListRow {
                                readonly property var d: (page.o.settings || [])[index] || ({})
                                first: index === 0
                                icon: ({game_mode: "game", hags: "gpu", capture: "camera", fso: "monitor", mouse: "motion"})[d.sid] || "gear"
                                title: d.title || ""; note: d.sub || ""
                                ToggleSwitch { checked: d.on === true; enabled: !page.busy
                                               onToggled: function (v) { tools.optSettingTo(d.sid, v) } }
                            }
                        }
                    }
                    ListGroup {
                        width: parent.width; title: "Power mode"
                        ListRow {
                            readonly property var act: (page.o.plans || []).filter(function (x) { return x.active })[0] || null
                            title: page.o.refreshed !== true ? "Working…" : page.o.plans_ok ? (act ? act.name : "—") : "Windows did not give its list of power modes."
                            note: !page.o.plans_ok ? "" : ({"Balanced": "Fast when needed, quiet when not. Best for most people.", "High performance": "The processor always stays fast. Warmer and louder.",
                                    "Power saver": "Slower, but the battery lasts longest.", "Silent": "The maker's quiet mode: slower fans, a little less speed.", "Turbo": "The maker's fastest mode: warmer and louder.",
                                    "Performance": "The maker's everyday mode."})[act ? act.name : ""] || "Decides how fast the processor may run."
                            Segmented {
                                visible: page.o.plans_ok === true && (page.o.plans || []).length > 1
                                model: (page.o.plans || []).map(function (p) { return p.name })
                                index: (page.o.plans || []).map(function (p) { return p.active }).indexOf(true)
                                onPicked: function (i) { var p = page.o.plans[i]; if (p && !p.active && !page.busy) tools.optPower(p.guid) }
                            }
                        }
                    }
                    Column {                                 // under everything that can be changed on this side; the lists stay level
                        width: parent.width; spacing: 8
                        Disclose { id: hist; text: "Changes so far" }
                        ListGroup {
                            visible: hist.open
                            width: parent.width
                            ListRow { visible: (page.o.history || []).length === 0; first: true; icon: "clock"; title: "Nothing changed yet." }
                            Repeater {
                                model: hist.open ? (page.o.history || []).length : 0
                                ListRow {
                                    readonly property var d: (page.o.history || [])[index] || ({t: 0, status: ""})
                                    first: index === 0
                                    title: d.title || ""; note: Tr.line(Tr.date(d.t, true, true) + " · " + Tr.t(d.status))
                                    Pill { visible: d.undo === true; small: true; icon: "undo"; label: Tr.t("Undo"); onClicked: if (!page.busy) tools.optUndo(d.id) }
                                }
                            }
                        }
                    }
                }
                Column {
                    width: parent.w; spacing: 8
                    ListGroup {
                        width: parent.width; title: "Programs that open with Windows"
                        side: { var a = page.o.startup || []; return a.length ? Tr.line(a.filter(function (x) { return x.enabled }).length + Tr.t(" of ") + a.length + Tr.t(" on")) : "" }
                        ListRow { visible: (page.o.startup || []).length === 0; first: true; title: page.o.refreshed !== true ? "Working…" : "No program opens with Windows." }
                        Repeater {
                            model: (page.o.startup || []).length
                            ListRow {
                                readonly property var d: (page.o.startup || [])[index] || ({})
                                first: index === 0
                                // the program's file, short: the whole command is long and says little
                                readonly property string file: { var m = /([^\\\/"]+\.exe)/i.exec(d.cmd || ""); return m ? m[1] : d.where || "" }
                                title: d.name || ""; noteLines: 1
                                note: Tr.line(file + ((d.where || "").indexOf("HKLM") === 0 ? " · " + Tr.t("for every user") : ""))
                                ToggleSwitch { checked: d.enabled === true; enabled: !page.busy
                                               onToggled: function (v) { tools.optStartup(d.key, v) } }
                            }
                        }
                    }
                    Text { x: 4; width: parent.width - 8; wrapMode: Text.Wrap; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.3
                           text: Tr.t("Switching one off only stops it from opening with Windows. Nothing is deleted.") }
                }
            }
        }
    }
}
