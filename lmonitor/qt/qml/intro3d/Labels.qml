import QtQuick
import Lmonitor
import "Timeline.mjs" as TL

// The labels of the 3D laptop (a port of the prototype's labels(t)): during the orbit
// (7.45 .. 8.85 s) they hang next to their parts; in the Home pose (from 9.9 s) they stand in a
// column left and right of the laptop. A line and a dot lead to the part. Numbers count up the
// first time, then follow the live values smoothly.
Item {
    id: lb
    property real t: 0
    property var defs: []              // [{k, side, n, v, s, c, show}]
    property var pts: ({})             // k -> [x, y] on this item
    property var box: [0, 0]           // the laptop's projected left / right edge (x0, x1)
    property real stageBottom: height  // the stage's bottom (labels stay above it)
    property var stage: null           // Home's stage {x, y, w, h}: labels stay inside it at any zoom
    property bool plate: false          // zoomed in: the labels sit on a backing plate (readable over the model)
    property string hot: ""            // the part under the pointer: its label stands out, the others step back
    readonly property real hud: TL.sm(TL.seg(t, 7.45, 7.85)) * (1 - TL.sm(TL.seg(t, 8.6, 8.85)))
    readonly property bool appP: t >= 9.9
    readonly property real countK: appP ? TL.eo(TL.seg(t, 10.0, 10.9)) : TL.eo(TL.seg(t, 7.5, 8.3))

    // where each label goes (recomputed with the anchors)
    readonly property var places: {
        var out = {}
        if (!appP && hud <= 0) return out
        ;[-1, 1].forEach(function (side) {
            var ls = lb.defs.filter(function (d) { return d.show && d.side === side && lb.pts[d.k] })
                           .map(function (d) { return {d: d, a: lb.pts[d.k]} })
                           .sort(function (p, q) { return p.a[1] - q.a[1] })
            var last = lb.appP && lb.stage ? lb.stage.y + 30 - 70 : -1e9
            ls.forEach(function (o) { o.y = Math.max(o.a[1] - (lb.appP ? 0 : 60), last + 70); last = o.y })
            var over = ls.length ? ls[ls.length - 1].y - (lb.appP ? lb.stageBottom - 40 : lb.height - 60) : 0
            if (over > 0) ls.forEach(function (o) { o.y -= over })
            ls.forEach(function (o) {
                var gi = lb.defs.indexOf(o.d)
                var ex = lb.appP ? (side < 0 ? lb.box[0] - 26 : lb.box[1] + 26) : TL.cl(o.a[0] + side * 150, 40, lb.width - 40)
                if (lb.appP && lb.stage) { var mg = lb.stage.w < 1000 ? 138 : 160; ex = side < 0 ? Math.max(ex, lb.stage.x + mg) : Math.min(ex, lb.stage.x + lb.stage.w - mg) }
                var inView = !lb.stage || (o.a[0] > lb.stage.x + 4 && o.a[0] < lb.stage.x + lb.stage.w - 4 && o.a[1] > lb.stage.y + 4 && o.a[1] < lb.stage.y + lb.stage.h - 4)
                var k = lb.appP ? TL.eo(TL.seg(lb.t, 9.95 + gi * .08, 10.4 + gi * .08)) : lb.hud
                out[o.d.k] = {x: ex, y: o.y, ax: o.a[0], ay: o.a[1], k: k, line: inView}
            })
        })
        return out
    }

    Repeater {
        model: lb.defs
        Item {
            id: tag
            readonly property var p: lb.places[modelData.k] || null
            readonly property real k: p ? p.k : 0
            readonly property int side: modelData.side
            visible: modelData.show && p !== null && k > .005
            anchors.fill: parent
            readonly property bool isHot: lb.hot === modelData.k
            opacity: lb.hot === "" || isHot ? 1 : .35
            Behavior on opacity { NumberAnimation { duration: 140 } }
            // the leader line and the dot
            // (two thin rectangles: cheaper than a Shape, which is re-tessellated on every move)
            component Seg: Rectangle {
                property real x1; property real y1; property real x2; property real y2
                x: x1; y: y1 - height / 2
                width: Math.hypot(x2 - x1, y2 - y1); height: 1.2
                transformOrigin: Item.Left
                rotation: Math.atan2(y2 - y1, x2 - x1) * 180 / Math.PI
                color: Qt.rgba(120 / 255, 140 / 255, 165 / 255, .75)
                antialiasing: true
            }
            readonly property real mx: p ? p.ax + (p.x - p.ax) * .55 : 0
            Seg { visible: tag.p !== null && tag.p.line; opacity: tag.k; x1: tag.p ? tag.p.ax : 0; y1: tag.p ? tag.p.ay : 0; x2: tag.mx; y2: tag.p ? tag.p.y : 0 }
            Seg { visible: tag.p !== null && tag.p.line; opacity: tag.k; x1: tag.mx; y1: tag.p ? tag.p.y : 0; x2: tag.p ? tag.p.x + (tag.side < 0 ? -4 : 4) : 0; y2: tag.p ? tag.p.y : 0 }
            Rectangle {
                visible: tag.p !== null && tag.p.line
                x: (tag.p ? tag.p.ax : 0) - width / 2; y: (tag.p ? tag.p.ay : 0) - height / 2
                width: 7 * tag.k + 4 * tag.k; height: width; radius: width / 2
                color: modelData.c; border.width: 2 * tag.k; border.color: "#0C0F14"
            }
            Rectangle {                         // hovered: a ring around its point on the model
                visible: tag.isHot
                x: (tag.p ? tag.p.ax : 0) - width / 2; y: (tag.p ? tag.p.ay : 0) - height / 2
                width: 26; height: 26; radius: 13
                color: "transparent"; border.width: 2; border.color: modelData.c
            }
            Rectangle {                         // zoomed in: a plate behind the text, readable over the model
                x: col.x - 8; y: col.y - 5; width: col.width + 16; height: col.height + 10; radius: 8
                color: Qt.rgba(11 / 255, 14 / 255, 19 / 255, .82); border.width: 1; border.color: Qt.rgba(1, 1, 1, .07)
                opacity: lb.plate ? tag.k : 0
                visible: opacity > .01
                Behavior on opacity { NumberAnimation { duration: 180 } }
            }
            // the text
            Column {
                id: col
                spacing: 1
                x: (tag.p ? tag.p.x : 0) - (tag.side < 0 ? width : 0) + (1 - tag.k) * tag.side * -12
                y: (tag.p ? tag.p.y : 0) - height / 2
                opacity: tag.k
                Text { anchors.right: tag.side < 0 ? parent.right : undefined; text: modelData.n; color: "#7D8696"
                       font.family: Tokens.font; font.pixelSize: 11; font.weight: Font.Bold; font.letterSpacing: .3 }
                Text {
                    id: val
                    anchors.right: tag.side < 0 ? parent.right : undefined
                    // the first number counts up, then follows the live value smoothly
                    readonly property var m: /^([^0-9]*)([0-9]+(?:\.[0-9]+)?)(.*)$/.exec(modelData.v || "")
                    readonly property real target: m ? parseFloat(m[2]) : 0
                    readonly property int dec: m ? (m[2].split(".")[1] || "").length : 0
                    // follows the live value on the page's clock (an animation of its own on every change
                    // drew the window at the screen's full rate most of the time)
                    property real shownV: target
                    property real fromV: target
                    property real gk: 1
                    onTargetChanged: { if (lb.t <= 11 || Motion.reduced) { shownV = target; gk = 1 } else { fromV = shownV; gk = 0 } }
                    Connections {
                        target: Motion
                        enabled: val.gk < 1
                        function onStepped(dt) { val.gk = Math.min(1, val.gk + dt / .6); val.shownV = val.fromV + (val.target - val.fromV) * (1 - Math.pow(1 - val.gk, 3)) }
                    }
                    text: m ? m[1] + (shownV * lb.countK).toFixed(dec) + m[3] : (modelData.v || "—")
                    textFormat: Text.PlainText
                    LayoutMirroring.enabled: false
                    color: modelData.c
                    font.family: Tokens.font; font.pixelSize: 19; font.weight: Font.ExtraBold
                    style: Text.Raised; styleColor: Qt.rgba(0, 0, 0, .35)
                }
                Text { anchors.right: tag.side < 0 ? parent.right : undefined; text: modelData.s; color: "#5F6878"
                       font.family: Tokens.font; font.pixelSize: 11 }
            }
        }
    }
}
