import QtQuick
import QtQuick3D
import LmonitorMesh 1.0

// One procedural mesh (lmonitor/qt/mesh3d.py): s = {kind: ..., sizes ...}.
Model {
    property var s
    pickable: true
    geometry: Mesh { spec: s ? JSON.stringify(s) : "" }
}
