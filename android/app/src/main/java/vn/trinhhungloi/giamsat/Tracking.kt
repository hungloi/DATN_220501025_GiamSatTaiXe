package vn.trinhhungloi.giamsat

import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min

internal class FrameRate {
    private var start = -1L
    private var count = 0
    private var fps = 0f

    fun tick(ms: Long): Float {
        if (start < 0 || ms < start) start = ms
        else if (++count > 0 && ms - start >= 1000) {
            fps = count * 1000f / (ms - start)
            count = 0
            start = ms
        }
        return fps
    }
}

internal enum class Behavior(val title: String) {
    EyesClosed("Nhắm mắt kéo dài"), Yawning("Ngáp"), HeadTurn("Quay hoặc cúi đầu kéo dài"),
    RepeatedHeadTurns("Quay đầu qua lại"), PhoneUse("Dùng điện thoại"), Smoking("Hút thuốc"),
    Drinking("Uống nước"), Eating("Ăn uống"), Distracted("Mất tập trung")
}

internal data class Evidence(val kind: Behavior, val durationMs: Long)
internal data class Head(val eyesClosed: Boolean, val yawning: Boolean, val yaw: Float, val pitch: Float,
                         val ear: Float = Float.NaN, val mar: Float = Float.NaN)
internal data class Observation(val head: Head?, val actions: Set<Behavior>)
internal data class State(val signals: Set<Behavior>, val confirmed: List<Evidence>)

internal data class Limits(
    val duration: Map<Behavior, Long>, val releaseMs: Long,
    val turnYaw: Double, val turnPitch: Double, val attentionYaw: Double, val attentionPitch: Double,
    val turnWindow: Long, val turnCount: Int,
)

/** Uses elapsed time, not a fixed frame count, across fast and slow devices. */
internal class Tracker(private val limits: Limits) {
    private data class Run(val start: Long, var last: Long, var saved: Boolean = false)
    private val runs = mutableMapOf<Behavior, Run>()
    private val turns = ArrayDeque<Pair<Long, Int>>()
    private var neutral = false
    private var lastFrame = -1L

    fun reset() {
        runs.clear()
        turns.clear()
        neutral = false
        lastFrame = -1
    }

    fun update(obs: Observation, now: Long): State {
        if (now < lastFrame || now - lastFrame >= limits.releaseMs) reset()
        lastFrame = now
        val signals = linkedSetOf<Behavior>()
        val face = obs.head
        if (face == null) {
            turns.clear()
            neutral = false
        } else {
            if (face.eyesClosed) signals += Behavior.EyesClosed
            if (face.yawning) signals += Behavior.Yawning
            val yaw = abs(face.yaw)
            val pitch = abs(face.pitch)
            if (yaw >= limits.turnYaw || pitch >= limits.turnPitch) {
                signals += Behavior.HeadTurn
            } else if ((yaw >= limits.attentionYaw || pitch >= limits.attentionPitch)
                && Behavior.Distracted in obs.actions) signals += Behavior.Distracted
            while (turns.isNotEmpty() && now - turns.first().first > limits.turnWindow) turns.removeFirst()
            if (yaw <= limits.turnYaw * .55) neutral = true
            if (yaw >= limits.turnYaw) {
                val side = if (face.yaw > 0) 1 else -1
                if (neutral || (turns.isNotEmpty() && turns.last().second != side)) {
                    turns.addLast(now to side)
                    neutral = false
                    if (turns.size >= limits.turnCount && turns.any { it.second != side }) {
                        signals += Behavior.RepeatedHeadTurns
                        turns.clear()
                    }
                }
            }
        }
        signals.addAll(obs.actions.filter { it != Behavior.Distracted })
        runs.entries.removeAll { (kind, run) ->
            now - run.last >= limits.releaseMs || (!run.saved && kind !in signals)
        }
        val events = mutableListOf<Evidence>()
        for (kind in signals) {
            val run = runs.getOrPut(kind) { Run(now, now) }
            run.last = now
            if (!run.saved && now - run.start >= limits.duration.getValue(kind)) {
                run.saved = true
                events += Evidence(kind, now - run.start)
            }
        }
        return State(signals, events)
    }
}

internal data class Box(val label: String, val conf: Float, val l: Float, val t: Float, val r: Float, val b: Float) {
    private val area get() = (r - l) * (b - t)
    fun invalidPhone(width: Int, height: Int): Boolean = label == "PhoneUse" &&
        (area > .6 * width * height || ((l <= width * .025 || r >= width * .975) && b - t > height * .7))

    fun overlaps(other: Box, iou: Float): Boolean {
        if (label != other.label) return false
        val intersection = max(0f, min(r, other.r) - max(l, other.l)) *
            max(0f, min(b, other.b) - max(t, other.t))
        fun contains(a: Box, b: Box) = (b.l + b.r) / 2 in a.l..a.r && (b.t + b.b) / 2 in a.t..a.b
        return intersection > (area + other.area - intersection) * iou || contains(this, other) || contains(other, this)
    }
}

/** YOLO11 raw output is [1, 4 + classes, anchors] with xywh in the padded input. */
internal fun decode(
    raw: Array<FloatArray>, labels: List<String>, width: Int, height: Int, side: Int,
    thresholds: FloatArray, iou: Float
): List<Box> {
    require(raw.size == 4 + labels.size && thresholds.size == labels.size)
    val scale = side.toFloat() / max(width, height)
    val left = (side - width * scale) / 2
    val top = (side - height * scale) / 2
    val candidates = ArrayList<Box>()
    for (i in raw[0].indices) {
        var cls = 0
        for (c in 1 until labels.size) if (raw[c + 4][i] > raw[cls + 4][i]) cls = c
        val score = raw[cls + 4][i]
        if (score < thresholds[cls] || labels[cls] == "SafeDriving" || labels[cls] == "Drowsy") continue
        val x = (raw[0][i] - left) / scale
        val y = (raw[1][i] - top) / scale
        val w = raw[2][i] / (2 * scale)
        val h = raw[3][i] / (2 * scale)
        val box = Box(labels[cls], score, max(0f, x - w), max(0f, y - h),
            min(width.toFloat(), x + w), min(height.toFloat(), y + h))
        if (box.r > box.l && box.b > box.t && !box.invalidPhone(width, height)) candidates.add(box)
    }
    val result = ArrayList<Box>()
    for (candidate in candidates.sortedByDescending { it.conf }) {
        if (result.none { it.overlaps(candidate, iou) }) result.add(candidate)
        if (result.size == 300) break
    }
    return result
}
