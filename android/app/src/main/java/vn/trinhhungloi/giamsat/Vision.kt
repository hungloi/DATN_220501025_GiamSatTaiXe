package vn.trinhhungloi.giamsat

import ai.onnxruntime.OnnxTensor
import ai.onnxruntime.OrtEnvironment
import ai.onnxruntime.OrtSession
import android.app.ActivityManager
import android.content.Context
import android.graphics.*
import android.util.Log
import com.google.android.gms.tasks.Tasks
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.face.Face
import com.google.mlkit.vision.face.FaceContour
import com.google.mlkit.vision.face.FaceDetection
import com.google.mlkit.vision.face.FaceDetectorOptions
import org.json.JSONArray
import org.json.JSONObject
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.concurrent.TimeUnit
import java.util.concurrent.Executors
import java.util.concurrent.Future
import android.os.SystemClock
import kotlin.math.abs
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min

internal class Settings(
    val cfg: JSONObject,
    val lowMemory: Boolean,
    val telegramToken: String = "",
    val telegramChatId: String = "",
    val telegramForVideos: Boolean = false,
) {
    private fun sec(k: String) = (cfg.getDouble(k) * 1000).toLong()
    val limits = Limits(
        Behavior.entries.associateWith { (cfg.getJSONObject("confirm_seconds").getDouble(it.name) * 1000).toLong() },
        sec("release_seconds"), cfg.getDouble("yaw"), cfg.getDouble("pitch"),
        cfg.getDouble("attention_yaw"), cfg.getDouble("attention_pitch"),
        sec("head_turn_window"), cfg.getInt("head_turn_count"), cfg.getDouble("mar"), cfg.getDouble("ear")
    )
    val confidence = cfg.getDouble("confidence").toFloat()
    val ear = cfg.getDouble("ear")
    val mar = cfg.getDouble("mar")
    val iou = cfg.getDouble("iou").toFloat()
    fun threshold(label: String) = cfg.getJSONObject("event_confidence")
        .optDouble(label, cfg.getDouble("confidence")).toFloat()
    val telegramConfigured get() = telegramToken.isNotBlank() && telegramChatId.isNotBlank()

    companion object {
        private const val PREFS = "driver_settings"
        private const val KEY_CONFIG = "config_json"
        private const val KEY_TOKEN = "telegram_token"
        private const val KEY_CHAT = "telegram_chat_id"
        private const val KEY_VIDEO = "telegram_for_videos"

        fun defaults(context: Context): JSONObject =
            JSONObject(context.assets.open("monitoring.json").bufferedReader().use { it.readText() })

        fun load(context: Context): Settings {
            val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            val base = defaults(context)
            val saved = prefs.getString(KEY_CONFIG, null)
            val merged = if (saved.isNullOrBlank()) base else runCatching {
                val custom = JSONObject(saved)
                if (custom.optInt("profile_version", 1) == 1) {
                    if (custom.optDouble("mar") == .55) custom.remove("mar")
                    custom.optJSONObject("event_confidence")?.apply {
                        if (optDouble("PhoneUse") == .50) put("PhoneUse", base.getJSONObject("event_confidence").getDouble("PhoneUse"))
                        if (optDouble("Smoking") == .45) put("Smoking", base.getJSONObject("event_confidence").getDouble("Smoking"))
                    }
                    custom.remove("profile_version")
                }
                if (custom.optInt("profile_version") == 2) {
                    if (custom.optDouble("mar") == .40) custom.remove("mar")
                    custom.remove("profile_version")
                }
                mergeJson(base, custom)
            }.getOrDefault(base)
            val lowMem = context.getSystemService(ActivityManager::class.java).let {
                it.isLowRamDevice || it.memoryClass <= 128 || !android.os.Process.is64Bit()
            }
            return Settings(
                merged,
                lowMem,
                prefs.getString(KEY_TOKEN, "").orEmpty(),
                prefs.getString(KEY_CHAT, "").orEmpty(),
                prefs.getBoolean(KEY_VIDEO, merged.optBoolean("telegram_for_videos", false)),
            )
        }

        fun save(
            context: Context,
            cfg: JSONObject,
            token: String,
            chatId: String,
            allowVideo: Boolean,
        ): Settings {
            cfg.put("telegram_for_videos", allowVideo)
            context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
                .putString(KEY_CONFIG, cfg.toString())
                .putString(KEY_TOKEN, token.trim())
                .putString(KEY_CHAT, chatId.trim())
                .putBoolean(KEY_VIDEO, allowVideo)
                .apply()
            return load(context)
        }

        private fun mergeJson(base: JSONObject, override: JSONObject): JSONObject {
            val result = JSONObject(base.toString())
            override.keys().forEach { key ->
                val v = override.opt(key)
                if (v is JSONObject && result.opt(key) is JSONObject) {
                    result.put(key, mergeJson(result.getJSONObject(key), v))
                } else if (v != null) {
                    result.put(key, v)
                }
            }
            return result
        }
    }
}

