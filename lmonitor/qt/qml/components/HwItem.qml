import QtQuick
import QtQuick.Window
import Lmonitor
import "../Lmonitor/terms.js" as Terms
import "."

// One part on the Hardware page (1.40.0): its name with its live readings; a click opens its facts
// under it and a button that shows it on the drawing. facts: [[name, value], ...], empty ones are
// left out. part: the part of the Your PC drawing ("" = none).
Item {
    id: root
    property string icon: ""
    property string title: ""
    property var metrics: []                      // texts, joined with dots
    property var metricColors: []                 // theirs, in the same order (a hot temperature)
    property string small: ""                     // a word before the readings ("est.")
    property var facts: []
    property string part: ""
    property bool first: false
    property bool open: false
    property string whyKind: ""                   // 1.41.0: a reading of this kind is missing -> its "i" (WhyDot)
    property bool whyMissing: false
    readonly property var shown: facts.filter(function (f) { return f && f[1] !== "" && f[1] !== null && f[1] !== undefined })
    readonly property var seen: metrics.filter(function (x) { return x !== "" && x !== "—" && x !== undefined })
    width: parent ? parent.width : 400
    height: visible ? head.height + body.height : 0
    Rectangle { visible: !root.first; x: 16; width: parent.width - 16; height: 1; color: Tokens.line }
    Item {
        id: head
        width: parent.width; height: Math.max(56, ttl.height + 18)
        activeFocusOnTab: true
        Accessible.role: Accessible.Button; Accessible.name: root.title
        Keys.onSpacePressed: root.open = !root.open
        Keys.onReturnPressed: root.open = !root.open
        FocusRing { gap: -3; radius: 14 }
        Rectangle { anchors.fill: parent; anchors.margins: 2; radius: 14; color: ma.containsMouse ? Tokens.well : "transparent" }
        Rectangle { x: 16; anchors.verticalCenter: parent.verticalCenter; width: 34; height: 34; radius: 9; color: Tokens.well
                    Icon { anchors.centerIn: parent; name: root.icon || "dots"; size: 19; stroke: 1.8
                           color: root.part === "cpu" ? Tokens.cpu : root.part === "gpu" ? Tokens.gpu : Tokens.sub } }
        Text { id: ttl; x: 62; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 62 - mrow.width - 52
               wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight
               text: root.title; color: Tokens.text; font.family: Tokens.font; font.pointSize: 11; font.weight: Font.DemiBold }
        Row {                                     // the readings, left to right in both languages
            id: mrow
            z: 1                                  // above the row's click area: the "i" takes its own click
            anchors.right: parent.right; anchors.rightMargin: 38; anchors.verticalCenter: parent.verticalCenter; spacing: 6
            layoutDirection: Tr.rtl ? Qt.RightToLeft : Qt.LeftToRight
            Text { visible: root.small !== ""; text: root.small; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 9; anchors.verticalCenter: parent.verticalCenter }
            Repeater {
                model: root.seen.length
                Row { spacing: 6; layoutDirection: Tr.rtl ? Qt.RightToLeft : Qt.LeftToRight
                      Text { visible: index > 0; text: "·"; color: Tokens.dim; font.family: Tokens.font; font.pointSize: 10.6 }
                      Text { text: root.seen[index] || ""; color: root.metricColors[index] || Tokens.text
                             font.family: Tokens.font; font.pointSize: 10.6; font.weight: Font.Bold } }
            }
            WhyDot { kind: root.whyKind || "cpu"; missing: root.whyKind !== "" && root.whyMissing; anchors.verticalCenter: parent.verticalCenter }
        }
        Icon { anchors.right: parent.right; anchors.rightMargin: 14; anchors.verticalCenter: parent.verticalCenter; name: "chev"; color: Tokens.dim; opacity: 0.75
               rotation: root.open ? 90 : 0; Behavior on rotation { NumberAnimation { duration: Motion.ms(220); easing.type: Easing.OutCubic } } }
        MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.open = !root.open }
    }
    Fold {
        id: body
        y: head.height; width: parent.width; open: root.open; gap: 14
        Column {
            id: inner
            x: 62; width: parent.width - 78; spacing: 9
            Repeater {
                model: body.built ? root.shown.length : 0
                Item {
                    readonly property var fact: root.shown[index] || ["", ""]
                    width: inner.width; height: Math.max(20, fv.height)
                    InfoDot { term: Terms.of(parent.fact[0]); x: Math.min(180, fl.implicitWidth + 7); y: 2 }
                    Text { id: fl; width: 196; elide: Text.ElideRight; text: Tr.t(parent.fact[0]); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 10 }
                    Text { id: fv; x: 204; width: parent.width - 204; wrapMode: Text.WordWrap; text: Tr.val(parent.fact[1]); color: Tokens.text
                           font.family: Tokens.font; font.pointSize: 10; font.weight: Font.DemiBold }
                }
            }
            Item { width: 1; height: 3 }
            Pill { visible: root.part !== ""; icon: "pin"; label: Tr.t("Show on the map"); onClicked: Window.window.openPart(root.part) }
        }
    }
}
