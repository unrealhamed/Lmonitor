import QtQuick
import Lmonitor
import "../components"
import "ease.js" as E

// The 2D layer of the startup intro (the prototype's .ov): the app's own background, the
// Lmonitor mark (0 .. 1.45 s) and this computer's brand (1.0 .. 2.8 s),
// as plain QML bound to the intro's clock t (Intro2D.qml plays the laptop / desktop PC above it).
Item {
    id: ov
    property real t: 0
    property var plan: ({})
    property bool laptop: true
    property real fadeK: 0                       // the background fades into the app
    readonly property real s: Math.min(width / 1600, height / 900)
    readonly property real ox: (width - 1600 * s) / 2
    readonly property real oy: (height - 900 * s) / 2

    Item {
        id: bg
        anchors.fill: parent
        opacity: 1 - ov.fadeK
        visible: opacity > .001
        // exactly what the app itself is drawn on, in light and in dark: when the app takes over,
        // nothing behind the drawing changes (1.40.0: in light mode the stage was black and the
        // start ended in a jump from black to white)
        Rectangle { anchors.fill: parent; color: Tokens.bg0 }
        Wallpaper { anchors.fill: parent; mirrored: false }
    }
    Item {
        id: canvas
        x: ov.ox; y: ov.oy; width: 1600; height: 900
        scale: ov.s; transformOrigin: Item.TopLeft
            // ---- 1. the Lmonitor mark (0 - 1.45 s)
            Item {
                id: mark
                visible: ov.t < 1.5
                x: 800 - 300; y: 450 - 200; width: 600; height: 400     // a real size: a layer needs one
                readonly property real out: E.prog(ov.t, 0.95, 0.5, "inout")
                opacity: Math.pow(1 - out, 3)          // clears faster than it shrinks
                transform: [Scale { origin.x: 300; origin.y: 200; xScale: E.lerp(1, 0.55, mark.out); yScale: xScale }, Translate { y: -110 * mark.out }]
                Item { x: 300; y: 200
                Item {
                    id: icon                         // the Lmonitor logo (1.28.1): pops in, a light passes over it
                    readonly property real k: E.prog(ov.t, 0, 0.55, "pop")
                    x: -42; y: -66; width: 84; height: 84
                    scale: E.lerp(0.2, 1, k); opacity: Math.min(1, k * 2.5)
                    Repeater { model: 8              // a soft light: faint circles over each other, no hard edge
                               Rectangle { anchors.centerIn: parent; width: 100 + index * 16; height: width; radius: width / 2; color: "#2DD4A0"; opacity: 0.03 } }
                    Image { anchors.fill: parent; source: "../Lmonitor/logo.png"; sourceSize.width: 168; sourceSize.height: 168
                            smooth: true; mipmap: true }
                    // the light sweep, 0.25 .. 0.8 s. 1.42.0: a white copy of the logo seen through a few narrow windows that
                    // move over it - so the light has the logo's own round shape (it was a square), also without layers
                    Item {
                        id: sweep
                        anchors.fill: parent
                        readonly property real p: E.prog(ov.t, 0.25, 0.55, "ease")
                        visible: p > 0 && p < 1
                        Repeater { model: 6
                            Item {
                                readonly property real w: 34 - index * 6
                                readonly property real at: -20 + 124 * sweep.p - w / 2
                                x: Math.max(0, at); width: Math.max(0, Math.min(84, at + w) - x); height: 84; clip: true; opacity: 0.085
                                Image { x: -parent.x; width: 84; height: 84; source: "../Lmonitor/logo_light.png"; smooth: true }
                            } }
                    }
                }
                Text {
                    readonly property real k: E.prog(ov.t, 0.3, 0.5, "out")
                    x: -150; width: 300; y: 32 + 14 * (1 - k); horizontalAlignment: Text.AlignHCenter
                    text: "Lmonitor"; color: Tokens.text; opacity: k
                    font.family: Tokens.fontDisplay; font.pixelSize: 32; font.weight: Font.ExtraBold
                }
                }
            }

            // ---- 2. the brand (1.0 - 2.8 s; short: 0 - 0.65 s)
            Item {
                id: brandStep
                visible: ov.t >= 0.95 && ov.t < 2.85
                x: 0; y: 450 - 200; width: 1600; height: 400               // a real size: a layer needs one
                readonly property real out: E.prog(ov.t, 2.25, 0.55, "inout")
                opacity: 1 - out
                transform: Scale { origin.x: 800; origin.y: 200; xScale: E.lerp(1, 1.25, brandStep.out); yScale: xScale }
                Item { x: 800; y: 200
                // the light streak behind the name
                Rectangle {
                    id: streak
                    readonly property real k: E.prog(ov.t, 1.0, 1.0, "line")
                    x: -nameRow.width * 1.1; y: -4; width: nameRow.width * 2.2; height: 2
                    opacity: k < 0.6 ? 1 : 1 - (k - 0.6) / 0.4
                    transform: Scale { origin.x: nameRow.width * 1.1; xScale: Math.min(1, streak.k / 0.6) * (1 + 0.1 * Math.max(0, (streak.k - 0.6) / 0.4)) }
                    gradient: Gradient { orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: "transparent" } GradientStop { position: 0.5; color: Qt.rgba(0.23, 0.69, 1, 0.9) } GradientStop { position: 1; color: "transparent" } }
                }
                // the name, letter by letter
                Item {
                    id: nameBox
                    x: -nameRow.width / 2 + 11; y: -46; width: nameRow.width; height: 92
                    Row {
                        id: nameRow
                        spacing: 0
                        Repeater {
                            model: (ov.plan.brand || "").split("")
                            Item {
                                readonly property real k: E.prog(ov.t, 1.0 + index * 0.07, 0.6, "letter")
                                width: letter.implicitWidth + 22; height: 92
                                opacity: Math.min(1, k * 1.6)
                                transform: [Rotation { axis { x: 1; y: 0; z: 0 } origin.y: 46; angle: -70 * (1 - Math.min(1, k)) },
                                            Translate { y: 40 * (1 - k) }]
                                Text { id: letter; text: modelData; color: Tokens.light ? "#5B6677" : "#AEB8C6"
                                       font.family: Tokens.font; font.pixelSize: 92; font.weight: Font.ExtraBold }
                                // the metallic shine passing over the letters
                                Item {
                                    clip: true; height: 92
                                    readonly property real sk: E.prog(ov.t, 1.55, 1.1, "ease")
                                    readonly property real bandX: -200 + (nameRow.width + 400) * sk - parent.x
                                    x: Math.max(0, bandX); width: Math.max(0, Math.min(letter.width, bandX + 140) - Math.max(0, bandX))
                                    visible: sk > 0 && sk < 1 && width > 0
                                    Text { x: -parent.x; text: modelData; color: "white"; font.family: Tokens.font; font.pixelSize: 92; font.weight: Font.ExtraBold }
                                }
                            }
                        }
                    }
                }
                // the short blue line and the subtitle
                Rectangle {
                    readonly property real k: E.prog(ov.t, 1.45, 0.7, "line")
                    x: -210 * k; y: 64; width: 420 * k; height: 2
                    gradient: Gradient { orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: "transparent" } GradientStop { position: 0.5; color: "#3AB0FF" } GradientStop { position: 1; color: "transparent" } }
                }
                Text {
                    x: -500; width: 1000; y: 82; horizontalAlignment: Text.AlignHCenter
                    opacity: E.prog(ov.t, 1.6, 0.5, "ease")
                    textFormat: Text.StyledText
                    text: Tr.line(Tr.t("Found: ") + "@@" + Tr.t(ov.laptop ? "Laptop" : "Desktop") + "##"        // the tags go in after the direction is set
                                  + [ov.laptop ? ov.plan.family || "" : ov.plan.board || ov.plan.family || "", ov.plan.cpu || "", ov.plan.gpu || ""].filter(function (x) { return x !== "" }).map(function (x) { return " · " + x }).join("")).replace("@@", "<b><font color='" + Tokens.text + "'>").replace("##", "</font></b>")
                    color: Tokens.sub; font.family: Tokens.font; font.pixelSize: 15
                }
                }
            }
    }
}
