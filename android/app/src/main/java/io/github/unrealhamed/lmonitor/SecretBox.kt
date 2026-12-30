package io.github.unrealhamed.lmonitor

import java.math.BigInteger
import java.security.SecureRandom

/** NaCl's secretbox (XSalsa20 + Poly1305), as in native/core/nacl and nacl.js: what the app says to the PC while its page is closed. Tested against nacl.js (tests/test_phase133.py). */
object SecretBox {
    private val SIGMA = "expand 32-byte k".toByteArray()
    private val P = BigInteger.ONE.shiftLeft(130) - BigInteger.valueOf(5)
    private val CLAMP = BigInteger("0ffffffc0ffffffc0ffffffc0fffffff", 16)
    private val MASK = BigInteger.ONE.shiftLeft(128) - BigInteger.ONE
    private val chance = SecureRandom()

    private fun le(b: ByteArray, i: Int) = (b[i].toInt() and 255) or ((b[i + 1].toInt() and 255) shl 8) or ((b[i + 2].toInt() and 255) shl 16) or ((b[i + 3].toInt() and 255) shl 24)
    private fun put(o: ByteArray, i: Int, v: Int) { o[i] = v.toByte(); o[i + 1] = (v ushr 8).toByte(); o[i + 2] = (v ushr 16).toByte(); o[i + 3] = (v ushr 24).toByte() }

    /** One block of Salsa20 (64 bytes) or, with [h], HSalsa20 (32 bytes). */
    private fun block(key: ByteArray, input: ByteArray, h: Boolean): ByteArray {
        val s = IntArray(16)
        for (i in 0..3) { s[i * 5] = le(SIGMA, i * 4); s[1 + i] = le(key, i * 4); s[11 + i] = le(key, 16 + i * 4); s[6 + i] = le(input, i * 4) }
        val x = s.copyOf()
        fun q(a: Int, b: Int, c: Int, d: Int) { x[b] = x[b] xor (x[a] + x[d]).rotateLeft(7); x[c] = x[c] xor (x[b] + x[a]).rotateLeft(9); x[d] = x[d] xor (x[c] + x[b]).rotateLeft(13); x[a] = x[a] xor (x[d] + x[c]).rotateLeft(18) }
        repeat(10) { q(0, 4, 8, 12); q(5, 9, 13, 1); q(10, 14, 2, 6); q(15, 3, 7, 11); q(0, 1, 2, 3); q(5, 6, 7, 4); q(10, 11, 8, 9); q(15, 12, 13, 14) }
        if (h) return ByteArray(32).also { o -> intArrayOf(0, 5, 10, 15, 6, 7, 8, 9).forEachIndexed { i, k -> put(o, i * 4, x[k]) } }
        return ByteArray(64).also { o -> for (i in 0..15) put(o, i * 4, x[i] + s[i]) }
    }

    /** [m] with the stream of (nonce, key) over it; the first 32 bytes of the stream are the key of the sum. */
    private fun stream(m: ByteArray, nonce: ByteArray, key: ByteArray): Pair<ByteArray, ByteArray> {
        val sub = block(key, nonce.copyOf(16), true); val at = ByteArray(16); System.arraycopy(nonce, 16, at, 0, 8)
        val out = ByteArray(m.size); var one = ByteArray(32); var n = 0L; var i = -32
        while (i < m.size) {
            for (k in 0..7) at[8 + k] = (n ushr (8 * k)).toByte(); val b = block(sub, at, false); if (n == 0L) one = b.copyOf(32)
            for (k in 0..63) { val j = i + k; if (j >= 0 && j < m.size) out[j] = (m[j].toInt() xor b[k].toInt()).toByte() }
            i += 64; ++n
        }
        return out to one
    }
    private fun num(b: ByteArray, from: Int, n: Int, top: Boolean): BigInteger { val r = ByteArray(n + 1); for (i in 0 until n) r[n - i] = b[from + i]; if (top) r[0] = 1; return BigInteger(1, r) }
    private fun sum(c: ByteArray, key: ByteArray): ByteArray {
        val r = num(key, 0, 16, false).and(CLAMP); val s = num(key, 16, 16, false); var a = BigInteger.ZERO; var i = 0
        while (i < c.size) { val n = minOf(16, c.size - i); a = (a + num(c, i, n, true)).multiply(r).mod(P); i += n }
        val t = (a + s).and(MASK).toByteArray(); return ByteArray(16) { k -> if (k < t.size) t[t.size - 1 - k] else 0 }
    }
    fun seal(m: ByteArray, key: ByteArray, nonce: ByteArray = ByteArray(24).also { chance.nextBytes(it) }): ByteArray { val (c, k) = stream(m, nonce, key); return nonce + sum(c, k) + c }
    fun open(b: ByteArray, key: ByteArray): ByteArray? {
        if (b.size < 40) return null; val nonce = b.copyOf(24); val c = b.copyOfRange(40, b.size); val (m, k) = stream(c, nonce, key); val t = sum(c, k); var d = 0
        for (i in 0..15) d = d or (t[i].toInt() xor b[24 + i].toInt()); return if (d == 0) m else null
    }
}
