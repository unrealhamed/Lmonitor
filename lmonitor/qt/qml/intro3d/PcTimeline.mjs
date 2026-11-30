// The desktop PC intro's timeline: a port of the pure functions of t in
// docs/intro3d/Lmonitor-intro-3D-PC.html ("DESKTOP PC SCENE"). Numbers are copied as they are
// (1 unit = 100 mm: the case is 2.3 x 4.8 x 4.6; the scene is scaled by 100 in QML, as the laptop's).
import {D2R, cl, lerp, sm, eo, eio, seg, track} from "Timeline.mjs"

export const CW = 2.3, CH = 4.8, CD = 4.6, FT = .12, X0 = -CW / 2, X1 = CW / 2, Z0 = -CD / 2, Z1 = CD / 2
export const MBX = X0 + .24
export const MB = {z0: -1.95, z1: .49, y0: 1.5, y1: 4.55}
export const SOCK = [-1.05, 3.75]
export const KF = 1.5
// the tower cooler's fin stack (x), the GPU's box and its rotation centre
export const FX0 = MBX + .4, FX1 = MBX + 1.62
export const GC = [-.2, 2.38, -.55]
export const GX = [MBX + .02, MBX + 1.42], GY = [2.06, 2.68], GZ = [-2.18, 1.12]

// the case fans spin up 3.75 .. 5.1 s (revolutions, and the rate 0..1)
export function pcRev(t) { const a = 3.75, b = 5.1; return t < a ? 0 : t < b ? (t - a) ** 2 / (2 * (b - a)) : (b - a) / 2 + (t - b) }
export function pcRate(t) { const a = 3.75, b = 5.1; return t < a ? 0 : t < b ? (t - a) / (b - a) : 1 }
export function fanAng(t) { return pcRev(t) * Math.PI * 2 * KF }

// the camera: elevation e, distance d, yaw, target (tx, ty, tz) - plus the idle sway after 9.95
export function camAt(t, dragYaw = 0, dragPitch = 0) {
    const K = (...k) => track(k, t)
    let e = K([0, 14], [3.45, 14], [4.6, 11], [5.5, 6], [6.4, 4], [7.6, 20], [8.95, 13], [9.95, 12])
    const d = K([0, 17.5], [3.45, 17.5], [4.6, 15.5], [5.5, 12.5], [6.4, 6.2], [7.6, 11.5], [8.95, 11], [9.95, 13])
    let yaw = K([0, 36], [3.45, 36], [4.6, 50], [5.5, 90], [6.4, 90], [7.6, 56], [8.95, 122], [9.95, 62])
    const tx = K([0, 0], [5.5, 0], [6.4, -.3], [7.6, .6], [8.95, .6], [9.95, .05])
    const ty = K([0, 2.45], [5.5, 2.5], [6.4, 3.05], [7.6, 2.85], [8.95, 2.85], [9.95, 2.45])
    const tz = K([0, 0], [5.5, 0], [6.4, -.55], [7.6, -.25], [8.95, -.25], [9.95, 0])
    if (t > 9.95) { const s = t - 9.95; yaw += 8 * Math.sin(s * .4) * sm(s / 1.5); e += 2 * Math.sin(s * .3) * sm(s / 1.5) }
    yaw += dragYaw
    e = cl(e + dragPitch, -10, 70)
    return {e, d, yaw, tx, ty, tz}
}
// the landing shake (3.28 .. 3.8 s)
export function shake(t) {
    if (t > 3.28 && t < 3.8) { const k = (t - 3.28) / .52; return [Math.sin(k * Math.PI * 3.3) * .04 * (1 - k), Math.sin(k * Math.PI * 5) * .09 * (1 - k)] }
    return [0, 0]
}
export function camPos(c, t) {
    const s = shake(t), er = c.e * D2R, yr = c.yaw * D2R, ce = Math.cos(er)
    return [c.tx + s[0] + c.d * ce * Math.sin(yr), c.ty + s[1] + c.d * Math.sin(er), c.tz + c.d * ce * Math.cos(yr)]
}
// the case flying in (2.35 .. 3.33 s) and its bounce: T(x, y, z) T(0, 2.4, 0) RY RZ RX T(0, -2.4, 0)
export function caseXf(t) {
    const k = eo(seg(t, 2.35, 3.33)), b = t > 3.33 && t < 3.6 ? Math.sin((t - 3.33) / .27 * Math.PI) * .08 : 0
    return {x: lerp(3, 0, k), y: lerp(7, 0, k) + b, z: lerp(-45, 0, k), ry: lerp(-1.3, 0, k), rz: lerp(-.45, 0, k), rx: lerp(.5, 0, k)}
}
// the glass side door: hinged at the rear edge, opens 0 -> 112 degrees (4.95 .. 5.95 s)
export function doorAng(t) { return track([[4.95, 0], [5.05, 3], [5.95, 112]], t) }
// the exploded view of a part: out 6.45 .. 7.45 s, back 8.7 .. 9.5 s, d = that part's stagger
export function XP(t, d = 0) { return eio(seg(t, 6.45 + d, 7.45 + d)) * (1 - eio(seg(t, 8.7 + d * .4, 9.5))) }

