import QtQuick
import QtQuick.Shapes
import QtQuick.Window
import Lmonitor
import "../../components"
import "../parts"
import "../draw.js" as D
import "../fmt.js" as F

// Laptop: one fan taken apart (1.43.0, approved picture docs/design/fan-open.html). From the top: the laptop's bottom with the
// openings the air comes in through, the blades, the motor, the fan's frame with its fins. The frame has the ways out this fan
// has on the laptop's map (F.fanExits: back, side or both). Everything is drawn for a fan on the left; one on the right is its
// mirror image. Flat shapes under one matrix, no 3D.
Item {
    id: dv
    width: 820; height: 640
    property var page
    property string part: ""
    readonly property var bounds: [66, 24, 754, 604]
    readonly property var lv: page && page.yp ? page.yp : ({})
    readonly property var hw: page ? page.hw || ({}) : ({})
    readonly property var lay: (hw.chassis || {}).laptop || ({})
    readonly property int fanN: (lay.fans || []).length || 2
    readonly property int want: page ? page.openFan : 0
    property int idx: 0                                     // the fan that is drawn (changes while the parts are together)
    readonly property var fans: page ? page.fanSpeeds : []
    readonly property var rpm: fans[idx]                    // undefined = this fan says nothing
    readonly property bool known: F.known(rpm)
    readonly property bool stopped: known && rpm <= 0
    readonly property real rps: F.fanRps(known ? rpm : fans[0], lv.fan_full)
    readonly property real share: known && lv.fan_full ? Math.min(1, rpm / lv.fan_full) : 0

    readonly property var exits: F.fanExits(lay, idx)
    readonly property bool tuf: F.tuf507(hw)                // drawn from photos of that very laptop; every other one gets the common shape
    readonly property var frame: tuf ? frames.tuf : frames[exits.back && exits.side ? "both" : exits.side ? "side" : "back"]
    readonly property var frames: ({
        tuf: {plate: "M-102 -108H112C124 -60 122 0 96 48C70 92 20 106 -28 98C-62 92 -84 72 -92 44H-102Z",
              wall: "M112 -106C124 -60 122 0 96 48C70 92 20 106 -28 98C-62 92 -84 72 -92 44",
              arms: [[62, 80, 112, 132, 13], [-96, -100, -122, -126, 15]], strip: "M108 -108L122 -108L129 -158L116 -158Z"},
        back: {plate: "M-106 -108H106V8C106 66 60 104 0 104C-60 104 -106 66 -106 8Z",
               wall: "M106 -106V8C106 66 60 104 0 104C-60 104 -106 66 -106 8V-106", arms: [[70, 70, 100, 98, 15], [-70, 70, -100, 98, 15]], strip: ""},
        both: {plate: "M-102 -108H106V34C106 80 80 104 36 104H-102Z", wall: "M106 -106V34C106 80 80 104 36 104H-102",
               arms: [[78, 76, 106, 102, 15], [-96, -100, -122, -126, 15]], strip: ""},
        side: {plate: "M-102 -108H106V34C106 80 80 104 36 104H-102Z", wall: "M-102 -106H106V34C106 80 80 104 36 104H-102",
               arms: [[78, 76, 106, 102, 15], [90, -92, 118, -118, 15]], strip: ""}})
    readonly property var tufHoles: [[[-71, -58], [-33, -58], [-33, 28], [-71, 8]], [[-19, -58], [19, -58], [19, 64], [-19, 38]],
                                     [[33, -58], [71, -58], [71, 20], [33, 52]]]
    readonly property var tufPanel: [[-92, -108], [106, -108], [106, 106], [-92, 106]]
    readonly property string holes: tuf ? tufHoles.map(D.poly).join(" ") : D.slots()
    readonly property string plate: "M-120 -150H106V106H-134V-134Z"
    readonly property string eyes: D.eyes()
    readonly property color sideC: Tokens.ypUnder
    readonly property color rim: Tokens.ypCaps

    // ---- the movement: lying flat as on the map, then turned, then apart
    property real tilt: 0
    property real screws: 0
    property real ringK: 0
    property int hot: -1                                    // the layer that is pointed at
    readonly property var dys: [-158, -46, 48, 138]
    readonly property real side: exits.right ? -1 : 1       // -1: the mirror image
    readonly property real ma: 1 - 0.134 * tilt
    readonly property real mb: 0.5 * tilt
    // a point of a layer (opened) on the picture
    function pt(i, x, y, z) { return [300 + 0.866 * (side * x - y), 330 + dys[i] - z / 2 + 0.5 * (side * x + y)] }
    readonly property var layers: [cover, rotor, motor, housing]
    readonly property var labels: [lIn, lBlades, lMotor, lOut]
    function enter() {
        idx = want; openAnim.stop(); closeAnim.stop(); swap.stop(); stack.opacity = 1
        tilt = 0; screws = 0; ringK = 0; hot = -1
        for (var i = 0; i < 4; ++i) layers[i].k = 0
        openAnim.restart()
        for (var j = 0; j < 4; ++j) labels[j].show()
    }
    function together() { openAnim.stop(); hot = -1; closeAnim.restart(); for (var j = 0; j < 4; ++j) labels[j].hide() }
    function leave() { swap.stop(); together() }
    onWantChanged: if (want !== idx && tilt > 0) swap.restart()
    SequentialAnimation {                                   // the other fan: this one goes together, that one opens
        id: swap
        ScriptAction { script: dv.together() }
        PauseAnimation { duration: Motion.reduced ? 0 : 330 }
        NumberAnimation { target: stack; property: "opacity"; to: 0; duration: Motion.ms(110) }
        ScriptAction { script: Qt.callLater(dv.enter) }
    }
    component Go: NumberAnimation { duration: 1; easing.type: Easing.OutQuart }
    ParallelAnimation {
        id: openAnim
        readonly property real u: Motion.reduced ? 0.001 : 1
        SequentialAnimation { PauseAnimation { duration: 120 * openAnim.u }
                              Go { target: dv; property: "tilt"; to: 1; duration: 750 * openAnim.u; easing.type: Easing.InOutCubic } }
        SequentialAnimation { PauseAnimation { duration: 380 * openAnim.u } Go { target: dv; property: "screws"; to: 1; duration: 600 * openAnim.u } }
        SequentialAnimation { PauseAnimation { duration: 680 * openAnim.u } Go { target: cover; property: "k"; to: 1; duration: 1000 * openAnim.u } }
        SequentialAnimation { PauseAnimation { duration: 800 * openAnim.u } Go { target: rotor; property: "k"; to: 1; duration: 1000 * openAnim.u } }
        SequentialAnimation { PauseAnimation { duration: 920 * openAnim.u } ParallelAnimation {
            Go { target: motor; property: "k"; to: 1; duration: 1000 * openAnim.u }
            Go { target: housing; property: "k"; to: 1; duration: 1000 * openAnim.u } } }
        SequentialAnimation { PauseAnimation { duration: 1100 * openAnim.u } Go { target: dv; property: "ringK"; to: 1; duration: 1000 * openAnim.u } }
    }
    ParallelAnimation {
        id: closeAnim
        readonly property int ms: Motion.reduced ? 1 : 420
        Go { target: dv; properties: "tilt,screws"; to: 0; duration: closeAnim.ms; easing.type: Easing.InOutQuad }
        Go { target: dv; property: "ringK"; to: 0; duration: closeAnim.ms / 2 }
        Go { targets: [cover, rotor, motor, housing]; property: "k"; to: 0; duration: closeAnim.ms; easing.type: Easing.InOutQuad }
    }

    // ---- the pieces the layers are made of
    component Plane: Item {                                 // lies `h` above its layer, turned by the matrix
        id: pl
        property real h: 0
        property bool both: false                           // round things: never mirrored
        x: 300; y: 330 - h * dv.tilt / 2
        transform: Matrix4x4 {
            readonly property real s: pl.both ? 1 : dv.side
            matrix: Qt.matrix4x4(dv.ma * s, -0.866 * dv.tilt, 0, 0, dv.mb * s, 1 - 0.5 * dv.tilt, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1)
        }
    }
    component Solid: Item {                                 // a shape with a height: the same outline a few times over itself
        id: so
        property string d: ""
        property real from: 0
        property real high: 8
        property color fill: Tokens.ypUnder
        property color stroke: "transparent"
        property real sw: 1
        property bool both: false
        property real step: 4                               // half of it on the picture: small enough to look like one side
        Repeater {
            model: Math.ceil(so.high / so.step)
            Plane { h: so.from + index * so.step; both: so.both; Sketch { d: so.d; fill: so.fill; stroke: so.stroke; sw: so.sw } }
        }
    }
    component Layer: Item {
        property int n: 0
        property real k: 0                                  // 0 = together .. 1 = apart
        property real rest: 0
        width: 820; height: 640
        y: rest + (dv.dys[n] - rest) * k + 3 * Motion.wave(7.2, n * 0.12) * k
        opacity: dv.hot < 0 || dv.hot === n ? 1 : 0.26
        Behavior on opacity { NumberAnimation { duration: Motion.ms(180) } }
        // a layer that steps back fades as one picture (piece by piece it looked smoky); only while it does
        layer.enabled: opacity < 0.99
        layer.smooth: true
        layer.textureSize: Qt.size(Math.ceil(820 * dv.sharp), Math.ceil(640 * dv.sharp))
    }
    readonly property real sharp: { var p = dv.parent; while (p && p.fit === undefined) p = p.parent
                                    return Math.min(3, Math.max(1, (p ? p.fit : 1) * Screen.devicePixelRatio)) }
    component Stack: Item {                                 // cooling fins with the copper pipe on them
        id: st
        property string fins: ""
        property string box: ""
        property string pipe: ""
        Solid { d: st.fins; high: 20; fill: Tokens.ypAluA }
        Plane { h: 20; Sketch { d: st.fins; fill: Tokens.ypFinL } Sketch { d: st.box; stroke: Tokens.ypLineHi } }
        Plane { h: 24
                Sketch { d: st.pipe; stroke: Tokens.ypCuEdge; sw: 13 }
                Sketch { d: st.pipe; stroke: Tokens.ypCopperA; sw: 10 }
                HeatDash { d: dv.stopped ? "" : st.pipe; sw: 3; dashLen: 9; gapLen: 13; speed: 70 } }
    }

    Item {
        id: stack
        anchors.fill: parent

        // ================ the frame, its fins and the warm air
        Layer {
            id: housing
            n: 3; rest: 6
            Plane {                                         // the warm air, only out of the ways this fan has: the same as on the map (parts/Wind.qml)
                h: 10
                Wind {
                    id: air; of: dv.idx; reading: dv.lv
                    vents: !dv.lv || !dv.known ? [] : (dv.exits.back ? [{x: -96, y: -140, len: 204, dx: 0, dy: -1, reach: 134, deep: 14, k: dv.share}] : [])
                                            .concat(dv.exits.side ? [{x: -128, y: -104, len: 142, dx: -1, dy: 0, reach: 104, deep: 10, k: dv.share}] : [])
                    temps: [[(dv.lv.cpu || {}).temp, "cpu"], [(dv.lv.gpu || {}).temp, "gpu"]]; reveal: dv.ringK
                }
            }
            Repeater {                                      // the arms that hold it in the laptop
                model: dv.frame.arms
                Item {
                    readonly property string line: "M" + modelData[0] + " " + modelData[1] + "L" + modelData[2] + " " + modelData[3]
                    Solid { d: parent.line; from: -7; high: 7; fill: "transparent"; stroke: dv.sideC; sw: modelData[4] }
                    Plane { Sketch { d: parent.parent.line; stroke: Tokens.ypLineHi; sw: modelData[4] + 2 }
                            Sketch { d: parent.parent.line; stroke: Tokens.ypBody; sw: modelData[4] }
                            Rectangle { x: modelData[2] - 3.2; y: modelData[3] - 3.2; width: 6.4; height: 6.4; radius: 3.2; color: Tokens.ypHole } }
                }
            }
            Solid { d: dv.frame.strip; from: -7; high: 7 }
            Plane { Sketch { d: dv.frame.strip; fill: Tokens.ypBody; stroke: Tokens.ypLineHi } }
            Solid { d: dv.frame.plate + " " + dv.eyes; from: -7; high: 7 }
            Plane {
                Sketch { d: dv.frame.plate; fill: Tokens.ypFloor; stroke: Tokens.ypLineHi }
                Sketch { d: dv.eyes; fill: Tokens.ypDeep; stroke: Tokens.ypLineHi; opacity: 0.85 }
            }
            Stack { visible: dv.exits.back; fins: D.fins(-96, -146, 204, 34, 8, 3.2, true); box: "M-100 -148H106V-110H-100Z"; pipe: "M-100 -129H104" }
            Stack { visible: dv.exits.side; fins: D.fins(-134, -104, 28, 142, 8, 3.2, false); box: "M-136 -107H-104V37H-136Z"; pipe: "M-120 -98V30" }
            Solid { d: dv.frame.wall; high: 17; fill: "transparent"; stroke: Tokens.ypAluA; sw: 5 }
            Plane { h: 17; Sketch { d: dv.frame.wall; stroke: Tokens.ypWall; sw: 5 } }
            Plane {
                h: 1
                Repeater {                                  // the wires, from the motor to a small plug
                    model: ["#D9534B", "#D8B23A", "#5A8FD0"]
                    Sketch { readonly property int i: index
                             d: "M" + (-20 + i * 5) + " " + (34 + i * 2) + "C" + (-34 + i * 5) + " 66 " + (-40 + i * 5) + " 92 " + (-14 + i * 4) + " " + (118 + i * 3)
                                + "C" + (12 + i * 3) + " " + (144 + i * 3) + " 30 " + (132 + i * 3) + " 44 " + (132 + i * 3)
                             stroke: modelData; sw: 2.2 }
                }
                Rectangle { x: 43; y: 128; width: 13; height: 14; radius: 2; color: Tokens.ypAluA; border.width: 1; border.color: Tokens.ypLineHi }
            }
            Plane { h: 1; both: true                        // the seat of the motor
                    Rectangle { x: -37; y: -37; width: 74; height: 74; radius: 37; color: Tokens.ypFloor; border.width: 1; border.color: Tokens.ypLineHi }
                    Rectangle { x: -30; y: -30; width: 60; height: 60; radius: 30; color: "transparent"; border.width: 1; border.color: Tokens.ypLineHi } }
            Solid { d: D.circle(0, 0, 12); from: 1; high: 10; fill: Tokens.ypAluA; both: true }
            Plane { h: 11; both: true
                    Rectangle { x: -12; y: -12; width: 24; height: 24; radius: 12; color: Tokens.ypWall }
                    Rectangle { x: -5; y: -5; width: 10; height: 10; radius: 5; color: Tokens.ypHole } }
            Repeater {                                      // a fan that does not say how fast it turns: plain specks at an even pace
                model: dv.known || air.count ? [] : (dv.exits.back ? [-66, -20, 26, 72].map(function (v) { return [v, -152, v, -232] }) : [])
                                         .concat(dv.exits.side ? [-86, -36, 14].map(function (v) { return [-140, v, -200, v] }) : [])
                Airflow {
                    function at(x, y) { return (300 + 0.866 * (dv.side * x - y)) + "," + (324 + 0.5 * (dv.side * x + y)) }
                    d: "M" + at(modelData[0], modelData[1]) + " L" + at(modelData[2], modelData[3])
                    reach: 999; count: 3; duration: 1; speed: Math.min(1, 0.35 + dv.rps * 0.48); phase: index * 0.21; reveal: dv.ringK
                }
            }
        }

        // ================ the motor: a small board, nine coils, the shaft
        Layer {
            id: motor
            n: 2; z: 2
            Solid { d: D.circle(0, 0, 46); from: -6; high: 6; both: true }
            Plane { both: true; Rectangle { x: -46; y: -46; width: 92; height: 92; radius: 46; color: Tokens.ypPcb; border.width: 1; border.color: Tokens.ypPcbLine } }
            Solid { d: D.spokes(9, -5, -43, 10, 32, 1.5); high: 10; fill: Tokens.ypAluA; both: true }
            Plane { h: 10; both: true; Sketch { d: D.spokes(9, -5, -43, 10, 32, 1.5); fill: Tokens.ypFinL } }
            Solid { d: D.spokes(9, -7.5, -34, 15, 16, 3.5); high: 13; fill: Tokens.ypCopperB; both: true }
            Plane { h: 13; both: true
                    Sketch { d: D.spokes(9, -7.5, -34, 15, 16, 3.5); fill: Tokens.ypCopperA }
                    Sketch { d: D.windings(9); stroke: Tokens.ypCuEdge; sw: 0.9 } }
            Solid { d: D.circle(0, 0, 12); high: 16; fill: Tokens.ypAluA; both: true }
            Plane { h: 16; both: true; Rectangle { x: -12; y: -12; width: 24; height: 24; radius: 12; color: Tokens.ypBody; border.width: 1; border.color: dv.rim } }
            Solid { d: D.circle(0, 0, 4.5); from: 16; high: 18; fill: Tokens.ypAluA; both: true }
            Plane { h: 34; both: true; Rectangle { x: -4.5; y: -4.5; width: 9; height: 9; radius: 4.5; color: dv.rim } }
        }

        Repeater {                                          // thin lines: these parts sit on each other
            model: [[-92, 44], [100, -100], [0, 0]]
            Sketch {
                z: 3
                readonly property var a: dv.pt(0, modelData[0], modelData[1], 0)
                d: "M" + a[0] + "," + a[1] + " V" + (a[1] + 296)
                stroke: Tokens.ypDim; dash: [3, 5]; opacity: cover.k * dv.ringK * (dv.hot < 0 ? 0.55 : 0.2)
            }
        }

        // ================ the blades, with how fast they turn as a ring
        Layer {
            id: rotor
            n: 1; z: 4; rest: -5
            property real angle: 0
            property real cur: 0
            Connections {
                target: Motion
                enabled: dv.visible
                function onStepped(dt) {
                    rotor.cur += (dv.rps - rotor.cur) * Math.min(1, dt * 1.9)
                    if (rotor.cur > 0.002) rotor.angle = (rotor.angle + dt * 360 * rotor.cur) % 360
                }
            }
            Plane { both: true
                    Sketch { d: D.blades(0, 0, 88, 13); fill: Tokens.ypDie; rotation: rotor.angle; transformOrigin: Item.TopLeft }
                    Rectangle { x: -88; y: -88; width: 176; height: 176; radius: 88; color: "transparent"; border.width: 1.4; border.color: Tokens.ypPartHi } }
            Plane { h: 12; both: true
                    Sketch { d: D.blades(0, 0, 88, 13); rotation: rotor.angle; transformOrigin: Item.TopLeft        // lit like the fans on the map (parts/Fan.qml)
                             shade: RadialGradient { centerX: 0; centerY: 0; focalX: 0; focalY: 0; centerRadius: 88
                                 GradientStop { position: 0.3; color: Qt.darker(Tokens.ypBlade, 1.3) }
                                 GradientStop { position: 0.6; color: Tokens.ypBlade }
                                 GradientStop { position: 0.95; color: Qt.lighter(Tokens.ypBlade, Tokens.light ? 1.12 : 1.4) } } }
                    Sketch { d: D.bladeEdges(0, 0, 88, 13); stroke: Qt.lighter(Tokens.ypBlade, Tokens.light ? 1.45 : 1.75); sw: 1.3; rotation: rotor.angle; transformOrigin: Item.TopLeft }
                    Rectangle { x: -89; y: -89; width: 178; height: 178; radius: 89; color: "transparent"; border.width: 2.2; border.color: dv.rim } }
            Solid { d: D.circle(0, 0, 31); high: 19; both: true }
            Plane { h: 19; both: true
                    Rectangle { x: -31; y: -31; width: 62; height: 62; radius: 31; color: Tokens.ypShroudTop; border.width: 1.2; border.color: dv.rim }
                    Rectangle { x: -20; y: -20; width: 40; height: 40; radius: 20; color: "transparent"; border.width: 1; border.color: Tokens.ypLineHi }
                    Item { rotation: rotor.angle; transformOrigin: Item.TopLeft
                           Repeater { model: 3
                                      Rectangle { x: 13.5 * Math.sin(index * 2.0944) - 2.4; y: -13.5 * Math.cos(index * 2.0944) - 2.4
                                                  width: 4.8; height: 4.8; radius: 2.4; color: Tokens.ypHole } } }
                    Rectangle { x: -4; y: -4; width: 8; height: 8; radius: 4; color: dv.rim } }
            Plane {
                h: 6; both: true; opacity: dv.ringK; visible: dv.known
                property real v: dv.share
                Behavior on v { NumberAnimation { duration: Motion.ms(400); easing.type: Easing.OutCubic } }
                Rectangle { x: -105.5; y: -105.5; width: 211; height: 211; radius: 105.5; color: "transparent"; border.width: 5
                            border.color: Tokens.tint(Tokens.ypText, 0.10) }
                Sketch { d: D.arc(103, -135, 360 * parent.v * dv.ringK); stroke: Tokens.accent; sw: 5 }
            }
        }

        // ================ the piece of the laptop's bottom over the fan
        Layer {
            id: cover
            n: 0; z: 5; rest: -10
            Solid { d: dv.plate + " " + dv.holes; high: 8 }
            Plane {
                h: 8
                Sketch { d: dv.plate + " " + dv.holes; fill: Tokens.ypShroudTop }
                Sketch { d: dv.holes; fill: Tokens.ypDeep; opacity: 0.5 }                       // an opening reads as one over anything
                Item {
                    visible: dv.tuf                                                             // the ribbed plate, its ribs run on across the openings
                    Sketch { d: dv.tuf ? D.hatch(dv.tufPanel, 7) : ""; stroke: Tokens.ypShroudBot; sw: 1.6; opacity: 0.55 }
                    Sketch { d: dv.tuf ? dv.tufHoles.map(function (h) { return D.hatch(h, 7) }).join(" ") : ""; stroke: Tokens.ypShroudTop; sw: 2.6 }
                    Sketch { d: D.poly(dv.tufPanel); stroke: Tokens.ypShroudBot; sw: 1.6 }
                    Sketch { d: D.fins(-92, -155, 198, 6, 9, 5, true); fill: Tokens.ypShroudTop }
                    Sketch { d: "M78 -4L82 -8L84 -6L81 -3Z M2 72L6 68L8 70L5 73Z"; stroke: dv.sideC; sw: 2 }
                }
                Sketch { d: dv.holes; stroke: dv.rim }
                Sketch { d: dv.tuf ? "M-110 -126L18 -126L30 -113L-97 -113L-97 -8L-110 8Z" : "M-98 -128H88"           // the rubber foot
                         fill: dv.tuf ? Tokens.ypFoot : "transparent"; stroke: dv.tuf ? Tokens.ypLineHi : Tokens.ypFoot; sw: dv.tuf ? 1 : 12 }
                Sketch { d: "M106 -150H-120L-134 -134V106"; stroke: dv.rim; sw: 1.6 }           // the laptop's own edges
                Sketch { d: "M106 -150V106H-134"; stroke: dv.rim; sw: 1.1; dash: [5, 5] }       // here the bottom goes on
            }
            Repeater {                                      // the screws turn out first
                model: dv.tuf ? [[-60, -138], [70, -138]] : [[-112, -100], [-112, 88], [90, 88]]
                Item {
                    readonly property real up: 8 + 26 * dv.screws
                    readonly property var at: modelData
                    Solid { d: D.circle(parent.at[0], parent.at[1], 2.4); from: 8; high: 26; fill: Tokens.ypAluA; opacity: dv.screws; visible: opacity > 0.9 }
                    Solid { d: D.circle(parent.at[0], parent.at[1], 5.6); from: parent.up; high: 4; fill: Tokens.ypAluA }
                    Plane { h: parent.up + 4
                            Item { x: modelData[0]; y: modelData[1]; rotation: 540 * dv.screws; transformOrigin: Item.TopLeft
                                   Rectangle { x: -5.6; y: -5.6; width: 11.2; height: 11.2; radius: 5.6; color: dv.rim }
                                   Sketch { d: "M-3.2 0H3.2M0 -3.2V3.2"; stroke: Tokens.ypHole; sw: 1.5 } } }
                }
            }
        }
    }

    // ---- what each layer is
    component Tag: DLabel {
        property int n: 0
        property var at: [0, 0, 0]
        readonly property var p: dv.pt(n, at[0], at[1], at[2])
        px: p[0]; py: p[1]; ly: [130, 256, 378, 499][n]; delay: 1350 + n * 120
        opacity: dv.hot < 0 || dv.hot === n ? 1 : 0.4
        Behavior on opacity { NumberAnimation { duration: Motion.ms(180) } }
    }
    Tag { id: lIn; n: 0; at: [dv.side > 0 ? 106 : -96, dv.side > 0 ? -96 : -140, 8]
          name: "Bottom of the laptop"; value: Tr.t("Air comes in here"); sub: Tr.t("A blanket or a bed blocks it") }
    Tag { id: lBlades; n: 1; at: [64 * dv.side, -64, 12]; name: "Blades"
          value: dv.stopped ? Tr.t("Off") : F.rpm(dv.rpm)
          sub: !dv.known ? Tr.t("Speed not known") : dv.stopped ? Tr.t("off: the laptop is cool")
             : dv.lv.fan_full ? Tr.line(Math.round(dv.share * 100) + "%" + Tr.t(" of the usual full speed")) : "" }
    Tag { id: lMotor; n: 2; at: [31 * dv.side, -31, 8]; name: "Motor"
          value: !dv.known ? F.DASH : dv.stopped ? Tr.t("Off") : Tr.t("Running"); sub: Tr.t("Copper coils turn the blades") }
    // the heatsink has no sensor: the same guess as everywhere (fmt.js heatsink), marked with "≈"
    readonly property bool hasGpu: (hw.gpu || {}).discrete === true
    readonly property var sinkT: F.heatsink((lv.cpu || {}).temp, (lv.cpu || {}).power, hasGpu ? (lv.gpu || {}).temp : null, hasGpu ? (lv.gpu || {}).power : null)
    readonly property bool farSide: !exits.back && side > 0                // its line starts on the far side: behind the motor
    Tag { id: lOut; n: 3; z: dv.farSide ? -1 : 0; at: dv.exits.back ? (dv.side > 0 ? [104, -129, 24] : [-100, -129, 24]) : [-120, dv.side > 0 ? 30 : -98, 24]
          name: "Heat goes out"; valueColor: Tokens.ypTemp(dv.sinkT, "gpu")
          value: F.known(dv.sinkT) ? "≈ " + dv.sinkT + " °C" : F.DASH
          sub: Tr.t(dv.exits.back && dv.exits.side ? "Two ways out: back and side" : dv.exits.side ? "One way out: the side" : "One way out: the back") }

    Segmented {                                             // the other fan of this laptop
        visible: dv.fanN > 1 && !!dv.page
        x: 586; y: 566; opacity: lOut.k; scale: lOut.tk; transformOrigin: Item.TopLeft         // as readable as the labels in a small window
        model: { var a = []; for (var i = 0; i < dv.fanN; ++i) a.push(dv.page ? dv.page.fanName(i) : ""); return a }
        index: dv.want
        onPicked: function (i) { dv.page.openFan = i }
    }

    MouseArea {                                             // a layer (or its words) pointed at: the others step back. A click still goes back
        anchors.fill: parent
        z: -1
        acceptedButtons: Qt.NoButton
        hoverEnabled: true
        onExited: dv.hot = -1
        onPositionChanged: function (m) { dv.hot = cover.k > 0.98 ? dv.layerAt(m.x, m.y) : -1 }
    }
    function layerAt(px, py) {
        if (px > 580) { for (var j = 0; j < 4; ++j) if (Math.abs(py - labels[j].ly) < 42) return j; return -1 }
        var r = [106, 100, 46, 118]
        for (var i = 0; i < 4; ++i) {
            var u = (px - 300) / 0.866, v = (py - 322 - dys[i]) / 0.5, a = (u + v) / 2 * side, b = (v - u) / 2
            if (i === 1 || i === 2 ? Math.hypot(a, b) < r[i] : Math.abs(a) < (i ? 134 : 120) && b < 106 && b > -150) return i
        }
        return -1
    }
}
