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
internal data class Head @JvmOverloads constructor(val eyesClosed: Boolean, val yawning: Boolean, val yaw: Float, val pitch: Float,
                         val ear: Float = Float.NaN, val mar: Float = Float.NaN, val allowAdaptive: Boolean = true,
                         val offset: Offset? = null)
internal data class Observation(val head: Head?, val actions: Set<Behavior>)
internal data class State(val signals: Set<Behavior>, val confirmed: List<Evidence>)

internal data class Limits(
    val duration: Map<Behavior, Long>, val releaseMs: Long,
    val turnYaw: Double, val turnPitch: Double, val attentionYaw: Double, val attentionPitch: Double,
    val turnWindow: Long, val turnCount: Int, val mar: Double = .36, val ear: Double = .19,
)

/** Uses elapsed time, not a fixed frame count, across fast and slow devices. */
internal class Tracker(private val limits: Limits) {
    private data class Run(val start: Long, var last: Long, var saved: Boolean = false,
                           var missing: Long? = null, var skipped: Long = 0)
    private val runs = mutableMapOf<Behavior, Run>()
    private val turns = ArrayDeque<Pair<Long, Int>>()
    private var neutral = false
    private var turnSide = 0
    private val pose = RelativePose()
    private var holdingPitch = false
    private var pending: Pair<Int, Long>? = null
    private var lastFrame = -1L

    private data class Eye(val time: Long, val ratio: Float, val closed: Boolean)
    private val eyes = ArrayDeque<Eye>()

    private val openMouth = ArrayDeque<Long>()

    private fun yawning(face: Head, now: Long): Boolean {
        if (limits.mar != .36) return face.yawning
        if (!(face.mar > .30f)) openMouth.clear()
        while (openMouth.isNotEmpty() && now - openMouth.first() > 900) openMouth.removeFirst()
        if (face.yawning && face.mar.isFinite() &&
            (openMouth.isEmpty() || now - openMouth.last() >= 100)) {
            if (openMouth.size == 3) openMouth.removeFirst()
            openMouth.addLast(now)
        }
        return face.yawning || openMouth.size == 3
    }

    private var closedSince: Long? = null
    private var lastLow: Long? = null
    private var wideMouthAt: Long? = null

    private fun resetEyes() {
        eyes.clear()
        wideMouthAt = null
        closedSince = null
        lastLow = null
    }

    private fun closed(face: Head, now: Long): Boolean {
        while (eyes.isNotEmpty() && now - eyes.first().time > 15000) eyes.removeFirst()
        val ear = face.ear
        if (!ear.isFinite() || ear <= 0f || ear >= .55f || limits.ear != .19) {
            resetEyes()
            return face.eyesClosed
        }
        val limit = if (eyes.size >= 10) {
            val values = eyes.map { it.ratio }.sorted()
            (.78 * values[(.8 * values.size).toInt()]).coerceIn(.19, .235)
        } else limits.ear
        val low = face.eyesClosed || (face.allowAdaptive && ear < limit)
        var smoothed = false
        if (!low && face.allowAdaptive && ear >= limit && ear < limit + .020) {
            val recent = eyes.filter { now - it.time <= 1500 }
            if (recent.size >= 3 && recent.count { it.closed } >= .75 * recent.size) smoothed = true
        }
        val start = closedSince
        val anchor = lastLow
        if (!(face.mar <= .30f)) wideMouthAt = now
        val mouthTime = wideMouthAt
        if (low) {
            lastLow = now
        } else if (face.allowAdaptive && start != null && now - start >= 300 &&
            anchor != null && now - anchor <= 360 && (mouthTime == null || now - mouthTime > 1000) &&
            ear < minOf(limit + .035, limit * 1.15, .25)) {
            smoothed = true
        }
        if (low || smoothed) {
            if (start == null) closedSince = now
        } else {
            closedSince = null
            lastLow = null
        }
        if (eyes.isEmpty() || now - eyes.last().time >= 100)
            eyes.addLast(Eye(now, ear, low))
        return low || smoothed
    }

    fun reset() {
        pose.reset()
        resetTurns()
        resetEyes()
        openMouth.clear()
        runs.clear()
        lastFrame = -1
    }

    private var lastTurnFrame: Long? = null

    private fun resetTurns() {
        lastTurnFrame = null
        turnSide = 0
        turns.clear()
        neutral = false
        holdingPitch = false
        pending = null
    }

