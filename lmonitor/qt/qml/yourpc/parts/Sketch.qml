import QtQuick
import QtQuick.Shapes
import Lmonitor

// One drawn shape of the Your PC picture (SVG path syntax), smooth at every size.
Shape {
    id: s
    property string d: ""
    property color fill: "transparent"
    property color stroke: "transparent"
    property real sw: 1
    property var dash: []                   // [] = solid; else dash pattern in line widths
    property real dashOffset: 0
    property bool moving: false             // re-cut often (moving dashes): the faster renderer
    preferredRendererType: moving ? Shape.GeometryRenderer : Shape.CurveRenderer
    ShapePath {
        fillColor: s.fill
        strokeColor: s.stroke
        strokeWidth: s.stroke.a > 0 ? s.sw : -1
        capStyle: ShapePath.RoundCap
        joinStyle: ShapePath.RoundJoin
        strokeStyle: s.dash.length ? ShapePath.DashLine : ShapePath.SolidLine
        dashPattern: s.dash.length ? s.dash : [4, 2]
        dashOffset: s.dashOffset
        PathSvg { path: s.d }
    }
}
