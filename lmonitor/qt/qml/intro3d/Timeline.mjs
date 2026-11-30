// The intro's timeline: a port of the prototype's pure functions of t (docs/intro3d/
// Lmonitor-intro-3D-v3.html). Numbers are copied as they are (world units: the laptop is
// 3.36 x 2.28; the scene is scaled by 100 in QML).

export const D2R = Math.PI / 180
export const T_APP = 9.6
export const W = 3.36, DP = 2.28, SH = .115, DK = .022, KT = SH + DK, LT = .075, F = .03
export const PCBY = F + .008, PCBT = .012, PT = PCBY + PCBT
export const BX0 = -1.52, BX1 = 1.52, BZ0 = -1.04, BZ1 = .5
export const CPU = [-.38, -.45], GPU = [.36, -.45], FANS = [[-1.11, -.4], [1.11, -.4]], FR = .355
export const yPlate = PT + .008 + .006, PH = .02, yPipe = yPlate + PH + .012
export const FINS = [[-1.49, -.77], [.77, 1.49]], FZ = -.93, FD = .16, FY0 = F + .006, FH = .074
export const LIFT = {tray: 0, board: .24, cool: .52, fan: .78, bat: .16, spk: .1}
export const KF = 1.6

export function cl(x, a = 0, b = 1) { return Math.max(a, Math.min(b, x)) }
export function lerp(a, b, k) { return a + (b - a) * k }
export function sm(k) { k = cl(k); return k * k * (3 - 2 * k) }
export function eo(k) { return 1 - Math.pow(1 - cl(k), 3) }
export function eio(k) { k = cl(k); return k < .5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2 }
export function seg(t, a, b) { return cl((t - a) / (b - a)) }
export function track(keys, t, ease = eio) {
    if (t <= keys[0][0]) return keys[0][1]
    for (let i = 1; i < keys.length; i++) {
        if (t <= keys[i][0]) {
            const [a, va] = keys[i - 1], [b, vb] = keys[i]
            return lerp(va, vb, ease((t - a) / (b - a)))
        }
    }
    return keys[keys.length - 1][1]
}

export function fanRev(t) { const a = 5.4, b = 6.9; return t < a ? 0 : t < b ? (t - a) ** 2 / (2 * (b - a)) : (b - a) / 2 + (t - b) }
export function fanRate(t) { const a = 5.4, b = 6.9; return t < a ? 0 : t < b ? (t - a) / (b - a) : 1 }
export function fanAng(t) { return fanRev(t) * Math.PI * 2 * KF }

// the camera: elevation e, distance d, target (0, ty, tz), yaw - plus the idle sway after 9.95
export function camAt(t, dragYaw = 0, dragPitch = 0) {
    const K = (...k) => track(k, t)
    let e = K([0, 38], [3.45, 38], [4.48, 15], [4.85, 15], [5.95, 89.9], [6.3, 89.9], [7.6, 30], [8.95, 24], [9.95, 56])
    const d = K([0, 6.3], [3.45, 6.3], [4.48, 5.4], [4.85, 5.4], [5.95, 4.55], [6.3, 4.45], [7.6, 3.75], [8.95, 3.55], [9.95, 4.6])
    const ty = K([0, .22], [3.45, .22], [4.48, .95], [4.85, .95], [5.95, .08], [6.3, .08], [7.6, .32], [8.95, .3], [9.95, .02])
    const tz = K([0, 0], [3.45, 0], [4.48, -.45], [4.85, -.45], [5.95, 0], [6.3, 0], [7.6, -.12], [8.95, -.1], [9.95, .02])
    let yaw = K([0, 0], [6.3, 0], [7.6, -34], [8.95, 27], [9.95, 0])
    if (t > 9.95) { const s = t - 9.95; yaw += 7 * Math.sin(s * .42) * sm(s / 1.5); e += 2.2 * Math.sin(s * .31) * sm(s / 1.5) }
    yaw += dragYaw
    e = cl(e + dragPitch, 12, 89.9)
    return {e, d, ty, tz, yaw}
}
// the landing shake (3.28 .. 3.8 s)
export function shake(t) {
    if (t > 3.28 && t < 3.8) { const k = (t - 3.28) / .52; return [Math.sin(k * Math.PI * 3.3) * .02 * (1 - k), Math.sin(k * Math.PI * 5) * .045 * (1 - k)] }
    return [0, 0]
}
export function camPos(c, t) {
    const s = shake(t), er = c.e * D2R, yr = c.yaw * D2R, ce = Math.cos(er)
    return [s[0] + c.d * ce * Math.sin(yr), c.ty + s[1] + c.d * Math.sin(er), c.tz + c.d * ce * Math.cos(yr)]
}
// the laptop flying in (2.35 .. 3.33 s) and its bounce: translate, then RY, RZ, RX (radians)
export function lap(t) {
    const k = eo(seg(t, 2.35, 3.33)), b = t > 3.33 && t < 3.6 ? Math.sin((t - 3.33) / .27 * Math.PI) * .035 : 0
    return {x: lerp(1.4, 0, k), y: lerp(3.2, 0, k) + b, z: lerp(-17, 0, k), ry: lerp(-.35, 0, k), rz: lerp(-28 * D2R, 0, k), rx: lerp(34 * D2R, 0, k)}
}
export function lidAng(t) { return track([[3.4, 0], [3.55, 6], [4.45, 102], [4.85, 104], [5.9, 178]], t) * D2R }
export function explode(t) { return eio(seg(t, 6.45, 7.5)) * (1 - eio(seg(t, 8.7, 9.55))) }
export function hsl(h) {
    h = ((h % 1) + 1) % 1
    const f = n => { const k = (n + h * 12) % 12; return .5 - .5 * Math.max(-1, Math.min(k - 3, 9 - k, 1)) }
    return [f(0), f(8), f(4)]
}
// a key's own timing (fly-off) - the prototype's t0
export function keyT0(k, i, isPad) {
    return isPad ? 5.3 : (k.row === 5 && k.w > .7 ? 5.2 : 4.85 + Math.abs(k.x) / 1.5 * .35 + ((i * 37) % 10) / 50 + k.row * .03)
}