private class Yolo(context: Context, @Volatile private var settings: Settings) : AutoCloseable {
    private val env = OrtEnvironment.getEnvironment()
    private val session = OrtSession.SessionOptions().use { opts ->
        opts.setIntraOpNumThreads(if (settings.lowMemory) 2 else 3)
        opts.setInterOpNumThreads(1)
        val model = context.assets.open("best.onnx").use { it.readBytes() }
        env.createSession(model, opts)
    }
    private val inputName = session.inputNames.first()
    private val labels = JSONArray(session.metadata.customMetadata.getValue("labels")).let { a ->
        List(a.length()) { a.getString(it) }
    }
    @Volatile private var thresholds = FloatArray(labels.size) { settings.threshold(labels[it]) }

    fun updateSettings(next: Settings) {
        settings = next
        thresholds = FloatArray(labels.size) { next.threshold(labels[it]) }
    }
    private val brush = Paint(Paint.FILTER_BITMAP_FLAG)
    private var size = if (settings.lowMemory) 320 else 480
    private var square = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888)
    private var pixels = IntArray(size * size)
    private var buffer = ByteBuffer.allocateDirect(12 * size * size).order(ByteOrder.nativeOrder()).asFloatBuffer()

    fun shrink() {
        if (size == 320) return
        size = 320
        square.recycle()
        square = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888)
        // The original pixel array and direct buffer are large enough for the smaller input.
    }

    fun predict(image: Bitmap): List<Box> {
        val w = image.width
        val h = image.height
        val scale = size.toFloat() / max(w, h)
        val dx = (size - w * scale) / 2
        val dy = (size - h * scale) / 2
        val canvas = Canvas(square)
        canvas.drawColor(Color.rgb(128, 128, 128))
        canvas.drawBitmap(image, null, RectF(dx, dy, size - dx, size - dy), brush)
        square.getPixels(pixels, 0, size, 0, 0, size, size)
        val n = size * size
        buffer.clear()
        for (shift in intArrayOf(16, 8, 0)) {
            for (i in 0 until n) buffer.put(((pixels[i] shr shift) and 255) / 255f)
        }
        buffer.flip()
        val shape = longArrayOf(1L, 3L, size.toLong(), size.toLong())
        OnnxTensor.createTensor(env, buffer, shape).use { input ->
            session.run(mapOf(inputName to input)).use { result ->
                @Suppress("UNCHECKED_CAST")
                val raw = (result[0].value as Array<Array<FloatArray>>)[0]
                return decode(raw, labels, w, h, size, thresholds, settings.iou)
            }
        }
    }

    override fun close() {
        square.recycle()
        session.close()
    }
}

