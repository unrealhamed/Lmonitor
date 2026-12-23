pragma Singleton
import QtQuick

// Design tokens of the "Slate" design: every color, size and font of the window.
// Main.qml fills the mode colors from backend.ui (engine Theme.UI_SURFACES / UI_ACCENTS).
QtObject {
    // surfaces (dark mode values; light mode values come from the engine)
    property color bg0: "#0E1014"        // window background; also the inside of inputs
    property color bg1: "#15181D"        // sidebar
    property color card: "#15181D"       // cards
    property color cardHi: "#15181D"
    property color raised: "#232831"     // a selected segment, a secondary button (dark)
    property color line: "#252A32"       // hairline borders
    property color lineStrong: "#333944" // borders of controls, empty tracks
    // text
    property color text: "#ECEFF3"
    property color sub: "#A7AFBB"
    property color dim: "#737B89"
    // accent and states
    property color accent: "#2DD4A0"
    property color accentHover: "#4BE0B2"
    property color accentText: "#0B1015"
    property color warn: "#FBBF24"
    property color danger: "#F87171"
    property color info: "#60A5FA"
    property bool light: false
    // 1.40.0 glass design: the sunk "well" of a segmented control / search box, the faint top
    // highlight of a panel, a soft sheen at the top of cards, state colors
    readonly property color well: light ? "#0E141E32" : "#0EFFFFFF"
    readonly property color glassHi: light ? "#E6FFFFFF" : "#17FFFFFF"
    readonly property color sheen: light ? "#40FFFFFF" : "#09FFFFFF"
    // 1.42.0 (components/Glass.qml): the light at the top of a panel, its bright edge, the shade at its foot
    property bool solid: false                           // Lite mode: no light, no shade, no shadow
    readonly property color sheenTop: light ? "#8CFFFFFF" : "#15FFFFFF"
    readonly property color glassEdge: light ? "#E6FFFFFF" : "#24FFFFFF"
    readonly property color shade: light ? "#08142850" : "#1A000000"
    readonly property color glassStrong: light ? "#C2F8F9FB" : "#BD1E1F24"
    readonly property color menu: light ? "#F6F7FA" : "#26272C"      // menus and tips: solid, over anything
    readonly property color good: light ? "#2FB05A" : "#3CC46C"
    // the same two as text: on white the plain ones are too pale to read (1.42.0)
    readonly property color goodText: light ? "#1A7038" : good
    readonly property color warnText: light ? "#855B00" : warn
    readonly property color hot: light ? "#EF7A22" : "#F28A33"
    readonly property color wallA: Qt.rgba(accent.r, accent.g, accent.b, light ? 0.20 : 0.24)
    readonly property color wallB: light ? Qt.rgba(1, 0.78, 0.66, 0.42) : Qt.rgba(0.46, 0.28, 0.55, 0.30)
    readonly property color wallC: light ? Qt.rgba(0.78, 0.73, 0.96, 0.42) : Qt.rgba(0.15, 0.35, 0.42, 0.30)
    readonly property color wallD: light ? Qt.rgba(0.67, 0.87, 0.81, 0.40) : Qt.rgba(0.42, 0.28, 0.18, 0.22)
    property int radiusCard: 18
    // data colors (charts, cards): the same hues in both modes, deeper on white so they read
    readonly property color cyan: light ? "#1E95B3" : "#4CC0DB"
    readonly property color blue: light ? "#3F76E8" : "#6D9CFA"
    readonly property color violet: light ? "#8459E0" : "#AE8CF4"
    readonly property color green: light ? "#23A27C" : "#3FC79C"
    readonly property color orange: light ? "#D0821F" : "#EDA74C"
    readonly property color cpu: blue
    readonly property color gpu: green
    readonly property color ram: violet
    readonly property color disk: orange
    readonly property color track: lineStrong          // empty part of a bar or ring
    // ---- "Your PC" drawing (docs/design/your-pc/HANDOFF.md section 1): the hardware is drawn
    // in these colors; the light mode keeps the same parts on a pale stage
    readonly property color ypCase: light ? "#F4F6F9" : "#11151B"
    readonly property color ypInner: light ? "#E3E7ED" : "#1A1F27"
    readonly property color ypBoard: light ? "#E9EDF2" : "#141922"
    readonly property color ypTrace: light ? "#D8DEE6" : "#19202A"
    readonly property color ypLine: light ? "#C3CAD4" : "#2B323D"
    readonly property color ypLineHi: light ? "#A8B1BD" : "#3A4250"
    readonly property color ypHole: light ? "#CDD3DB" : "#0A0D11"
    readonly property color ypPart: light ? "#DCE1E8" : "#1B2029"
    readonly property color ypPartHi: light ? "#CBD2DB" : "#262C36"
    readonly property color ypChip: light ? "#C4CBD5" : "#2A303A"
    readonly property color ypSlot: light ? "#EEF1F5" : "#0F1318"
    readonly property color ypBlade: light ? "#8B96A5" : "#3A4250"
    readonly property color ypHub: light ? "#B3BCC7" : "#1B2028"
    readonly property color ypShroudTop: light ? "#E4E8EE" : "#2A303A"
    readonly property color ypShroudBot: light ? "#D3D9E1" : "#171B22"
    readonly property color ypPcb: light ? "#CFE7DD" : "#0F2620"
    readonly property color ypPcbLine: light ? "#8CC2AE" : "#2A5446"
    readonly property color ypText: light ? "#1D2430" : "#E8EBF0"
    readonly property color ypSub: light ? "#5B6574" : "#8A93A3"
    readonly property color ypDim: light ? "#7A8494" : "#5F6878"
    readonly property color ypCaps: light ? "#677181" : "#7D8696"
    readonly property color ypHeat: light ? "#E08A1E" : "#FFA94D"
    readonly property color ypHot: light ? "#E2562B" : "#FF7A45"
    readonly property color ypWarm: light ? "#C99A12" : "#F5C451"
    readonly property color ypRed: light ? "#D93C3C" : "#FF5D5D"
    readonly property color ypRead: light ? "#1F86D6" : "#5AB8FF"
    readonly property color ypWrite: light ? "#7B55D6" : "#B18CFF"
    // data coming in (download, disk read) / going out (upload, disk write) on Home and the
    // Network usage page (1.28.0): a teal next to the accent and a warm amber, readable on the
    // dark cards and, darker, on the light ones
    readonly property color ypIn: light ? "#0B8577" : "#3FD0C2"
    readonly property color ypOut: light ? "#A8640A" : "#F2B45A"
    // the cooler of the laptop drawing (1.40.0): aluminium fins, exhaust, copper plates and pipes
    // the parts of the laptop drawing: in light mode darker than the board around them, or they fade into it
    readonly property color ypBody: light ? "#A3AFBF" : ypPartHi
    readonly property color ypEdge: light ? "#66748A" : ypLineHi
    readonly property color ypDie: light ? "#46536A" : "#1A1F28"
    readonly property color ypAluA: light ? "#C6CFDA" : "#323A46"
    readonly property color ypAluB: light ? "#95A2B4" : "#1E242D"
    readonly property color ypFinL: light ? "#56647A" : "#56606E"
    readonly property color ypFinRail: light ? "#66748A" : "#444D5A"
    readonly property color ypDuct: light ? "#A3AFBF" : "#161B22"
    readonly property color ypDuctIn: light ? "#46536A" : "#050709"
    readonly property color ypLouver: light ? "#B4BECB" : "#262D37"
    readonly property color ypCuEdge: light ? "#6B4022" : "#2C1A0E"
    readonly property color ypCuHi: light ? "#FFE0C2" : "#FFCB9A"
    readonly property color ypPlateA: light ? "#E9CDB1" : "#6A4A33"
    readonly property color ypPlateB: light ? "#CFA27C" : "#4A3222"
    readonly property color ypPlateL: light ? "#A97A55" : "#8C6444"
    readonly property color ypCopperA: "#C9824A"
    readonly property color ypCopperB: "#8E5A33"
    readonly property color ypDash: "#FFC08A"
    // temperature colors (1.30.0): normal = the text color (white on dark), warm = yellow,
    // hot = red, at the part's limit = dark red. Limits per kind of part, from where that hardware
    // really runs and slows itself down (the same table as engine.Thresholds.TEMPS).
    readonly property color tempWarm: light ? "#A87900" : "#FFD400"
    readonly property color tempHot: light ? "#D92D20" : "#FF3B30"
    readonly property color tempMax: light ? "#8E0F1F" : "#C8102E"
    readonly property var tempLimits: ({cpu: [95, 88, 75], gpu: [87, 81, 72], hot: [105, 95, 85],
                                        drive: [75, 65, 55], board: [95, 85, 70]})
    function ypTemp(v, kind) {           // temperature -> color; kind: cpu (default), gpu, hot, drive, board
        if (v === null || v === undefined || isNaN(v)) return ypText
        var l = tempLimits[kind || "cpu"] || tempLimits.board
        return v >= l[0] ? tempMax : v >= l[1] ? tempHot : v >= l[2] ? tempWarm : ypText
    }
    function fg(a) { return Qt.rgba(text.r, text.g, text.b, a) }
    function accentA(a) { return Qt.rgba(accent.r, accent.g, accent.b, a) }
    function tint(c, a) { return Qt.rgba(c.r, c.g, c.b, a) }
    // shape / type
    property int radius: 12                              // buttons, inputs, small panels
    readonly property int gap: 14
    readonly property var _families: Qt.fontFamilies()
    readonly property string font: _families.indexOf("Segoe UI Variable Text") >= 0 ? "Segoe UI Variable Text" : "Segoe UI"
    readonly property string fontDisplay: _families.indexOf("Segoe UI Variable Display") >= 0 ? "Segoe UI Variable Display" : "Segoe UI"
    // Windows' own icon font (Windows 11; Windows 10 has the same glyphs in MDL2)
    readonly property string iconFont: _families.indexOf("Segoe Fluent Icons") >= 0 ? "Segoe Fluent Icons" : "Segoe MDL2 Assets"
    readonly property int fsTitle: 26
    readonly property int fsHead: 15
    readonly property int fsBig: 34
    readonly property int fsBody: 13
    readonly property int fsSmall: 12

    function fmtNet(bps, unit) {        // the same text as the overlay (engine.fmt_net)
        if (bps === null || bps === undefined) return "--"
        if (unit === "bits") {
            var bits = bps * 8
            return bits >= 1e6 ? (bits / 1e6).toFixed(1) + "Mbps" : (bits / 1e3).toFixed(0) + "Kbps"
        }
        return bps >= 1048576 ? (bps / 1048576).toFixed(1) + "MB/s" : (bps / 1024).toFixed(0) + "KB/s"
    }
    function sevColor(s) {
        return s === "warn" ? danger : s === "notice" ? warn : s === "ok" ? accent
             : s === "info" ? info : dim
    }
    function statusColor(s) {
        return s === "hot" || s === "high" || s === "full" ? danger
             : s === "warm" || s === "low" ? warn
             : s === "ok" ? accent : dim
    }
    function statusText(s) {
        return Tr.t(({ok: "Optimal", warm: "Warm", hot: "Hot", high: "Very busy",
                      low: "Low space", full: "Almost full"})[s] || "No data")
    }
}
