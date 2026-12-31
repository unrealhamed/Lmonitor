import QtQuick
import Lmonitor
import "../draw.js" as D

// Small specks moving along one path: data on a wire, charge, or the warm air that leaves the PC. One shared clock (Motion);
// nothing runs while the page is not on screen or motion is reduced.
// reach > 0: only the last part of the path, from `reach` units before its end (the warm air on its way out; 1.43.0: the cool
// air coming in is not drawn any more).
Item {
    id: af
    property string d: ""                   // SVG path
    property int count: 5
    property real duration: 3.2             // seconds for one speck to travel its way
    property color color: Tokens.ypHot
    property real speed: 1                  // faster when the fans turn faster
    property real reveal: 1
    property real reach: 0
    visible: !Motion.reduced && d !== "" && reveal > 0.004
    opacity: reveal

    Sketch { visible: af.reach <= 0; d: visible ? af.d : ""; stroke: Tokens.tint(af.color, Tokens.light ? 0.08 : 0.05); sw: 8 }

    // the way as points at even distances, worked out once; a step only looks up where each speck is
    readonly property int cuts: 80
    readonly property var way: D.even(d, cuts, reach)
    property real phase: 0
    function put() {
        if (!way.length) return
        for (var i = 0; i < specks.count; ++i) {
            var s = specks.itemAt(i), p = (phase + i / count) % 1, q = p * cuts, n = Math.floor(q), a = way[n], b = way[Math.min(cuts, n + 1)]
            if (!s) continue
            s.x = a[0] + (b[0] - a[0]) * (q - n); s.y = a[1] + (b[1] - a[1]) * (q - n)
            s.opacity = Math.min(1, p / 0.15, (1 - p) / 0.15) * 0.95                       // fade in, travel, fade out
        }
    }
    onWayChanged: put()
    Component.onCompleted: put()
    Connections { target: Motion; enabled: af.visible
                  function onStepped(dt) { af.phase = (af.phase + dt * af.speed / af.duration) % 1; af.put() } }
    Repeater {
        id: specks
        model: af.count
        onItemAdded: af.put()               // also while nothing moves (another window is in front): else they lie in the corner of the map
        Item {
            Rectangle { x: -5; y: -5; width: 10; height: 10; radius: 5; color: Tokens.tint(af.color, 0.22) }
            Rectangle { x: -2.2; y: -2.2; width: 4.4; height: 4.4; radius: 2.2; color: af.color }
        }
    }
}
