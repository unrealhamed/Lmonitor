.pragma library
// Small 3D math for the "3D view" (row-major 4x4 matrices as flat arrays of 16 numbers).
// The world: x to the right, y toward the front, z up out of the board. The camera turns the
// world (yaw about z, then pitch about x) and a perspective with depth flattened to 0 puts it
// on the screen (Qt Quick then divides by w on the GPU; z = 0 keeps every item drawable,
// the drawing order gives what is in front).

function ident() { return [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1] }
function mul(a, b) {
    var r = new Array(16)
    for (var i = 0; i < 4; ++i)
        for (var j = 0; j < 4; ++j) {
            var s = 0
            for (var k = 0; k < 4; ++k) s += a[i * 4 + k] * b[k * 4 + j]
            r[i * 4 + j] = s
        }
    return r
}
function trans(x, y, z) { return [1, 0, 0, x, 0, 1, 0, y, 0, 0, 1, z, 0, 0, 0, 1] }
function scale(s) { return [s, 0, 0, 0, 0, s, 0, 0, 0, 0, s, 0, 0, 0, 0, 1] }
function rotX(deg) { var a = deg * Math.PI / 180, c = Math.cos(a), s = Math.sin(a)
                     return [1, 0, 0, 0, 0, c, -s, 0, 0, s, c, 0, 0, 0, 0, 1] }
function rotY(deg) { var a = deg * Math.PI / 180, c = Math.cos(a), s = Math.sin(a)
                     return [c, 0, s, 0, 0, 1, 0, 0, -s, 0, c, 0, 0, 0, 0, 1] }
function rotZ(deg) { var a = deg * Math.PI / 180, c = Math.cos(a), s = Math.sin(a)
                     return [c, -s, 0, 0, s, c, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1] }
// perspective toward the viewer at distance d, then to the screen point (cx, cy); depth -> 0
function persp(d, cx, cy) { return [1, 0, -cx / d, cx, 0, 1, -cy / d, cy, 0, 0, 0, 0, 0, 0, -1 / d, 1] }

// the camera: centre (wx, wy) of the world on the screen point (cx, cy), turned and tilted
// (looking down at the board: pitch 0 = straight down), zoom s, eye distance d
function camera(wx, wy, wz, yaw, pitch, s, d, cx, cy) {
    var m = trans(-wx, -wy, -wz)
    m = mul(rotZ(yaw), m)
    m = mul(rotX(pitch), m)      // tilt: the far side goes up the screen and away
    m = mul(scale(s), m)
    return mul(persp(d, cx, cy), m)
}
// a tower seen from its open side: turns around the vertical (y) axis, tilts about x
function cameraTower(wx, wy, wz, yaw, pitch, s, d, cx, cy) {
    var m = trans(-wx, -wy, -wz)
    m = mul(rotY(yaw), m)
    m = mul(rotX(pitch), m)
    m = mul(scale(s), m)
    return mul(persp(d, cx, cy), m)
}
function apply(m, x, y, z) {
    var X = m[0] * x + m[1] * y + m[2] * z + m[3]
    var Y = m[4] * x + m[5] * y + m[6] * z + m[7]
    var W = m[12] * x + m[13] * y + m[14] * z + m[15]
    return [X / W, Y / W]
}
function toQt(m) {
    return Qt.matrix4x4(m[0], m[1], m[2], m[3], m[4], m[5], m[6], m[7],
                        m[8], m[9], m[10], m[11], m[12], m[13], m[14], m[15])
}
// faces of a box (for Box3.qml): each maps a w x h rectangle (u right, v down) into the world
function faceTop(x, y, w, h, z) { return [1, 0, 0, x, 0, 1, 0, y, 0, 0, 1, z, 0, 0, 0, 1] }
// front (+y side) and back walls: u along x, v down from the top edge (z0 + d) to z0
function faceFront(x, y, z0, d) { return [1, 0, 0, x, 0, 0, 1, y, 0, -1, 0, z0 + d, 0, 0, 0, 1] }
// left / right walls: u along y, v down
function faceSide(x, y, z0, d) { return [0, 0, 1, x, 1, 0, 0, y, 0, -1, 0, z0 + d, 0, 0, 0, 1] }

// a plane standing at x (facing along x): u toward the viewer (z), v down (y)
function faceX(x, y0, z0) { return [0, 0, 1, x, 0, 1, 0, y0, 1, 0, 0, z0, 0, 0, 0, 1] }
// a plane lying at height y (facing up / down in a tower): u along x, v toward the viewer (z)
function faceY(x0, y, z0) { return [1, 0, 0, x0, 0, 0, 1, y, 0, 1, 0, z0, 0, 0, 0, 1] }

function inPoly(pts, px, py) {
    var c = false
    for (var i = 0, j = pts.length - 1; i < pts.length; j = i++) {
        var xi = pts[i][0], yi = pts[i][1], xj = pts[j][0], yj = pts[j][1]
        if (((yi > py) !== (yj > py)) && (px < (xj - xi) * (py - yi) / (yj - yi) + xi)) c = !c
    }
    return c
}
