import QtQuick
import Lmonitor

// Nothing to read or write: a few pale dots come and go along the way, slowly (the number beside them stays the real one).
Item {
    id: q
    property var way: []                    // points on the picture
    property color color: Tokens.cyan
    visible: !Motion.reduced && opacity > 0.004 && way.length > 1
    property real run: 0
    function put() {
        for (var j = 0; j < 3 && way.length > 1; ++j) {
            var d = dots.itemAt(j), t = (run + j / 3) * 2 * Math.PI, s = (0.5 - 0.5 * Math.cos(t)) * (way.length - 1), i = Math.min(way.length - 2, Math.floor(s)), k = s - i
            if (!d) return
            d.x = way[i][0] + (way[i + 1][0] - way[i][0]) * k + (Math.sin(t) > 0 ? -3.5 : 3.5); d.y = way[i][1] + (way[i + 1][1] - way[i][1]) * k
        }
    }
    onWayChanged: put()
    Component.onCompleted: put()
    Connections { target: Motion; enabled: q.visible
                  function onStepped(dt) { q.run = (q.run + dt * 0.09) % 1; q.put() } }
    Repeater {
        id: dots
        model: 3
        onItemAdded: q.put()
        Item {
            Rectangle { x: -5; y: -5; width: 10; height: 10; radius: 5; color: Tokens.tint(q.color, 0.11) }
            Rectangle { x: -2.2; y: -2.2; width: 4.4; height: 4.4; radius: 2.2; color: Tokens.tint(q.color, 0.55) }
        }
    }
}
