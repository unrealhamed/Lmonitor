import QtQuick
import Lmonitor
import "."                      // components/Text.qml

// The reason behind a "--" (1.41.0): one line in plain words and, when a fix exists, its button.
// Opened by a WhyDot (Main.qml: explainMissing); a click anywhere else or Esc closes it.
Item {
    id: root
    property string kind: ""
    property point at: Qt.point(0, 0)            // the dot's place in this item
    property var term: null                      // 1.42.0: or a word explained: [title, one line] (InfoDot)
    readonly property var info: term ? {text: term[1], fix: ""} : kind ? (backend.dashboard.why || ({}))[kind] || null : null
    readonly property var fixLabel: ({admin: "Open again as administrator", pawnio: "Install PawnIO",
                                      presentmon: "Start the FPS counter again"})
    visible: info !== null
    function close() { kind = ""; term = null }
    MouseArea { anchors.fill: parent; onClicked: root.close() }
    Rectangle {
        id: box
        objectName: "whyBox"
        width: Math.min(320, root.width - 24); height: col.height + 24; radius: 12
        x: Math.max(12, Math.min(root.width - width - 12, root.at.x - width / 2))
        y: root.at.y + 22 + height > root.height - 12 ? Math.max(12, root.at.y - height - 8) : root.at.y + 22
        color: "transparent"
        Glass { anchors.fill: parent; radius: parent.radius; fill: Tokens.menu; line: Tokens.lineStrong }
        Appear {}
        //     // solid: the page does not show through
        LayoutMirroring.enabled: Tr.rtl; LayoutMirroring.childrenInherit: true   // Persian: from the right
        MouseArea { anchors.fill: parent }       // a click inside does not close it
        Column {
            id: col
            x: 14; y: 12; width: parent.width - 28; spacing: 10
            Row {
                anchors.left: parent.left; spacing: 8
                Icon { name: "info"; size: 15; color: Tokens.accent; anchors.verticalCenter: parent.verticalCenter }
                Text { text: root.term ? Tr.t(root.term[0]) : Tr.t("Why there is no number"); color: Tokens.text; font.family: Tokens.font
                       font.pointSize: 9; font.weight: Font.DemiBold; anchors.verticalCenter: parent.verticalCenter }
            }
            Text { width: parent.width; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignLeft; text: root.info ? Tr.t(root.info.text) : ""
                   color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.6; lineHeight: 1.15 }
            Pill { anchors.left: parent.left; visible: !!(root.info && root.info.fix); small: true; primary: true
                   label: root.info && root.info.fix ? Tr.t(root.fixLabel[root.info.fix]) : ""
                   onClicked: { backend.fixMissing(root.info.fix); root.close() } }
        }
    }
}
