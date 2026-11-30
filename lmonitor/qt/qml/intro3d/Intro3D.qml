import QtQuick
import Lmonitor
import "../yourpc/fmt.js" as F
import "Timeline.mjs" as TL
import "PcTimeline.mjs" as PT

// The 3D startup intro and the live 3D laptop of Home (a native port of docs/intro3d/
// Lmonitor-intro-3D-v3.html). One clock t drives everything. One View3D: during the intro it
// fills the window; over 9.1 .. 9.95 s it moves and narrows onto Home's stage (StageSlot.qml)
// while the camera reaches the app pose, and then it stays bound to that stage. At 9.6 s the
// app plays its own entrance; the background fades over 9.4 .. 9.95 s.
// Desktop: the same, with the desktop PC (PcScene.qml, PcTimeline.mjs: a port of
// docs/intro3d/Lmonitor-intro-3D-PC.html) - same clock, overlay, hand-off, labels and picking.
Item {
    id: root
    objectName: "intro3d"
    property var plan: ({})
    property var hw: ({})
    property var live: null
    property Item slot: null                 // Home's stage (StageSlot) while Home shows the laptop
    property bool introOn: false             // play the intro now (else: straight to the Home pose)
    property bool shown: true                // window shown, not minimized
    property bool quiet: false               // a game runs / the window is covered: render nothing
    property bool homeVisible: true          // Home is the page shown
    signal appEntrance()
    signal introDone()

    readonly property bool laptopMode: plan.laptop === true
    readonly property bool pcMode: !laptopMode
    readonly property real entranceAt: TL.T_APP
    readonly property real endAt: 10.7
    property real t: introOn ? 0 : 9.95
    readonly property bool playing: introOn && t < endAt
    readonly property bool covering: playing && (warming || t < 9.4)   // the app behind is not drawn
    property bool entered: !introOn
    property bool doneSent: !introOn
    // turned on again (the 3D view was switched on): play from the start
    onIntroOnChanged: if (introOn) restart()
    function restart() {
        t = 0; entered = false; doneSent = false; warmStep = 0
        drag.ty = 0; drag.tp = 0; drag.tz = 1
    }
    // ---- warm-up: before the clock starts, the scene is drawn once (tiny and invisible) at the
    // moments where new parts appear, so the graphics card compiles every shader then - behind the
    // dark background - and not in the middle of the animation (measured before: 1.1 s of freezes
    // at 2.4 s and 0.6 s at 5.3 s). The compiled shaders are kept on disk (app.py pipeline_cache).
    // (desktop: the landing, the power-on, the door, the scan, the exploded view)
    readonly property var warmTimes: pcMode ? [2.45, 3.0, 4.5, 5.9, 6.9, 8.3] : [2.45, 2.6, 5.6, 6.9, 8.3]
    property int warmStep: introOn ? 0 : 99
    readonly property bool warming: introOn && warmStep < warmTimes.length * 2
    readonly property real sceneT: warming ? warmTimes[Math.floor(warmStep / 2)] : t

    // ---- the stage on Home
    property var stageR: null
    readonly property bool stageUp: slot !== null && slot.visible && homeVisible && slot.width > 50
    readonly property bool stageActive: stageUp && shown && !quiet && !playing
    function updateRect() {
        if (!slot || !slot.visible) { stageR = null; return }
        var a = slot.mapToItem(root, 0, 0), b = slot.mapToItem(root, slot.width, slot.height)
        var r = {x: Math.min(a.x, b.x), y: Math.min(a.y, b.y), w: Math.abs(b.x - a.x), h: Math.abs(b.y - a.y)}
        if (!stageR || Math.abs(stageR.x - r.x) + Math.abs(stageR.y - r.y) + Math.abs(stageR.w - r.w) + Math.abs(stageR.h - r.h) > .5) stageR = r
    }
    onSlotChanged: updateRect()
    Connections { target: root.slot; ignoreUnknownSignals: true
                  function onWidthChanged() { root.updateRect() } function onHeightChanged() { root.updateRect() } function onVisibleChanged() { root.updateRect() } }
    onWidthChanged: updateRect()
    onHeightChanged: updateRect()
    readonly property var fit: stageR ? (pcMode ? PT.stageFit(stageR.w, stageR.h) : TL.stageFit(stageR.w, stageR.h)) : null
    readonly property real handK: introOn ? TL.eio(TL.seg(t, 9.1, 9.95)) : 1

    // ---- live data
    readonly property var lv: live || ({})
    readonly property var cpuL: lv.cpu || ({})
    readonly property var gpuL: lv.gpu || ({})
    readonly property var fansL: lv.fans || []
    readonly property real fanAvg: F.avg(fansL) || 0
    // how many fans (hw_ident.fan_census): only from sources that name real fans; 0 = not reported
    readonly property int fanCount: lv.fan_info && F.known(lv.fan_info.count) ? lv.fan_info.count : 0
    function heatOf(temp) { return F.known(temp) ? TL.lerp(.2, 1, TL.cl((temp - 35) / 60)) : .6 }
    readonly property real liveRate: fansL.length ? (fanAvg <= 0 ? 0 : TL.cl(fanAvg / 2600, .25, 1.6))
                                                  : (F.known(cpuL.use) ? .35 + cpuL.use / 100 * .9 : .6)
    property real fanPhase: 0
    readonly property real kf: pcMode ? PT.KF : TL.KF
    function introFanAng(x) { return pcMode ? PT.fanAng(x) : TL.fanAng(x) }
    readonly property real fanAngle: playing ? introFanAng(sceneT) : fanPhase
    readonly property real fanRateK: playing ? (pcMode ? PT.pcRate(sceneT) : TL.fanRate(sceneT)) : liveRate

    // ---- the clock: every frame during the intro, 30 fps on Home, nothing when not seen
    FrameAnimation {
        running: root.playing && root.shown
        onTriggered: {
            if (root.warming) { if (root.v3 && root.v3.visible) root.warmStep++; return }
            root.advance(Math.min(frameTime, .05))
        }
    }
    QtObject {
        id: stageTick                         // Home: stepped by the page's clock (Motion, 30/s with 3D on)
        readonly property bool running: root.stageActive && !Motion.reduced
    }
    Connections {
        target: Motion
        enabled: stageTick.running
        function onStepped(dt) { root.advance(Math.min(dt, .1)) }
    }
    function advance(dt) {
        if (!playing) fanPhase += dt * Math.PI * 2 * kf * liveRate
        t += dt
        if (playing) fanPhase = introFanAng(t)
        updateRect()
        check()
    }
    function check() {
        if (!entered && t >= entranceAt) { entered = true; appEntrance() }
        if (!doneSent && t >= endAt) { doneSent = true; introDone() }
    }
    function skip() {
        if (!playing) return
        t = Math.max(t, 9.9)
        if (playing) fanPhase = introFanAng(t)
        check()
    }

    // ================================================================ the layers
    IntroOverlay2D {
        anchors.fill: parent
        visible: root.introOn && root.t < 10.1
        t: root.t
        plan: root.plan
        laptop: root.laptopMode
        fadeK: TL.sm(TL.seg(root.t, 9.4, 9.95))
        fadeMark: 1
        warm: root.warming                  // its blur effects are made during the warm-up too
    }

    // the 3D view is made when it is first needed (its textures are drawn meanwhile, app.py)
    // desktop on Home: the view is cut at the stage's edges (a part opened brings the tall case close
    // and it would cover the page's title); the Loader is moved back so the view keeps window coordinates
    Item {
        id: clipBox
        readonly property bool on: root.pcMode && root.stageR !== null && root.handK >= 1 && !root.warming
        readonly property real topRow: on ? 36 : 0       // the stage's top row (its Back button) stays clear
        x: on ? root.stageR.x : 0; y: on ? root.stageR.y + topRow : 0
        width: on ? root.stageR.w : root.width; height: on ? root.stageR.h - topRow : root.height
        clip: on
        Loader {
            id: v3L                         // no size of its own: the view sets its own rect
            x: -clipBox.x; y: -clipBox.y
            active: root.playing || root.slot !== null
            sourceComponent: v3Comp
        }
    }
    readonly property Item v3: v3L.item
    Component { id: v3Comp
    Stage3D {
        // kept made (not hidden) from the warm-up on: hiding the view frees its buffers and showing it
        // again at 2.3 s re-made them (a 0.1 s freeze); until 2.3 s it is only fully transparent
        readonly property bool want: root.playing || root.stageUp
        pc: root.pcMode
        visible: want
        // full window during the intro, the stage after it (slid and narrowed between 9.1 and 9.95 s)
        readonly property var target: root.stageR && root.fit ? [root.stageR.x + root.fit.dx, root.stageR.y + root.fit.dy, root.stageR.w, root.stageR.h]
                                                              : [0, 0, root.width, root.height]
        readonly property real k: root.stageR ? root.handK : 0
        x: root.warming ? 0 : TL.lerp(0, target[0], k); y: root.warming ? 0 : TL.lerp(0, target[1], k)
        width: TL.lerp(root.width, target[2], k); height: TL.lerp(root.height, target[3], k)   // warm-up too: full size (a resize re-makes its buffers)
        fov: root.fit ? 2 * Math.atan(TL.lerp(Math.tan((root.pcMode ? 15 : 16) * TL.D2R), Math.tan(root.fit.fov / 2 * TL.D2R), k) / (drag.zoom * (1 + (root.pcMode ? .15 : .5) * root.focusE))) / TL.D2R
                      : root.pcMode ? 30 : 32
        opacity: root.warming || root.playing && root.t < 2.3 ? .01 : (root.stageR || !root.introOn ? 1 : 1 - TL.sm(TL.seg(root.t, 9.4, 9.95)))
        t: root.sceneT
        dragYaw: drag.yaw
        dragPitch: drag.pitch
        keep: root.playing && root.t < 2.36
        // a part opened: the camera closes in on it (the whole laptop slides so the part comes to the
        // middle), its group lifts out and stays lit, the rest dims - all in the same 3D scene
        focusPart: root.shownPart
        focusK: root.focusE
        hoverPart: root.openPart === "" ? (root.partOf[dragArea.over] || "") : ""
        hoverK: root.hoverK
        scenePos: Qt.vector3d(-root.focusVec.x * root.focusE, -root.focusVec.y * root.focusE * (root.pcMode ? 1 : .6), -root.focusVec.z * root.focusE)
        brand: root.plan.brand || root.plan.family || "LMONITOR"
        cpuHeat: root.playing ? 1 : root.heatOf(root.cpuL.temp)
        gpuHeat: root.playing ? 1 : root.heatOf(root.gpuL.temp)
        fanAngle: root.fanAngle
        fanRateK: root.fanRateK
        low: Motion.lowEnd
    } }

    // ---- labels
    function at(node) {
        if (!node || !v3 || !v3.visible) return null
        var p = v3.mapFrom3DScene(node.scenePosition)
        return [p.x + v3.x, p.y + v3.y]
    }
    readonly property var drives: (hw.drives || []).filter(function (d) { return d.kind !== "usb" })
    readonly property var dl: lv.drives && drives.length ? lv.drives[drives[0].id] || ({}) : ({})
    readonly property var sticks: hw.ram ? hw.ram.sticks || [] : []
    readonly property var bat: lv.battery || null
    // desktop: the fans label reads the CPU fan when one is named (CPU_FAN1...), else the average
    readonly property var fanNames: lv.fan_names || []
    readonly property int cpuFanI: {
        for (var i = 0; i < fanNames.length && i < fansL.length; ++i) if (/cpu/i.test(fanNames[i])) return i
        return -1
    }
    readonly property var defs: pcMode ? pcDefs : lapDefs
    readonly property var pcDefs: [
        {k: "cpu", side: 1, c: "#FFA94D", show: true, n: Tr.t("Processor · CPU"),
         v: F.temp(cpuL.temp), s: F.join([F.cpuModel(hw.cpu || {}), F.known(cpuL.use) ? F.pct(cpuL.use) : ""])},
        {k: "gpu", side: 1, c: "#3AB0FF", show: hw.gpu ? hw.gpu.discrete === true : true, n: Tr.t("Graphics · GPU"),
         v: F.temp(gpuL.temp), s: F.join([F.shortGpu(hw.gpu ? hw.gpu.name : ""), F.known(gpuL.use) ? F.pct(gpuL.use) : ""])},
        {k: "fan", side: -1, c: "#E8EBF0", show: true, n: Tr.t("Fans"),
         v: !fansL.length ? F.DASH : F.rpm(cpuFanI >= 0 ? fansL[cpuFanI] : fanAvg),
         s: F.join([fanCount > 0 ? Tr.line(fanCount + Tr.t(fanCount === 1 ? " fan" : " fans")) : "",
                    !fansL.length ? Tr.t("Speed not reported") : cpuFanI >= 0 ? fanNames[cpuFanI] : Tr.t("average")])},
        {k: "ram", side: -1, c: "#E8EBF0", show: !!lv.ram, n: Tr.t("RAM memory"),
         v: lv.ram ? lv.ram.used.toFixed(1) + " / " + Math.round(lv.ram.total) + " GB" : F.DASH,
         s: sticks.length ? F.join([sticks.length + " × " + sticks[0].gb + " GB", sticks[0].type || ""]) : ""},
        {k: "ssd", side: -1, c: "#E8EBF0", show: drives.length > 0,
         n: drives.length ? Tr.t(F.driveLabel(drives[0].kind)) + (drives[0].letters && drives[0].letters.length ? " " + drives[0].letters[0] : "") : "",
         v: F.known(dl.free_gb) ? F.size(dl.free_gb) : (drives.length ? F.size(drives[0].size_gb) : F.DASH),
         s: F.known(dl.free_gb) ? Tr.t("free") : ""}
    ]
    readonly property var lapDefs: [
        {k: "cpu", side: -1, c: "#FFA94D", show: true, n: Tr.t("Processor · CPU"),
         v: F.temp(cpuL.temp), s: F.join([F.cpuModel(hw.cpu || {}), F.known(cpuL.use) ? F.pct(cpuL.use) : ""])},
        {k: "fan", side: -1, c: "#E8EBF0", show: true, n: Tr.t("Fans"),
         v: fansL.length ? F.rpm(fanAvg) : F.DASH,
         s: F.join([fanCount > 0 ? Tr.line(fanCount + Tr.t(fanCount === 1 ? " fan" : " fans")) : "",
                    fansL.length ? Tr.line(fansL.map(function (x) { return Math.round(x) }).join(" / ") + " rpm") : Tr.t("Speed not reported")])},
        {k: "ram", side: -1, c: "#E8EBF0", show: !!lv.ram, n: Tr.t("RAM memory"),
         v: lv.ram ? lv.ram.used.toFixed(1) + " / " + Math.round(lv.ram.total) + " GB" : F.DASH,
         s: sticks.length ? F.join([sticks.length + " × " + sticks[0].gb + " GB", sticks[0].form || ""]) : ""},
        {k: "gpu", side: 1, c: "#3AB0FF", show: hw.gpu ? hw.gpu.discrete === true : true, n: Tr.t("Graphics · GPU"),
         v: F.temp(gpuL.temp), s: F.join([F.shortGpu(hw.gpu ? hw.gpu.name : ""), F.known(gpuL.use) ? F.pct(gpuL.use) : ""])},
        {k: "ssd", side: 1, c: "#E8EBF0", show: drives.length > 0,
         n: drives.length ? Tr.t(F.driveLabel(drives[0].kind)) + (drives[0].letters && drives[0].letters.length ? " " + drives[0].letters[0] : "") : "",
         v: F.known(dl.free_gb) ? F.size(dl.free_gb) : (drives.length ? F.size(drives[0].size_gb) : F.DASH),
         s: F.known(dl.free_gb) ? Tr.t("free") : ""},
        {k: "bat", side: -1, c: "#3AB0FF", show: bat !== null, n: Tr.t("Battery"),
         v: bat ? F.pct(bat.pct) : F.DASH,
         s: !bat ? "" : F.join([bat.plugged ? Tr.t("Plugged in") : Tr.t("On battery"), F.rateW(bat.rate_w),
                                F.known(bat.remaining_wh) && F.known(bat.full_wh) ? bat.remaining_wh.toFixed(1) + " / " + bat.full_wh.toFixed(1) + " Wh" : "",
                                F.known(F.batHealth(bat, hw.battery)) ? Tr.t("Health") + " " + F.batHealth(bat, hw.battery) + "%" : ""])}
    ]
    property var anchorsNow: ({})
    property var boxNow: [0, 0]
    function updateLabels() {
        if (!v3 || !v3.scene) return
        var sc = v3.scene
        var a = {cpu: at(sc.aCpu), gpu: at(sc.aGpu), fan: at(sc.aFan), ram: at(sc.aRam), ssd: at(sc.aSsd), bat: at(sc.aBat)}
        var xs = sc.corners.map(function (n) { var p = root.at(n); return p ? p[0] : 0 })
        anchorsNow = a
        boxNow = [Math.min.apply(null, xs), Math.max.apply(null, xs)]
    }
    property int tickN: 0
    onTChanged: {
        tickN++
        if (labels.visible && (playing || dragArea.pressed || Math.abs(drag.yaw - drag.ty) > .05 || tickN % 3 === 0)) updateLabels()
    }
    Labels {
        id: labels
        anchors.fill: parent
        visible: root.v3 !== null && root.v3.visible && (root.t >= 7.4 && root.t <= 8.9 || root.t >= 9.9 && root.stageUp)
        opacity: 1 - Math.min(1, root.openK * 3)       // a part open: its facts are in the side panel
        // zooming moves only the camera: the labels stay in the stage, on a plate when the model is under them
        stage: root.stageR
        plate: drag.zoom > 1.04
        hot: dragArea.over
        t: root.t
        defs: root.defs
        pts: root.anchorsNow
        box: root.boxNow
        stageBottom: root.stageR ? root.stageR.y + root.stageR.h : root.height
    }

    // ---- the light wave at the hand-off (from the stage's centre)
    Rectangle {
        readonly property real k: TL.seg(root.t, 9.55, 10.6)
        readonly property real sz: 40 + TL.eo(k) * 1100
        visible: root.introOn && k > 0 && k < 1
        x: (root.stageR ? root.stageR.x + root.stageR.w / 2 : root.width / 2) - sz / 2
        y: (root.stageR ? root.stageR.y + root.stageR.h / 2 : root.height / 2) - sz / 2
        width: sz; height: sz; radius: sz / 2
        color: "transparent"
        border.width: 2 + 3 * (1 - k); border.color: Qt.rgba(58 / 255, 176 / 255, 1, .8)
        opacity: (1 - k) * .85
    }

    // ---- input: skip the intro; on Home drag to turn, double-click to reset
    focus: playing
    Keys.onPressed: function (e) { if (root.playing) { root.skip(); e.accepted = true } }
    MouseArea {
        anchors.fill: parent
        enabled: root.playing
        visible: enabled
        acceptedButtons: Qt.AllButtons
        onPressed: root.skip()
    }
    QtObject {
        id: drag
        property real ty: 0
        property real tp: 0
        property real yaw: 0
        property real pitch: 0
        property real tz: 1                     // mouse-wheel zoom (target, eased)
        property real zoom: 1
    }
    // ---- select and open a part
    readonly property string openPart: slot && slot.openPart ? slot.openPart : ""
    property real openK: 0
    Behavior on openK { NumberAnimation { duration: Motion.reduced ? 1 : 750; easing.type: Easing.InOutCubic } }
    readonly property real focusE: TL.eio(openK)
    property vector3d focusVec: Qt.vector3d(0, 0, 0)
    property real hoverK: dragArea.over !== "" && openPart === "" ? 1 : 0
    Behavior on hoverK { NumberAnimation { duration: 160 } }
    // the part the scene shows opened: kept while it closes, so it folds back instead of snapping
    property string shownPart: ""
    onOpenKChanged: if (openK <= 0 && openPart === "") shownPart = ""
    onOpenPartChanged: {
        if (openPart !== "") shownPart = openPart
        if (openPart !== "" && v3 && v3.scene) {           // where the part is, relative to the laptop (read once: it moves while it opens)
            var sc = v3.scene, a = {cpu: sc.aCpu, gpu: sc.aGpu, ram: sc.aRam, nvme: sc.aSsd, battery: sc.aBat,
                                    fans: pcMode ? sc.aFan : null, psu: pcMode ? sc.aPsu : null}[openPart]
            var p = a ? a.scenePosition : null
            if (openPart === "fans" && sc.hits.length && !pcMode) {
                var f0 = sc.hits[2][1].scenePosition, f1 = sc.hits[3][1].scenePosition
                p = Qt.vector3d((f0.x + f1.x) / 2, (f0.y + f1.y) / 2, (f0.z + f1.z) / 2)
            }
            if (p) {
                var o = sc.scenePosition, c = pcMode ? PT.camAt(9.95) : null      // desktop: to the camera's aim point (not the floor)
                focusVec = c ? Qt.vector3d(p.x - o.x - c.tx * 100, p.y - o.y - c.ty * 100, p.z - o.z - c.tz * 100)
                             : Qt.vector3d(p.x - o.x, p.y - o.y, p.z - o.z)
            }
        }
        openK = openPart !== "" ? 1 : 0
    }
    // label keys <-> Home's part names
    readonly property var partOf: ({cpu: "cpu", gpu: "gpu", fan: "fans", ram: "ram", ssd: "nvme", bat: "battery", psu: "psu"})
    readonly property var labelOf: ({cpu: "cpu", gpu: "gpu", fans: "fan", ram: "ram", nvme: "ssd", battery: "bat", psu: "psu"})   // psu: desktop, no label
    // the pointer's ray (from the camera through the pixel) against each part's box, in the box's own
    // space - right at any angle, zoom or drag; the nearest box hit wins, so a part in front is the
    // one picked and boxes never fight. -> Home's part name or ""
    function rayPick(x, y) {
        if (!v3 || !v3.visible || !v3.scene) return ""
        var hs = v3.scene.hits
        if (!hs || !hs.length) return ""
        var lx = x - v3.x, ly = y - v3.y
        if (lx < 0 || ly < 0 || lx > v3.width || ly > v3.height) return ""
        var n = v3.mapTo3DScene(Qt.vector3d(lx, ly, 0)), f = v3.mapTo3DScene(Qt.vector3d(lx, ly, 5000))
        var best = "", bt = 2
        for (var i = 0; i < hs.length; ++i) {
            var h = hs[i][1]
            if (!h) continue
            var t = rayBox(h.mapPositionFromScene(n), h.mapPositionFromScene(f), h.half, 1.15)   // 15 % more forgiving
            if (t >= 0 && t < bt) { bt = t; best = hs[i][0] }
        }
        return best
    }
    function rayBox(a, b, half, pad) {          // segment a -> b against the box +-half: entry 0..1, or -1
        var o = [a.x, a.y, a.z], d = [b.x - a.x, b.y - a.y, b.z - a.z], h = [half.x * pad, half.y * pad, half.z * pad]
        var t0 = 0, t1 = 1
        for (var i = 0; i < 3; ++i) {
            if (Math.abs(d[i]) < 1e-9) { if (o[i] < -h[i] || o[i] > h[i]) return -1; continue }
            var u = (-h[i] - o[i]) / d[i], v = (h[i] - o[i]) / d[i]
            if (u > v) { var w = u; u = v; v = w }
            t0 = Math.max(t0, u); t1 = Math.min(t1, v)
            if (t0 > t1) return -1
        }
        return t0
    }
    // the part under the pointer (window coordinates) as a label key: the model itself (ray), else
    // its label, else close to its point (small parts stay easy to hit)
    function pickAt(x, y) {
        var r = rayPick(x, y)
        if (r !== "") return labelOf[r]
        var best = "", bd = 40 * 40, pl = labels.places || {}
        for (var i = 0; i < defs.length; ++i) {
            var d = defs[i], a = anchorsNow[d.k], q = pl[d.k]
            if (!d.show) continue
            if (q && labels.opacity > .5 && Math.abs(q.x - x) < 95 && y > q.y - 18 && y < q.y + 58) return d.k
            if (!a) continue
            var dd = (a[0] - x) * (a[0] - x) + (a[1] - y) * (a[1] - y)
            if (dd < bd) { bd = dd; best = d.k }
        }
        return best
    }
    // where each part's click box is on the window now: [[part, x, y], ...] (the screenshot tests)
    function partPoints() {
        var out = []
        if (!v3 || !v3.visible || !v3.scene) return out
        var hs = v3.scene.hits
        for (var i = 0; i < hs.length; ++i) {
            var p = v3.mapFrom3DScene(hs[i][1].scenePosition)
            out.push([hs[i][0], p.x + v3.x, p.y + v3.y])
        }
        return out
    }
    function openAt(x, y) {
        var k = pickAt(x, y)
        if (!k || !slot) return false
        var a = anchorsNow[k] || [x, y]
        var p = slot.mapFromItem(root, a[0], a[1])
        slot.picked(partOf[k], p.x, p.y)
        return true
    }
    Timer {                                     // the drag eases toward where the pointer put it
        interval: 16; repeat: true
        running: Math.abs(drag.yaw - drag.ty) + Math.abs(drag.pitch - drag.tp) + Math.abs(drag.zoom - drag.tz) * 50 > .05
        onTriggered: { drag.yaw += (drag.ty - drag.yaw) * .12; drag.pitch += (drag.tp - drag.pitch) * .12; drag.zoom += (drag.tz - drag.zoom) * .18; root.updateLabels() }
    }
    MouseArea {
        id: dragArea
        // the view's rect (desktop: within the stage it is cut to)
        x: root.v3 ? Math.max(root.v3.x, clipBox.x) : 0; y: root.v3 ? Math.max(root.v3.y, clipBox.y) : 0
        width: root.v3 ? Math.min(root.v3.x + root.v3.width, clipBox.x + clipBox.width) - x : 0
        height: root.v3 ? Math.min(root.v3.y + root.v3.height, clipBox.y + clipBox.height) - y : 0
        enabled: !root.playing && root.stageUp
        visible: enabled
        hoverEnabled: true
        property string over: ""
        property bool moved: false
        cursorShape: pressed && moved ? Qt.ClosedHandCursor : over !== "" ? Qt.PointingHandCursor : Qt.OpenHandCursor
        property real sx: 0; property real sy: 0; property real y0: 0; property real p0: 0
        onPressed: function (m) { sx = m.x; sy = m.y; y0 = drag.ty; p0 = drag.tp; moved = false }
        onPositionChanged: function (m) {
            if (!pressed) { over = root.openPart === "" ? root.pickAt(m.x + x, m.y + y) : ""; return }
            if (Math.abs(m.x - sx) + Math.abs(m.y - sy) > 6) moved = true
            if (!moved) return
            drag.ty = TL.cl(y0 + (m.x - sx) * .25, -60, 60)
            drag.tp = TL.cl(p0 + (m.y - sy) * .15, -40, 30)
        }
        onExited: over = ""
        // a click: open the part under it; with a part open, a click anywhere goes back (as Back / Esc)
        onClicked: function (m) {
            if (moved) return
            if (root.openPart === "") { root.openAt(m.x + x, m.y + y); return }
            var k = root.pickAt(m.x + x, m.y + y)                  // another part: switch to it, else back
            if (k && root.partOf[k] !== root.openPart) root.openAt(m.x + x, m.y + y)
            else if (root.slot) root.slot.closeAsked()
        }
        onDoubleClicked: { drag.ty = 0; drag.tp = 0; drag.tz = 1 }
        onWheel: function (w) { drag.tz = TL.cl(drag.tz * (w.angleDelta.y > 0 ? 1.1 : 1 / 1.1), .75, 2.4) }
    }
}
