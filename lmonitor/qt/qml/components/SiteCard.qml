import QtQuick
import QtQuick.Shapes
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

// 1.44.0: a required update whose download is slow or failed: the way to get the new version from the website.
// It fades in and slides up a little. Its border turns slowly and now and then a light passes over it: 30 steps a second at
// most, none while it is hidden or nobody works with the window, none in Lite mode, Power saver or with Windows' animations off.
Item {
    id: root
    property bool open: false
    property bool live: true                      // the window is on screen and somebody works with it
    property real k: open ? 1 : 0
    Behavior on k { NumberAnimation { duration: Motion.ms(450); easing.type: Easing.OutCubic } }
    width: parent ? parent.width : 460; height: Math.round(box.height * k)
    visible: k > 0; opacity: k; clip: k < 1
    property real t: 0                            // s; the border goes round in 6, the light passes every 3.5
    property real late: 0
    FrameAnimation { running: root.open && root.visible && root.live && !Motion.still && !Motion.resting
                     onTriggered: { root.late += frameTime; if (root.late >= 0.0325) { root.t = (root.t + root.late) % 42; root.late = 0 } } }
    readonly property color ca: Tokens.logoA
    readonly property color cb: Tokens.logoB

    Item {
        id: box
        y: 8 * (1 - root.k); width: parent.width; height: col.height + 34
        Shape {
            anchors.fill: parent
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                strokeWidth: -1
                fillGradient: ConicalGradient {
                    centerX: box.width / 2; centerY: box.height / 2; angle: -60 * root.t
                    GradientStop { position: 0; color: root.ca }
                    GradientStop { position: 0.25; color: root.cb }
                    GradientStop { position: 0.5; color: Tokens.tint(root.cb, 0.15) }
                    GradientStop { position: 0.75; color: Tokens.tint(root.ca, 0.15) }
                    GradientStop { position: 1; color: root.ca }
                }
                PathRectangle { width: box.width; height: box.height; radius: 16 }
            }
        }
        Rectangle { anchors.fill: parent; anchors.margins: 1.2; radius: 15; color: Tokens.light ? "#FBFCFE" : "#1B1D23" }
        Rectangle {                              // the light: part of the panel's own shape, so it never shows an edge
            id: light
            readonly property real p: -0.3 + 1.6 * Math.min(1, (root.t % 3.5) / 2.1)
            readonly property real peak: Math.max(0, Math.min(1, Math.min(p + 0.3, 1.3 - p) / 0.3)) * (Tokens.light ? 0.10 : 0.06)
            readonly property color c: Tokens.light ? root.cb : "white"
            anchors.fill: parent; anchors.margins: 1.2; radius: 15; visible: peak > 0
            gradient: Gradient { orientation: Gradient.Horizontal
                GradientStop { position: Math.max(0, Math.min(1, light.p - 0.18)); color: Tokens.tint(light.c, 0) }
                GradientStop { position: Math.max(0, Math.min(1, light.p)); color: Tokens.tint(light.c, light.peak) }
                GradientStop { position: Math.max(0, Math.min(1, light.p + 0.18)); color: Tokens.tint(light.c, 0) } }
        }
        Column {
            id: col
            x: 18; y: 17; width: parent.width - 36; spacing: 11
            Item {
                width: parent.width; height: 38
                Rectangle { width: 32; height: 32; radius: 9; anchors.verticalCenter: parent.verticalCenter; color: Tokens.tint(root.cb, 0.12)
                            Icon { anchors.centerIn: parent; name: "globe"; size: 17; stroke: 1.7; color: root.cb } }
                Column {
                    x: 42; width: parent.width - x; anchors.verticalCenter: parent.verticalCenter; spacing: 1
                    Text { text: Tr.t("Download it from the website"); color: Tokens.text; font.family: Tokens.font; font.pixelSize: 15; font.weight: Font.Bold }
                    Text { text: Tr.t("The same version, straight from the Lmonitor website"); color: Tokens.sub; font.family: Tokens.font; font.pixelSize: 12 }
                }
            }
            Rectangle {                          // the link; its name and arrow run left to right in both languages
                id: link
                width: parent.width; height: 42; radius: 11
                color: ma.containsMouse ? Tokens.tint(root.cb, 0.08) : Tokens.fg(0.04)
                border.width: 1; border.color: ma.containsMouse ? Tokens.tint(root.cb, 0.4) : Tokens.line
                Behavior on color { ColorAnimation { duration: Motion.ms(200) } }
                Behavior on border.color { ColorAnimation { duration: Motion.ms(200) } }
                scale: ma.pressed ? 0.985 : 1
                Behavior on scale { NumberAnimation { duration: Motion.ms(90) } }
                activeFocusOnTab: root.open
                Accessible.role: Accessible.Link; Accessible.name: "Lmonitor website"
                Keys.onSpacePressed: backend.openWebsite()
                Keys.onReturnPressed: backend.openWebsite()
                FocusRing { gap: -1; radius: 11 }
                // a text takes one colour: each letter gets its own step between the logo's two
                function shaded(s) {
                    var out = ""
                    for (var i = 0; i < s.length; ++i) {
                        var c = Motion.mix(root.ca, root.cb, i / (s.length - 1))
                        out += s[i] === " " ? "&nbsp;" : "<font color=\"" + String(Qt.rgba(c.r, c.g, c.b, 1)) + "\">" + s[i] + "</font>"
                    }
                    return out
                }
                Item {
                    anchors.fill: parent
                    transform: Scale { origin.x: link.width / 2; xScale: Tr.rtl ? -1 : 1 }
                    Text { x: 14; anchors.verticalCenter: parent.verticalCenter; textFormat: Text.StyledText; text: link.shaded("Lmonitor website")
                           font.family: Tokens.font; font.pixelSize: 15; font.weight: Font.Bold }
                    Icon { name: "out"; size: 15; stroke: 2.2; color: root.cb; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                           property real d: ma.containsMouse ? 2 : 0
                           Behavior on d { NumberAnimation { duration: Motion.ms(200) } }
                           anchors.rightMargin: 14 - d; anchors.verticalCenterOffset: -d }
                }
                MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: backend.openWebsite() }
            }
            Text { width: parent.width; wrapMode: Text.WordWrap; lineHeight: 1.15; color: Tokens.sub; font.family: Tokens.font; font.pixelSize: 12
                   text: Tr.t("Download the setup file and run it. Your settings and sessions stay as they are.") }
        }
    }
}
