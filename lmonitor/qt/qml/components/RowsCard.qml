import QtQuick
import Lmonitor
import "."                      // components/Text.qml: upright text in Persian

// One titled section of label/value rows (Hardware, session details).
// rows: [{kind: "row"|"bar", a, b, c}]. A row with no value is a full-width
// paragraph. c = a "#rrggbb" colour (row) or a 0..1 fraction (bar).
Card {
    id: sec
    property string title: ""
    property var rows: []
    property real fs: Tokens.fsBody                // the size of its texts
    height: 60 + body.implicitHeight
    Text { x: 20; y: 16; visible: sec.title !== ""; text: Tr.t(sec.title); color: Tokens.accent
           width: parent.width - 40; elide: Text.ElideRight
           font.family: Tokens.font; font.pixelSize: 15; font.bold: true }
    Column {
        id: body
        x: 20; y: sec.title !== "" ? 46 : 16; width: parent.width - 40
        Repeater {
            model: (sec.rows || []).length
            Item {
                readonly property var row: sec.rows[index] || ({kind: "row", a: "", b: "", c: null})
                width: body.width
                height: Math.max(val.implicitHeight, 20) + 12
                Rectangle { visible: index > 0; width: parent.width; height: 1; color: Tokens.line }
                Text { visible: row.b === ""; x: 0; y: 8; width: parent.width; wrapMode: Text.Wrap
                       text: Tr.t(row.a); color: Tokens.sub
                       font.family: Tokens.font; font.pixelSize: sec.fs }
                Text { visible: row.b !== ""; x: 0; y: 8; width: parent.width * 0.38; text: Tr.t(row.a)
                       color: Tokens.dim; elide: Text.ElideRight
                       font.family: Tokens.font; font.pixelSize: sec.fs }
                Text { id: val; visible: row.b !== ""; x: parent.width * 0.40; y: 8; width: parent.width * 0.60
                       horizontalAlignment: Text.AlignRight; wrapMode: Text.Wrap
                       text: Tr.val(row.b)
                       color: row.kind === "row" && typeof row.c === "string" && row.c.charAt(0) === "#" ? row.c : Tokens.text
                       font.family: Tokens.font; font.pixelSize: sec.fs; font.bold: true }
                Rectangle { visible: row.kind === "bar" && row.c !== null
                            x: 0; y: parent.height - 5; width: parent.width; height: 3; radius: 2; color: Tokens.track
                    Rectangle { height: parent.height; radius: 2; color: Tokens.accent
                                width: parent.width * Math.max(0, Math.min(1, Number(row.c) || 0)) } }
            }
        }
    }
}
