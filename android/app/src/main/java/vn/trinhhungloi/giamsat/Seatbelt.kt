package vn.trinhhungloi.giamsat

import kotlin.math.abs

internal enum class Belt(val title: String) {
    UNKNOWN("Dây an toàn · Chưa xác định"),
    POSSIBLE("Có dấu hiệu dây an toàn"),
    VISIBLE("Nhìn thấy dây an toàn")
}

internal class BeltTracker {
    private val samples = ArrayDeque<Belt>()
    private var sampled = -1000L
    private var supported = -1000L
    private var state = Belt.UNKNOWN

    fun reset() {
        samples.clear()
        sampled = -1000L
        supported = -1000L
        state = Belt.UNKNOWN
    }

    fun update(now: Long, still: Boolean, score: Float, stripe: () -> Boolean): Belt {
        if (still || now < sampled || now - sampled > 750) reset()
        if (now - sampled < 200) return state
        val signal = when {
            score >= .5f -> Belt.VISIBLE
            stripe() -> Belt.POSSIBLE
            else -> Belt.UNKNOWN
        }
        if (still) return signal
        sampled = now
        if (samples.size == 5) samples.removeFirst()
        samples.addLast(signal)
        if (samples.count { it != Belt.UNKNOWN } >= 4) {
            supported = now
            state = if (samples.count { it == Belt.VISIBLE } >= 4) Belt.VISIBLE else Belt.POSSIBLE
        } else if (now - supported >= 1000) state = Belt.UNKNOWN
        return state
    }
}

// Scan a small, face-relative grid for an inward diagonal with two contrasting
// edges. A strap-like pattern is only a hint, never evidence of a locked buckle.
internal fun shoulderStripe(width: Int, height: Int, center: Float, chin: Float,
                            faceWidth: Float, pixel: (Int, Int) -> Int): Boolean {
    if (faceWidth < 36 || chin < 0 || chin + faceWidth > height) return false
    val grid = Array(16) { row ->
        val y = (chin + row * faceWidth / 12).toInt()
        IntArray(97) { col ->
            val x = (center + (col - 48) * faceWidth / 32).toInt()
            if (x !in 0 until width || y !in 0 until height) -1 else {
                val rgb = pixel(x, y)
                ((rgb shr 16 and 255) + 2 * (rgb shr 8 and 255) + (rgb and 255)) / 4
            }
        }
    }
    for (side in intArrayOf(-1, 1)) for (start in 16..40 step 2) {
        for (slope in 3..11) for (half in 4..7) {
            if (abs(start - slope * 3) > 19) continue
            var dark = 0
            var light = 0
            for ((i, row) in grid.withIndex()) {
                val mid = 48 + side * (start - i * slope / 4)
                val a = mid - half
                val b = mid + half
                if (a < 2 || b + 2 >= row.size || row[a-2] < 0 || row[b+2] < 0) continue
                val inside = row[mid]
                if (abs(row[a+2] - inside) > 24 || abs(row[b-2] - inside) > 24) continue
                val left = row[a-2] - row[a+2]
                val right = row[b+2] - row[b-2]
                if (left > 14 && right > 14) dark++
                if (left < -14 && right < -14) light++
            }
            if (dark >= 10 || light >= 10) return true
        }
    }
    return false
}