    private fun trackHead(face: Head, angles: Pair<Float, Float>, now: Long, continuous: Boolean,
                          actions: Set<Behavior>, signals: MutableSet<Behavior>) {
        val yaw = abs(angles.first)
        val pitch = abs(angles.second)
        val direction = if (angles.first > 0) 1 else -1
        val entry = when {
            turnSide != direction -> limits.turnYaw + min(3.0, limits.turnYaw * .1)
            continuous -> limits.turnYaw * .78
            else -> limits.turnYaw
        }
        turnSide = if (yaw >= entry) direction else 0
        holdingPitch = pitch >= limits.turnPitch * (if (continuous && holdingPitch) .78 else 1.0)
        if (turnSide != 0 || holdingPitch) signals += Behavior.HeadTurn
        else if ((yaw >= limits.attentionYaw || pitch >= limits.attentionPitch)
            && Behavior.Distracted in actions) signals += Behavior.Distracted

        while (turns.isNotEmpty() && now - turns.first().first > limits.turnWindow) turns.removeFirst()
        val raw = abs(face.yaw)
        val x = face.offset?.x?.takeIf { continuous && it.isFinite() }
        val side = if ((x ?: face.yaw) > 0) 1 else -1
        if (continuous) {
            if (lastTurnFrame?.let { now - it > 300 } == true) {
                turns.clear()
                pending = null
                neutral = false
            }
            lastTurnFrame = now
            val prev = pending
            val scale = if (prev?.first == side) .75 else 1.0
            val threshold = limits.turnYaw * scale
            // A stable profile may outlast a noisy Euler estimate. With no
            // contour use the original angle gate, as on earlier ML Kit builds.
            val valid = if (x == null) {
                raw <= 85 && abs(face.pitch) <= 80 && raw >= limits.turnYaw
            } else {
                val offset = abs(x) * 170.0
                val aligned = side * face.yaw.toDouble()
                abs(x) >= .32 * threshold / 30 ||
                    (raw <= 85 && aligned >= threshold * .32 &&
                     offset >= threshold * .35 && max(aligned, offset * 1.6) >= threshold)
            }
            if (!valid) {
                pending = null
                if (if (x == null) raw <= limits.turnYaw * .55 else abs(x) < .08f) neutral = true
                return
            }
            if (prev == null || prev.first != side) {
                pending = side to now
                return
            }
            if (now - prev.second < 320 || turns.lastOrNull()?.second == side) return
        } else {
            if (raw <= limits.turnYaw * .55) neutral = true
            if (raw < limits.turnYaw) return
        }
        if (neutral || (turns.isNotEmpty() && turns.last().second != side)) {
            turns.addLast(now to side)
            neutral = false
            if (turns.size >= limits.turnCount && turns.any { it.second != side }) {
                signals += Behavior.RepeatedHeadTurns
                turns.clear()
            }
        }
    }

    @JvmOverloads
    fun update(obs: Observation, now: Long, continuous: Boolean = false): State {
        if (now < lastFrame || now - lastFrame >= limits.releaseMs) reset()
        lastFrame = now
        val signals = linkedSetOf<Behavior>()
        val face = obs.head
        val angles = if (continuous) pose.update(face, now) else face?.let { it.yaw to it.pitch }
        if (face == null) {
            resetEyes()
            openMouth.clear()
        } else {
            if (closed(face, now)) signals += Behavior.EyesClosed
            if (yawning(face, now)) signals += Behavior.Yawning
        }
        if (face == null && continuous && lastTurnFrame?.let { now - it <= 300 } == true) {
            pending = null
            neutral = false
            turnSide = 0
            holdingPitch = false
        } else if (face == null || angles == null) resetTurns()
        else trackHead(face, angles, now, continuous, obs.actions, signals)
        signals.addAll(obs.actions.filter { it != Behavior.Distracted })
        if (Behavior.Yawning in signals) signals.remove(Behavior.Drinking)
        runs.entries.removeAll { (kind, run) ->
            if (now - run.last >= limits.releaseMs) return@removeAll true
            if (run.saved) return@removeAll false
            val grace = when {
                kind == Behavior.PhoneUse || kind == Behavior.Smoking -> 250L
                kind == Behavior.HeadTurn -> 300L
                kind == Behavior.Drinking && Behavior.Yawning !in signals -> 320L
                kind == Behavior.Yawning && face != null &&
                    (face.yawning || face.mar >= limits.mar * .5) -> 750L
                else -> 0L
            }
            if (kind !in signals && run.missing == null) run.missing = now
            val gap = now - (run.missing ?: return@removeAll false)
            if (grace == 0L || gap > grace) return@removeAll true
            if (kind in signals) {
                run.skipped += gap
                run.missing = null
            }
            !run.saved && run.skipped > limits.duration.getValue(kind) * .6
        }
        val events = mutableListOf<Evidence>()
        for (kind in signals) {
            val run = runs.getOrPut(kind) { Run(now, now) }
            run.last = now
            val duration = now - run.start - run.skipped
            if (!run.saved && duration >= limits.duration.getValue(kind)) {
                run.saved = true
                events += Evidence(kind, duration)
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
