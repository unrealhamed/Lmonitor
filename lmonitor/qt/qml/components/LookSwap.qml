import QtQuick
import Lmonitor

// Light / dark and the accent colour change in one go (1.42.0). The colours of the window are some seventy values used in
// hundreds of places; drawings (Canvas) follow a picture later and fading buttons slower still, so the window was half old,
// half new for a moment. Now a still picture of the old window lies on top while everything under it takes the new colours
// at once, then it fades away in 160 ms - with Lite mode, Power saver or Windows' animations off it is just taken away.
// Costs nothing at rest: the picture exists only during the change. Place it over `stage`, with the same transforms.
Item {
    id: sw
    property Item stage: null
    property var colors: ({})                    // backend.ui
    property bool fresh: true                    // nothing was shown yet: take the colours as they are
    property bool calm: false                    // no fade
    readonly property bool busy: phase > 0       // Main.qml: every animation jumps to its end meanwhile
    property int phase: 0                        // 1 taking the picture, 2 new colours under it, 3 fading
    readonly property var keys: ["bg0", "bg1", "card", "cardHi", "raised", "line", "lineStrong", "text", "sub", "dim",
                                 "accent", "accentHover", "accentText", "warn", "danger", "info", "light"]
    function differs() {
        return keys.some(function (k) {
            var v = sw.colors[k]
            return v !== undefined && (k === "light" ? Tokens.light !== v : !Qt.colorEqual(Tokens[k], v))
        })
    }
    function take() { for (var i = 0; i < keys.length; ++i) if (colors[keys[i]] !== undefined) Tokens[keys[i]] = colors[keys[i]] }
    onColorsChanged: {
        if (!differs()) return
        if (fresh || GraphicsInfo.api === GraphicsInfo.Software) { take(); return }
        if (phase === 0) { phase = 1; shot.sourceItem = stage; shot.scheduleUpdate(); guard.restart() }
        else if (phase > 1) take()               // changed again while it fades
    }
    function next() {
        if (phase !== 1) return
        phase = 2; frames.n = 0
        take()
    }
    function done() { guard.stop(); phase = 0; shot.sourceItem = null; opacity = 1 }
    ShaderEffectSource {
        id: shot
        anchors.fill: parent
        live: false; visible: sw.phase > 0       // (hidden, it would never take its picture)
        onScheduledUpdateCompleted: Qt.callLater(sw.next)
    }
    FrameAnimation {                             // the drawings under it need two pictures to be ready
        id: frames
        property int n: 0
        running: sw.phase === 2
        onTriggered: if (++n >= 3) { if (sw.calm) sw.done(); else { sw.phase = 3; fade.start() } }
    }
    NumberAnimation { id: fade; target: sw; property: "opacity"; from: 1; to: 0; duration: 160; easing.type: Easing.OutQuad; onFinished: sw.done() }
    Timer { id: guard; interval: 900; onTriggered: { sw.take(); fade.stop(); sw.done() } }     // the window was hidden meanwhile: no picture came
}
