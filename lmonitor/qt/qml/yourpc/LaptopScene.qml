import QtQuick
import Lmonitor
import "../components"
import "parts"
import "draw.js" as D
import "fmt.js" as F
import "lift.js" as L

// The laptop seen from below with the bottom cover off (HANDOFF section 4). Its inside follows
// the layout chosen for this model (lmonitor/hardware/hardware_layout.py chassis(), data/chassis.json):
// how many fans and where, the fin stacks and side vents, the heat pipes from the chips to the
// fins, the memory, the M.2 drive and the battery. How sure that layout is (the model's family,
// the fan count the laptop reports, or a guess) is written under the drawing - it is never
// presented as a measurement. Only parts that were detected are drawn; every label is a live
// reading. Scene coordinates: 820 x 640 (the design's), drawing moved down by 90.
Item {
    id: sc
    width: 820; height: 640
    property var hw: ({})                    // backend.hardwareLayout
    property var live: null                 // Clock.map
    property string hoverPart: ""
    // Areas lie over each other (a chip on the cooler): the new one may say "entered" before the old one
    // says "left", so leaving only clears the light when it is still that part's own.
    function point(part, on) { if (on) hovered(part); else if (hoverPart === part) hovered("") }
    property string openPart: ""
    // the parts that can be opened, for the drawing and for its labels
    function canOpen(part) {
        return part === "pipes" ? !neutral : part === "fans" ? fanList.length > 0 : part === "gpu" ? hasGpu : part === "ram" ? slots > 0
             : driveParts.indexOf(part) >= 0 ? drives.some(function (d) { return F.drivePart(d) === part }) : part === "battery" ? bat !== null : part === "cpu"
    }
    // these are not zoomed: the part itself is lifted out of the drawing (parts/Lift.qml, details/*Lift.qml)
    readonly property var liftFile: ({pipes: "LaptopLift", cpu: "LaptopLift", gpu: "LaptopLift", ram: "RamLift", nvme: "DriveLift", m2sata: "DriveLift", ssd: "DriveLift", hdd: "DriveLift", drive: "DriveLift", battery: "BatteryLift"})
    function lifts(part) { return liftFile[part] !== undefined }
    // where a part lies that comes out in one movement, the drive that is meant, and whether its small drawing has made room for it
    readonly property bool laptopMap: true
    function stickOf(p) { for (var i = 0; i < m2Drives.length; ++i) if (F.drivePart(m2Drives[i]) === p) return i; return -1 }
    function partR(p) {
        var i = stickOf(p)
        return p === "ram" ? [lay.ram[0], lay.ram[1], 110, 20 + 24 * Math.max(0, slots - 1)] : p === "battery" ? batR : i >= 0 ? [stickR[0], stickR[1] + i * 28, 100, 16] : p === "drive" ? plainR : bayR
    }
    function liftDrive(p) { var i = stickOf(p); return i >= 0 ? m2Drives[i] : p === "drive" ? firstDrive : bayDrive }
    readonly property string gone: inside.item && !rig.resting && rig.c.z > 0.42 ? rig.part : ""
    readonly property var traceO: [boardBox[0], boardBox[1]]
    readonly property color boardC: Tokens.light ? "#DCE2EA" : Tokens.ypBoard
    readonly property color traceC: Tokens.light ? "#BAC4D1" : Tokens.ypTrace
    readonly property bool onCool: rig.part === "pipes" || rig.part === "cpu" || rig.part === "gpu" || rig.part === ""
    readonly property bool lifted: lifts(openPart)
    readonly property bool aside: openPart !== "" && !lifted        // another part is open: the rest steps back
    property alias rig: rig
    Lift { id: rig; brisk: !sc.onCool
           view: function (t) { return brisk ? L.part(t, "laptop", part, sc.partR(part)) : L.laptop(t, part === "gpu" && sc.hasGpu ? sc.gpuR : sc.cpuR) } }
    property bool whole: false                                       // the page shows the drawing as it is, not zoomed
    readonly property bool still: whole && rig.t === rig.goal
    readonly property real loose: !onCool ? 0 : 5 * L.io((rig.t - 0.15) / 0.3)      // the cooler's screws come out first
    readonly property real chipK: !onCool ? restK : 1 - L.io((rig.t - 0.04) / 0.3)      // on the map the chips are drawn over their cooler
    readonly property real restK: rig.brisk ? (rig.c.far === undefined ? 1 : rig.c.far) : 1 - L.io((rig.c.b - 0.1) / 0.5)     // what is not the chosen chip goes, close up
    function hit(x, y) { return inside.item ? inside.item.hit(x, y - g.y) : ({}) }
    readonly property var sinkT: F.heatsink(cpuL.temp, cpuL.power, hasGpu ? gpuL.temp : null, hasGpu ? gpuL.power : null)
    readonly property var boardBox: board.bb
    signal picked(string part, real x, real y)
    signal hovered(string part)

    // ---- the layout: hardware_layout.py gives it whole (both sides from one middle line); until then only the case
    readonly property var bare: ({case: [20, 40, 560, 380, 26], fans: [], fins: [], side_fins: [], pipes: [], pipes_igpu: [], air: [], vents: [70, 550],
        board: [[60, 70], [540, 70], [540, 250], [430, 250], [430, 300], [170, 300], [170, 250], [60, 250]],
        cpu: [219, 122, 56, 62], gpu: [315, 118, 66, 70], ram: [180, 212], m2: [320, 222], battery: [100, 312, 400, 84], cells: 4, feet: []})
    readonly property var ch: hw.chassis || ({})
    readonly property var lay: ch.laptop && ch.laptop.fans ? ch.laptop : bare
    readonly property real axis: cs[0] + cs[2] / 2           // the middle line of the laptop
    readonly property var cs: lay.case
    readonly property var cpuR: lay.cpu
    readonly property var gpuR: lay.gpu
    readonly property var batR: lay.battery
    readonly property var fanList: lay.fans || []
    // how sure the drawing is: "family" / "reported" / "estimate" (see hardware_layout.chassis)
    readonly property string level: ch.level || "estimate"
    // 1.40.2: the model is not in the list: its parts only, no made-up fans, pipes or vents
    readonly property bool neutral: (ch.key || "") === "neutral"
    readonly property string modelLabel: (hw.system || {}).label || ""

    // what the stage zooms to for each part (scene coordinates: the drawing is 90 lower)
    readonly property var boxes: ({cpu: [cpuR[0] + cpuR[2] / 2 - 45, cpuR[1] + cpuR[3] / 2 + 45, 90, 90],
                                   gpu: [gpuR[0] + gpuR[2] / 2 - 45, gpuR[1] + gpuR[3] / 2 + 25, 90, 130],
                                   ram: [lay.ram[0] - 10, lay.ram[1] + 84, 130, 60],
                                   nvme: driveBox("nvme"), m2sata: driveBox("m2sata"), ssd: driveBox("ssd"), hdd: driveBox("hdd"), drive: driveBox("drive"),
                                   battery: [batR[0] - 10, batR[1] + 84, batR[2] + 20, batR[3] + 16],
                                   pipes: [coolBox[0], coolBox[1] + 84, coolBox[2], coolBox[3] + 12],
                                   fans: [56, 170, 490, 120]})
    readonly property var fansBox: {                           // around the fans of this layout (they are not in the same place on every laptop)
        var x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9
        fanList.forEach(function (q) { x0 = Math.min(x0, q[0] - q[2]); y0 = Math.min(y0, q[1] - q[2]); x1 = Math.max(x1, q[0] + q[2]); y1 = Math.max(y1, q[1] + q[2]) })
        return fanList.length ? [x0 - 6, y0 - 6, x1 - x0 + 12, y1 - y0 + 12] : [60, 72, 480, 124]
    }
    // which fan a click on "fans" means (the first one for its words), and what the picture zooms to for it
    function fanAt(x, y) { for (var i = 0; i < fanList.length; ++i) if (Math.hypot(x - fanList[i][0], y - 90 - fanList[i][1]) < fanList[i][2] + 12) return i; return 0 }
    function fanBox(i) { var q = fanList[i], r = q[2] + 14; return [q[0] - r, q[1] + 90 - r, 2 * r, 2 * r] }
    // light mode: the same strong colors on every part (the dark mode keeps its own)
    readonly property color partFace: Tokens.light ? Tokens.ypBody : Tokens.ypPart
    readonly property color partInner: Tokens.light ? Tokens.ypDie : Tokens.ypChip
    readonly property color partInk: Tokens.light ? "#F2F5F9" : Tokens.ypSub
    readonly property color outline: Tokens.light ? "#7C899C" : Tokens.ypLine
    // a layout that is only an estimate shows fans once their speeds are read
    readonly property bool fansSure: level !== "estimate" || fansL.length > 0
    // the cooler: its pipes as lines, the box around all of it, and whether a point is on it
    readonly property var pipeD: hasGpu ? lay.pipes : (lay.pipes_igpu || lay.pipes)
    readonly property var pipeLines: D.lines(pipeD.join(" "))
    readonly property var stacks: (lay.fins || []).map(function (f) { return [f[0] - 4, cs[1], f[2] + 8, f[1] + f[3] - cs[1] + 2] })
                                  .concat((lay.side_fins || []).map(function (f) { return [f[0] - 7, f[1] - 4, f[2] + 14, f[3] + 8] }))
    readonly property var plates: (hasGpu ? [cpuR, gpuR] : [cpuR]).map(function (p) { return [p[0] - 14, p[1] - 10, p[2] + 28, p[3] + 20] })
    readonly property var coolBox: {
        var x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9
        function add(x, y) { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y) }
        stacks.concat(plates).forEach(function (r) { add(r[0], r[1]); add(r[0] + r[2], r[1] + r[3]) })
        pipeLines.forEach(function (l) { l.pts.forEach(function (p) { add(p[0] - 5, p[1] - 5); add(p[0] + 5, p[1] + 5) }) })
        return [x0, y0, x1 - x0, y1 - y0]
    }
    // around what stands still beside the cooler, with room for the light of a part that is pointed at
    readonly property var sideBox: { var r = [[lay.ram[0], lay.ram[1], 110, 44], bayR, stickR, plainR, batR], x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9
        r.forEach(function (q) { x0 = Math.min(x0, q[0]); y0 = Math.min(y0, q[1]); x1 = Math.max(x1, q[0] + q[2]); y1 = Math.max(y1, q[1] + q[3]) })
        return [x0 - 30, y0 - 30, x1 - x0 + 60, y1 - y0 + 60] }
    readonly property var chipBox: { var c = cpuR, q = hasGpu ? gpuR : cpuR, x0 = Math.min(c[0], q[0]), y0 = Math.min(c[1], q[1] - 20), x1 = Math.max(c[0] + c[2], q[0] + q[2]), y1 = Math.max(c[1] + c[3], q[1] + q[3] + 20)
        return [x0 - 30, y0 - 30, x1 - x0 + 60, y1 - y0 + 60] }
    // the first free place for the board's name down its left side: under no drive, memory or battery, and still on the board (0 = none)
    readonly property int boardNameY: { var inside = D.tileIn(lay.board), taken = [[lay.ram[0], lay.ram[1], 110, 44], driveR, batR].concat(m2Drives.length ? [stickR] : [], bayDrive ? [bayR] : [])
        for (var y = 216; y <= 300; y += 6) if (inside(68, y, 24) && !taken.some(function (r) { return r[0] < 128 && r[0] + r[2] > 64 && r[1] < y + 26 && r[1] + r[3] > y - 2 })) return y
        return 0 }
    readonly property int boardNameW: [[lay.ram[0], lay.ram[1], 110, 44], driveR, batR, stickR, bayR].reduce(function (w, r) { return r && r[0] > 68 && r[1] < boardNameY + 26 && r[1] + r[3] > boardNameY ? Math.min(w, r[0] - 74) : w }, 240)
    function onCooler(x, y) {
        return stacks.concat(plates).some(function (r) { return x >= r[0] && x <= r[0] + r[2] && y >= r[1] && y <= r[1] + r[3] })
               || D.near(pipeLines, x, y, 8)
    }
    // the warm air needs room outside the case: above it, and at a side that has a vent of its own (1.44.0); there the readings stand a little further out
    readonly property int airL: ventsOut.some(function (v) { return v.dx < 0 }) ? 28 : 0
    readonly property int airR: ventsOut.some(function (v) { return v.dx > 0 }) ? 22 : 0
    readonly property int airT: ventsOut.length ? 48 : 0
    readonly property var bounds: [14 - airL, 122 - airT, 750 + airL + Math.max(0, airR - 12), 430 + airT]          // what is drawn (fit to the stage)
    readonly property real tagRoom: 142                       // how wide the words beside the layers may be, also in a small window
    readonly property var boundsTight: [14 - airL, 122 - airT, 724 + airL + airR + (airL + airR ? 8 : 0), 430 + airT]     // a smaller window: the labels' real width (no spare; they do not shrink with the case)

    readonly property var lv: live || ({})
    // the same numbers as the tiles beside the drawing (the newest readings)
    readonly property var cpuL: F.over(lv.cpu, Clock.live.now, {use: "c_use", temp: "c_temp", power: "c_pow"})
    readonly property var gpuL: F.over(lv.gpu, Clock.live.now, {use: "g_use", temp: "g_temp", hot: "g_hot", power: "g_pow"})
    readonly property var cpuD: hw.cpu || ({})
    readonly property var gpuD: hw.gpu || ({})
    readonly property bool hasGpu: gpuD.discrete === true
    readonly property var sticks: hw.ram ? hw.ram.sticks : []
    readonly property int slots: hw.ram ? Math.min(2, Math.max(hw.ram.slots, sticks.length)) : 0
    readonly property var drives: F.driveList(hw)                    // the system drive first
    readonly property var bat: hw.battery || null
    readonly property var batL: lv.battery || null
    readonly property var fansL: lv.fans || []
    readonly property var firstDrive: drives.length ? drives[0] : null
    // Each drive is drawn as what Windows says it is (F.drivePart): an M.2 stick (NVMe or SATA), a 2.5" drive in
    // its bay (SATA SSD or hard disk) or, when nothing says, a plain box. The system drive always has its place;
    // the other kind is drawn too when the laptop has room for both (a bay of its own).
    readonly property var driveParts: ["nvme", "m2sata", "ssd", "hdd", "drive"]
    function isDisk(d) { return !!d && (d.kind === "hdd" || d.kind === "sata_ssd") }
    readonly property string drivePart: firstDrive ? F.drivePart(firstDrive) : "nvme"
    readonly property bool diskFirst: isDisk(firstDrive)
    readonly property bool stickFirst: !!firstDrive && F.isM2(firstDrive)
    readonly property bool plainFirst: !!firstDrive && !diskFirst && !stickFirst
    readonly property var m2Drives: stickFirst || (diskFirst && lay.bay) ? drives.filter(function (d) { return F.isM2(d) }).slice(0, 2) : []
    readonly property var bayDrive: diskFirst ? firstDrive : lay.bay ? drives.filter(isDisk)[0] || null : null
    readonly property var bayR: lay.bay || [lay.m2[0], lay.m2[1] - 10, 100, 66]
    readonly property var stickR: [lay.m2[0], lay.m2[1], 100, 16 + 28 * Math.max(0, m2Drives.length - 1)]
    readonly property var plainR: [lay.m2[0], lay.m2[1] - 6, 100, 34]
    readonly property var driveR: diskFirst ? bayR : plainFirst ? plainR : stickR
    function driveBox(part) {            // what the picture zooms to for a kind of drive
        var r = bayDrive && F.drivePart(bayDrive) === part ? bayR : m2Drives.some(function (d) { return F.drivePart(d) === part }) ? stickR : driveR
        return [r[0] - 10, r[1] + 84, r[2] + 20, r[3] + 24]
    }
    function driveLive(d) { return d && lv.drives ? lv.drives[d.id] || ({}) : ({}) }

    // fan speed: the sensor's RPM -> turns a second (fmt.js); 0 = the fan really stands still
    function fanRps(rpm) { return F.fanRps(rpm, lv.fan_full) }
    // the i-th drawn fan's reading (as many as reported; fewer readings: the first again)
    function fanReading(i) { return sc.fansL.length > i ? sc.fansL[i] : sc.fansL.length ? sc.fansL[0] : undefined }
    readonly property real fanAvg: F.avg(fansL) || 0

    function introAll() {
        var k = [caseOutline, board, fans, pipes, cpuP, gpuP, ramP, stickP, bayP, plainP, batP]
        for (var i = 0; i < k.length; ++i) if (k[i]) k[i].intro(0)
    }
    // after the parts (1.1 s) the labels come in, then the air starts to move (1.3 s)
    property real labelReveal: 1
    // 1 while a part is open: the rest (labels, air, glow) steps back
    property real focusK: openPart !== "" ? 1 : 0
    readonly property real homeK: (1 - focusK) * (1 - L.cl(rig.t * 4))      // the names come back once the parts lie in their places again
    Behavior on focusK { NumberAnimation { duration: Motion.ms(450); easing.type: Easing.InOutQuad } }
    property real flowReveal: 1
    function delayedLabels() {
        if (Motion.reduced) { labelReveal = 1; flowReveal = 1; return }
        introTail.restart()
    }
    SequentialAnimation {
        id: introTail
        ScriptAction { script: { sc.labelReveal = 0; sc.flowReveal = 0 } }
        PauseAnimation { duration: 1100 }
        NumberAnimation { target: sc; property: "labelReveal"; to: 1; duration: 500; easing.type: Easing.OutCubic }
    }
    SequentialAnimation {
        running: introTail.running
        PauseAnimation { duration: 1300 }
        NumberAnimation { target: sc; property: "flowReveal"; to: 1; duration: 600; easing.type: Easing.OutCubic }
    }
    // one line for each way out: two lines that end at the same vent would draw the same specks twice
    readonly property var airOut: {
        var ends = []
        return (lay.air || []).filter(function (d) {
            var n = d.match(/-?[\d.]+/g).slice(-2).map(Number)
            if (ends.some(function (e) { return Math.hypot(e[0] - n[0], e[1] - n[1]) < 20 })) return false
            ends.push(n); return true })
    }

    // where the warm air really comes out: every fin stack at the back, every one at a side (the same as fmt.js fanExits), with the fan next to it
    readonly property var ventsOut: {
        var out = [], c = cs, r = 0.7 * (c[4] || 26), mid = c[0] + c[2] / 2
        function fan(x, y) { var b = 0, d = 1e9; sc.fanList.forEach(function (f, i) { var e = Math.hypot(f[0] - x, f[1] - y); if (e < d) { d = e; b = i } }); return b }
        ;(lay.fins || []).forEach(function (f) { var a = Math.max(c[0] + r, f[0]), b = Math.min(c[0] + c[2] - r, f[0] + f[2])
            out.push({x: a, y: c[1] + 4, len: b - a, dx: 0, dy: -1, reach: 88, fan: fan((a + b) / 2, f[1])}) })
        ;(lay.side_fins || []).forEach(function (f) { var right = f[0] + f[2] / 2 > mid
            out.push({x: right ? Math.max(c[0] + c[2], f[0] + f[2] + 5.5) - 4 : Math.min(c[0], f[0] - 5.5) + 4, y: f[1], len: f[3], dx: right ? 1 : -1, dy: 0, reach: 36, fan: fan(f[0], f[1] + f[3] / 2)}) })
        return out
    }
    // the same with each fan's own speed, as a part of its full speed
    readonly property var wind: !fansSure || !fansL.length ? [] : ventsOut.map(function (v) {
        return {x: v.x, y: v.y, len: v.len, dx: v.dx, dy: v.dy, reach: v.reach, k: Math.max(0, Math.min(1, (sc.fanReading(v.fan) || 0) / (sc.lv.fan_full || 6000)))} })

    Item {
        id: g
        y: 90
        width: 820; height: 550

        Item { id: below }                              // the piece of the laptop under an opened part

        // the warm air comes out from under the case, so it lies over no part and no name. It leans back with the case
        Level {
            rig: rig; n: sc.onCool ? 3 : 4; show: sc.restK
            Wind { id: air; vents: sc.wind; reading: sc.live; temps: [[(sc.lv.cpu || {}).temp, "cpu"], [sc.hasGpu ? (sc.lv.gpu || {}).temp : null, "gpu"]]; reveal: sc.flowReveal * sc.homeK }
        }

        Level {
        rig: rig; n: sc.onCool ? 3 : 4; show: sc.restK
        // ---- the case (bottom view) and the vents along the back
        Still {
        box: [sc.cs[0] - 8, sc.cs[1] - 4, sc.cs[2] + 16, sc.cs[3] + 10]; still: sc.still
        Part {
            id: caseOutline; order: 0; box: [sc.cs[0] - 2, sc.cs[1] - 2, sc.cs[2] + 4, sc.cs[3] + 4]
            Rectangle { x: sc.cs[0]; y: sc.cs[1]; width: sc.cs[2]; height: sc.cs[3]; radius: sc.cs[4] || 26; color: Tokens.ypCase
                        border.width: 1.6; border.color: sc.outline }
            Rectangle { x: sc.cs[0] + 12; y: sc.cs[1] + 12; width: sc.cs[2] - 24; height: sc.cs[3] - 24; radius: 18; color: "transparent"
                        border.width: 1; border.color: Tokens.light ? "#C3CBD6" : Tokens.ypInner }
            // the vents along the back, between the exhausts
            Sketch { d: { var s = "", v = sc.lay.vents || [70, 550], f = sc.lay.fins || []
                          for (var x = v[0] + D.evenly(v[1] - v[0], 12, 6); x + 6 <= v[1]; x += 12) { var free = true
                              for (var i = 0; i < f.length; ++i) if (x + 6 > f[i][0] - 10 && x < f[i][0] + f[i][2] + 10) free = false
                              if (free) s += D.rect(x, sc.cs[1] + 4, 6, 4) }
                          return s }
                   fill: Tokens.light ? Tokens.ypEdge : Tokens.ypHole }
            // rubber feet
            Repeater { model: sc.lay.feet || []
                       Rectangle { x: modelData[0]; y: modelData[1]; width: modelData[2]; height: modelData[3]; radius: 10; color: "transparent"
                                   border.width: 1; border.color: sc.outline } }
            Outlets { fins: sc.lay.fins || []; sideFins: sc.lay.side_fins || []; caseTop: sc.cs[1]; axis: sc.axis
                      ends: [sc.cs[0] + 0.7 * (sc.cs[4] || 26), sc.cs[0] + sc.cs[2] - 0.7 * (sc.cs[4] || 26)] }
        }

        // ---- main board with its traces
        Part {
            id: board; order: 1; box: [58, 68, 484, 234]
            readonly property var poly: sc.lay.board
            readonly property var bb: { var x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9
                                        for (var i = 0; i < poly.length; ++i) { x0 = Math.min(x0, poly[i][0]); y0 = Math.min(y0, poly[i][1])
                                                                                x1 = Math.max(x1, poly[i][0]); y1 = Math.max(y1, poly[i][1]) }
                                        return [x0, y0, x1 - x0, y1 - y0] }
            Sketch { d: D.poly(board.poly); fill: sc.boardC; stroke: sc.outline }
            Sketch { d: D.traces(board.bb[0], board.bb[1], board.bb[2], board.bb[3], 24, D.tileIn(board.poly)); stroke: sc.traceC; sw: 1 }
        }
        }

        Column {                                        // the board's own name, on a free corner of it
            x: 68; y: sc.boardNameY; opacity: sc.labelReveal * sc.homeK; visible: !!(sc.hw.system && sc.hw.system.board) && sc.lay.board[0][0] <= 60 && y > 0
            Text { text: Tr.t("Motherboard"); color: Tokens.ypCaps; font.family: Tokens.font; font.pixelSize: 8; font.weight: Font.DemiBold }
            Text { text: sc.hw.system ? sc.hw.system.board || "" : ""; color: Tokens.ypSub; font.family: Tokens.font; font.pixelSize: 10
                   width: Math.min(implicitWidth, sc.boardNameW); elide: Text.ElideRight }          // a long name ends before the RAM, not under it
        }

        // ---- heat glows (strength from the temperatures)
        Glow { reveal: cpuP.enter * (1 - 0.88 * sc.focusK); x: sc.cpuR[0] + sc.cpuR[2] / 2 - radius; y: sc.cpuR[1] + sc.cpuR[3] / 2 - 7 - radius
               radius: 100; color: Tokens.ypHeat; period: 3000
               strength: F.known(sc.cpuL.temp) ? Math.max(0.25, Math.min(1, (sc.cpuL.temp - 30) / 55)) : 0.3 }
        Glow { reveal: cpuP.enter * (1 - 0.88 * sc.focusK); visible: sc.hasGpu
               x: sc.gpuR[0] + sc.gpuR[2] / 2 - radius; y: sc.gpuR[1] + sc.gpuR[3] / 2 - 7 - radius; radius: 100; color: Tokens.ypWarm; period: 4200
               strength: F.known(sc.gpuL.temp) ? Math.max(0.2, Math.min(1, (sc.gpuL.temp - 30) / 55)) : 0.25 }

        // ---- what lies on the board beside the cooler
        Still {
        box: sc.sideBox; still: sc.still
        // ---- memory: one stick per detected module, an outline for an empty slot
        Part {
            id: ramP; order: 6; part: "ram"; box: [sc.lay.ram[0] - 2, sc.lay.ram[1] - 2, 114, 48]; visible: sc.slots > 0 && sc.gone !== part
            hovered: sc.hoverPart === part; dimmed: sc.aside; selected: sc.openPart === part
            Repeater {
                model: sc.slots
                Item {
                    readonly property bool filled: index < sc.sticks.length
                    readonly property real xx: sc.lay.ram[0]
                    readonly property real yy: sc.lay.ram[1] + index * 24
                    Rectangle { x: parent.xx; y: parent.yy; width: 110; height: 20; radius: 3
                                color: parent.filled ? Tokens.ypBody : "transparent"
                                border.width: 1; border.color: parent.filled ? Tokens.ypEdge : Tokens.ypLine }
                    Sketch { visible: !parent.filled; d: D.rect(parent.xx, parent.yy, 110, 20); stroke: Tokens.light ? Tokens.ypLineHi : Tokens.ypLine; dash: [3, 3] }
                    Repeater { model: parent.filled ? 4 : 0
                               Rectangle { x: sc.lay.ram[0] + 6 + index * 26; y: parent.yy + 4; width: 20; height: 12; radius: 1.5
                                           color: Tokens.ypDie } }
                }
            }
        }

        // ---- an empty 2.5" bay (the family has one, the drive in use is an M.2 one)
        Rectangle {
            visible: !!sc.lay.bay && !sc.bayDrive && !sc.drives.some(function (d) { return F.drivePart(d) === "drive" })   // an unknown drive may be in it
                     && !(sc.m2Drives.length && sc.stickR[0] < sc.bayR[0] + sc.bayR[2] && sc.stickR[0] + 100 > sc.bayR[0] && sc.stickR[1] < sc.bayR[1] + sc.bayR[3] && sc.stickR[1] + sc.stickR[3] > sc.bayR[1])      // nor one drawn over another
            x: sc.bayR[0]; y: sc.bayR[1]; width: sc.bayR[2]; height: sc.bayR[3]; radius: 5
            color: "transparent"; border.width: 1; border.color: Tokens.ypEdge; opacity: 0.45
            Text { anchors.centerIn: parent; text: Tr.t("Empty 2.5\" bay"); color: Tokens.ypSub
                   font.family: Tokens.font; font.pixelSize: 9 }
        }

        // ---- the drive(s): M.2 sticks, a 2.5" drive in its bay, or a plain box for a drive of unknown type
        Part {
            id: stickP; order: 7; part: sc.m2Drives.length ? F.drivePart(sc.m2Drives[0]) : ""
            box: [sc.stickR[0] - 2, sc.stickR[1] - 2, sc.stickR[2] + 4, sc.stickR[3] + 4]; visible: sc.m2Drives.length > 0
            readonly property var parts: sc.m2Drives.map(F.drivePart)
            hovered: parts.indexOf(sc.hoverPart) >= 0; dimmed: sc.aside; selected: parts.indexOf(sc.openPart) >= 0
            Repeater {
                model: sc.m2Drives
                Item {
                    id: stick
                    visible: !(sc.gone !== "" && sc.stickOf(sc.gone) === index)
                    readonly property real xx: sc.lay.m2[0]
                    readonly property real yy: sc.lay.m2[1] + index * 28
                    readonly property bool sata: modelData.kind === "sata_m2"
                    Rectangle { x: parent.xx; y: parent.yy; width: 100; height: 16; radius: 3; color: Tokens.ypBody
                                border.width: 1; border.color: Tokens.ypEdge }
                    Rectangle { x: parent.xx + 4; y: parent.yy + 4; width: 34; height: 8; radius: 1; color: Tokens.ypDie }
                    Text { visible: stick.sata; x: parent.xx + 44; y: parent.yy; height: 16; verticalAlignment: Text.AlignVCenter
                           text: "SATA"; color: Tokens.text; font.family: Tokens.font; font.pixelSize: 8; font.weight: Font.Bold }
                    DriveLed { x: parent.xx + 90; y: parent.yy + 6; dl: sc.driveLive(modelData) }
                }
            }
        }
        Part {                                      // a flat metal case with its connector; the platter of a hard disk
            id: bayP; order: 7; part: sc.bayDrive ? F.drivePart(sc.bayDrive) : ""
            box: [sc.bayR[0] - 2, sc.bayR[1] - 2, sc.bayR[2] + 4, sc.bayR[3] + 4]; visible: !!sc.bayDrive && sc.gone !== part
            hovered: visible && sc.hoverPart === part; dimmed: sc.aside; selected: visible && sc.openPart === part
            readonly property var r: sc.bayR
            readonly property bool hdd: part === "hdd"
            readonly property real d: Math.min(r[2], r[3]) * 0.62
            Rectangle { x: bayP.r[0]; y: bayP.r[1]; width: bayP.r[2]; height: bayP.r[3]; radius: 5; color: Tokens.ypBody
                        border.width: 1; border.color: Tokens.ypEdge }
            Rectangle { visible: bayP.hdd; x: bayP.r[0] + bayP.r[2] * 0.42 - bayP.d / 2; y: bayP.r[1] + bayP.r[3] / 2 - bayP.d / 2
                        width: bayP.d; height: bayP.d; radius: bayP.d / 2; color: "transparent"; border.width: 1; border.color: Tokens.ypEdge }
            Rectangle { visible: bayP.hdd; x: bayP.r[0] + bayP.r[2] * 0.42 - 4; y: bayP.r[1] + bayP.r[3] / 2 - 4
                        width: 8; height: 8; radius: 4; color: Tokens.ypDie }
            Rectangle { visible: !bayP.hdd; x: bayP.r[0] + 8; y: bayP.r[1] + 8; width: bayP.r[2] * 0.4; height: bayP.r[3] * 0.3; radius: 2; color: Tokens.ypDie }
            Rectangle { x: bayP.r[0] + bayP.r[2] - 7; y: bayP.r[1] + bayP.r[3] * 0.2; width: 4; height: bayP.r[3] * 0.6; radius: 1; color: Tokens.ypEdge }
            DriveLed { x: bayP.r[0] + 8; y: bayP.r[1] + bayP.r[3] - 10; dl: sc.driveLive(sc.bayDrive) }
        }
        Part {
            id: plainP; order: 7; part: "drive"; box: [sc.plainR[0] - 2, sc.plainR[1] - 2, sc.plainR[2] + 4, sc.plainR[3] + 4]; visible: sc.plainFirst && sc.gone !== part
            hovered: sc.hoverPart === part; dimmed: sc.aside; selected: sc.openPart === part
            Rectangle { x: sc.plainR[0]; y: sc.plainR[1]; width: sc.plainR[2]; height: sc.plainR[3]; radius: 5; color: Tokens.ypBody
                        border.width: 1; border.color: Tokens.ypEdge }
            DriveLed { x: sc.plainR[0] + 88; y: sc.plainR[1] + sc.plainR[3] / 2 - 2; dl: sc.driveLive(sc.firstDrive) }
        }

        // ---- the battery
        Part {
            id: batP; order: 8; part: "battery"; box: [sc.batR[0] - 2, sc.batR[1] - 2, sc.batR[2] + 4, sc.batR[3] + 4]; visible: sc.bat !== null && sc.gone !== part
            hovered: sc.hoverPart === part; dimmed: sc.aside; selected: sc.openPart === part
            readonly property int n: sc.lay.cells || 4
            readonly property real cw: (sc.batR[2] - 24 - (n - 1) * 8) / n
            Rectangle { x: sc.batR[0]; y: sc.batR[1]; width: sc.batR[2]; height: sc.batR[3]; radius: 12; color: Tokens.light ? Tokens.ypBody : "#161B22"
                        border.width: 1; border.color: Tokens.ypEdge }
            Repeater { model: batP.n
                       Rectangle { x: sc.batR[0] + 12 + index * (batP.cw + 8); y: sc.batR[1] + 10; width: batP.cw; height: sc.batR[3] - 20; radius: 8
                                   color: Tokens.light ? Tokens.ypDie : "#1C222B"; border.width: 1; border.color: Tokens.light ? Tokens.ypEdge : Tokens.ypPartHi } }
            Rectangle { x: sc.batR[0] + 12; y: sc.batR[1] + sc.batR[3] - 18; width: sc.batR[2] - 24; height: 4; radius: 2; color: Tokens.light ? "#E4E9F0" : Tokens.ypPartHi }
            Rectangle { x: sc.batR[0] + 12; y: sc.batR[1] + sc.batR[3] - 18; height: 4; radius: 2; color: Tokens.accent; opacity: 0.9
                        width: sc.batL && F.known(sc.batL.pct) ? (sc.batR[2] - 24) * sc.batL.pct / 100 : 0
                        Behavior on width { NumberAnimation { duration: Motion.ms(900); easing.type: Easing.OutCubic } } }
        }
        }
        }

        Item { id: under }                              // the chips on the board, seen once the cooler is up

        Level {
        rig: rig; n: sc.onCool ? 0 : 4; show: sc.restK
        // ---- the fans
        Part {
            id: fans; order: 2; part: "fans"; box: sc.fansBox
            hovered: sc.hoverPart === part; dimmed: sc.aside; selected: sc.openPart === part
            Repeater {
                model: sc.fanList
                Fan { id: lapFan; visible: sc.fansSure; x: modelData[0] - fr; y: modelData[1] - fr; r: modelData[2]; rise: rig.rise; blades: modelData[2] >= 40 ? 13 : 9
                      rps: sc.fanRps(sc.fanReading(index)); hover: fans.lift; angle: 0
                      transform: Scale { origin.x: lapFan.fr; xScale: F.fanExits(sc.lay, index).right ? -1 : 1 } }    // the right one is the left one's mirror image, as when it is opened
            }
        }

        Repeater {                                      // nothing says this laptop has fans here: dashed places, not fans
            model: sc.fansSure || sc.neutral ? [] : sc.fanList
            Item {
                opacity: fans.opacity
                Sketch { d: D.circle(modelData[0], modelData[1], modelData[2] - 2); stroke: sc.outline; dash: [4, 4] }
                Text { x: modelData[0] - 20; y: modelData[1] - 10; width: 40; horizontalAlignment: Text.AlignHCenter; text: "?"
                       color: Tokens.ypDim; font.family: Tokens.font; font.pixelSize: 15; font.weight: Font.Bold }
            }
        }

        // ---- the cooler: fin stacks, plates on the chips, pipes between them
        Part {
            id: pipes; order: 3; part: "pipes"; box: sc.coolBox; visible: !sc.neutral
            hovered: sc.hoverPart === part; dimmed: sc.aside; selected: false
            Cooler { fins: sc.lay.fins || []; sideFins: sc.lay.side_fins || []; box: sc.coolBox; still: sc.still; rise: rig.rise; loose: sc.loose
                     plates: sc.hasGpu ? [sc.cpuR, sc.gpuR] : [sc.cpuR]
                     pipes: sc.pipeD }
        }
        // the chips lie under the cooler; on the map they are drawn over it, so they are seen
        Still {
        box: sc.chipBox; still: sc.still; opacity: sc.chipK; visible: opacity > 0.004
        // ---- the processor die
        Part {
            id: cpuP; order: 4; part: "cpu"; box: [sc.cpuR[0] - 2, sc.cpuR[1] - 2, sc.cpuR[2] + 4, sc.cpuR[3] + 4]
            hovered: sc.hoverPart === part; dimmed: sc.aside; selected: false
            Rectangle { x: sc.cpuR[0]; y: sc.cpuR[1]; width: sc.cpuR[2]; height: sc.cpuR[3]; radius: 6; color: sc.partFace; opacity: 0.95
                        border.width: 1; border.color: Tokens.ypEdge }
            Rectangle { x: sc.cpuR[0] + 12; y: sc.cpuR[1] + 14; width: sc.cpuR[2] - 24; height: sc.cpuR[3] - 28; radius: 3; color: sc.partInner }
            Text { x: sc.cpuR[0] + 12; y: sc.cpuR[1] + sc.cpuR[3] / 2 - 7; width: sc.cpuR[2] - 24; horizontalAlignment: Text.AlignHCenter; text: "CPU"
                   color: sc.partInk; font.family: Tokens.font; font.pixelSize: 7; font.weight: Font.ExtraBold }
        }

        // ---- the graphics die and its memory chips (laptops with a graphics chip of their own)
        Part {
            id: gpuP; order: 5; part: "gpu"; box: [sc.gpuR[0] - 2, sc.gpuR[1] - 22, sc.gpuR[2] + 4, sc.gpuR[3] + 44]; visible: sc.hasGpu
            hovered: sc.hoverPart === part; dimmed: sc.aside; selected: false
            Rectangle { x: sc.gpuR[0]; y: sc.gpuR[1]; width: sc.gpuR[2]; height: sc.gpuR[3]; radius: 6; color: sc.partFace; opacity: 0.95
                        border.width: 1; border.color: Tokens.ypEdge }
            Rectangle { x: sc.gpuR[0] + 14; y: sc.gpuR[1] + 14; width: sc.gpuR[2] - 28; height: sc.gpuR[3] - 28; radius: 3; color: sc.partInner }
            Text { x: sc.gpuR[0] + 14; y: sc.gpuR[1] + sc.gpuR[3] / 2 - 6; width: sc.gpuR[2] - 28; horizontalAlignment: Text.AlignHCenter; text: "GPU"
                   color: sc.partInk; font.family: Tokens.font; font.pixelSize: 7; font.weight: Font.ExtraBold }
            Repeater {
                model: [[4, -20], [36, -20], [4, 74], [36, 74]]
                Rectangle { x: sc.gpuR[0] + modelData[0] * sc.gpuR[2] / 66; y: modelData[1] < 0 ? sc.gpuR[1] - 20 : sc.gpuR[1] + sc.gpuR[3] + 4
                            width: 26 * Math.min(1, sc.gpuR[2] / 66); height: 14; radius: 2
                            color: Tokens.light ? Tokens.ypDie : "#20262F"; border.width: 1; border.color: Tokens.light ? Tokens.ypEdge : "#2F3743" }
            }
        }
        }
        }

        Item { id: front }                              // an opened part
        Item { id: over }
        Loader {
            id: inside
            asynchronous: true
            readonly property bool wanted: sc.lifted || !rig.resting
            onWantedChanged: { if (!wanted) { source = ""; return }
                               var f = sc.liftFile[sc.openPart]
                               setSource("details/" + f + ".qml", f === "LaptopLift" ? {scene: sc, under: under, over: over} : {scene: sc, under: below, front: front, over: over}) }
        }

        // ---- a laptop that does not say how fast its fans turn: specks on their way to the vents, at an even pace
        Level {
            rig: rig; n: sc.onCool ? 3 : 4; show: sc.restK
            Repeater {
                model: sc.fansSure && !sc.fansL.length && !air.count ? sc.airOut : []
                Airflow { d: modelData; reach: 78; count: 3; duration: 1.3; reveal: sc.flowReveal * sc.homeK }
            }
        }

        // ---- how sure this layout is (never shown as a measurement); 1.42.0: as readable as the parts' names
        Text {
            id: sureT
            objectName: "layoutNote"
            horizontalAlignment: Tr.rtl ? Text.AlignRight : Text.AlignLeft
            x: sc.cs[0]; y: sc.cs[1] + sc.cs[3] + 10; width: sc.cs[2]
            opacity: sc.labelReveal * sc.homeK
            wrapMode: Text.WordWrap; maximumLineCount: 2
            elide: Text.ElideRight; color: Tokens.ypSub; font.family: Tokens.font; font.pixelSize: 13
            text: sc.neutral
                  ? Tr.t("Lmonitor does not know the inside of this model yet. You see its parts, but not their real places.")
                  : sc.level === "family"
                  ? Tr.t("This drawing shows the usual layout of this laptop model. It was not drawn from your own device.")
                  : sc.level === "reported"
                  ? Tr.line(Tr.t("Drawing: ") + sc.fanList.length + Tr.t(sc.fanList.length === 1 ? " fan (the laptop says so)" : " fans (the laptop says so)")
                            + " · " + Tr.t("their places are a guess"))
                  : Tr.t("A guess: Lmonitor does not know this model, so the places of the fans (?) are not sure")
        }

        // ---- 1.40.4: a model that is not in the list says its exact name, to send for a drawing
        Row {
            objectName: "beside"                 // not a part of the drawing (phone/MapOut.qml leaves it out)
            x: sc.cs[0]; y: sureT.y + sureT.height + 6; spacing: 8
            visible: sc.neutral && !!sc.modelLabel
            opacity: sc.labelReveal * sc.homeK
            Text {
                anchors.verticalCenter: parent.verticalCenter
                width: Math.min(implicitWidth, sc.cs[2] - copyB.width - reqT.implicitWidth - 40); elide: Text.ElideRight
                text: Tr.line(Tr.t("Model: ") + sc.modelLabel)
                color: Tokens.ypSub; font.family: Tokens.font; font.pixelSize: 11
            }
            Rectangle {
                id: copyB
                property bool done: false
                anchors.verticalCenter: parent.verticalCenter
                width: copyT.implicitWidth + 16; height: 20; radius: 10
                color: copyM.containsMouse ? Tokens.ypRead : "transparent"
                border.width: 1; border.color: Tokens.ypDim
                Text { id: copyT; anchors.centerIn: parent; text: copyB.done ? Tr.t("Copied") : Tr.t("Copy")
                       color: copyM.containsMouse ? "#FFFFFF" : Tokens.ypSub; font.family: Tokens.font; font.pixelSize: 10 }
                MouseArea { id: copyM; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                            onClicked: { backend.copyText(sc.modelLabel); copyB.done = true; copyTimer.restart() } }
                Timer { id: copyTimer; interval: 1800; onTriggered: copyB.done = false }
            }
            Rectangle {                                 // 1.40.4: a GitHub issue with the model filled in
                anchors.verticalCenter: parent.verticalCenter
                width: reqT.implicitWidth + 16; height: 20; radius: 10
                color: reqM.containsMouse ? Tokens.ypRead : "transparent"
                border.width: 1; border.color: Tokens.ypRead
                Text { id: reqT; anchors.centerIn: parent; text: Tr.t("Ask for this drawing")
                       color: reqM.containsMouse ? "#FFFFFF" : Tokens.ypRead; font.family: Tokens.font; font.pixelSize: 10 }
                MouseArea { id: reqM; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                            onClicked: backend.requestMap() }
            }
        }

        // ---- the labels (right column), never crossing
        readonly property var fanEdge: { var m = sc.fanList.length ? sc.fanList[0] : [482, 140, 52]
                                         for (var i = 1; i < sc.fanList.length; ++i) if (sc.fanList[i][0] > m[0]) m = sc.fanList[i]
                                         return [m[0] + m[2], m[1]] }
        // a smaller window: the drawing is small there and the texts are not
        readonly property bool tight: !!sc.parent && !!sc.parent.b && sc.parent.b[2] === sc.boundsTight[2]
        readonly property real y0: tight ? sc.cs[1] + 14 : 48
        readonly property real pitch: tight ? 61 : 62             // (1.46.0: they ended with the case, and the last line of one touched the name of the next)
        readonly property var want: [0, 1, 2, 3, 4, 5, 6].map(function (i) { return y0 + i * pitch })
        readonly property var ly: D.spread(want, Math.min(58, pitch), 40, 440)
        // each label takes the slot that fits the height of its part (a battery by the hinge gets a top slot). Strictly in that
        // order, so the leader lines never cross (1.46.0: heights were compared in steps of 60, and near ones could cross)
        // (a label that is not there takes none; two parts at the same height: their lines start a little apart, still on the parts)
        readonly property var pys: { var no = 1e4, y = [g.finR ? g.finR[1] + g.finR[3] - 4 : no, sc.neutral ? 80 : g.fanEdge[1],
                                         sc.cpuR[1] + sc.cpuR[3] * 0.12, sc.hasGpu ? sc.gpuR[1] + sc.gpuR[3] - 6 : no,
                                         sc.drives.length ? sc.driveR[1] + Math.min(8, sc.driveR[3] / 2) : no, sc.lay.ram[1] + 34, sc.batR[1] + sc.batR[3] - 26]
                                     var o = [0, 1, 2, 3, 4, 5, 6].sort(function (a, b) { return y[a] - y[b] || a - b })
                                     for (var i = 1; i < 7; ++i) y[o[i]] = Math.max(y[o[i]], y[o[i - 1]] + 7)
                                     return y }
        readonly property var slot: { var r = [], o = [0, 1, 2, 3, 4, 5, 6].sort(function (a, b) { return g.pys[a] - g.pys[b] })
                                      for (var i = 0; i < 7; ++i) r[o[i]] = g.ly[i]
                                      return r }
        readonly property var finR: sc.lay.fins && sc.lay.fins.length ? sc.lay.fins[sc.lay.fins.length - 1] : null
        // a label does what a click on its part does: the same signal, from the part's own point
        function pick(l) { sc.picked(l.key, l.px, l.py + g.y) }
        LeaderLabel {                                   // no sensor reads the cooler: worked out, and said so
            key: "pipes"; tone: Tokens.ypCopperA; lx: 606 + sc.airR; ex: 588 + sc.airR; reveal: sc.labelReveal * sc.homeK
            can: sc.canOpen(key); onActivated: g.pick(this); onPointed: function (on) { sc.point(key, on) }
            visible: g.finR !== null
            px: g.finR ? g.finR[0] + g.finR[2] - 2 : 0; py: g.pys[0]; ly: g.slot[0]; name: "Heatsink"
            hover: pipes.lift
            value: F.known(sc.sinkT) ? "≈ " + sc.sinkT + "°" : F.DASH
            sub: Tr.t("estimated")
        }
        LeaderLabel {
            key: "fans"; tone: Tokens.ypIn; lx: 606 + sc.airR; ex: 588 + sc.airR; reveal: sc.labelReveal * sc.homeK
            can: sc.canOpen(key); onActivated: g.pick(this); onPointed: function (on) { sc.point(key, on) }
            px: sc.neutral ? 540 : g.fanEdge[0]; py: g.pys[1]; ly: g.slot[1]; name: sc.neutral ? "Cooling" : "Fans"
            hover: fans.lift
            value: F.fans(sc.fansL)
            sub: sc.fansL.length ? (sc.fanAvg <= 0 ? Tr.t("off: the laptop is cool") : (sc.lv.fan_names || []).length === sc.fansL.length ? sc.lv.fan_names.join(" / ") : "")
                                 : (sc.lv.fan_info && sc.lv.fan_info.count > 0 ? Tr.line(sc.lv.fan_info.count + Tr.t(sc.lv.fan_info.count === 1 ? " fan" : " fans") + " · ") : "")
                                   + Tr.t("Speed not known")
        }
        LeaderLabel {
            key: "cpu"; tone: Tokens.cpu; lx: 606 + sc.airR; ex: 588 + sc.airR; reveal: sc.labelReveal * sc.homeK
            can: sc.canOpen(key); onActivated: g.pick(this); onPointed: function (on) { sc.point(key, on) }
            px: sc.cpuR[0] + sc.cpuR[2]; py: g.pys[2]; ly: g.slot[2]; name: "CPU"
            hover: cpuP.lift; valueColor: Tokens.ypTemp(sc.cpuL.temp)
            value: F.deg(sc.cpuL.temp)
            sub: F.join([F.cpuModel(sc.cpuD), F.known(sc.cpuL.use) ? F.pct(sc.cpuL.use) : ""])
        }
        LeaderLabel {
            key: "gpu"; tone: Tokens.gpu; lx: 606 + sc.airR; ex: 588 + sc.airR; reveal: sc.labelReveal * sc.homeK
            can: sc.canOpen(key); onActivated: g.pick(this); onPointed: function (on) { sc.point(key, on) }
            visible: sc.hasGpu
            px: sc.gpuR[0] + sc.gpuR[2]; py: g.pys[3]; ly: g.slot[3]; name: "GPU"
            hover: gpuP.lift; valueColor: Tokens.ypTemp(sc.gpuL.temp, "gpu")
            value: F.deg(sc.gpuL.temp)
            // with the hot spot the model is left out (the GPU tile names it): all three were cut at the edge
            readonly property bool hotToo: !Tr.rtl && F.known(sc.gpuL.hot)
            sub: F.join([hotToo ? "" : F.shortGpu(sc.gpuD.name), F.known(sc.gpuL.use) ? F.pct(sc.gpuL.use) : "",
                         hotToo ? Tr.t("hot spot") + " " + Math.round(sc.gpuL.hot) + "°" : ""])
        }
        LeaderLabel {
            key: sc.drivePart; tone: Tokens.ypWarm; lx: 606 + sc.airR; ex: 588 + sc.airR; reveal: sc.labelReveal * sc.homeK
            can: sc.canOpen(key); onActivated: g.pick(this); onPointed: function (on) { sc.point(key, on) }
            visible: sc.drives.length > 0
            px: sc.driveR[0] + sc.driveR[2]; py: g.pys[4]; ly: g.slot[4]
            hover: sc.diskFirst ? bayP.lift : sc.plainFirst ? plainP.lift : stickP.lift
            readonly property var dd: sc.firstDrive || ({})
            readonly property var dl: sc.driveLive(sc.firstDrive)
            name: Tr.t(F.driveLabel(dd.kind)) + (dd.letters && dd.letters.length ? " " + dd.letters[0] : "")
            value: F.deg(dl.temp)
            sub: F.known(dl.free_gb) ? Tr.line(F.size(dl.free_gb) + Tr.t(" free")) : F.size(dd.size_gb)
        }
        LeaderLabel {
            key: "ram"; tone: Tokens.ram; lx: 606 + sc.airR; ex: 588 + sc.airR; reveal: sc.labelReveal * sc.homeK
            can: sc.canOpen(key); onActivated: g.pick(this); onPointed: function (on) { sc.point(key, on) }
            // 1.29.0: also with no slots reported (memory built onto the board, common in thin laptops):
            // before, the memory had no label at all there
            visible: sc.slots > 0 || !!lv.ram
            px: sc.lay.ram[0] + 110; py: g.pys[5]; ly: g.slot[5]; name: "Memory"
            hover: ramP.lift
            value: lv.ram ? lv.ram.used.toFixed(1) + " / " + Math.round(lv.ram.total) + " GB" : F.DASH
            sub: sc.sticks.length ? F.join([F.sticks(sc.sticks), Tr.t(sc.sticks[0].form || "")])
                 : sc.slots === 0 ? Tr.t("RAM slots not known") : ""
        }
        LeaderLabel {
            key: "battery"; tone: Tokens.accent; lx: 606 + sc.airR; ex: 588 + sc.airR; reveal: sc.labelReveal * sc.homeK
            can: sc.canOpen(key); onActivated: g.pick(this); onPointed: function (on) { sc.point(key, on) }
            visible: sc.bat !== null
            px: sc.batR[0] + sc.batR[2]; py: g.pys[6]; ly: g.slot[6]; name: "Battery"
            hover: batP.lift; valueColor: Tokens.accent
            value: sc.batL ? F.pct(sc.batL.pct) : F.DASH
            sub: !sc.batL ? "" : sc.batL.plugged
                 ? (F.known(sc.batL.rate_w) && sc.batL.rate_w > 0 ? Tr.line(Tr.t("Charging") + " · +" + Math.round(sc.batL.rate_w) + " W")
                                                                    : Tr.t(sc.batL.pct >= 99 ? "Plugged in · full" : "Plugged in"))
                 : Tr.line(sc.batL.secs_left ? Tr.t(F.duration(sc.batL.secs_left)) + Tr.t(" left") : Tr.t("On battery"))
        }

        // ---- where the pointer can open a part (on top of the drawing)
        MouseArea {                                     // the whole cooler: pipes, fins, plates (the chips and fans are over it)
            visible: sc.canOpen("pipes")
            x: sc.coolBox[0]; y: sc.coolBox[1]; width: sc.coolBox[2]; height: sc.coolBox[3]
            containmentMask: QtObject { function contains(p: point): bool { return sc.onCooler(p.x + sc.coolBox[0], p.y + sc.coolBox[1]) } }
            hoverEnabled: true; cursorShape: Qt.PointingHandCursor
            onContainsMouseChanged: sc.point("pipes", containsMouse)
            onClicked: function (m) { var q = mapToItem(sc, m.x, m.y); sc.picked("pipes", q.x, q.y) }
        }
        Repeater {
            model: [["cpu", sc.cpuR[0] - 4, sc.cpuR[1] - 6, sc.cpuR[2] + 8, sc.cpuR[3] + 10],
                    ["gpu", sc.gpuR[0] - 4, sc.gpuR[1] - 24, sc.gpuR[2] + 8, sc.gpuR[3] + 46],
                    ["ram", sc.lay.ram[0] - 4, sc.lay.ram[1] - 4, 118, 52],
                    ["battery", sc.batR[0] - 4, sc.batR[1] - 4, sc.batR[2] + 8, sc.batR[3] + 8]]
                   .concat(sc.m2Drives.map(function (d, i) { return [F.drivePart(d), sc.stickR[0] - 4, sc.stickR[1] + i * 28 - 4, 108, 24] }))
                   .concat(sc.bayDrive ? [[F.drivePart(sc.bayDrive), sc.bayR[0] - 4, sc.bayR[1] - 4, sc.bayR[2] + 8, sc.bayR[3] + 8]] : [])
                   .concat(sc.plainFirst ? [["drive", sc.plainR[0] - 4, sc.plainR[1] - 4, sc.plainR[2] + 8, sc.plainR[3] + 8]] : [])
                   .concat(sc.fanList.map(function (f) { return ["fans", f[0] - f[2] - 6, f[1] - f[2] - 4, 2 * f[2] + 12, 2 * f[2] + 8] }))
            MouseArea {
                visible: sc.canOpen(modelData[0])
                x: modelData[1]; y: modelData[2]; width: modelData[3]; height: modelData[4]
                hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                onContainsMouseChanged: sc.point(modelData[0], containsMouse)
                onClicked: function (m) { var q = mapToItem(sc, m.x, m.y); sc.picked(modelData[0], q.x, q.y) }
            }
        }
    }
}
