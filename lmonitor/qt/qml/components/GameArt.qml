import QtQuick
import Lmonitor
import "."

// A game's tile: its own icon when Windows still knows its program file (1.42.0, exe: lmonitor/qt/gameicon.py), else its first
// letter on a quiet color of its own (always the same for one name).
Rectangle {
    id: root
    property string name: ""
    property string exe: ""
    property bool bench: false
    readonly property bool real: !bench && pic.status === Image.Ready && pic.implicitWidth > 1
    width: 36; height: width; radius: width * 0.25
    readonly property var tones: ["#4D6A8C", "#8C6A4D", "#6A5A8C", "#4D8C7A", "#8C4D5E", "#5E7A4D", "#7A6A4D", "#4D5E8C"]
    color: { if (bench) return "#5A6370"
             if (real) return Tokens.well
             var h = 0; for (var i = 0; i < name.length; ++i) h = (h * 31 + name.charCodeAt(i)) % 9973
             return tones[h % tones.length] }
    Text { visible: !root.bench && !root.real; anchors.centerIn: parent; text: root.name.substring(0, 1).toUpperCase(); color: "white"
           font.family: Tokens.font; font.pixelSize: Math.round(root.width * 0.36); font.weight: Font.Bold }
    Image {
        id: pic
        anchors.centerIn: parent; width: Math.round(root.width * 0.78); height: width; visible: root.real
        asynchronous: true; smooth: true; mipmap: true; fillMode: Image.PreserveAspectFit
        source: root.exe !== "" && !root.bench && backend.gameIcons === true ? "image://gameicon/" + encodeURIComponent(root.exe) : ""
        transform: Scale { origin.x: pic.width / 2; xScale: Tr.rtl ? -1 : 1 }       // never mirrored
    }
    Icon { visible: root.bench; anchors.centerIn: parent; name: "play"; color: "white"; size: root.width * 0.45 }
}
