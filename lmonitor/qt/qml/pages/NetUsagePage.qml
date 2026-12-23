import QtQuick
import QtQuick.Window
import Lmonitor
import "../components"
import "../components/scale.js" as Scale
import "../yourpc/parts"

// Network usage (opened from the Network section on Home): right now - both speeds with their
// last minute, the connection (adapter, type, link speed) and the totals since start-up and
// today, live every second; below, the last 7 / 15 / 30 days as a list: pick a day to see its total,
// its four parts (night, morning, afternoon, evening) and its programs; pick a part for its programs. Those numbers are Windows' own records (written about
// once an hour); Lmonitor reads them only while this page is open.
Item {
    id: page
    readonly property Item scroller: flick       // Back returns to the same place (Main.qml)
    readonly property var d: backend.netUsage
    readonly property bool ready: d.state === "ready"
    readonly property var ranges: [7, 15, 30]
    readonly property color cDown: Tokens.ypIn
    readonly property color cUp: Tokens.ypOut
    readonly property var n: backend.dashboard && backend.dashboard.network ? backend.dashboard.network : ({})
    readonly property int g: Tokens.gap
    Component.onCompleted: backend.setNetUsageOpen(true)
    Component.onDestruction: backend.setNetUsageOpen(false)

    // 1.40.0 (the approved design): a wide live card; the days next to the chosen day
    function speed(k) { var v = (Clock.live.now || ({}))[k]; return v === null || v === undefined ? "" : Scale.net(v, backend.settings.net_unit) }
    component Title: Text { color: Tokens.text; font.family: Tokens.font; font.pointSize: 10; font.weight: Font.DemiBold }
    component Small: Text { color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.6 }
    Flickable {
        id: flick
        anchors.fill: parent
        contentWidth: width; contentHeight: col.height + 32
        boundsBehavior: Flickable.StopAtBounds
        Column {
            id: col
            width: parent.width; spacing: 14

            Card {                                          // ---- right now (every second)
                id: liveCard
                width: parent.width; height: 172
                Title { x: 18; y: 16; text: Tr.t("Right now") }
                Small { anchors.right: parent.right; anchors.rightMargin: 18; y: 18; color: Tokens.dim
                        text: page.n.connected === false ? Tr.t("Not connected")
                              : Tr.line([page.n.kind || page.n.adapter || "", page.n.link ? (page.n.link >= 1000 ? (page.n.link / 1000) + " Gb/s" : page.n.link + " Mb/s") : ""]      // the address is on Hardware
                                        .filter(function (x) { return x !== "" }).join(" · ")) }
                Row {                                       // both speeds
                    id: speeds
                    x: 18; y: 58; spacing: 30
                    Repeater {
                        model: 2
                        Column { spacing: 6; width: Math.max(86, sv.implicitWidth)
                                 Row { spacing: 5
                                       Icon { name: index ? "ul" : "dl"; size: 14; color: Tokens.dim; anchors.verticalCenter: parent.verticalCenter }
                                       Text { text: Tr.t(index ? "Upload" : "Download"); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8 } }
                                 Text { id: sv; color: Tokens.text
                                        text: page.n.connected === false ? "—" : (page.speed(index ? "net_up" : "net_down") || (index ? page.n.up : page.n.down) || "—").replace(/([0-9.]+)\s*([A-Za-z].*)/, "$1 $2")
                                        font.family: Tokens.fontDisplay; font.pixelSize: 19; font.weight: Font.DemiBold } }
                    }
                }
                Item {                                      // the last minute: both lines from the same bottom, with a scale, the time and the two colours' names
                    x: speeds.x + speeds.width + 30; y: 62; width: parent.width - x - 18; height: 72
                                        LiveTrace { id: nowTrace; width: parent.width; height: parent.height; keys: ["net_down", "net_up"]; colors: [Tokens.cyan, Tokens.orange]; floorTop: 65536; fillTop: 0.34 }
                    Rectangle { width: parent.width; height: 1; color: Tokens.line }
                    Small { anchors.right: parent.right; y: -18; color: Tokens.dim
                            text: Tr.line(Tr.t("Top of the chart: ") + "\u2066" + Scale.net(nowTrace.range[1], backend.settings.net_unit) + "\u2069") }
                    Item { y: parent.height + 8; width: parent.width; height: 14
                           Small { x: Tr.rtl ? parent.width - width : 0; color: Tokens.dim; text: Tr.t("30 seconds ago") }
                           Small { x: Tr.rtl ? 0 : parent.width - width; color: Tokens.dim; text: Tr.t("now") }
                           Row { anchors.horizontalCenter: parent.horizontalCenter; spacing: 16
                                 Repeater { model: [[Tokens.cyan, "Download"], [Tokens.orange, "Upload"]]
                                            Row { spacing: 6
                                                  Rectangle { width: 8; height: 8; radius: 4; color: modelData[0]; anchors.verticalCenter: parent.verticalCenter }
                                                  Small { color: Tokens.dim; text: Tr.t(modelData[1]) } } } } }
                }
                Row { x: 18; y: 142; spacing: 6
                      Small { color: Tokens.dim; text: Tr.t("Since start-up") + ":" }
                      Small { color: Tokens.dim; text: page.n.rx ? "↓ " + page.n.rx + " · ↑ " + page.n.tx : "—" } }
            }

            Card {                                          // ---- not ready: reading / needs admin / error
                visible: !page.ready
                width: parent.width; height: 170
                Column {
                    anchors.centerIn: parent; width: parent.width - 80; spacing: 8
                    Icon { anchors.horizontalCenter: parent.horizontalCenter; size: 30; color: Tokens.dim; name: page.d.state === "admin" ? "lock" : page.d.state === "error" ? "alert" : "clock" }
                    Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
                           color: Tokens.text; font.family: Tokens.font; font.pointSize: 10.3; font.weight: Font.DemiBold
                           text: page.d.state === "admin" ? Tr.t("Needs administrator rights")
                                 : page.d.state === "error" ? Tr.t("Windows' internet list could not be read")
                                 : Tr.t("Reading Windows' list...") }
                    Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
                           color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9
                           text: page.d.state === "admin" ? Tr.t("Windows shows this list only to a program opened as administrator. Open Lmonitor the usual way and press Yes.")
                                 : page.d.state === "error" ? Tr.t(page.d.error || "")
                                 : Tr.t("This takes a few seconds. Windows adds to its list about once an hour and keeps 30 to 60 days.") }
                }
            }

            Row {                                           // ---- pick a day | what it used
                visible: page.ready
                width: parent.width; spacing: 14
                readonly property real tall: Math.max(480, dayCard.need)
                Card {                                      // the days, newest first: name, bar, amount
                    id: daysCard
                    width: Math.round((parent.width - 14) * 0.42); height: parent.tall
                    Title { id: daysT; x: 18; y: 16; text: Tr.t("Days") }
                    // Windows' records are read when the page opens; this reads them again now
                    RefreshIcon { objectName: "netRefresh"; x: daysT.x + daysT.width + 6; anchors.verticalCenter: daysT.verticalCenter; busy: page.d.busy === true; onClicked: backend.netUsageRefresh() }
                    Small { anchors.right: parent.right; anchors.rightMargin: 18; y: 18; text: page.d.total ? Tr.line(Tr.t("Total ") + page.d.total) : "" }
                    // 1.42.0: how many days, in the card it changes, right over the list (it stood in the window's corner, as if it changed the live numbers too)
                    Segmented { id: rangeSeg; objectName: "netRange"; x: 18; y: 48; model: ["7 days", "15 days", "30 days"]
                                index: Math.max(0, page.ranges.indexOf(page.d.days || 7))
                                onPicked: function (i) { backend.netUsageRange(page.ranges[i]) } }
                    ListView {
                        id: dayList
                        x: 8; y: rangeSeg.y + rangeSeg.height + 10; width: parent.width - 16; height: parent.height - y - 10; clip: true
                        boundsBehavior: Flickable.StopAtBounds
                        readonly property var bars: page.d.bars || []
                        model: bars.length
                        delegate: Item {
                            id: dayRow
                            readonly property var b: dayList.bars[dayList.bars.length - 1 - index] || ({})
                            readonly property bool sel: b.sel === true
                            width: dayList.width; height: 46
                            Rectangle { anchors.fill: parent; anchors.topMargin: 2; anchors.bottomMargin: 2; radius: 12
                                        color: dayRow.sel ? Tokens.accentA(0.16) : dayMa.containsMouse ? Tokens.well : "transparent"
                                        border.width: dayRow.sel ? 1 : 0; border.color: Tokens.accentA(0.5) }
                            Text { x: 12; anchors.verticalCenter: parent.verticalCenter; width: parent.width * 0.40; elide: Text.ElideRight
                                   text: dayRow.b.name || ""; color: dayRow.sel ? Tokens.accent : Tokens.text
                                   font.family: Tokens.font; font.pointSize: 9.8; font.weight: dayRow.sel ? Font.Bold : Font.DemiBold }
                            Rectangle { x: parent.width * 0.40 + 22; anchors.verticalCenter: parent.verticalCenter; width: Math.max(20, parent.width - x - 92); height: 8; radius: 4; color: Tokens.well
                                        Rectangle { readonly property real f: Math.min(1, (dayRow.b.down || 0) + (dayRow.b.up || 0))
                                                    width: f > 0 ? Math.max(6, parent.width * f) : 0; height: parent.height; radius: 4
                                                    color: dayRow.sel ? Tokens.accent : Tokens.accentA(0.5) } }
                            Text { anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter
                                   text: dayRow.b.text || ""; color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.4; font.weight: Font.DemiBold }
                            MouseArea { id: dayMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                        onClicked: backend.netUsageDay(dayRow.b.start) }
                        }
                        Rectangle {                         // where the list is, when it is longer than its card
                            visible: dayList.contentHeight > dayList.height + 1
                            parent: dayList; anchors.right: parent.right; width: 4; radius: 2; color: Tokens.lineStrong
                            height: Math.max(30, dayList.height * dayList.visibleArea.heightRatio); y: dayList.height * dayList.visibleArea.yPosition
                        }
                    }
                }
                Card {                                      // the chosen day: its total, its four parts, its programs
                    id: dayCard
                    readonly property real need: appsCol.y + appsCol.height + 20
                    width: parent.width - daysCard.width - 14; height: parent.tall
                    Text { id: dayT; x: 18; y: 16; width: parent.width - dayTot.width - 50; elide: Text.ElideRight; text: page.d.dayName || ""; color: Tokens.text
                           font.family: Tokens.font; font.pointSize: 12; font.weight: Font.Bold }
                    Small { x: 18; y: 42; text: "↓ " + (page.d.dayDown || "—") + "   ↑ " + (page.d.dayUp || "—") }
                    Text { id: dayTot; anchors.right: parent.right; anchors.rightMargin: 18; y: 16; text: page.d.dayTotal || "—"; color: Tokens.text
                           font.family: Tokens.fontDisplay; font.pixelSize: 26; font.weight: Font.Bold }
                    Row {                                   // night, morning, afternoon, evening
                        id: partsRow
                        x: 18; y: 74; width: parent.width - 36; spacing: 8
                        Repeater {
                            model: 4
                            Rectangle {
                                id: pt
                                readonly property var p: (page.d.parts || [])[index] || ({})
                                readonly property bool sel: p.sel === true
                                width: (partsRow.width - 24) / 4; height: 96; radius: 14
                                opacity: p.empty === true ? 0.5 : 1
                                color: sel ? Tokens.accentA(0.16) : ptMa.containsMouse ? Qt.tint(Tokens.well, Tokens.fg(0.05)) : Tokens.well
                                border.width: sel ? 1.5 : 0; border.color: Tokens.accent
                                Text { x: 12; y: 10; text: Tr.t(pt.p.name || ""); color: pt.sel ? Tokens.accent : Tokens.text
                                       font.family: Tokens.font; font.pointSize: 9.6; font.weight: Font.Bold }
                                Text { x: 12; y: 31; text: pt.p.range || ""; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8 }
                                Text { x: 12; y: 53; text: pt.p.text || "—"; color: Tokens.text; font.family: Tokens.font; font.pointSize: 10.4; font.weight: Font.Bold }
                                Rectangle { x: 12; y: 80; width: parent.width - 24; height: 6; radius: 3; color: Tokens.fg(0.08)
                                            Rectangle { width: pt.p.frac > 0 ? Math.max(5, parent.width * pt.p.frac) : 0; height: 6; radius: 3; color: Tokens.accent } }
                                MouseArea { id: ptMa; anchors.fill: parent; hoverEnabled: true; enabled: pt.p.empty === false; cursorShape: Qt.PointingHandCursor
                                            onClicked: backend.netUsagePart(index) }
                            }
                        }
                    }
                    Column {                                // the six hours of the chosen part: click one for its programs
                        id: hoursCol
                        readonly property var rows: page.d.partHours || []
                        x: 18; y: 180; width: parent.width - 36; visible: rows.length > 0
                        Repeater {
                            model: hoursCol.rows.length
                            Item {
                                id: hr
                                readonly property var h: hoursCol.rows[index] || ({})
                                readonly property bool sel: h.sel === true
                                width: hoursCol.width; height: 32
                                opacity: h.empty === true ? 0.5 : 1
                                Rectangle { anchors.fill: parent; anchors.topMargin: 1; anchors.bottomMargin: 1; radius: 9
                                            color: hr.sel ? Tokens.accentA(0.16) : hrMa.containsMouse ? Tokens.well : "transparent"
                                            border.width: hr.sel ? 1 : 0; border.color: Tokens.accentA(0.5) }
                                Text { x: 12; anchors.verticalCenter: parent.verticalCenter; text: hr.h.range || ""; color: hr.sel ? Tokens.accent : Tokens.text
                                       font.family: Tokens.font; font.pointSize: 9.2; font.weight: hr.sel ? Font.Bold : Font.DemiBold }
                                Rectangle { x: 138; anchors.verticalCenter: parent.verticalCenter; width: Math.max(20, parent.width - x - 96); height: 7; radius: 3.5; color: Tokens.well
                                            Rectangle { width: hr.h.frac > 0 ? Math.max(5, parent.width * hr.h.frac) : 0; height: parent.height; radius: 3.5
                                                        color: hr.sel ? Tokens.accent : Tokens.accentA(0.55) } }
                                Text { anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter
                                       text: hr.h.later === true ? "—" : hr.h.text || ""; color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.2; font.weight: Font.DemiBold }
                                MouseArea { id: hrMa; anchors.fill: parent; hoverEnabled: true; enabled: hr.h.empty === false; cursorShape: Qt.PointingHandCursor
                                            onClicked: backend.netUsageHour(hr.h.h) }
                            }
                        }
                    }
                    readonly property real low: hoursCol.visible ? hoursCol.height + 10 : 0      // what is under the hours moves down
                    Row { x: 20; y: 180 + dayCard.low; spacing: 6; visible: !!page.d.peak
                          Icon { name: "clock"; size: 14; color: Tokens.dim; anchors.verticalCenter: parent.verticalCenter }
                          Small { text: page.d.peak ? Tr.line(Tr.t("Busiest hour: ") + page.d.peak.range + " · " + page.d.peak.text) : "" } }
                    Rectangle { x: 18; y: 208 + dayCard.low; width: parent.width - 36; height: 1; color: Tokens.line }
                    Title { x: 18; y: 222 + dayCard.low; width: parent.width - 150; elide: Text.ElideRight
                            // the hour is kept together as one left-to-right piece ("07:00 – 08:00"), also inside a Persian line
                            text: page.d.hourText ? (Tr.rtl ? "\u200F" : "") + Tr.t("Programs") + " · \u2066" + page.d.hourText + "\u2069"
                                  : page.d.part >= 0 ? Tr.line(Tr.t("Programs") + " · " + Tr.t(((page.d.parts || [])[page.d.part] || ({})).name || "")) : Tr.t("Programs - whole day") }
                    Pill { visible: page.d.part >= 0; anchors.right: parent.right; anchors.rightMargin: 14; y: 217 + dayCard.low; small: true; label: Tr.t("Whole day")
                           onClicked: backend.netUsagePart(page.d.part) }
                    Small { visible: (page.d.apps || []).length === 0; anchors.horizontalCenter: parent.horizontalCenter; y: 300 + dayCard.low
                            text: page.d.partial ? Tr.t("Administrator rights are needed to see each program.") : Tr.t("Nothing was used in this time") }
                    Column {
                        id: appsCol
                        x: 18; y: 256 + dayCard.low; width: parent.width - 36; spacing: 11
                        Repeater {
                            model: (page.d.apps || []).slice(0, 10)
                            Item {
                                width: appsCol.width; height: 28
                                Text { width: parent.width - 100; elide: Text.ElideRight; text: Tr.t(modelData.name); color: Tokens.text
                                       font.family: Tokens.font; font.pointSize: 9.4 }
                                Text { anchors.right: parent.right; text: modelData.total; color: Tokens.text
                                       font.family: Tokens.font; font.pointSize: 9.4; font.weight: Font.DemiBold }
                                Rectangle { y: 22; width: parent.width; height: 6; radius: 3; color: Tokens.well
                                            Rectangle { width: Math.max(3, parent.width * modelData.frac); height: parent.height; radius: 3
                                                        color: Tokens.accent } }
                            }
                        }
                    }
                }
            }
            Text {
                visible: page.ready
                x: 4; width: parent.width - 8; wrapMode: Text.WordWrap; color: page.d.partial ? Tokens.warn : Tokens.dim
                font.family: Tokens.font; font.pointSize: 8.3
                // Windows' records could not be read: the numbers are Lmonitor's own count
                text: page.d.partial
                      ? (page.d.partial === "admin" ? Tr.t((page.d.apps || []).length > 1 ? "The list of programs is from the last reading as administrator." : "Administrator rights are needed to see each program.")
                                                    : Tr.t("Windows' internet list could not be read") + (page.d.error ? ": " + Tr.t(page.d.error) : ".")) + " " + Tr.t((page.d.apps || []).length > 1 ? "Newer use is only counted as a total." : "Here you see only the total that Lmonitor counted itself.")
                      : Tr.t("Choose a day, a part of it, then an hour. You then see which programs used the internet.") + " " + Tr.line(Tr.t("Newest entry from Windows: ") + (page.d.updated || "—"))
            }
        }
    }
}
