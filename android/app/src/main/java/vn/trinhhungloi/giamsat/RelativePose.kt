package vn.trinhhungloi.giamsat

import kotlin.math.abs

/** Normalized nose offset in the face contour, before any preview mirroring. */
internal data class Offset(val x: Float, val y: Float)

internal class RelativePose {
    private data class Sample(val time: Long, val head: Head)
    private val initial = ArrayDeque<Sample>()
    private val recent = ArrayDeque<Sample>()
    private var reference: Head? = null
    private var last: Long? = null

    fun reset() {
        recent.clear()
        initial.clear()
        reference = null
        last = null
    }

    private fun median(samples: Collection<Sample>): Head {
        fun mid(values: List<Float>): Float {
            val v = values.sorted()
            return (v[(v.size - 1) / 2] + v[v.size / 2]) / 2f
        }
        val offsets = samples.mapNotNull { it.head.offset }
        val offset = if (offsets.size * 2 > samples.size)
            Offset(mid(offsets.map { it.x }), mid(offsets.map { it.y })) else null
        return samples.last().head.copy(yaw = mid(samples.map { it.head.yaw }),
            pitch = mid(samples.map { it.head.pitch }), offset = offset)
    }

    fun update(head: Head?, now: Long): Pair<Float, Float>? {
        last?.let { if (now < it || now - it > 2000) reset() }
        if (head == null || !head.yaw.isFinite() || !head.pitch.isFinite()) {
            recent.clear()
            initial.clear()
            return null
        }
        last = now
        val sample = Sample(now, head)
        if (reference == null) {
            initial.addLast(sample)
            while (now - initial.first().time > 2000 || initial.size > 180) initial.removeFirst()
            if (initial.size < 7 || now - initial.first().time < 1400) return null
            reference = median(initial)
            initial.clear()
        }
        recent.addLast(sample)
        while (now - recent.first().time > 160 || recent.size > 20) recent.removeFirst()
        val current = median(recent)
        val base = checkNotNull(reference)
        val yaw = current.yaw - base.yaw
        val pitch = current.pitch - base.pitch
        val validYaw = abs(yaw) < 95 && abs(current.yaw) < 85
        val validPitch = abs(pitch) < 80 && abs(current.pitch) < 80
        val a = base.offset
        val b = current.offset
        // ML Kit can return Euler angles without a complete contour.
        if (a == null || b == null)
            return (if (validYaw) yaw else 0f) to (if (validPitch) pitch else 0f)
        var x = (b.x - a.x) * 170f
        var y = (b.y - a.y) * 200f
        if (validYaw && abs(x) > 12 && yaw * x > 0 && abs(yaw) > abs(x)) x = yaw
        if (validPitch && abs(y) > 10 && pitch * y < 0 && abs(pitch) > abs(y)) y = -pitch
        return x to y
    }
}
