import QtQuick
import Lmonitor
import "."                      // components/Text.qml

// PC cooling as a small card (1.42.0, it was a list on the Hardware page): does this PC still cool as in its first week, and
// under it how each part stands. From the person's own games (engine CoolingTrend), so it needs no test. The details of a
// part show while the mouse rests on it. Made for a narrow column: a value stands near its name.
Card {
    id: root
    readonly property var c: backend.dashboard && backend.dashboard.cooling ? backend.dashboard.cooling : null
    readonly property var parts: c ? [{k: "cpu", t: "Processor"}, {k: "gpu", t: "Graphics card"}].filter(function (x) { return c[x.k] && c[x.k].status && c[x.k].status !== "none" }) : []
    readonly property real clean: c && c.clean ? c.clean : 6
    readonly property int needDays: c && c.need_days ? c.need_days : 8
    // the warmest part decides the sentence
    readonly property real worst: { var w = -99; for (var i = 0; i < parts.length; ++i) { var p = c[parts[i].k]; if (p.diff !== undefined && p.status !== "learning") w = Math.max(w, p.diff) } return w }
    readonly property bool known: worst > -99
    readonly property int days: { var d = 0; for (var i = 0; i < parts.length; ++i) d = Math.max(d, c[parts[i].k].days || 0); return d }
    readonly property color tone: !known ? Tokens.sub : worst >= clean ? Tokens.hot : worst >= 3 ? Tokens.orange : Tokens.good
    height: Math.max(40, said.height) + (partRows.visible ? partRows.height + 10 : 0) + 36
    Rectangle { x: 18; y: 18; width: 40; height: 40; radius: 12; color: root.known ? Tokens.tint(root.tone, 0.16) : Tokens.well
                Icon { anchors.centerIn: parent; name: "fan"; size: 20; color: root.tone } }
    Column {
        id: said
        x: 72; y: 18; width: root.width - 72 - 20; spacing: 3
        Text { objectName: "coolNowTitle"; width: parent.width; wrapMode: Text.WordWrap; color: Tokens.text; font.family: Tokens.font; font.pointSize: 10.4; font.weight: Font.DemiBold
               text: Tr.t(!root.parts.length ? "Not enough games yet" : !root.known ? "Still learning how your PC cools"
                          : root.worst >= root.clean ? "Hotter than in its first week" : root.worst >= 3 ? "A little warmer than in its first week" : "Cools as well as in its first week") }
        Text { width: parent.width; wrapMode: Text.WordWrap; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8
               text: !root.parts.length ? Tr.t("Every game of 10 minutes or more is compared with your PC's first week, at the same amount of work.")
                     : !root.known ? (root.days < root.needDays ? Tr.line(Tr.t("A good comparison needs about 8 days of games: ") + root.days + Tr.t(" days so far"))
                                                                : Tr.t("It still needs a few more games."))
                     : Tr.t(root.worst >= root.clean ? "Cleaning the fans and new thermal paste usually fix it."
                            : root.worst >= 3 ? "Keep an eye on it, and keep the air vents free." : "The same amount of work, then and now, in all your games.") }
    }
    Column {
        id: partRows
        visible: root.parts.length > 0
        x: 20; y: 18 + Math.max(40, said.height) + 10; width: root.width - 40
        Repeater {
            model: root.parts
            Item {
                id: st
                objectName: "coolNowPart"
                readonly property var p: root.c ? root.c[modelData.k] || ({}) : ({})
                width: partRows.width; height: 38
                Rectangle { width: parent.width; height: 1; color: Tokens.line }
                Icon { x: 11; anchors.verticalCenter: parent.verticalCenter; name: modelData.k === "cpu" ? "chip" : "gpu"; size: 16; color: modelData.k === "cpu" ? Tokens.cpu : Tokens.gpu }
                Text { x: 52; anchors.verticalCenter: parent.verticalCenter; text: Tr.t(modelData.t); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9 }
                Text { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                       text: st.p.status === "learning" ? Tr.t("Learning") : st.p.status === "same" ? Tr.t("As before") : (st.p.diff > 0 ? "+" : "−") + Math.abs(Math.round(st.p.diff || 0)) + "°"
                       color: st.p.status === "warmer" ? (st.p.diff >= root.clean ? Tokens.hot : Tokens.orange) : st.p.status === "learning" ? Tokens.sub : Tokens.good
                       font.family: Tokens.font; font.pointSize: 9.4; font.weight: Font.DemiBold }
                HintArea { cursorShape: Qt.ArrowCursor; raw: true
                           text: st.p.status === "learning" ? Tr.line((st.p.matched || 0) + Tr.t(" of 4 games so far"))
                                 : Tr.line(st.p.matched + Tr.t(" sessions of ") + st.p.games + Tr.t(st.p.games === 1 ? " game in the last week, with the same amount of work" : " games in the last week, with the same amount of work")) }
            }
        }
    }
}
