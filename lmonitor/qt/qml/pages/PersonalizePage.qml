import QtQuick
import QtQuick.Window
import Lmonitor
import "../components"

// Settings (1.40.0; was "Personalize"): grouped lists - General, Motion, Appearance, Keyboard.
// Only settings: the tour and What's new are on About (1.44.0).
// Every switch is a real setting, saved at once (backend.setSetting).
Item {
    id: page
    readonly property Item scroller: flick       // Back returns to the same place (Main.qml)
    readonly property var s: backend.settings
    readonly property var hw: backend.hardwareLayout || ({})       // 1.40.1: the saved reading of the parts
    readonly property bool reading: hw.refreshing === true || hw.ready !== true
    readonly property bool winStill: s.sys_anim === false      // animations are off in Windows: that decides
    readonly property bool still: winStill || s.ui_solid === true || s.motion === "saver"
    property int pend: 0                                // the interface size being picked
    Timer { id: sizeT; interval: 350; onTriggered: { backend.setSetting("ui_scale", page.pend); page.pend = 0 } }
    Flickable {                                         // scrolls when the window is small
        id: flick
        anchors.fill: parent
        contentHeight: col.height + 32
        boundsBehavior: Flickable.StopAtBounds
        Item {
            id: col
            // 1.41.1: two columns on a wide window (one column of 760 left half the page empty); one column otherwise
            readonly property bool two: parent.width >= 1300
            readonly property real cw: two ? (width - 24) / 2 : width
            width: two ? Math.min(parent.width, 1560) : Math.min(parent.width, 760); x: (parent.width - width) / 2
            height: two ? Math.max(colA.height, colB.height) : colA.height + 28 + colB.height
            Column {
                id: colA
                width: col.cw; spacing: 28
                    ListGroup {
                        width: parent.width; title: "General"
                        ListRow { icon: "globe"; title: "Language"; note: "The language of the window, the menu next to the clock and the overlay."
                                  Segmented { model: ["English", "فارسی"]; index: page.s.language === "fa" ? 1 : 0
                                              onPicked: function (i) { backend.setSetting("language", i === 1 ? "fa" : "en") } } }
                        ListRow { icon: "home"; title: "First page"; note: "The page you see when Lmonitor opens."
                                  Segmented { model: ["Your PC", "Classic"]; index: page.s.home_style === "classic" ? 1 : 0
                                              onPicked: function (i) { backend.setSetting("home_style", i === 1 ? "classic" : "yourpc") } } }
                        ListRow { icon: "refresh"; title: "Find my PC's parts again"
                                  note: page.reading ? Tr.t("Finding the parts of your PC...")
                                        : page.hw.failed_again === true ? Tr.t("Windows did not answer in time. The drawing stays as it was.")
                                        : page.hw.changed === true ? Tr.t("Done: the drawing shows your parts as they are now.")
                                        : page.hw.changed === false ? Tr.t("Done: no part has changed.")
                                        : Tr.t("Use it after you change or add a part.")
                                          + (page.hw.saved ? " " + Tr.t("Last read:") + " " + Tr.date(page.hw.saved, false, true) : "")
                                  Pill { small: true; icon: "refresh"; enabled: !page.reading
                                         label: Tr.t(page.reading ? "Reading..." : "Read again"); onClicked: backend.relayout() } }
                        ListRow { icon: "power"; title: "Start with Windows"
                                  note: backend.autostartError !== "" ? Tr.t("Could not change it: ") + Tr.t(backend.autostartError)
                                        : "Lmonitor opens when you sign in and waits next to the clock."
                                  noteColor: backend.autostartError !== "" ? Tokens.warn : Tokens.sub
                                  ToggleSwitch { checked: backend.autostart; onToggled: function (v) { backend.setAutostart(v) } } }
                        ListRow { id: freeRow; objectName: "openFree"; Spot { name: "openfree"; part: freeRow }
                                  icon: "check"; title: "Open without asking"; visible: backend.openFree >= 0; noteLines: 3
                                  note: page.s.open_free !== false ? "Lmonitor needs administrator rights for temperatures and FPS. You allowed that when you installed it, so Windows does not ask every time."
                                                                   : "Windows asks for administrator rights each time you open Lmonitor."
                                  ToggleSwitch { checked: page.s.open_free !== false; onToggled: function (v) { backend.setSetting("open_free", v) } } }
                        ListRow { icon: "bell"; title: "Warnings"; note: "Heat, a full drive, full RAM, a worn battery, falling FPS. Choose which ones you want."
                                  clickable: true; onClicked: Window.window.goTo("Hardware") }
                        ListRow { icon: "info"; title: "Offer to report errors"                  // 1.41.0
                                  note: "When Lmonitor has an error, it prepares a report. You read it first. Nothing is sent unless you send it on GitHub yourself."
                                  ToggleSwitch { objectName: "errOffer"; checked: page.s.err_offer !== false
                                                 onToggled: function (v) { backend.setSetting("err_offer", v) } } }
                    }
                    ListGroup {
                        width: parent.width; title: "Motion"                  // all that moves, in one place: how light, how much, and at the start
                        ListRow { objectName: "liteMode"; icon: "layers"; title: "Lite mode for older PCs"; noteLines: 2   // 1.41.0
                                  note: "For older or slower PCs. Nothing moves by itself, so Lmonitor uses less. The numbers stay the same."
                                  ToggleSwitch { checked: page.s.ui_solid === true; onToggled: function (v) { backend.setSetting("ui_solid", v) } } }
                        ListRow { icon: "motion"; title: "Animations"
                                  note: page.winStill ? "Animations are off in Windows, so nothing moves by itself."
                                        : page.s.ui_solid === true ? "Lite mode is on, so nothing moves by itself."
                                        : page.s.motion === "saver" ? "Power saver: nothing moves by itself, and charts take a step with every new number. The processor has much less work."
                                        : "Full: fans turn and charts slide, very smoothly."
                                  Segmented { enabled: page.s.ui_solid !== true && !page.winStill; opacity: enabled ? 1 : 0.4       // Lite mode or Windows decides
                                              model: ["Full", "Power saver"]                   // 1.41.0: two choices
                                              index: page.s.motion === "saver" ? 1 : 0
                                              onPicked: function (i) { backend.setSetting("motion", ["full", "saver"][i]) } } }
                        ListRow { icon: "spark"; title: "Start animation"
                                  note: page.winStill ? "It is off because animations are off in Windows."
                                        : page.still ? "It does not play while Lite mode or Power saver is on."
                                        : "A short animation of your PC when Lmonitor opens. Esc or a click skips it."
                                  ToggleSwitch { checked: page.s.intro !== "off" && !page.still; enabled: !page.still
                                                 onToggled: function (v) { backend.setSetting("intro", v ? "full" : "off") } } }
                    }
            }
            Column {
                id: colB
                Spot { name: "look"; part: lookBox }
                x: col.two ? col.cw + 24 : 0; y: col.two ? 0 : colA.height + 28
                width: col.cw; spacing: 28
                    ListGroup {
                        id: lookBox; width: parent.width; title: "Appearance"
                        ListRow { icon: "sun"; title: "Light or dark"; note: "The overlay in games always stays dark."
                                  Segmented { model: ["Light", "Dark", "Like Windows"]
                                              index: ["light", "dark", "auto"].indexOf(page.s.ui_mode)
                                              onPicked: function (i) { backend.setSetting("ui_mode", ["light", "dark", "auto"][i]) } } }
                        ListRow { icon: "tag"; title: "Accent color"; note: Tr.t((backend.uiAccents.filter(function (a) { return a.key === page.s.ui_accent })[0] || ({name: ""})).name)
                                  Row {
                                      spacing: 12
                                      Repeater {
                                          model: backend.uiAccents
                                          Rectangle {
                                              readonly property bool on: page.s.ui_accent === modelData.key
                                              width: 26; height: 26; radius: 13; color: modelData.hex
                                              activeFocusOnTab: true
                                              Accessible.role: Accessible.RadioButton; Accessible.checked: on; Accessible.name: Tr.t(modelData.name)
                                              Keys.onSpacePressed: backend.setSetting("ui_accent", modelData.key)
                                              Keys.onReturnPressed: backend.setSetting("ui_accent", modelData.key)
                                              FocusRing { gap: -8; radius: 21 }
                                              Rectangle { anchors.centerIn: parent; width: 34; height: 34; radius: 17; color: "transparent"
                                                          border.width: 2; border.color: modelData.hex; visible: parent.on }
                                              MouseArea { anchors.fill: parent; anchors.margins: -4; cursorShape: Qt.PointingHandCursor
                                                          onClicked: backend.setSetting("ui_accent", modelData.key) }
                                          }
                                      }
                                  } }
                        Item {                                  // interface size: a slider over the sizes there are
                            width: parent.width; height: 74
                            Rectangle { x: 16; width: parent.width - 16; height: 1; color: Tokens.line }
                            Rectangle { x: 16; anchors.verticalCenter: parent.verticalCenter; width: 28; height: 28; radius: 7; color: Tokens.well
                                        Icon { anchors.centerIn: parent; name: "text" } }
                            Text { x: 56; y: 10; text: Tr.t("Text and button size"); color: Tokens.text; font.family: Tokens.font; font.pointSize: 9.6; font.weight: Font.DemiBold }
                            Text { x: 56; y: 28; text: Tr.t("Also with Ctrl and the mouse wheel. Ctrl 0 brings the normal size back."); color: Tokens.sub; font.family: Tokens.font; font.pointSize: 8.3 }
                            SliderRow { x: 56; y: 46; width: parent.width - 72; unit: "%"; from: backend.uiScales[0]; to: backend.uiScales[backend.uiScales.length - 1]; step: backend.uiScales[1] - backend.uiScales[0]
                                        value: page.pend || page.s.ui_scale
                                        onMoved: function (v) { page.pend = v; sizeT.restart() } }      // applied when the pointer rests (the window is laid out again)
                        }
                    }
                    ListGroup {
                        width: parent.width; title: "Keyboard"
                        KeyRow {}                               // the two that can be changed stand first, with what belongs to them
                        ListRow { icon: "layers"; title: "Change the overlay's look in games"; note: "Follows the key above: change that one and this one changes too."
                                  readonly property string k: backend.keyPicker.lookOf(page.s.overlay_key || "F9")
                                  visible: k !== ""; value: "\u2066" + k.split(/\+(?=.)/).join(" + ") + "\u2069" }
                        KeyRow { what: "mark_key" }             // 1.43.0: the player's own mark on the graph of a session
                        ListRow { icon: "monitor"; title: "Full screen"; value: "F11" }
                        ListRow { icon: "search"; title: "Search pages"; value: "\u2066Ctrl + K\u2069" }
                        ListRow { icon: "back"; title: "Back"; value: "\u2066Alt + ←\u2069" }
                    }
            }
        }
    }
}
