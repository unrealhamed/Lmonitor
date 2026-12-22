import QtQuick
import QtQuick.Shapes
import Lmonitor
import "."                      // components/Text.qml

// The small moving picture of one "What's new" slide. One clock `t` (0..1, again and again)
// drives everything, so nothing runs while the box is closed (`running`).
// art: netusage / hours / meter / frametime / smooth / anything else (a plain pulse)
Item {
    id: art
    property string kind: ""
    property bool running: false
    property real t: 0
    readonly property color cDown: Tokens.cyan
    readonly property color cUp: Tokens.violet
    NumberAnimation on t { from: 0; to: 1; duration: 3600; loops: Animation.Infinite; running: art.running }
    onRunningChanged: if (running) t = 0

    function clamp(x) { return Math.max(0, Math.min(1, x)) }
    function ease(x) { x = clamp(x); return 1 - Math.pow(1 - x, 3) }
    // 0 -> 1 between t = a and t = b
    function step(a, b) { return ease((t - a) / (b - a)) }

    // ---- network usage: day bars grow one after the other, one day gets picked
    Item {
        visible: art.kind === "netusage"
        anchors.centerIn: parent; width: 300; height: 150
        readonly property var days: [0.35, 0.6, 0.25, 0.8, 0.5, 1.0, 0.45, 0.7, 0.3, 0.55]
        Repeater {
            model: 10
            Item {
                readonly property real g: art.step(0.03 * index, 0.03 * index + 0.3)
                readonly property real full: 118 * parent.days[index]
                x: index * 30; width: 30; height: 150
                Rectangle { visible: index === 5; anchors.fill: parent; anchors.margins: 1; radius: 5
                            opacity: art.step(0.5, 0.62); color: Tokens.accentA(0.16)
                            border.width: 1; border.color: Tokens.accent }
                Rectangle { id: nd; x: 7; width: 16; radius: 3; color: art.cDown
                            height: parent.full * 0.8 * parent.g; y: 142 - height }
                Rectangle { x: 7; width: 16; radius: 3; color: art.cUp
                            height: parent.full * 0.2 * parent.g; y: nd.y - height }
            }
        }
    }

    // ---- hour list: rows slide in, their bars fill, one row is chosen
    Column {
        visible: art.kind === "hours"
        anchors.centerIn: parent; width: 300; spacing: 6
        Repeater {
            model: [["14:00 - 15:00", 0.35, "420 MB"], ["15:00 - 16:00", 0.6, "730 MB"],
                    ["16:00 - 17:00", 1.0, "1.2 GB"], ["17:00 - 18:00", 0.2, "240 MB"]]
            Rectangle {
                readonly property real g: art.step(0.08 * index, 0.08 * index + 0.22)
                readonly property real pick: index === 2 ? art.step(0.6, 0.72) : 0
                width: 300; height: 32; radius: 7; opacity: g
                transform: Translate { x: (1 - g) * 40 }
                color: pick > 0 ? Tokens.accentA(0.16 * pick) : Tokens.fg(0.05)
                border.width: pick > 0.5 ? 1 : 0; border.color: Tokens.accent
                Text { x: 10; y: 4; text: modelData[0]; color: Tokens.text
                       font.family: Tokens.font; font.pixelSize: 11; font.bold: true }
                Text { anchors.right: parent.right; anchors.rightMargin: 10; y: 4; text: modelData[2]; color: Tokens.text
                       font.family: Tokens.font; font.pixelSize: 11; font.bold: true }
                Rectangle { x: 10; y: 22; width: 280; height: 4; radius: 2; color: Tokens.track
                            Rectangle { height: 4; radius: 2; color: art.cDown
                                        width: 280 * modelData[1] * art.step(0.08 * index + 0.15, 0.08 * index + 0.5) } }
            }
        }
    }

    // ---- own meter: a pulse once a "minute", the amount counts up
    Item {
        visible: art.kind === "meter"
        anchors.centerIn: parent; width: 300; height: 150
        readonly property real beat: (art.t * 4) % 1
        Rectangle { anchors.centerIn: dot; width: 26 + 70 * parent.beat; height: width; radius: width / 2
                    color: "transparent"; border.width: 2; border.color: Tokens.accent; opacity: 1 - parent.beat }
        Rectangle { id: dot; x: 40; y: 62; width: 26; height: 26; radius: 13; color: Tokens.accent }
        Text { x: 120; y: 36; text: (120 + Math.floor(art.t * 4) * 85 + Math.round(85 * art.ease(parent.beat * 2))) + " MB"
               color: Tokens.text; font.family: Tokens.font; font.pixelSize: 34; font.bold: true }
        Row { x: 120; y: 92; spacing: 5
              Repeater { model: 8
                         Rectangle { width: 14; height: 8 + 26 * [0.3, 0.6, 0.4, 0.9, 0.5, 0.7, 0.35, 0.8][index]
                                     radius: 2; color: art.cDown; anchors.bottom: parent.bottom
                                     opacity: index <= Math.floor(art.t * 8) ? 1 : 0.15 } } }
    }

    // ---- frame time: before (broken, "--") and now (one steady line being drawn)
    Canvas {
        id: ftCanvas
        visible: art.kind === "frametime"
        anchors.centerIn: parent; width: 300; height: 150
        readonly property real p: art.t
        onPChanged: if (visible) requestPaint()
        onVisibleChanged: if (visible) requestPaint()
        onPaint: {
            var ctx = getContext("2d"); ctx.reset()
            var dim = Tokens.fg(0.28), a = Tokens.accent
            ctx.lineWidth = 2.5; ctx.lineCap = "round"; ctx.lineJoin = "round"
            ctx.strokeStyle = dim                                   // before: pieces
            var segs = [[10, 60], [85, 120], [150, 205], [235, 290]]
            for (var i = 0; i < segs.length; ++i) {
                ctx.beginPath(); ctx.moveTo(segs[i][0], 38 + (i % 2) * 5); ctx.lineTo(segs[i][1], 40 - (i % 2) * 4); ctx.stroke()
            }
            var end = 10 + 280 * art.ease(p * 1.5)                  // now: one line
            ctx.strokeStyle = a; ctx.beginPath()
            for (var x = 10; x <= end; x += 6) {
                var y = 112 + Math.sin(x / 19) * 5 + Math.sin(x / 7) * 2
                if (x === 10) ctx.moveTo(x, y); else ctx.lineTo(x, y)
            }
            ctx.stroke()
            ctx.fillStyle = "white"; ctx.beginPath(); ctx.arc(end, 112 + Math.sin(end / 19) * 5 + Math.sin(end / 7) * 2, 3.5, 0, 2 * Math.PI); ctx.fill()
        }
        Text { x: 10; y: 6; text: "--  ms"; color: Tokens.fg(0.35); font.family: Tokens.font; font.pixelSize: 13; font.bold: true }
        Text { x: 10; y: 76; text: "7.0 ms"; color: Tokens.text; font.family: Tokens.font; font.pixelSize: 13; font.bold: true }
    }

    // ---- charts in one piece: two lines scrolling without a break
    Canvas {
        id: smCanvas
        visible: art.kind === "smooth"
        anchors.centerIn: parent; width: 300; height: 150
        readonly property real p: art.t
        onPChanged: if (visible) requestPaint()
        onVisibleChanged: if (visible) requestPaint()
        onPaint: {
            var ctx = getContext("2d"); ctx.reset()
            ctx.strokeStyle = Tokens.line; ctx.lineWidth = 1
            for (var g = 0; g < 3; ++g) { ctx.beginPath(); ctx.moveTo(0, 20 + g * 55); ctx.lineTo(300, 20 + g * 55); ctx.stroke() }
            var cols = [Tokens.cyan, Tokens.violet], off = p * 2 * Math.PI
            ctx.lineWidth = 2.5; ctx.lineJoin = "round"
            for (var k = 0; k < 2; ++k) {
                ctx.strokeStyle = cols[k]; ctx.beginPath()
                for (var x = 0; x <= 300; x += 5) {
                    var y = 50 + k * 50 + Math.sin(x / 30 + off * (k + 1)) * 16 + Math.sin(x / 11 + off * 2) * 4
                    if (x === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y)
                }
                ctx.stroke()
            }
        }
    }

    // ---- a new look: cards fall into place one by one
    Item {
        visible: art.kind === "design"
        anchors.centerIn: parent; width: 300; height: 150
        Rectangle { x: 0; y: 0; width: 70; height: 150; radius: 8; color: Tokens.bg1; border.width: 1; border.color: Tokens.line
                    opacity: art.step(0, 0.15)
                    Column { x: 10; y: 12; spacing: 9
                             Repeater { model: 5
                                        Row { spacing: 6; opacity: art.step(0.08 + index * 0.05, 0.2 + index * 0.05)
                                              Rectangle { width: 9; height: 9; radius: 3; color: index === 0 ? Tokens.accent : Tokens.lineStrong }
                                              Rectangle { width: 30; height: 7; radius: 3; y: 1; color: index === 0 ? Tokens.accentA(0.5) : Tokens.lineStrong } } } } }
        Repeater {
            model: 4
            Rectangle {
                readonly property real g: art.step(0.2 + index * 0.08, 0.42 + index * 0.08)
                x: 82 + (index % 2) * 112; y: 4 + Math.floor(index / 2) * 74 + (1 - g) * 18
                width: 104; height: 66; radius: 8; opacity: g
                color: Tokens.card; border.width: 1; border.color: Tokens.line
                Rectangle { x: 10; y: 10; width: 18; height: 18; radius: 5; color: Tokens.tint([Tokens.cyan, Tokens.violet, Tokens.green, Tokens.orange][index], 0.2) }
                Rectangle { x: 10; y: 38; width: 34 + 20 * parent.g; height: 10; radius: 3; color: Tokens.text; opacity: 0.85 }
                Rectangle { x: 10; y: 54; width: 70; height: 4; radius: 2; color: Tokens.lineStrong
                            Rectangle { width: parent.width * 0.6 * parent.parent.g; height: 4; radius: 2
                                        color: [Tokens.cyan, Tokens.violet, Tokens.green, Tokens.orange][index] } }
            }
        }
    }

    // ---- light and dark: a window turns from one mode to the other
    Item {
        visible: art.kind === "lightdark"
        anchors.centerIn: parent; width: 300; height: 150
        readonly property real m: art.t < 0.5 ? art.step(0.15, 0.4) : 1 - art.step(0.65, 0.9)   // 0 dark .. 1 light
        function mix(a, b) { return Qt.rgba(a.r + (b.r - a.r) * m, a.g + (b.g - a.g) * m, a.b + (b.b - a.b) * m, 1) }
        Rectangle {
            anchors.fill: parent; radius: 10; clip: true
            color: parent.mix(Qt.color("#0E1014"), Qt.color("#F3F4F6"))
            border.width: 1; border.color: parent.mix(Qt.color("#252A32"), Qt.color("#E3E6EA"))
            Rectangle { x: 1; y: 1; width: 78; height: parent.height - 2; color: parent.parent.mix(Qt.color("#15181D"), Qt.color("#FFFFFF")) }
            Repeater { model: 3
                       Rectangle { x: 92; y: 14 + index * 44; width: 194; height: 34; radius: 7
                                   color: parent.parent.mix(Qt.color("#15181D"), Qt.color("#FFFFFF"))
                                   border.width: 1; border.color: parent.parent.mix(Qt.color("#252A32"), Qt.color("#E3E6EA"))
                                   Rectangle { x: 10; y: 12; width: 60 + index * 25; height: 9; radius: 4
                                               color: parent.parent.parent.mix(Qt.color("#ECEFF3"), Qt.color("#12151A")) } } }
            Rectangle { x: 12; y: 16; width: 54; height: 9; radius: 4; color: Tokens.accent }
        }
        Text { anchors.right: parent.right; anchors.rightMargin: 10; y: 6
               text: parent.m > 0.5 ? "\uE706" : "\uE708"; color: Tokens.accent; font.family: Tokens.iconFont; font.pixelSize: 18 }
    }

    // ---- a new Home: four cards, the numbers count up, the gauge fills
    Item {
        visible: art.kind === "dashboard"
        anchors.centerIn: parent; width: 300; height: 150
        Repeater {
            model: 4
            Rectangle {
                readonly property real g: art.step(0.05 + index * 0.07, 0.35 + index * 0.07)
                readonly property color tone: [Tokens.cyan, Tokens.violet, Tokens.green, Tokens.orange][index]
                x: index * 76; y: 18; width: 70; height: 112; radius: 8; opacity: Math.min(1, g * 2)
                color: Tokens.card; border.width: 1; border.color: Tokens.line
                Text { x: 8; y: 8; text: Math.round([41, 64, 29, 256][index] * parent.g) + (index === 3 ? "" : "%")
                       color: Tokens.text; font.family: Tokens.fontDisplay; font.pixelSize: 17; font.weight: Font.DemiBold }
                Canvas {
                    visible: index < 2
                    x: 13; y: 40; width: 44; height: 44
                    readonly property real f: parent.g
                    onFChanged: requestPaint()
                    onPaint: {
                        var c = getContext("2d"); c.reset(); c.lineWidth = 5; c.lineCap = "round"
                        c.strokeStyle = Tokens.lineStrong; c.beginPath(); c.arc(22, 22, 17, 0.75 * Math.PI, 2.25 * Math.PI); c.stroke()
                        c.strokeStyle = parent.tone; c.beginPath(); c.arc(22, 22, 17, 0.75 * Math.PI, 0.75 * Math.PI + 1.5 * Math.PI * 0.6 * f); c.stroke()
                    }
                }
                Rectangle { visible: index >= 2; x: 8; y: 92; width: 54; height: 5; radius: 3; color: Tokens.lineStrong
                            Rectangle { height: 5; radius: 3; color: parent.parent.tone; width: parent.width * 0.55 * parent.parent.g } }
            }
        }
    }

    // ---- fewer settings: many choices fade away, two stay
    Item {
        visible: art.kind === "simple"
        anchors.centerIn: parent; width: 300; height: 150
        readonly property real gone: art.step(0.25, 0.55)
        Repeater {
            model: 12
            Rectangle {
                readonly property bool keep: index === 5 || index === 6
                x: 18 + (index % 4) * 68; y: 14 + Math.floor(index / 4) * 44
                width: 58; height: 32; radius: 8
                opacity: keep ? 1 : 1 - parent.gone
                scale: keep ? 1 + 0.12 * parent.gone : 1 - 0.3 * parent.gone
                color: keep ? Tokens.accentA(0.18) : Tokens.fg(0.06)
                border.width: 1; border.color: keep ? Tokens.accent : Tokens.line
                Text { anchors.centerIn: parent; visible: parent.keep; text: index === 5 ? "\uE706" : "\uE708"
                       color: Tokens.accent; font.family: Tokens.iconFont; font.pixelSize: 15 }
            }
        }
    }

    // ---- game report: the numbers count up, then two sessions compare (one bar grows)
    Item {
        visible: art.kind === "report"
        anchors.centerIn: parent; width: 300; height: 150
        Repeater {
            model: 4
            Rectangle {
                readonly property real g: art.step(0.05 + index * 0.06, 0.35 + index * 0.06)
                x: (index % 2) * 104; y: 10 + Math.floor(index / 2) * 62; width: 96; height: 54; radius: 8
                color: Tokens.card; border.width: 1; border.color: Tokens.line; opacity: Math.min(1, g * 2)
                Text { x: 8; y: 6; text: Tr.t(["FPS", "1% Low", "GPU", "CPU"][index]); color: Tokens.dim
                       font.family: Tokens.font; font.pixelSize: 10 }
                Text { x: 8; y: 22; text: Math.round([144, 98, 71, 83][index] * parent.g) + (index >= 2 ? "°" : "")
                       color: Tokens.text; font.family: Tokens.fontDisplay; font.pixelSize: 20; font.weight: Font.DemiBold }
            }
        }
        Repeater {
            model: 2
            Item {
                readonly property real g: art.step(0.5, 0.8)
                x: 214; y: 20 + index * 60; width: 80; height: 50
                Text { text: Tr.t(index === 0 ? "before" : "after"); color: Tokens.dim; font.family: Tokens.font; font.pixelSize: 10 }
                Rectangle { y: 18; height: 14; radius: 4; color: index === 0 ? Tokens.fg(0.25) : Tokens.accent
                            width: (index === 0 ? 50 : 50 + 22 * parent.g) }
            }
        }
    }

    // ---- 1.41.1 the PC check: a card for every part, then its grade (A / B / C)
    Item {
        visible: art.kind === "parts"
        anchors.centerIn: parent; width: 300; height: 150
        Repeater {
            model: [{i: "chip", t: "CPU", g: "A"}, {i: "gpu", t: "GPU", g: "A"}, {i: "ram", t: "RAM", g: "B"},
                    {i: "disk", t: "Storage", g: "C"}, {i: "fan", t: "Fans", g: "A"}, {i: "battery", t: "Battery", g: "B"}]
            Rectangle {
                id: pcard
                readonly property real g: art.step(0.04 + index * 0.05, 0.24 + index * 0.05)
                readonly property real s: art.step(0.34 + index * 0.06, 0.46 + index * 0.06)       // the grade
                readonly property color tone: modelData.g === "A" ? Tokens.good : modelData.g === "B" ? Tokens.warn : Tokens.danger
                x: (index % 3) * 102; y: 6 + Math.floor(index / 3) * 72 + (1 - g) * 14
                width: 96; height: 64; radius: 9; opacity: g; color: Tokens.card
                border.width: 1; border.color: Tokens.tint(tone, 0.55 * s)
                Icon { x: 10; y: 10; name: modelData.i; size: 17; color: Tokens.sub }
                Text { x: 10; y: 38; width: 76; elide: Text.ElideRight; text: Tr.t(modelData.t); color: Tokens.text
                       font.family: Tokens.font; font.pixelSize: 11; font.weight: Font.DemiBold }
                Rectangle { x: 62; y: 8; width: 26; height: 26; radius: 13; opacity: pcard.s; scale: 0.6 + 0.4 * pcard.s
                            color: Tokens.tint(pcard.tone, 0.18)
                            Text { anchors.centerIn: parent; text: modelData.g; color: pcard.tone
                                   font.family: Tokens.fontDisplay; font.pixelSize: 15; font.weight: Font.Bold } }
            }
        }
    }

    // ---- warnings: a temperature line climbs, a warning pops up once
    Item {
        visible: art.kind === "alerts"
        anchors.centerIn: parent; width: 300; height: 150
        readonly property real g: art.step(0.05, 0.55)
        Canvas {
            x: 0; y: 20; width: 300; height: 110
            readonly property real f: parent.g
            onFChanged: requestPaint()
            onPaint: {
                var c = getContext("2d"); c.reset(); c.lineWidth = 3; c.strokeStyle = Tokens.warn; c.beginPath()
                var n = Math.max(2, Math.round(30 * f))
                for (var i = 0; i < n; ++i) { var x = i * 10, y = 95 - 70 * Math.pow(i / 29, 1.6) + 4 * Math.sin(i)
                                              if (i === 0) c.moveTo(x, y); else c.lineTo(x, y) }
                c.stroke()
            }
        }
        Rectangle {
            readonly property real p: art.step(0.55, 0.7)
            x: 70; y: 6; width: 220; height: 40; radius: 10; opacity: p; scale: 0.9 + 0.1 * p
            color: Tokens.card; border.width: 1; border.color: Tokens.warn
            Text { x: 12; anchors.verticalCenter: parent.verticalCenter; text: ""; color: Tokens.warn
                   font.family: Tokens.iconFont; font.pixelSize: 16 }
            Rectangle { x: 38; y: 12; width: 150; height: 6; radius: 3; color: Tokens.fg(0.35) }
            Rectangle { x: 38; y: 23; width: 110; height: 5; radius: 3; color: Tokens.fg(0.18) }
        }
    }

    // ---- settings for each game: two game icons, the overlay changes with each
    Item {
        visible: art.kind === "profiles"
        anchors.centerIn: parent; width: 300; height: 150
        readonly property bool second: art.t > 0.5
        Repeater {
            model: 2
            Rectangle {
                readonly property bool on: (index === 1) === parent.second
                x: 20; y: 18 + index * 64; width: 52; height: 52; radius: 12
                color: on ? Tokens.accentA(0.2) : Tokens.fg(0.06); border.width: on ? 2 : 1
                border.color: on ? Tokens.accent : Tokens.line
                Text { anchors.centerIn: parent; text: ""; color: parent.on ? Tokens.accent : Tokens.dim
                       font.family: Tokens.iconFont; font.pixelSize: 22 }
                Behavior on border.width { NumberAnimation { duration: 150 } }
            }
        }
        Rectangle {
            x: 100; y: 18; width: 180; height: 116; radius: 10; color: Tokens.bg0; border.width: 1; border.color: Tokens.line
            Rectangle {
                x: parent.parent.second ? 104 : 10; y: 10; width: parent.parent.second ? 64 : 150
                height: parent.parent.second ? 90 : 18; radius: 5; color: "#cc000000"
                Behavior on x { NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
                Behavior on width { NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
                Behavior on height { NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
                Rectangle { x: 6; y: 6; width: 30; height: 5; radius: 2; color: Tokens.green }
            }
        }
    }

    // ---- 1.31.0 the card overlay: tiles slide in one after the other, their rings fill up
    Item {
        visible: art.kind === "card"
        anchors.centerIn: parent; width: 300; height: 150
        Rectangle { x: 70; width: 160; height: 150; radius: 12; color: Qt.rgba(0.06, 0.07, 0.09, 0.92)
                    border.width: 1; border.color: Tokens.fg(0.10) }
        Repeater {
            model: [["FPS", "white", 0], ["GPU", Tokens.green, 0.69], ["CPU", Tokens.cyan, 0.88]]
            Rectangle {
                id: cardTile
                readonly property var row: modelData
                readonly property real g: art.step(0.08 + index * 0.1, 0.3 + index * 0.1)
                x: 78 + (1 - g) * 30; y: 8 + index * 46; width: 144; height: 40; radius: 8
                opacity: g; color: Tokens.fg(0.06)
                Text { x: 8; anchors.verticalCenter: parent.verticalCenter; text: modelData[0]; color: modelData[1]
                       font.family: Tokens.font; font.pixelSize: 10; font.bold: true; font.letterSpacing: 1 }
                Text { visible: index === 0; x: 40; anchors.verticalCenter: parent.verticalCenter
                       text: Math.round(60 + 60 * art.step(0.3, 0.6)); color: "white"
                       font.family: Tokens.font; font.pixelSize: 20 }
                Canvas {                          // the frame-time line drawing itself
                    visible: index === 0; x: 82; y: 12; width: 56; height: 16
                    readonly property real p: art.step(0.35, 0.8)
                    onPChanged: requestPaint()
                    onPaint: { var c = getContext("2d"); c.reset(); c.strokeStyle = "white"; c.lineWidth = 1.2; c.beginPath()
                               for (var x = 0; x <= 56 * p; x += 3) { var y = 10 - (x > 30 && x < 34 ? 8 : Math.sin(x) * 1.5)
                                   if (x === 0) c.moveTo(x, y); else c.lineTo(x, y) } c.stroke() }
                }
                Repeater {
                    model: index === 0 ? 0 : 2
                    Shape {
                        readonly property real f: cardTile.row[2] * (index === 0 ? 1 : 0.8) * art.step(0.4, 0.75)
                        x: 52 + index * 44; y: 5; width: 30; height: 30
                        preferredRendererType: Shape.CurveRenderer
                        ShapePath { strokeColor: Tokens.fg(0.14); strokeWidth: 3; fillColor: "transparent"
                            PathAngleArc { centerX: 15; centerY: 15; radiusX: 13; radiusY: 13; startAngle: 0; sweepAngle: 360 } }
                        ShapePath { strokeColor: index === 0 ? cardTile.row[1] : "#ffd54f"; strokeWidth: 3
                                    fillColor: "transparent"; capStyle: ShapePath.RoundCap
                            PathAngleArc { centerX: 15; centerY: 15; radiusX: 13; radiusY: 13; startAngle: -90; sweepAngle: 360 * f } }
                    }
                }
            }
        }
    }

    // ---- anything else: a calm pulse
    Rectangle {
        visible: ["netusage", "hours", "meter", "frametime", "smooth", "design", "lightdark", "dashboard", "simple",
                  "parts", "report", "alerts", "profiles", "intro", "card"].indexOf(art.kind) < 0
        anchors.centerIn: parent; width: 60 + 20 * Math.sin(art.t * 2 * Math.PI); height: width; radius: width / 2
        color: Tokens.accentA(0.25); border.width: 2; border.color: Tokens.accent
    }

    // ---- Your PC: a small laptop drawn from below - parts rise in, fans turn, heat moves,
    // then one part is circled and its label draws itself
    Item {
        visible: art.kind === "yourpc"
        anchors.centerIn: parent; width: 300; height: 150
        Rectangle { x: 20; y: 12; width: 190; height: 126; radius: 14; color: Tokens.ypCase; border.width: 1; border.color: Tokens.ypLine
                    opacity: art.step(0, 0.12) }
        Repeater {
            model: [40, 150]
            Item {
                x: modelData; y: 30; width: 40; height: 40
                opacity: art.step(0.08 + index * 0.06, 0.25 + index * 0.06)
                Rectangle { anchors.fill: parent; radius: 20; color: Tokens.ypHole; border.width: 1; border.color: Tokens.ypLine }
                Repeater { model: 7
                           Rectangle { x: 18; y: 4; width: 4; height: 16; radius: 2; color: Tokens.ypBlade
                                       transformOrigin: Item.Bottom; rotation: index * 360 / 7 + art.t * 720 } }
                Rectangle { anchors.centerIn: parent; width: 12; height: 12; radius: 6; color: Tokens.ypHub }
            }
        }
        Repeater {
            model: [[84, 38, 26, 28], [118, 36, 30, 32]]
            Rectangle { x: modelData[0]; y: modelData[1]; width: modelData[2]; height: modelData[3]; radius: 4
                        color: Tokens.ypPart; border.width: 1; border.color: Tokens.ypLineHi
                        opacity: art.step(0.2 + index * 0.06, 0.35 + index * 0.06)
                        transform: Translate { y: 8 * (1 - parent.opacity) } }
        }
        Rectangle { x: 80; y: 76; width: 70; height: 7; radius: 3; color: "#B0703F"; opacity: art.step(0.3, 0.42) }
        Rectangle { x: 80 + 70 * ((art.t * 3) % 1); y: 77; width: 8; height: 5; radius: 2; color: Tokens.ypDash; opacity: art.step(0.42, 0.5) }
        Rectangle { x: 50; y: 96; width: 130; height: 30; radius: 6; color: Tokens.ypPart; border.width: 1; border.color: Tokens.ypLineHi
                    opacity: art.step(0.32, 0.45)
                    Rectangle { x: 6; y: 22; height: 3; radius: 1.5; color: Tokens.accent; width: 118 * art.step(0.4, 0.7) } }
        Rectangle { x: 92 - 22; y: 52 - 22; width: 44; height: 44; radius: 22; color: "transparent"; border.width: 2; border.color: Tokens.accent
                    opacity: art.step(0.55, 0.65); scale: 0.6 + 0.4 * art.step(0.55, 0.7) }
        Rectangle { x: 114; y: 51; height: 1.5; color: Tokens.ypLineHi; width: 110 * art.step(0.62, 0.78) }
        Text { x: 230; y: 34; text: "CPU"; color: Tokens.ypCaps; font.family: Tokens.font; font.pixelSize: 10; font.weight: Font.Bold
               opacity: art.step(0.74, 0.84) }
        Text { x: 230; y: 48; text: Math.round(58 * art.step(0.74, 0.95)) + " °C"; color: Tokens.ypHeat
               font.family: Tokens.font; font.pixelSize: 17; font.weight: Font.Bold; opacity: art.step(0.74, 0.84) }
    }

    // ---- the launch intro: the name rises letter by letter, a laptop flies in and its lid
    // opens, the screen lights up, then it settles into the small Home drawing
    Item {
        visible: art.kind === "intro"
        anchors.centerIn: parent; width: 300; height: 150
        readonly property real nameOut: art.step(0.3, 0.38)
        Row {
            anchors.horizontalCenter: parent.horizontalCenter; y: 52
            opacity: 1 - parent.nameOut
            Repeater {
                model: ["L", "M", "O", "N", "I", "T", "O", "R"]
                Text { text: modelData; color: Tokens.text; font.family: Tokens.font; font.pixelSize: 28; font.weight: Font.ExtraBold
                       readonly property real k: art.step(0.02 + index * 0.025, 0.12 + index * 0.025)
                       opacity: k; transform: Translate { y: 14 * (1 - k) } }
            }
        }
        Rectangle { anchors.horizontalCenter: parent.horizontalCenter; y: 92; height: 2; radius: 1; color: Tokens.accent
                    width: 150 * art.step(0.14, 0.28); opacity: 1 - parent.nameOut }
        Item {                                  // the laptop: flies in, the lid opens, then it settles
            id: lap
            readonly property real fly: art.step(0.36, 0.5)
            readonly property real lid: art.step(0.5, 0.64)
            readonly property real settle: art.step(0.8, 0.95)
            x: 150; y: 104
            opacity: fly
            scale: (0.4 + 0.6 * fly) * (1 - 0.25 * settle)
            Rectangle { x: -80; y: -6; width: 160; height: 12; radius: 4; color: Tokens.ypCase; border.width: 1; border.color: Tokens.ypLine }
            Rectangle {                         // the lid, hinged at the deck
                x: -74; y: -6 - 86; width: 148; height: 86; radius: 6
                color: Tokens.light ? "#E4E8EE" : "#151920"; border.width: 1; border.color: Tokens.ypLineHi
                transform: Scale { origin.y: 86; yScale: Math.max(0.04, lap.lid) }
                Rectangle { anchors.fill: parent; anchors.margins: 7; radius: 3; color: Tokens.accent
                            opacity: 0.18 + 0.5 * art.step(0.62, 0.72) * (1 - 0.5 * lap.settle) }
            }
            Rectangle {                         // the power-on wave
                anchors.centerIn: parent; width: 60 + 260 * art.step(0.68, 0.85); height: width; radius: width / 2
                color: "transparent"; border.width: 2; border.color: Tokens.accent; opacity: 1 - art.step(0.68, 0.85)
                visible: art.t > 0.68 && art.t < 0.85
            }
        }
    }

    // ---- look inside: the layers of a graphics card fly apart and settle back
    Item {
        visible: art.kind === "exploded"
        anchors.centerIn: parent; width: 300; height: 150
        readonly property real open: art.step(0.1, 0.45) * (1 - art.step(0.8, 0.98))
        Repeater {
            model: [{c: Tokens.light ? "#DDE2E8" : "#1E232B", d: 42}, {c: Tokens.ypPcb, d: 14},
                    {c: Tokens.light ? "#E4E8EE" : "#151920", d: -14}, {c: Tokens.light ? "#E8ECF1" : "#2E3540", d: -42}]
            Item {
                x: 150; y: 75 + modelData.d * parent.open
                Item {
                    transform: Matrix4x4 { matrix: Qt.matrix4x4(0.866, -0.866, 0, 0, 0.5, 0.5, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1) }
                    Rectangle { x: -70; y: -30; width: 140; height: 60; radius: 6; color: modelData.c; border.width: 1; border.color: Tokens.ypLineHi }
                    Rectangle { visible: index === 1; x: -12; y: -12; width: 24; height: 24; radius: 3; color: Tokens.ypHot }
                    Repeater { model: index === 2 ? 4 : 0
                               Rectangle { x: -66; y: -22 + index * 14; width: 132; height: 4; radius: 2; color: "#B0703F" } }
                    Repeater { model: index === 3 ? 2 : 0
                               Rectangle { x: -50 + index * 54; y: -22; width: 44; height: 44; radius: 22; color: Tokens.ypHole
                                           border.width: 1; border.color: Tokens.ypLine } }
                }
            }
        }
    }

    // ---- 1.40.0 the new window: the sidebar slides in, glass panels rise one after the other
    Item {
        visible: art.kind === "glass"
        anchors.centerIn: parent; width: 300; height: 150
        Rectangle { anchors.fill: parent; radius: 14; color: Tokens.light ? "#E7EBF1" : "#0E1014"; border.width: 1; border.color: Tokens.line }
        Rectangle { x: 8 - 70 * (1 - art.step(0.02, 0.25)); y: 8; width: 70; height: 134; radius: 10; color: Tokens.card
                    border.width: 1; border.color: Tokens.lineStrong
                    Repeater { model: 5
                               Rectangle { x: 8; y: 12 + index * 22; width: 54; height: 14; radius: 5
                                           color: index === 1 ? Tokens.accentA(0.25) : Tokens.fg(0.06) } } }
        Repeater {
            model: [[86, 8, 100, 60], [192, 8, 100, 60], [86, 74, 206, 68]]
            Rectangle {
                readonly property real g: art.step(0.25 + index * 0.1, 0.5 + index * 0.1)
                x: modelData[0]; y: modelData[1] + 14 * (1 - g); width: modelData[2]; height: modelData[3]
                radius: 10; opacity: g; color: Tokens.card; border.width: 1; border.color: Tokens.lineStrong
                Rectangle { x: 10; y: 10; width: parent.width * 0.4; height: 6; radius: 3; color: Tokens.fg(0.15) }
                Rectangle { x: 10; y: 24; width: parent.width * 0.6 * art.step(0.55, 0.85); height: 10; radius: 3; color: Tokens.accent }
            }
        }
    }

    // ---- 1.40.0 your own chart: lines are added one after the other, each with its own glow
    Item {
        visible: art.kind === "lines"
        anchors.centerIn: parent; width: 300; height: 150
        Repeater {
            model: [[Tokens.orange, 0.0, 0.55], [Tokens.danger, 0.2, 0.35], [Tokens.green, 0.4, 0.75]]
            Shape {
                anchors.fill: parent
                readonly property real g: art.step(modelData[1], modelData[1] + 0.35)
                opacity: g > 0 ? 1 : 0
                ShapePath {
                    strokeColor: modelData[0]; strokeWidth: 2.6; fillColor: "transparent"
                    startX: 0; startY: 150 * modelData[2]
                    PathPolyline { path: { var p = [], n = 30, h = modelData[2]
                                           for (var k = 0; k <= n * parent.parent.g; ++k)
                                               p.push(Qt.point(k * 10, 150 * (h + 0.12 * Math.sin(k * 0.6 + h * 9))))
                                           return p.length > 1 ? p : [Qt.point(0, 150 * h), Qt.point(0.1, 150 * h)] } }
                }
            }
        }
    }

    // ---- 1.40.0 heat pipes: copper pipes run from the chips to the fins
    Item {
        visible: art.kind === "pipes"
        anchors.centerIn: parent; width: 300; height: 150
        Rectangle { x: 120; y: 80; width: 60; height: 44; radius: 6; color: Tokens.ypPart; border.width: 1; border.color: Tokens.ypLineHi }
        Repeater { model: 2
                   Rectangle { x: index ? 236 : 10; y: 18; width: 54; height: 24; radius: 3; color: Tokens.ypPart; border.width: 1; border.color: Tokens.ypLine } }
        Repeater {
            model: [24, 32]
            Shape {
                anchors.fill: parent
                opacity: art.step(0.1 + index * 0.15, 0.3 + index * 0.15)
                ShapePath { strokeColor: "#B0703F"; strokeWidth: 5; fillColor: "transparent"; capStyle: ShapePath.RoundCap
                            startX: 36; startY: modelData
                            PathCubic { x: 150; y: 96 + index * 8; control1X: 100; control1Y: modelData; control2X: 110; control2Y: 96 + index * 8 }
                            PathCubic { x: 264; y: modelData; control1X: 190; control1Y: 96 + index * 8; control2X: 200; control2Y: modelData } }
            }
        }
    }
}
