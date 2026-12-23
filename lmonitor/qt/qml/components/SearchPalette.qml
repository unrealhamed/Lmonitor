import QtQuick
import Lmonitor
import "."                      // components/Text.qml (plain here: outside the mirrored stage)

// Ctrl+K (1.40.0): type a few letters of a page's name (English or Persian), Enter opens it.
// Up / Down choose, Esc closes. Outside the mirrored stage, so it lays itself out for Persian.
Item {
    id: root
    property var pages: []
    property var hidden: []                 // pages not offered (the Home page that is not chosen)
    signal picked(int i)
    property bool open: false
    property int sel: 0
    visible: open || fade.running
    opacity: open ? 1 : 0
    Behavior on opacity { NumberAnimation { id: fade; duration: Motion.ms(140) } }
    function toggle() { if (open) close(); else { open = true; field.text = ""; sel = 0; field.forceActiveFocus() } }
    function close() { open = false }
    readonly property var hits: {
        var q = field.text.trim().toLowerCase(), out = []
        for (var i = 0; i < pages.length; ++i) {
            if (hidden.indexOf(i) >= 0) continue
            var nm = pages[i].name || pages[i].label                      // the name on the sidebar, or the page's older one
            var all = [pages[i].label, nm, Tr.t(pages[i].label), Tr.t(nm)].join("\n").toLowerCase()
            if (!q || all.indexOf(q) >= 0) out.push(i)
        }
        return out
    }
    // as on the sidebar: the group, then the page ("Hardware > Overview")
    function title(p) {
        if (p.label === "Your PC" || p.label === "Classic") return Tr.t("Home")
        return p.name && p.name !== p.label && p.label !== "Cooling test" ? Tr.t(p.label) + "  ›  " + Tr.t(p.name) : Tr.t(p.name || p.label)
    }
    onHitsChanged: sel = 0
    Rectangle { anchors.fill: parent; color: Tokens.light ? Qt.rgba(0.16, 0.19, 0.26, 0.16) : Qt.rgba(0, 0, 0, 0.32)
                MouseArea { anchors.fill: parent; onClicked: root.close() } }
    Rectangle {
        id: box
        LayoutMirroring.enabled: Tr.rtl; LayoutMirroring.childrenInherit: true
        anchors.horizontalCenter: parent.horizontalCenter; y: parent.height * 0.16
        width: Math.min(520, parent.width - 80); height: 54 + list.height + 10
        radius: 16; color: "transparent"
        Glass { anchors.fill: parent; radius: parent.radius; fill: Tokens.menu; line: Tokens.lineStrong }
        scale: root.open ? 1 : 0.95
        Behavior on scale { NumberAnimation { duration: Motion.ms(160); easing.type: Easing.OutCubic } }
        MouseArea { anchors.fill: parent }
        Text { id: icon; anchors.left: parent.left; anchors.leftMargin: 18; anchors.verticalCenter: field.verticalCenter; text: "\uE721"; color: Tokens.dim; font.family: Tokens.iconFont; font.pixelSize: 16 }
        TextInput {
            id: field
            anchors.left: icon.right; anchors.leftMargin: 12; anchors.right: parent.right; anchors.rightMargin: 18
            y: 14; height: 26; verticalAlignment: TextInput.AlignVCenter; horizontalAlignment: TextInput.AlignLeft
                        color: Tokens.text; font.family: Tokens.font; font.pixelSize: 16; selectByMouse: true
            selectionColor: Tokens.accentA(0.35)
            Text { anchors.fill: parent; verticalAlignment: Text.AlignVCenter; horizontalAlignment: Text.AlignLeft; visible: !field.text
                   text: Tr.t("Search pages"); color: Tokens.dim; font: field.font }
            Keys.onEscapePressed: root.close()
            Keys.onDownPressed: root.sel = Math.min(root.hits.length - 1, root.sel + 1)
            Keys.onUpPressed: root.sel = Math.max(0, root.sel - 1)
            Keys.onReturnPressed: if (root.hits.length) { root.picked(root.hits[root.sel]); root.close() }
            Keys.onEnterPressed: if (root.hits.length) { root.picked(root.hits[root.sel]); root.close() }
        }
        Rectangle { x: 0; y: 54; width: parent.width; height: 1; color: Tokens.line }
        Column {
            id: list; x: 8; y: 60; width: parent.width - 16
            Repeater {
                model: root.hits
                Rectangle {
                    width: list.width; height: 38; radius: 9
                    color: index === root.sel ? Tokens.accentA(Tokens.light ? 0.14 : 0.22) : "transparent"
                    Text { anchors.left: parent.left; anchors.leftMargin: 12; anchors.verticalCenter: parent.verticalCenter; text: root.title(root.pages[modelData])
                           color: Tokens.text; font.family: Tokens.font; font.pixelSize: 14; font.weight: Font.Medium }
                    MouseArea { anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                onEntered: root.sel = index
                                onClicked: { root.picked(modelData); root.close() } }
                }
            }
            Text { visible: root.hits.length === 0; x: 12; height: 38; verticalAlignment: Text.AlignVCenter
                   text: Tr.t("No page has that name"); color: Tokens.dim; font.family: Tokens.font; font.pixelSize: 13 }
        }
    }
}
