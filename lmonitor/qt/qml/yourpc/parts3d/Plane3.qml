import QtQuick
import "../m3d.js" as M

// A flat plane anywhere in the 3D view (matrix m: one of m3d.js face* placements). Its
// children are drawn on it in its own coordinates.
Item {
    id: pl
    property var m: M.ident()
    x: 0; y: 0; width: 0; height: 0
    default property alias content: inner.data
    Item { id: inner; transform: Matrix4x4 { matrix: M.toQt(pl.m) } }
}