internal data class Marks(
    val width: Int, val height: Int, val bounds: RectF?, val eyes: List<List<PointF>>,
    val mouth: List<PointF>, val boxes: List<Box>, val observation: Observation, val warning: String?,
    val belt: Belt = Belt.UNKNOWN
) {
    fun draw(canvas: Canvas, scale: Float, mirror: Boolean = false) {
        val pen = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            style = Paint.Style.STROKE
            strokeWidth = min(max(1.5f, scale), max(1.5f, (bounds?.width() ?: width.toFloat()) * .02f))
            strokeCap = Paint.Cap.ROUND
            strokeJoin = Paint.Join.ROUND
            setShadowLayer(2f, 0f, 1f, Color.BLACK)
        }
        val green = 0xff44e7a3.toInt()
        val red = 0xffff745f.toInt()
        val head = observation.head
        if (bounds != null) {
            val len = min(bounds.width(), bounds.height()) * .16f
            pen.color = Color.WHITE
            pen.strokeWidth *= 1.45f
            for (x in listOf(bounds.left, bounds.right)) for (y in listOf(bounds.top, bounds.bottom)) {
                canvas.drawLine(x, y, if (x == bounds.left) x + len else x - len, y, pen)
                canvas.drawLine(x, y, x, if (y == bounds.top) y + len else y - len, pen)
            }
            pen.strokeWidth /= 1.45f
        }
        fun outline(points: List<PointF>, alert: Boolean) {
            if (points.size < 3) return
            pen.color = if (alert) red else green
            val path = Path()
            path.moveTo(points.first().x, points.first().y)
            points.drop(1).forEach { path.lineTo(it.x, it.y) }
            path.close()
            canvas.drawPath(path, pen)
        }
        for (eye in eyes) outline(eye, head?.eyesClosed == true)
        outline(mouth, head?.yawning == true)
        for (box in boxes) {
            val name = Behavior.entries.find { it.name == box.label }?.title ?: continue
            pen.color = 0xffffb552.toInt()
            canvas.drawRoundRect(box.l, box.t, box.r, box.b, 6f, 6f, pen)
            val title = "$name ${kotlin.math.round(box.conf * 100).toInt()}%"
            val font = Paint(Paint.ANTI_ALIAS_FLAG).apply {
                color = Color.BLACK
                textSize = min(6.5f * scale, width / 16f)
                isFakeBoldText = true
            }
            val pad = font.textSize * .3f
            val span = font.measureText(title) + 2 * pad
            val x = box.l.coerceIn(0f, max(0f, width - span))
            val y = max(0f, box.t - font.textSize - 2 * pad)
            canvas.save()
            if (mirror) canvas.scale(-1f, 1f, x + span / 2, y)
            canvas.drawRoundRect(x, y, x + span, y + font.textSize + 2 * pad,
                pad, pad, Paint().apply { color = pen.color })
            canvas.drawText(title, x + pad, y + pad - font.ascent(), font)
            canvas.restore()
        }
    }
}

/** Both detectors are bundled. No Play Services model download is required. */
internal class Vision(context: Context, @Volatile private var settings: Settings) : AutoCloseable {
    private val detector = runCatching {
        FaceDetection.getClient(FaceDetectorOptions.Builder()
            .setPerformanceMode(FaceDetectorOptions.PERFORMANCE_MODE_FAST)
            .setContourMode(FaceDetectorOptions.CONTOUR_MODE_ALL)
            .setClassificationMode(FaceDetectorOptions.CLASSIFICATION_MODE_ALL)
            .setLandmarkMode(FaceDetectorOptions.LANDMARK_MODE_ALL)
            .build())
    }.onFailure { Log.e("Driver", "Face init", it) }.getOrNull()
    private val yolo = runCatching { Yolo(context, settings) }
        .onFailure { Log.e("Driver", "YOLO init", it) }.getOrNull()

    private fun ratio(points: List<PointF>): Float {
        if (points.size < 4) return Float.NaN
        // Project onto the eye's own vertical axis so a tilted phone does not open the eyes.
        val a = points[0]
        val b = points[points.size / 2]
        val dx = b.x - a.x
        val dy = b.y - a.y
        val length2 = dx * dx + dy * dy
        if (length2 < 1f) return Float.NaN
        val ys = points.map { ((it.y - a.y) * dx - (it.x - a.x) * dy) / length2 }
        return ys.max() - ys.min()
    }

