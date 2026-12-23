import QtQuick
import Lmonitor
import "."                      // components/Text.qml
import "../share"

// Share a game session as a picture (1.41.0): a preview of share/ShareCard.qml and its options -
// story (1080 x 1920) or wide (1600 x 900), dark or light, English or Persian, the PC's model shown
// or not. Copy image / Save PNG / Open folder. Nothing is sent anywhere: the picture is drawn here
// and saved in Pictures\Lmonitor. Opened by Main.qml's openShare(session id) or, for a
// cooling test (1.41.1, share/CoolCard.qml), openCoolShare(when).
Item {
    id: dlg
    property int sid: -1
    property real cool: 0                        // > 0: this cooling test instead of a session
    readonly property bool cooling: cool > 0
    readonly property Item card: cooling ? coolCard : gameCard
    readonly property bool open: sid >= 0
    property bool wide: false
    property bool light: false
    property bool fa: Tr.lang === "fa"
    property bool hidePc: false
    property string saved: ""                    // the last picture saved ("" = none yet)
    property string note: ""
    readonly property var d: !open ? ({}) : cooling ? tools.coolingCard(cool, hidePc) : tools.shareCard(sid, hidePc)
    visible: open
    onOpenChanged: if (open) { saved = ""; note = ""; fa = Tr.lang === "fa"; Qt.callLater(function () { box.forceActiveFocus() }) }
    function close() { sid = -1 }

    // the card is drawn at its real size, then saved (grabToImage takes the item itself, not the preview's scale)
    function render(then) {
        card.painted()
        Qt.callLater(function () {
            var ok = card.grabToImage(function (res) {
                var path = tools.shareImagePath(dlg.cooling ? "Cooling test" : dlg.d.game || "session", dlg.wide ? "wide" : "story")
                if (res.saveToFile(path)) { dlg.saved = path; then(path) }
                else dlg.fail("The picture could not be saved.")
            })
            if (!ok) dlg.fail("The picture could not be saved.")
        })
    }
    property bool failed: false
    function fail(t) { failed = true; note = t }
    function savePng() { render(function (p) { dlg.failed = false; dlg.note = "Saved in Pictures\\Lmonitor." }) }
    function copy() { render(function (p) { if (tools.copyImage(p)) { dlg.failed = false; dlg.note = "Copied. Paste it into a chat or a post." } else dlg.fail("The picture could not be copied.") }) }
    function folder() { if (saved !== "") tools.showFile(saved); else render(function (p) { tools.showFile(p); dlg.failed = false; dlg.note = "Saved in Pictures\\Lmonitor." }) }

    Rectangle { anchors.fill: parent; color: Qt.rgba(0, 0, 0, 0.5) }
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons; onClicked: dlg.close(); onWheel: function (w) { w.accepted = true } }

    Rectangle {
        id: box
        objectName: "shareDialog"
        anchors.centerIn: parent
        width: Math.min(parent.width - 60, 1040); height: Math.min(parent.height - 60, 720)
        radius: Tokens.radius + 4; color: "transparent"
        Glass { anchors.fill: parent; radius: parent.radius; fill: Tokens.menu; line: Tokens.lineStrong }
        Appear {}
        focus: true
        Keys.onEscapePressed: dlg.close()
        LayoutMirroring.enabled: Tr.rtl; LayoutMirroring.childrenInherit: true
        MouseArea { anchors.fill: parent }       // a click inside does not close it

        Item {                                     // the preview
            id: pv
            anchors.left: parent.left; anchors.top: parent.top; anchors.bottom: parent.bottom; anchors.margins: 22
            width: parent.width * 0.52
            Rectangle { anchors.fill: parent; radius: 14; color: Tokens.well }
            Item {
                id: frame
                anchors.centerIn: parent
                readonly property real k: Math.min((pv.width - 24) / dlg.card.width, (pv.height - 24) / dlg.card.height)
                width: dlg.card.width * k; height: dlg.card.height * k
                clip: true
                LayoutMirroring.enabled: false; LayoutMirroring.childrenInherit: false
                ShareCard {
                    id: gameCard
                    visible: !dlg.cooling
                    d: dlg.cooling ? ({}) : dlg.d; wide: dlg.wide; light: dlg.light; fa: dlg.fa
                    transform: Scale { xScale: frame.k; yScale: frame.k }
                }
                CoolCard {
                    id: coolCard
                    visible: dlg.cooling
                    d: dlg.cooling ? dlg.d : ({}); wide: dlg.wide; light: dlg.light; fa: dlg.fa
                    transform: Scale { xScale: frame.k; yScale: frame.k }
                }
            }
        }
        Column {
            id: opts
            anchors.left: pv.right; anchors.leftMargin: 24; anchors.right: parent.right; anchors.rightMargin: 24
            // 1.41.1: in the middle of the height beside the picture (it sat at the top, the rest was empty)
            y: Math.max(26, (parent.height - height) / 2 - 20); spacing: 18
            Text { anchors.left: parent.left; text: Tr.t(dlg.cooling ? "Share this test" : "Share this session"); color: Tokens.text; font.family: Tokens.font; font.pixelSize: 22; font.bold: true }
            Text { width: parent.width; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignLeft; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9
                   text: Tr.t(dlg.cooling ? "A picture of this test with its real numbers. Nothing is sent: you decide where it goes." : "A picture of this game with its real numbers. Nothing is sent: you decide where it goes.") }
            Column { width: parent.width; spacing: 6
                     Text { anchors.left: parent.left; text: Tr.t("Size"); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.6; font.weight: Font.DemiBold }
                     Segmented { objectName: "shareSize"; width: parent.width; model: ["Tall 1080×1920", "Wide 1600×900"]; index: dlg.wide ? 1 : 0; onPicked: function (i) { dlg.wide = i === 1 } } }
            Column { width: parent.width; spacing: 6
                     Text { anchors.left: parent.left; text: Tr.t("Look"); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.6; font.weight: Font.DemiBold }
                     Segmented { width: parent.width; model: ["Dark", "Light"]; index: dlg.light ? 1 : 0; onPicked: function (i) { dlg.light = i === 1 } } }
            Column { width: parent.width; spacing: 6
                     Text { anchors.left: parent.left; text: Tr.t("Language"); color: Tokens.dim; font.family: Tokens.font; font.pointSize: 8.6; font.weight: Font.DemiBold }
                     Segmented { width: parent.width; model: ["English", "فارسی"]; index: dlg.fa ? 1 : 0; onPicked: function (i) { dlg.fa = i === 1 } } }
            Item { width: parent.width; height: 30
                   Text { anchors.left: parent.left; anchors.verticalCenter: parent.verticalCenter; text: Tr.t("Hide my PC's model"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.4 }
                   ToggleSwitch { objectName: "shareHidePc"; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; checked: dlg.hidePc; onToggled: function (v) { dlg.hidePc = v } } }
            Flow { width: parent.width; spacing: 8
                   Pill { objectName: "shareCopy"; primary: true; icon: "camera"; label: Tr.t("Copy image"); onClicked: dlg.copy() }
                   Pill { objectName: "shareSave"; icon: "dl"; label: Tr.t("Save picture"); onClicked: dlg.savePng() }
                   Pill { icon: "folder"; label: Tr.t("Open folder"); onClicked: dlg.folder() } }
            Text { visible: dlg.note !== ""; width: parent.width; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignLeft
                   text: Tr.t(dlg.note); color: dlg.failed ? Tokens.danger : Tokens.green; font.family: Tokens.font; font.pointSize: 8.8 }
        }
        Pill { anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: 22; label: Tr.t("Close"); onClicked: dlg.close() }
    }
}