// ---- the hand-off fit: the case's NDC box at the app pose
function mul(a, b) { const o = new Array(16).fill(0); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) { let s = 0; for (let k = 0; k < 4; k++) s += a[k * 4 + r] * b[c * 4 + k]; o[c * 4 + r] = s } return o }
function T(x, y, z) { return [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, y, z, 1] }
function RX(a) { const c = Math.cos(a), s = Math.sin(a); return [1, 0, 0, 0, 0, c, s, 0, 0, -s, c, 0, 0, 0, 0, 1] }
function RY(a) { const c = Math.cos(a), s = Math.sin(a); return [c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, 0, 0, 0, 1] }
function P(fov, asp, n, f) { const t = 1 / Math.tan(fov / 2); const m = new Array(16).fill(0); m[0] = t / asp; m[5] = t; m[10] = (f + n) / (n - f); m[11] = -1; m[14] = 2 * f * n / (n - f); return m }
function xf(m, v) { const [x, y, z] = v; return [m[0] * x + m[4] * y + m[8] * z + m[12], m[1] * x + m[5] * y + m[9] * z + m[13], m[2] * x + m[6] * y + m[10] * z + m[14], m[3] * x + m[7] * y + m[11] * z + m[15]] }
export function ndcBox(t, aspect, fovDeg = 30) {
    const c = camAt(t), cp = camPos(c, t)
    const V = mul(mul(RX(c.e * D2R), RY(-c.yaw * D2R)), T(-cp[0], -cp[1], -cp[2]))
    const PV = mul(P(fovDeg * D2R, aspect, .1, 200), V)
    let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9
    for (const a of [X0, X1]) for (const b of [Z0, Z1]) for (const y of [0, CH]) {
        const q = xf(PV, [a, y, b]), X = q[0] / q[3], Y = q[1] / q[3]
        x0 = Math.min(x0, X); x1 = Math.max(x1, X); y0 = Math.min(y0, Y); y1 = Math.max(y1, Y)
    }
    return [x0, x1, y0, y1]
}
// the app pose inside a stage of w x h px: the case between two label columns (170 px each,
// 140 in a smaller window) and 84 % of the height - the prototype's computeFit()
export function stageFit(w, h) {
    const asp = Math.max(.2, w / Math.max(1, h))
    const [x0, x1, y0, y1] = ndcBox(9.95, asp, 30)
    const col = w < 1000 ? 140 : 170
    const tw = Math.max(.2, (w - 2 * col) / w * 2), th = .84 * 2
    const s = Math.min(tw / (x1 - x0), th / (y1 - y0))
    const fov = 2 * Math.atan(Math.tan(15 * D2R) / s) / D2R
    return {fov, dx: -s * (x0 + x1) / 2 * w / 2, dy: s * (y0 + y1) / 2 * h / 2}
}