// ---- projection (for the hand-off fit): the camera matrix and a perspective of vertical fov
function mul(a, b) { const o = new Array(16).fill(0); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) { let s = 0; for (let k = 0; k < 4; k++) s += a[k * 4 + r] * b[c * 4 + k]; o[c * 4 + r] = s } return o }
function T(x, y, z) { return [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, y, z, 1] }
function RX(a) { const c = Math.cos(a), s = Math.sin(a); return [1, 0, 0, 0, 0, c, s, 0, 0, -s, c, 0, 0, 0, 0, 1] }
function RY(a) { const c = Math.cos(a), s = Math.sin(a); return [c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, 0, 0, 0, 1] }
function P(fov, asp, n, f) { const t = 1 / Math.tan(fov / 2); const m = new Array(16).fill(0); m[0] = t / asp; m[5] = t; m[10] = (f + n) / (n - f); m[11] = -1; m[14] = 2 * f * n / (n - f); return m }
function xf(m, v) { const [x, y, z] = v; return [m[0] * x + m[4] * y + m[8] * z + m[12], m[1] * x + m[5] * y + m[9] * z + m[13], m[2] * x + m[6] * y + m[10] * z + m[14], m[3] * x + m[7] * y + m[11] * z + m[15]] }
// NDC bounding box of the laptop (its 8 corners) seen at time t through a view of this aspect
export function ndcBox(t, aspect, fovDeg = 32) {
    const c = camAt(t), cp = camPos(c, t)
    const V = mul(mul(RX(c.e * D2R), RY(-c.yaw * D2R)), T(-cp[0], -cp[1], -cp[2]))
    const PV = mul(P(fovDeg * D2R, aspect, .05, 100), V)
    let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9
    for (const a of [-1, 1]) for (const b of [-1, 1]) for (const y of [0, SH]) {
        const q = xf(PV, [a * W / 2, y, b * DP / 2]), X = q[0] / q[3], Y = q[1] / q[3]
        x0 = Math.min(x0, X); x1 = Math.max(x1, X); y0 = Math.min(y0, Y); y1 = Math.max(y1, Y)
    }
    return [x0, x1, y0, y1]
}
// the app pose inside a stage of w x h px: the vertical fov and the view's pixel offset, so the
// laptop fits between the two label columns (165 px each) and 86 % of the height - the
// prototype's computeFit(), done with the lens and the view's position instead of a clip matrix
export function stageFit(w, h) {
    const asp = Math.max(.2, w / Math.max(1, h))
    const [x0, x1, y0, y1] = ndcBox(9.95, asp, 32)
    const col = w < 1000 ? 140 : 165                    // a smaller window: narrower label columns, a bigger laptop
    const tw = Math.max(.2, (w - 2 * col) / w * 2), th = .86 * 2
    const s = Math.min(tw / (x1 - x0), th / (y1 - y0))
    const fov = 2 * Math.atan(Math.tan(16 * D2R) / s) / D2R
    return {fov, dx: -s * (x0 + x1) / 2 * w / 2, dy: s * (y0 + y1) / 2 * h / 2}
}
