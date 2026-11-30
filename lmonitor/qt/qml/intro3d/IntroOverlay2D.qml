import QtQuick
import QtQuick.Effects
import QtQuick.Shapes
import Lmonitor
import "../components"
import "ease.js" as E

// The 2D layer of the startup intro (the prototype's .ov): the dark background with its radial
// light and vignette, the Lmonitor mark (0 .. 1.45 s) and this computer's brand (1.0 .. 2.8 s),
// as plain QML bound to the intro's clock t. Laptop: the 3D view plays above the background.
// Desktop / no 3D: only this layer plays, then fades into the app.
Item {
    id: ov
    property real t: 0
    property var plan: ({})
    property bool laptop: true
    property real fadeK: 0                       // the background fades into the app
    property real fadeMark: 1                    // the mark / brand themselves (desktop: they fade with it)
    property bool lite: false                    // the 2D intro: no layers / blur / glow (weak PCs)
    property bool warm: false                    // the 3D intro's warm-up: make the effects once (their shaders) before they are needed
    readonly property bool fx: !lite && GraphicsInfo.api !== GraphicsInfo.Software
    readonly property real s: Math.min(width / 1600, height / 900)
    readonly property real ox: (width - 1600 * s) / 2
    readonly property real oy: (height - 900 * s) / 2

    Item {
        id: bg
        anchors.fill: parent
        opacity: 1 - ov.fadeK
        visible: opacity > .001
        Shape {
            anchors.fill: parent
            ShapePath {
                strokeWidth: -1
                fillGradient: RadialGradient {
                    centerX: ov.width / 2; centerY: ov.height * 0.45; focalX: centerX; focalY: centerY
                    centerRadius: Math.max(ov.width, ov.height) * 0.7; focalRadius: 0
                    GradientStop { position: 0; color: "#121A26" } GradientStop { position: 0.7; color: "#0B0E13" } GradientStop { position: 1; color: "#0B0E13" }
                }
                PathRectangle { x: 0; y: 0; width: ov.width; height: ov.height }
            }
        }
    }
    Item {
        id: canvas
        x: ov.ox; y: ov.oy; width: 1600; height: 900
        scale: ov.s; transformOrigin: Item.TopLeft
        opacity: ov.fadeMark
            // ---- 1. the Lmonitor mark (0 - 1.45 s)
            Item {
                id: mark
                visible: !false && ov.t < 1.5
                x: 800 - 300; y: 450 - 200; width: 600; height: 400     // a real size: a layer needs one
                readonly property real out: E.prog(ov.t, 0.95, 0.5, "inout")
                opacity: ov.lite ? Math.pow(1 - out, 3) : 1 - out          // lite: no blur to hide it, so it clears faster
                transform: [Scale { origin.x: 300; origin.y: 200; xScale: E.lerp(1, 0.55, mark.out); yScale: xScale }, Translate { y: -110 * mark.out }]
                layer.enabled: (out > 0.01 || ov.warm) && ov.fx
                layer.effect: MultiEffect { blurEnabled: true; blurMax: 16; blur: 0.5 * mark.out }
                Item { x: 300; y: 200
                Rectangle {
                    id: icon
                    readonly property real k: E.prog(ov.t, 0, 0.55, "pop")
                    x: -42; y: -66; width: 84; height: 84; radius: 24; color: Tokens.accent
                    scale: E.lerp(0.2, 1, k); opacity: Math.min(1, k * 2.5)
                    Rectangle { anchors.centerIn: parent; width: 150; height: 150; radius: 75; z: -1; color: Tokens.accent; opacity: 0.18 }
                    Item {                          // the pulse line, drawn in from the left
                        x: (parent.width - 44) / 2 - 2; y: (parent.height - 44) / 2; height: 44
                        width: 48 * E.prog(ov.t, 0.25, 0.55, "ease"); clip: true
                        visible: width > 0.5
                        Shape {
                            x: 2; width: 44; height: 44
                            ShapePath {
                                strokeColor: "#06121D"; strokeWidth: 2.4 * 44 / 24 / 1.8; fillColor: "transparent"
                                capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
                                PathSvg { path: "M5.5,22 h7.3 l5.5,-12.8 7.3,25.7 5.5,-12.8 h7.3" }
                            }
                        }
                    }
                }
                Text {
                    readonly property real k: E.prog(ov.t, 0.3, 0.5, "out")
                    x: -150; width: 300; y: 32 + 14 * (1 - k); horizontalAlignment: Text.AlignHCenter
                    text: "Lmonitor"; color: "#E6EAF0"; opacity: k
                    font.family: Tokens.fontDisplay; font.pixelSize: 32; font.weight: Font.ExtraBold
                }
                }
            }

            // ---- 2. the brand (1.0 - 2.8 s; short: 0 - 0.65 s)
            Item {
                id: brandStep
                visible: ov.warm || ov.t >= 0.95 && ov.t < 2.85
                x: 0; y: 450 - 200; width: 1600; height: 400               // a real size: a layer needs one
                readonly property real out: false ? E.prog(ov.t, 0.42, 0.25, "inout") : E.prog(ov.t, 2.25, 0.55, "inout")
                readonly property real shortIn: false ? E.prog(ov.t, 0, 0.22, "out") : 1
                opacity: (1 - out) * shortIn
                transform: Scale { origin.x: 800; origin.y: 200; xScale: E.lerp(1, 1.25, brandStep.out); yScale: xScale }
                layer.enabled: (out > 0.01 || ov.warm) && ov.fx
                layer.effect: MultiEffect { blurEnabled: true; blurMax: 32; blur: 0.6 * brandStep.out }
                Item { x: 800; y: 200
                // the light streak behind the name
                Rectangle {
                    id: streak
                    readonly property real k: false ? 1 : E.prog(ov.t, 1.0, 1.0, "line")
                    x: -nameRow.width * 1.1; y: -4; width: nameRow.width * 2.2; height: 2
                    opacity: false ? 0.6 : (k < 0.6 ? 1 : 1 - (k - 0.6) / 0.4)
                    transform: Scale { origin.x: nameRow.width * 1.1; xScale: false ? 1 : Math.min(1, streak.k / 0.6) * (1 + 0.1 * Math.max(0, (streak.k - 0.6) / 0.4)) }
                    gradient: Gradient { orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: "transparent" } GradientStop { position: 0.5; color: Qt.rgba(0.23, 0.69, 1, 0.9) } GradientStop { position: 1; color: "transparent" } }
                }
                // the name, letter by letter
                Item {
                    id: nameBox
                    x: -nameRow.width / 2 + 11; y: -46; width: nameRow.width; height: 92
                    readonly property real glow: false ? 0.2 : E.frames([[0, 0], [0.4, 0.7], [1, 0.2]], E.prog(ov.t, 1.5, 1.4), "ease")
                    layer.enabled: (width > 0 || ov.warm) && ov.fx
                    layer.effect: MultiEffect { shadowEnabled: true; shadowColor: Qt.rgba(0.23, 0.69, 1, nameBox.glow); shadowBlur: 0.8 * nameBox.glow + 0.1
                                                shadowHorizontalOffset: 0; shadowVerticalOffset: 0 }
                    Row {
                        id: nameRow
                        spacing: 0
                        Repeater {
                            model: (ov.plan.brand || "").split("")
                            Item {
                                readonly property real k: false ? 1 : E.prog(ov.t, 1.0 + index * 0.07, 0.6, "letter")
                                width: letter.implicitWidth + 22; height: 92
                                opacity: Math.min(1, k * 1.6)
                                transform: [Rotation { axis { x: 1; y: 0; z: 0 } origin.y: 46; angle: -70 * (1 - Math.min(1, k)) },
                                            Translate { y: 40 * (1 - k) }]
                                Text { id: letter; text: modelData; color: "#AEB8C6"
                                       font.family: Tokens.font; font.pixelSize: 92; font.weight: Font.ExtraBold }
                                // the metallic shine passing over the letters
                                Item {
                                    clip: true; height: 92
                                    readonly property real sk: false ? 1 : E.prog(ov.t, 1.55, 1.1, "ease")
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
                    readonly property real k: false ? 1 : E.prog(ov.t, 1.45, 0.7, "line")
                    x: -210 * k; y: 64; width: 420 * k; height: 2
                    gradient: Gradient { orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: "transparent" } GradientStop { position: 0.5; color: "#3AB0FF" } GradientStop { position: 1; color: "transparent" } }
                }
                Text {
                    x: -500; width: 1000; y: 82; horizontalAlignment: Text.AlignHCenter
                    opacity: false ? 1 : E.prog(ov.t, 1.6, 0.5, "ease")
                    textFormat: Text.StyledText
                    text: Tr.line(Tr.t("Detected: ") + "<b><font color='#E6EAF0'>" + Tr.t(ov.laptop ? "Laptop" : "Desktop") + "</font></b>"
                                  + [ov.laptop ? ov.plan.family || "" : ov.plan.board || ov.plan.family || "", ov.plan.cpu || "", ov.plan.gpu || ""].filter(function (x) { return x !== "" }).map(function (x) { return " · " + x }).join(""))
                    color: "#8A93A3"; font.family: Tokens.font; font.pixelSize: 15
                }
                }
            }
    }
    Shape {                                      // the vignette
        anchors.fill: parent
        opacity: 1 - ov.fadeK
        visible: opacity > .001
        ShapePath {
            strokeWidth: -1
            fillGradient: RadialGradient {
                centerX: ov.width / 2; centerY: ov.height * 0.45; focalX: centerX; focalY: centerY
                centerRadius: Math.max(ov.width, ov.height) * 0.75; focalRadius: 0
                GradientStop { position: 0; color: "transparent" } GradientStop { position: 0.55; color: "transparent" } GradientStop { position: 1; color: Qt.rgba(0, 0, 0, 0.55) }
            }
            PathRectangle { x: 0; y: 0; width: ov.width; height: ov.height }
        }
    }
}
