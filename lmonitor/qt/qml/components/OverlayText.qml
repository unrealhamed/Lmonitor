import QtQuick
import QtQuick as Q
import "."                      // components/Text.qml: upright text in Persian

// A text on an overlay (1.43.0): digits of one width; the typeface is the look's own. The clearer the glass behind it, the stronger
// its soft dark shadow, so a number stays readable over a bright game with no background at all.
Text {
    id: ot
    property real glass: 1                       // how solid the background is, 0..1
    readonly property real help: Math.max(0, 1 - glass / 0.5)
    font.family: "Segoe UI Variable"             // the Dashboard's; the bar and the graphs set theirs
    font.features: ({"tnum": 1})
    color: "white"
    style: help > 0 ? Text.Outline : Text.Normal
    styleColor: Qt.rgba(0, 0, 0, 0.42 * help)
    Q.Loader {                                   // the shadow under it: the same text in black, one step lower
        active: ot.help > 0; z: -1; y: Math.max(1, ot.font.pixelSize * 0.09); width: ot.width; height: ot.height
        sourceComponent: Q.Text {
            text: ot.textFormat === Text.StyledText ? ot.text.replace(/ color='[^']*'/g, "") : ot.text
            font: ot.font; textFormat: ot.textFormat; elide: ot.elide; wrapMode: ot.wrapMode; lineHeight: ot.lineHeight
            horizontalAlignment: ot.horizontalAlignment; verticalAlignment: ot.verticalAlignment
            color: Qt.rgba(0, 0, 0, 0.6 * ot.help); style: Text.Outline; styleColor: Qt.rgba(0, 0, 0, 0.3 * ot.help)
        }
    }
}