    private fun distance(a: PointF, b: PointF) = hypot(a.x - b.x, a.y - b.y)

    private data class Located(val face: Face, val dx: Int, val dy: Int)

    private fun locate(image: Bitmap, still: Boolean): Located? {
        val client = detector ?: return null
        fun find(tile: Bitmap, x: Int, y: Int): Located? {
            val faces = Tasks.await(client.process(InputImage.fromBitmap(tile, 0)), 20, TimeUnit.SECONDS)
            return faces.maxByOrNull { it.boundingBox.width() * it.boundingBox.height() }?.let { Located(it, x, y) }
        }
        val full = find(image, 0, 0)
        if (!still || full != null) return full
        // A small face in a landscape photo may be lost in the detector's internal resize.
        // Only retry stills. Overlap tiles so a face on a boundary is not split in every crop.
        val size = min(image.width, image.height) * 3 / 5
        if (size < 180) return null
        fun offsets(length: Int): List<Int> {
            val span = length - size
            val n = ((span * 2 + size - 1) / size).coerceIn(1, 5)
            return (0..n).map { it * span / n }.sortedBy { abs(it - span / 2) }
        }
        for (y in offsets(image.height)) for (x in offsets(image.width)) {
            val tile = Bitmap.createBitmap(image, x, y, size, size)
            val match = find(tile, x, y)
            tile.recycle()
            if (match != null) {
                // A partial face on an artificial tile boundary can shift the eyes onto the cheeks.
                val box = match.face.boundingBox
                val margin = max(4, box.height() / 5)
                if ((y > 0 && box.top < margin) || (x > 0 && box.left < margin) ||
                    (y + size < image.height && box.bottom > size - margin) ||
                    (x + size < image.width && box.right > size - margin)) continue
                return match
            }
        }
        return null
    }

    private data class Detection(val taken: Long, val boxes: List<Box>, val valid: Boolean)
    private val objects = Executors.newSingleThreadExecutor()
    private var pending: Future<Detection>? = null
    private var latest: Detection? = null
    private var usable = false
    private var width = 0
    private var height = 0

    fun updateSettings(next: Settings) {
        settings = next
        objects.execute { yolo?.updateSettings(next) }
    }

    private val beltTracker = BeltTracker()

    fun resetLive() {
        beltTracker.reset()
        usable = false
        latest = null
    }

    private fun detect(image: Bitmap, taken: Long): Detection {
        return try {
            val result = yolo?.predict(image)
            if (SystemClock.elapsedRealtime() - taken > 240) yolo?.shrink()
            Detection(taken, result.orEmpty(), result != null)
        } catch (e: Exception) {
            Log.w("Driver", "YOLO detection", e)
            yolo?.shrink()
            Detection(taken, emptyList(), false)
        }
    }

    private fun objectsFor(image: Bitmap, live: Boolean): Detection {
        if (!live) {
            // Still images and recorded video must use the result for this exact frame.
            return objects.submit<Detection> { detect(image, SystemClock.elapsedRealtime()) }.get()
        }
        if (image.width != width || image.height != height) {
            resetLive()
            width = image.width
            height = image.height
        }
        val now = SystemClock.elapsedRealtime()
        pending?.let {
            if (it.isDone) {
                if (usable) latest = it.get()
                pending = null
            }
        }
        if (pending == null && yolo != null) {
            // The analyzer recycles its input. Only one private copy can be in flight.
            val copy = image.copy(Bitmap.Config.ARGB_8888, false)
            usable = true
            pending = objects.submit<Detection> {
                try { detect(copy, now) } finally { copy.recycle() }
            }
        }
        val result = latest ?: return Detection(now, emptyList(), yolo != null)
        return if (now - result.taken <= 350) result else Detection(now, emptyList(), false)
    }

