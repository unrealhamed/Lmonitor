import QtQuick
import Lmonitor

// The frame-time line of the overlays on a fixed time scale (the newest `secs` seconds). Every frame
// stands where it really was in time. A new picture is drawn with every reading (10 a second in a
// game); in between it slides by the clock at the real speed of time, about 60 steps a second. Where
// a frame stands depends on the time alone, so the next picture takes over without a jump (1.40.0).
// The height scale snaps to fixed steps and glides between them.
Item {
    id: fg
    property var values: []                    // frame times (ms), oldest first
    property real gap: 0                       // s from the newest frame to the reading
    property real atMs: 0                      // when that reading was taken
    property real secs: 2.0                    // = OverlayModel.CARD_GRAPH_SECS
    property real lead: 0.25                   // s the right edge is behind now: the next reading is there in time
    property color color: "white"
    property real lineWidth: 1.2
    readonly property real pps: width > 0 ? width / secs : 1      // px per second
    clip: true
    readonly property var steps: [10, 16.7, 25, 33.3, 50, 75, 100, 150, 250, 500, 1000]
    property real topMs: 25                    // ms at the top
    property real topNow: topMs
    Behavior on topNow { NumberAnimation { duration: 250; easing.type: Easing.OutCubic } }
    function pickTop() {
        var v = (values || []).slice().sort(function (a, b) { return a - b })
        if (!v.length) return
        var want = Math.max(4, v[Math.floor(v.length / 2)] * 2.2)
        for (var i = 0; i < steps.length; ++i)
            if (steps[i] >= want) { topMs = steps[i]; return }
        topMs = steps[steps.length - 1]
    }
    onValuesChanged: { pickTop(); cv.requestPaint() }
    onTopNowChanged: cv.requestPaint()
    onWidthChanged: cv.requestPaint()
    onHeightChanged: cv.requestPaint()
    onAtMsChanged: cv.requestPaint()
    property real nowMs: Date.now()
    property real drawnAt: 0                   // atMs of the picture on screen
    readonly property real room: Math.ceil(lead * pps)
    readonly property real smoothPos: cv.x - pps * (drawnAt % 1e7) / 1000      // read by the smoothness test
    Timer {
        interval: Clock.lowEnd ? 33 : 16; repeat: true
        running: fg.visible && fg.drawnAt > 0 && (fg.nowMs - fg.drawnAt) / 1000 < fg.lead + 0.05
        onTriggered: fg.nowMs = Date.now()
    }
    Canvas {
        id: cv
        x: fg.drawnAt <= 0 ? 0 : Math.min(0, Math.max(-fg.room, -(fg.nowMs - fg.drawnAt) / 1000 * fg.pps))
        width: fg.width + fg.room; height: fg.height
        renderStrategy: Canvas.Immediate       // the picture and its place change in the same frame
        onPaint: {
            fg.drawnAt = fg.atMs > 0 ? fg.atMs : Date.now(); fg.nowMs = Date.now()
            var c = getContext("2d")
            c.reset()
            var v = fg.values || [], n = v.length
            if (n < 2 || width <= 0 || height <= 0) return
            var H = height, top = fg.topNow, pxMs = fg.pps / 1000
            var x = width - fg.gap * fg.pps     // where the newest frame ended
            c.beginPath()
            for (var i = n - 1; i >= 0; --i) {
                var y = H - 1 - Math.min(Math.max(v[i], 0), top) / top * (H - 2)
                if (i === n - 1) c.moveTo(x, y); else c.lineTo(x, y)
                x -= v[i] * pxMs
                if (x < -2) break
            }
            c.strokeStyle = fg.color; c.lineWidth = fg.lineWidth; c.lineJoin = "round"
            c.stroke()
        }
    }
}
