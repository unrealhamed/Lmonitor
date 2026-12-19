import QtQuick

// The cooling test's graphics card load (1.41.0, qt/gpuload.py): a moving picture drawn at 1920 x 1080
// (shown small) by a heavy shader. Each frame it is made heavier while the card still waits for the
// screen (frames faster than 34 ms) and lighter when frames take over 55 ms - so the card stays fully
// busy and the window still moves. It only draws: nothing in the card's settings is touched.
Rectangle {
    id: root
    width: 400; height: 258
    color: "#0B0E13"
    property real iters: 32
    property real ft: 16                         // frame time, ms (smoothed)
    Item {
        id: pic
        x: 0; y: 0; width: parent.width; height: 225
        ShaderEffect {
            id: fx
            anchors.fill: parent
            property real time: 0
            property real iters: root.iters
            fragmentShader: "gpuload.frag.qsb"
            layer.enabled: true
            layer.textureSize: Qt.size(1920, 1080)
            layer.smooth: true
        }
    }
    FrameAnimation {
        running: true
        onTriggered: {
            fx.time += frameTime
            root.ft = root.ft * 0.9 + frameTime * 1000 * 0.1
            if (root.ft < 34) root.iters = Math.min(60000, root.iters * 1.04 + 1)
            else if (root.ft > 55) root.iters = Math.max(8, root.iters * 0.96)
        }
    }
    Rectangle {
        y: 225; width: parent.width; height: 33; color: "#12161D"
        Text {
            x: 12; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 24; elide: Text.ElideRight
            color: "#C9D2DE"; font.pixelSize: 12
            horizontalAlignment: fa ? Text.AlignRight : Text.AlignLeft
            text: (fa ? "آزمون خنک‌کننده · " : "Cooling test · ") + gpuName
        }
    }
}
