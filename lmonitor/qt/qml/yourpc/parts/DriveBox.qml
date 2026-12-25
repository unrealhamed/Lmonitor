import QtQuick
import Lmonitor
import "../draw.js" as D

// The closed metal case of a drive with a cable: a flat SSD, a hard disk (the round of its platter shows on it) or, when Windows
// does not say which, a plain one. Drawn in units of its own (150 / 146 wide), as large as `at` says.
Item {
    id: b
    property var rig
    property var at: [0, 0, 96, 67]
    property string kind: "ssd"             // ssd, hdd, drive
    property real z0: 0
    property real high: hdd ? 14 : 6
    property string label: hdd ? "HDD" : "SSD"
    property string sub: ""
    readonly property bool hdd: kind === "hdd"
    readonly property real vw: hdd ? 146 : 150
    readonly property real vh: at[3] * vw / at[2]
    readonly property color edge: Tokens.light ? "#8492A5" : "#59636F"
    // where the platter and the arm are, also for the opened drive (details/DriveLift.qml)
    readonly property real pr: vh * 0.435
    readonly property var disc: [pr + 7, vh / 2, pr]
    readonly property var arm: [vw * 0.735, vh * 0.8]
    x: at[0]; y: at[1]; width: vw; height: vh; scale: at[2] / vw; transformOrigin: Item.TopLeft
    component Round: Rectangle { property var c: [0, 0, 1]; x: c[0] - c[2]; y: c[1] - c[2]; width: 2 * c[2]; height: width; radius: c[2]; color: "transparent"; border.width: 1.2; border.color: b.edge }
    Slab {
        rig: b.rig; box: [0, 0, b.vw, b.vh]; z0: b.z0; high: b.high; r: b.hdd ? 4 : 6; line: Tokens.light ? "#66748A" : "#59636F"; lw: 1.2
        shade: Gradient { GradientStop { position: 0; color: Tokens.light ? "#EEF2F6" : "#333B47" } GradientStop { position: 1; color: Tokens.light ? "#BCC6D2" : "#1C2129" } }
        Rectangle { x: b.vw - 4; y: b.vh * 0.2; width: 6; height: b.vh * 0.6; radius: 1.5; color: Tokens.light ? Tokens.ypDie : "#0A0D11"; visible: b.z0 === 0 }
        Sketch { fill: Tokens.light ? "#8492A5" : "#6B7686"; d: D.circle(7, 7, 2.2) + D.circle(7, b.vh - 7, 2.2) + D.circle(b.vw - 7, 7, 2.2) + D.circle(b.vw - 7, b.vh - 7, 2.2) }
        Item {
            visible: b.hdd
            Round { c: [b.disc[0], b.disc[1], b.pr * 0.95]; border.width: 1.5 }
            Round { c: [b.disc[0], b.disc[1], b.pr * 0.27]; color: Tokens.light ? "#D5DCE5" : "#262D37" }
            Round { c: [b.arm[0], b.arm[1], 8]; color: Tokens.light ? "#D5DCE5" : "#262D37" }
            Rectangle { x: b.vw * 0.67; y: 12; width: b.vw * 0.27; height: b.vh * 0.46; radius: 2.5; color: Tokens.light ? "#FFFFFF" : "#8B96A5"
                        Text { anchors.fill: parent; anchors.margins: 3; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; text: b.label; color: "#1C2129"
                               font.family: Tokens.font; font.pixelSize: 13; font.weight: Font.ExtraBold; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 6 } }
        }
        Rectangle {
            visible: !b.hdd; x: 13; y: 15; width: b.vw - 40; height: b.vh - 30; radius: 4; color: Tokens.light ? "#F7F9FB" : "#3F4958"
            Rectangle { width: 6; height: parent.height; radius: 2; color: b.kind === "ssd" ? Tokens.cyan : Tokens.ypCaps }
            Column {
                anchors.verticalCenter: parent.verticalCenter; x: 15; width: parent.width - 20
                Text { width: parent.width; text: b.label; color: Tokens.light ? "#1D2430" : "#E8EBF0"; font.family: Tokens.font; font.pixelSize: 21; font.weight: Font.ExtraBold; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 9 }
                Text { width: parent.width; visible: text !== ""; text: b.sub; color: Tokens.light ? "#5B6574" : "#AEB8C6"; font.family: Tokens.font; font.pixelSize: 11; font.weight: Font.Bold; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 6 }
            }
        }
    }
}
