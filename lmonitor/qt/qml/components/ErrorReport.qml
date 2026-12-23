import QtQuick
import Lmonitor
import "."                      // components/Text.qml

// 1.41.0: Lmonitor ran into a new error - a small notice offers a ready report. "See the report"
// shows the whole text first (version, Windows, laptop / desktop, the chips and the last error lines,
// with user names and folders removed); only "Open on GitHub" opens a prefilled issue in the browser,
// where the person sends it or not. Nothing is ever sent by Lmonitor. Settings > Offer to report errors.
Item {
    id: root
    readonly property bool offered: backend.dashboard.err_new === true
    property bool reading: false
    property string text: ""
    visible: offered || reading
    // 1.41.1: read or copied = looked at. Only "Not now" / "Open on GitHub" counted before, so a report that was
    // copied, or closed with a click beside it, was offered again at every start
    function close() { backend.errorReportDismiss(); reading = false }
    LayoutMirroring.enabled: Tr.rtl; LayoutMirroring.childrenInherit: true      // Persian: from the right

    // ---- the notice (bottom corner)
    Rectangle {
        objectName: "errNotice"
        visible: root.offered && !root.reading
        anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: 18
        width: 360; height: nCol.height + 28; radius: 14
        color: "transparent"
        Glass { anchors.fill: parent; radius: parent.radius; fill: Tokens.menu; line: Tokens.lineStrong }
        Appear {}
        MouseArea { anchors.fill: parent }
        Column {
            id: nCol
            x: 16; y: 14; width: parent.width - 32; spacing: 10
            Row { anchors.left: parent.left; spacing: 8
                  Icon { name: "info"; size: 15; color: Tokens.orange; anchors.verticalCenter: parent.verticalCenter }
                  Text { text: Tr.t("Lmonitor had an error"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.4
                         font.weight: Font.DemiBold; anchors.verticalCenter: parent.verticalCenter } }
            Text { width: parent.width; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignLeft; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.6
                   text: Tr.t("A report is ready. You can read it and, if you like, send it on GitHub. Nothing is sent by itself.") }
            Row { anchors.left: parent.left; spacing: 8
                  Pill { objectName: "errSee"; small: true; primary: true; label: Tr.t("See the report")
                         onClicked: { root.text = backend.errorReportText(); root.reading = true } }
                  Pill { objectName: "errLater"; small: true; label: Tr.t("Not now"); onClicked: backend.errorReportDismiss() } }
        }
    }

    // ---- the whole report, before anything opens
    Rectangle { visible: root.reading; anchors.fill: parent; color: Qt.rgba(0, 0, 0, 0.45)
                MouseArea { anchors.fill: parent; onClicked: root.close() } }
    Rectangle {
        objectName: "errPreview"
        visible: root.reading
        anchors.centerIn: parent
        width: Math.min(720, root.width - 60); height: Math.min(620, root.height - 60); radius: Tokens.radius + 4
        color: "transparent"
        Glass { anchors.fill: parent; radius: parent.radius; fill: Tokens.menu; line: Tokens.lineStrong }
        Appear {}
        MouseArea { anchors.fill: parent }
        Text { id: pt; x: 22; y: 20; anchors.left: parent.left; anchors.leftMargin: 22; text: Tr.t("Error report"); color: Tokens.text
               font.family: Tokens.font; font.pixelSize: 20; font.bold: true }
        Text { id: pn; anchors.left: parent.left; anchors.leftMargin: 22; anchors.top: pt.bottom; anchors.topMargin: 6
               width: parent.width - 44; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignLeft
               color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.8
               text: Tr.t("This is all the report holds. Your user name, the PC's name and folders are removed. \"Open on GitHub\" opens it in your browser. You can still change it or not send it.") }
        Rectangle {
            anchors.left: parent.left; anchors.right: parent.right; anchors.margins: 22
            anchors.top: pn.bottom; anchors.topMargin: 14; anchors.bottom: btns.top; anchors.bottomMargin: 14
            radius: 10; color: Tokens.well; clip: true
            Flickable {
                id: fl
                anchors.fill: parent; anchors.margins: 12
                contentWidth: width; contentHeight: body.height
                boundsBehavior: Flickable.StopAtBounds
                LayoutMirroring.enabled: false
                TextEdit { id: body; objectName: "errBody"; width: fl.width; readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap
                           text: root.text; color: Tokens.text; font.family: "Consolas"; font.pixelSize: 12 }
            }
        }
        Row {
            id: btns
            anchors.left: parent.left; anchors.leftMargin: 22; anchors.bottom: parent.bottom; anchors.bottomMargin: 18; spacing: 8
            Pill { objectName: "errOpen"; primary: true; icon: "export"; label: Tr.t("Open on GitHub")
                   onClicked: { backend.errorReportOpen(); root.reading = false } }
            Pill { icon: "file"; label: Tr.t("Copy"); onClicked: { backend.copyText(root.text); backend.errorReportDismiss() } }
            Pill { label: Tr.t("Not now"); onClicked: root.close() }
        }
    }
}
