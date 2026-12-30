"""A QR code as rows of 0 / 1 (1.45.0, Settings > Phone): byte mode, error correction M, versions 1 to 6 - an address with a key in it
is about 90 letters, and a small own encoder is lighter than one more dependency. tests/test_phase130.py reads the codes with a real reader."""


class Qr:
    #      codewords of correction per block, blocks, data codewords of each block, centre of the small square
    SIZES = {1: (10, 1, 16, 0), 2: (16, 1, 28, 18), 3: (26, 1, 44, 22), 4: (18, 2, 32, 26), 5: (24, 2, 43, 30), 6: (16, 4, 27, 34)}
    MASKS = (lambda r, c: (r + c) % 2, lambda r, c: r % 2, lambda r, c: c % 3, lambda r, c: (r + c) % 3, lambda r, c: (r // 2 + c // 3) % 2,
             lambda r, c: r * c % 2 + r * c % 3, lambda r, c: (r * c % 2 + r * c % 3) % 2, lambda r, c: ((r + c) % 2 + r * c % 3) % 2)
    EXP, LOG = [1] * 512, [0] * 256
    for _i in range(1, 512):
        _v = EXP[_i - 1] << 1
        EXP[_i] = _v ^ 0x11D if _v > 255 else _v
    for _i in range(255):
        LOG[EXP[_i]] = _i

    @classmethod
    def correction(cls, data, n):
        """Reed-Solomon: the n codewords that let a reader mend a damaged code."""
        mul = lambda a, b: cls.EXP[cls.LOG[a] + cls.LOG[b]] if a and b else 0
        gen = [1]
        for i in range(n):
            gen = [(gen[j] if j < len(gen) else 0) ^ mul(gen[j - 1], cls.EXP[i]) if j else gen[0] for j in range(len(gen) + 1)]
        rest = list(data) + [0] * n
        for i in range(len(data)):
            k = rest[i]
            for j in range(1, n + 1):
                rest[i + j] ^= mul(gen[j], k)
        return rest[len(data):]

    @classmethod
    def rows(cls, text):
        data = text.encode("utf-8")
        ver = next((v for v, (_e, b, d, _a) in cls.SIZES.items() if len(data) + 2 <= b * d), None)
        if ver is None:
            raise ValueError("too long for this QR code: %d bytes" % len(data))
        ec, blocks, per, small = cls.SIZES[ver]
        bits = "0100" + format(len(data), "08b") + "".join(format(b, "08b") for b in data)
        bits += "0" * min(4, blocks * per * 8 - len(bits))
        bits += "0" * (-len(bits) % 8)
        words = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
        words += [(0xEC, 0x11)[i % 2] for i in range(blocks * per - len(words))]
        parts = [words[i * per:(i + 1) * per] for i in range(blocks)]
        fix = [cls.correction(p, ec) for p in parts]
        stream = [p[i] for i in range(per) for p in parts] + [p[i] for i in range(ec) for p in fix]
        flow = "".join(format(w, "08b") for w in stream)

        n = 17 + 4 * ver
        m = [[None] * n for _ in range(n)]
        for top, left in ((0, 0), (0, n - 7), (n - 7, 0)):               # the three corners, with their white frame
            for r in range(-1, 8):
                for c in range(-1, 8):
                    if 0 <= top + r < n and 0 <= left + c < n:
                        m[top + r][left + c] = int((0 <= r <= 6 and c in (0, 6)) or (0 <= c <= 6 and r in (0, 6)) or (2 <= r <= 4 and 2 <= c <= 4))
        for i in range(8, n - 8):
            m[6][i] = m[i][6] = 1 - i % 2
        if small:
            for r in range(-2, 3):
                for c in range(-2, 3):
                    m[small + r][small + c] = int(max(abs(r), abs(c)) != 1)
        spots = [[(8, i) for i in (0, 1, 2, 3, 4, 5, 7, 8)] + [(i, 8) for i in (7, 5, 4, 3, 2, 1, 0)],      # where the format stands, twice
                 [(n - 1 - i, 8) for i in range(7)] + [(8, n - 8 + i) for i in range(8)]]
        for r, c in spots[0] + spots[1] + [(n - 8, 8)]:
            m[r][c] = 1
        free, up, c = [], True, n - 1
        while c > 0:
            c -= c == 6
            for r in range(n - 1, -1, -1) if up else range(n):
                free += [(r, x) for x in (c, c - 1) if m[r][x] is None]
            up, c = not up, c - 2
        best = None
        for k, mask in enumerate(cls.MASKS):
            q = [row[:] for row in m]
            for i, (r, x) in enumerate(free):
                q[r][x] = (int(flow[i]) if i < len(flow) else 0) ^ (mask(r, x) == 0)
            f = v = k << 10                                             # correction M = 00
            for i in range(14, 9, -1):
                if v >> i & 1:
                    v ^= 0x537 << (i - 10)
            word = format((f | v) ^ 0x5412, "015b")
            for spot in spots:
                for bit, (r, x) in zip(word, spot):
                    q[r][x] = int(bit)
            q[n - 8][8] = 1
            score = cls.penalty(q)
            if best is None or score < best[0]:
                best = (score, q)
        return best[1]

    @staticmethod
    def penalty(q):
        n, out = len(q), 0
        for lines in (q, list(zip(*q))):
            for line in lines:
                s = "".join(map(str, line))
                run = 1
                for i in range(1, n + 1):
                    if i < n and s[i] == s[i - 1]:
                        run += 1
                    else:
                        out += run - 2 if run >= 5 else 0
                        run = 1
                out += 40 * sum(s[i:i + 11] in ("10111010000", "00001011101") for i in range(n - 10))
        out += 3 * sum(q[r][c] == q[r][c + 1] == q[r + 1][c] == q[r + 1][c + 1] for r in range(n - 1) for c in range(n - 1))
        return out + 10 * int(abs(sum(map(sum, q)) * 100 / (n * n) - 50) // 5)

    @classmethod
    def png(cls, text, edge=4):
        """The code as a small PNG, one point per square, with the white edge a reader needs."""
        import struct
        import zlib
        rows = cls.rows(text)
        n = len(rows) + 2 * edge
        full = [[0] * n for _ in range(edge)] + [[0] * edge + r + [0] * edge for r in rows] + [[0] * n for _ in range(edge)]
        raw = b"".join(b"\0" + bytes(0 if v else 255 for v in r) for r in full)
        part = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
        return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 0, 0, 0, 0)) + part(b"IDAT", zlib.compress(raw)) + part(b"IEND", b"")
