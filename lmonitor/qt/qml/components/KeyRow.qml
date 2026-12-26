import QtQuick
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

// A key that works in games: the one that shows and hides the overlay (1.42.0), or the one for the player's own mark (1.43.0, what:
// "mark_key"): the key as a key cap, "Change", and "Back to F9" when it is another one. Used by Settings > Keyboard. lmonitor/qt/hotkey.py listens; a key others use too is asked about first.
ListRow {
    id: root
    property string what: "overlay_key"          // the setting it changes
    readonly property bool mark: what === "mark_key"
    Loader { active: !root.mark; visible: false; sourceComponent: Component { Spot { name: "key"; part: root } } }
    Loader { active: root.mark; visible: false; sourceComponent: Component { Spot { name: "key.mark"; part: root } } }
    readonly property var pick: backend.keyPicker
    readonly property bool wait: pick.what === what && pick.state === "wait"
    readonly property bool ask: pick.what === what && pick.state === "ask"
    readonly property string said: pick.text[Tr.lang === "fa" ? 1 : 0] || ""
    readonly property string normal: { backend.settings; return pick.normalOf(what) }
    readonly property string cur: backend.settings[what] || normal
    icon: mark ? "star" : "key"
    title: ask ? "Do you want this key?" : mark ? "Mark a moment in a game or a cooling test" : "Show or hide the overlay in games"
    note: ask ? said : wait ? (said || "Press the key you want now. Esc: leave it as it is.") : mark ? "Press it when something odd happens. You find the mark on the session's graph, with what was measured then."
          : "Works while you play. Press it again to bring it back."
    noteColor: ask || (wait && said) ? Tokens.warnText : wait ? Tokens.accent : Tokens.sub
    minHeight: 58
    Component.onDestruction: if (pick.what === what) pick.cancel()
    onVisibleChanged: if (!visible && pick.what === what) pick.cancel()
    Row {
        spacing: 8
        Item {                                   // while it listens, the keys do nothing else in the window
            id: trap
            width: caps.width; height: 32
            focus: root.wait
            Keys.onShortcutOverride: function (e) { e.accepted = root.wait }
            Keys.onPressed: function (e) { e.accepted = root.wait }
            Keys.onReleased: function (e) { e.accepted = root.wait }
            Connections { target: root.pick; function onChanged() { if (root.wait) trap.forceActiveFocus() } }
            Row {
                id: caps
                anchors.verticalCenter: parent.verticalCenter; spacing: 4; layoutDirection: Tr.rtl ? Qt.RightToLeft : Qt.LeftToRight
                Repeater {
                    model: root.wait ? ["…"] : (root.ask ? root.pick.key : root.cur).split(/\+(?=.)/)          // ("Num +" is one key)
                    Row {
                    spacing: 4; layoutDirection: caps.layoutDirection
                    Text { visible: index > 0; anchors.verticalCenter: parent.verticalCenter; text: "+"; color: Tokens.sub; font.family: Tokens.font; font.pointSize: 9.6; font.weight: Font.DemiBold }
                    Rectangle {                  // one key cap
                        width: Math.max(34, capT.implicitWidth + 18); height: 30; radius: 8
                        color: Tokens.well; border.width: root.wait ? 1.5 : 1; border.color: root.wait ? Tokens.accent : Tokens.lineStrong
                        Rectangle { x: 1; y: 1; width: parent.width - 2; height: parent.height - 4; radius: 7; color: root.wait ? Tokens.accentA(0.16) : Tokens.cardHi }
                        Text { id: capT; anchors.centerIn: parent; anchors.verticalCenterOffset: -1; text: modelData; color: root.wait ? Tokens.accent : Tokens.text
                               font.family: Tokens.font; font.pointSize: 9.6; font.weight: Font.Bold }
                        SequentialAnimation on opacity {
                            running: root.wait && root.visible && !Motion.still; loops: Animation.Infinite; alwaysRunToEnd: true
                            NumberAnimation { to: 0.55; duration: 600; easing.type: Easing.InOutSine }
                            NumberAnimation { to: 1; duration: 600; easing.type: Easing.InOutSine }
                        }
                    }
                    }
                }
            }
        }
        Pill { visible: !root.wait && !root.ask; small: true; anchors.verticalCenter: parent.verticalCenter; label: "Change the key"; objectName: root.mark ? "markChange" : "keyChange"; onClicked: root.pick.start(root.what) }
        Pill { visible: !root.wait && !root.ask && root.cur !== root.normal; small: true; anchors.verticalCenter: parent.verticalCenter; label: root.mark ? "Back to the first key" : "Back to F9"; onClicked: root.pick.reset(root.what) }
        Pill { visible: root.wait; small: true; anchors.verticalCenter: parent.verticalCenter; label: "Cancel"; onClicked: root.pick.cancel() }
        Pill { visible: root.ask; small: true; primary: true; anchors.verticalCenter: parent.verticalCenter; label: "Pick another"; onClicked: root.pick.start(root.what) }
        Pill { visible: root.ask; small: true; anchors.verticalCenter: parent.verticalCenter; label: "Use it anyway"; onClicked: root.pick.accept() }
    }
}
