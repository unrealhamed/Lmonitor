"""Ed25519 signatures (RFC 8032), pure Python - used to check that an update manifest was signed
with Lmonitor's release key (lmonitor/updater.py). No extra library goes into the program; one
verification takes a few tens of milliseconds. Checked against the RFC's test vectors
(tests/test_phase65.py). sign() / public_key() are for tools/sign_release.py only."""
import hashlib

_p = 2 ** 255 - 19
_q = 2 ** 252 + 27742317777372353535851937790883648493
_d = -121665 * pow(121666, _p - 2, _p) % _p
_I = pow(2, (_p - 1) // 4, _p)


def _H(m):
    return hashlib.sha512(m).digest()


def _inv(x):
    return pow(x, _p - 2, _p)


def _xrecover(y):
    xx = (y * y - 1) * _inv(_d * y * y + 1) % _p
    x = pow(xx, (_p + 3) // 8, _p)
    if (x * x - xx) % _p:
        x = x * _I % _p
    if (x * x - xx) % _p:
        raise ValueError("not a point")
    return _p - x if x & 1 else x


_By = 4 * _inv(5) % _p
_Bx = _xrecover(_By)
_B = (_Bx, _By, 1, _Bx * _By % _p)
_ZERO = (0, 1, 1, 0)


def _add(P, Q):
    x1, y1, z1, t1 = P
    x2, y2, z2, t2 = Q
    a = (y1 - x1) * (y2 - x2) % _p
    b = (y1 + x1) * (y2 + x2) % _p
    c = t1 * 2 * _d * t2 % _p
    d = z1 * 2 * z2 % _p
    e, f, g, h = b - a, d - c, d + c, b + a
    return (e * f % _p, g * h % _p, f * g % _p, e * h % _p)


def _mul(s, P):
    Q = _ZERO
    while s > 0:
        if s & 1:
            Q = _add(Q, P)
        P = _add(P, P)
        s >>= 1
    return Q


def _encode(P):
    x, y, z, _ = P
    zi = _inv(z)
    x, y = x * zi % _p, y * zi % _p
    return int.to_bytes(y | ((x & 1) << 255), 32, "little")


def _decode(s):
    if len(s) != 32:
        raise ValueError("bad length")
    y = int.from_bytes(s, "little")
    sign = y >> 255
    y &= (1 << 255) - 1
    if y >= _p:
        raise ValueError("not canonical")
    x = _xrecover(y)
    if (x & 1) != sign:
        if x == 0:
            raise ValueError("bad sign")
        x = _p - x
    return (x, y, 1, x * y % _p)


def _equal(P, Q):
    x1, y1, z1, _ = P
    x2, y2, z2, _ = Q
    return (x1 * z2 - x2 * z1) % _p == 0 and (y1 * z2 - y2 * z1) % _p == 0


def _expand(sk):
    h = _H(sk)
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return a, h[32:]


def public_key(sk):
    """The 32-byte public key of a 32-byte secret key."""
    return _encode(_mul(_expand(sk)[0], _B))


def sign(sk, msg):
    a, prefix = _expand(sk)
    A = _encode(_mul(a, _B))
    r = int.from_bytes(_H(prefix + msg), "little") % _q
    R = _encode(_mul(r, _B))
    h = int.from_bytes(_H(R + A + msg), "little") % _q
    return R + int.to_bytes((r + h * a) % _q, 32, "little")


def verify(pk, msg, sig):
    """True only for a valid signature of msg by the holder of pk's secret key."""
    try:
        if len(pk) != 32 or len(sig) != 64:
            return False
        A = _decode(pk)
        R = _decode(sig[:32])
        s = int.from_bytes(sig[32:], "little")
        if s >= _q:
            return False
        h = int.from_bytes(_H(sig[:32] + pk + msg), "little") % _q
        return _equal(_mul(s, _B), _add(R, _mul(h, A)))
    except (ValueError, TypeError):
        return False