    fun analyze(image: Bitmap, still: Boolean = false, live: Boolean = false,
                time: Long = SystemClock.elapsedRealtime()): Marks {
        var faceOk = detector != null
        val located = try {
            locate(image, still)
        } catch (e: Exception) {
            Log.w("Driver", "Face detection", e)
            faceOk = false
            null
        }
        val face = located?.face
        val dx = located?.dx?.toFloat() ?: 0f
        val dy = located?.dy?.toFloat() ?: 0f
        fun contour(id: Int) = face?.getContour(id)?.points.orEmpty().map { PointF(it.x + dx, it.y + dy) }
        val eyes = listOf(contour(FaceContour.LEFT_EYE), contour(FaceContour.RIGHT_EYE))
        val top = contour(FaceContour.UPPER_LIP_BOTTOM)
        val bottom = contour(FaceContour.LOWER_LIP_TOP)
        val mouth = contour(FaceContour.UPPER_LIP_TOP) + contour(FaceContour.LOWER_LIP_BOTTOM).asReversed()
        val outline = contour(FaceContour.FACE)
        val nose = contour(FaceContour.NOSE_BOTTOM)
        val offset = if (outline.isNotEmpty() && nose.isNotEmpty()) {
            val l = outline.minOf { it.x }
            val t = outline.minOf { it.y }
            val w = outline.maxOf { it.x } - l
            val h = outline.maxOf { it.y } - t
            val tip = nose[nose.size / 2]
            if (w >= 24f && h >= 24f) Offset((tip.x - l) / w - .5f, (tip.y - t) / h) else null
        } else null
        val head = face?.let {
            val probs = listOfNotNull(it.leftEyeOpenProbability, it.rightEyeOpenProbability)
            val closed = if (probs.size == 2 && abs(it.headEulerAngleY) < 20f)
                probs.all { p -> p < .35f } else eyes.all { e -> ratio(e) < settings.ear }
            val mar = if (top.size >= 3 && bottom.size >= 3) {
                val width = distance(top.first(), top.last())
                if (width > 2f) distance(top[top.size / 2], bottom[bottom.size / 2]) / width else Float.NaN
            } else Float.NaN
            Head(closed, mar > settings.mar, it.headEulerAngleY, it.headEulerAngleX,
                (ratio(eyes[0]) + ratio(eyes[1])) / 2, mar, probs.none { p -> p >= .65f }, offset)
        }
        // A phone on an empty seat is not evidence of a driver's behaviour.
        // Avoid spending CPU on object detection until a face is in view.
        if (head == null) resetLive()
        if (head == null && faceOk) {
            return Marks(image.width, image.height, null, emptyList(), emptyList(), emptyList(),
                Observation(null, emptySet()), if (yolo == null) "Chưa chạy được YOLO" else null)
        }
        val result = objectsFor(image, live)
        val boxes = result.boxes
        val yoloOk = result.valid
        val actions = if (head == null) emptySet() else
            boxes.mapNotNull { b -> Behavior.entries.find { it.name == b.label } }.toSet()
        val warning = when {
            !faceOk && !yoloOk -> "Không chạy được nhận diện"
            !faceOk -> "Chưa phân tích được mắt và miệng"
            !yoloOk -> "Chưa chạy được YOLO"
            else -> null
        }
        val bounds = face?.boundingBox?.let { RectF(it).apply { offset(dx, dy) } }
        val belt = if (bounds == null) Belt.UNKNOWN else beltTracker.update(
            time, still, boxes.filter { it.label == "Seatbelt" }.maxOfOrNull { it.conf } ?: 0f
        ) {
            shoulderStripe(image.width, image.height, bounds.centerX(), bounds.bottom,
                bounds.width(), image::getPixel)
        }
        return Marks(image.width, image.height, bounds, eyes, mouth, boxes,
            Observation(head, actions), warning, belt)
    }

    override fun close() {
        detector?.close()
        try {
            objects.submit { yolo?.close() }.get()
        } finally {
            objects.shutdown()
        }
    }
}
