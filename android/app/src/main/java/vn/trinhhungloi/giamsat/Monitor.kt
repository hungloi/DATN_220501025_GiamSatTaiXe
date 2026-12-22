package vn.trinhhungloi.giamsat

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Matrix
import android.hardware.camera2.CameraCaptureSession
import android.hardware.camera2.CaptureRequest
import android.hardware.camera2.TotalCaptureResult
import android.media.MediaMetadataRetriever
import android.net.Uri
import android.os.Build
import android.os.SystemClock
import android.util.Log
import android.util.Size
import android.view.Surface
import androidx.activity.ComponentActivity
import androidx.camera.core.CameraSelector
import androidx.camera.camera2.interop.Camera2Interop
import androidx.camera.camera2.interop.ExperimentalCamera2Interop
import androidx.camera.core.CameraState
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy
import androidx.camera.core.Preview
import androidx.camera.core.resolutionselector.ResolutionSelector
import androidx.camera.core.resolutionselector.ResolutionStrategy
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.core.content.ContextCompat
import androidx.exifinterface.media.ExifInterface
import java.util.concurrent.Executors

internal data class Reading(
    val marks: Marks, val picture: Bitmap?, val mirror: Boolean, val source: String,
    val state: State, val elapsed: Long, val fps: Float, val eventSaved: Boolean,
    val saveError: Boolean, val finished: Boolean, val cameraFps: Float
)

internal class Monitor(
    private val owner: ComponentActivity, private val history: History,
    private val result: (Reading) -> Unit, private val error: (String) -> Unit
) : AutoCloseable {
    private val context = owner.applicationContext
    private val ui = ContextCompat.getMainExecutor(owner)
    private val worker = Executors.newSingleThreadExecutor()
    private val telegram = TelegramNotifier()
    @Volatile private var settings = Settings.load(context)
    private var tracker = Tracker(settings.limits)
    private val replay = Replay(settings.lowMemory)
    private var vision: Vision? = null
    private var camera: ProcessCameraProvider? = null
    private var cameraState: androidx.lifecycle.LiveData<CameraState>? = null
    @Volatile private var generation = 0
    private var since = 0L
    private var lastFrame = 0L
    private var analysisRate = FrameRate()
    @Volatile private var cameraFps = 0f

    private fun load() = vision ?: Vision(context, settings).also { vision = it }

    fun currentSettings(): Settings = settings

    fun updateSettings(next: Settings) {
        settings = next
        worker.execute {
            tracker = Tracker(next.limits)
            vision?.updateSettings(next)
        }
    }

    fun warmUp() {
        worker.execute { runCatching { load() }.onFailure { Log.e("Driver", "Init", it) } }
    }

    fun stop() {
        ++generation
        cameraFps = 0f
        cameraState?.removeObservers(owner)
        cameraState = null
        camera?.unbindAll()
        worker.execute {
            tracker.reset()
            replay.reset()
            vision?.resetLive()
            since = 0
            lastFrame = 0
            analysisRate = FrameRate()
        }
    }

    private fun fail(id: Int, reason: String, cause: Throwable? = null) {
        if (cause != null) Log.w("Driver", reason, cause)
        ui.execute {
            if (id == generation) {
                stop()
                error(reason)
            }
        }
    }

    @androidx.annotation.OptIn(ExperimentalCamera2Interop::class)
    fun start(view: PreviewView, front: Boolean) {
        stop()
        val id = generation
        val future = ProcessCameraProvider.getInstance(owner)
        future.addListener({
            if (id != generation) return@addListener
            try {
                val provider = future.get()
                camera = provider
                val preferred = if (front) CameraSelector.DEFAULT_FRONT_CAMERA else CameraSelector.DEFAULT_BACK_CAMERA
                val mirror = if (provider.hasCamera(preferred)) front else !front
                val selector = if (mirror) CameraSelector.DEFAULT_FRONT_CAMERA else CameraSelector.DEFAULT_BACK_CAMERA
                if (!provider.hasCamera(selector)) return@addListener fail(id, "Không tìm thấy camera. Bạn có thể mở tệp.")
                val res = ResolutionSelector.Builder().setResolutionStrategy(ResolutionStrategy(
                    Size(640, 480), ResolutionStrategy.FALLBACK_RULE_CLOSEST_HIGHER_THEN_LOWER)).build()
                val rotation = view.display?.rotation ?: Surface.ROTATION_0
                val builder = Preview.Builder().setTargetRotation(rotation).setResolutionSelector(res)
                val info = selector.filter(provider.availableCameraInfos).first()
                val target = info.supportedFrameRateRanges.filter { it.upper == 30 }
                    .maxByOrNull { it.lower }
                if (target != null) builder.setTargetFrameRate(target)
                Camera2Interop.Extender(builder).setSessionCaptureCallback(object : CameraCaptureSession.CaptureCallback() {
                    private val rate = FrameRate()
                    override fun onCaptureCompleted(session: CameraCaptureSession, request: CaptureRequest,
                                                    result: TotalCaptureResult) {
                        if (id == generation) cameraFps = rate.tick(SystemClock.elapsedRealtime())
                    }
                })
                val preview = builder.build()
                preview.setSurfaceProvider(view.surfaceProvider)
                val scan = ImageAnalysis.Builder().setTargetRotation(rotation).setResolutionSelector(res)
                    .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST).build()
                scan.setAnalyzer(worker) { image -> handleCamera(image, id, mirror) }
                val bound = provider.bindToLifecycle(owner, selector, preview, scan)
                cameraState = bound.cameraInfo.cameraState
                cameraState?.observe(owner) { state ->
                    if (id == generation && state.error != null) fail(id, "Camera đang bận hoặc bị chặn. Hãy thử lại.")
                }
            } catch (e: Exception) {
                fail(id, "Không mở được camera. Hãy thử camera khác hoặc chọn tệp.", e)
            }
        }, ui)
    }

    private fun handleCamera(proxy: ImageProxy, id: Int, mirror: Boolean) {
        try {
            val now = SystemClock.elapsedRealtime()
            if (id != generation) return
            val original = proxy.toBitmap()
            val angle = proxy.imageInfo.rotationDegrees.toFloat()
            val frame = if (angle == 0f) original else Bitmap.createBitmap(original, 0, 0,
                original.width, original.height, Matrix().apply { postRotate(angle) }, true)
            if (frame !== original) original.recycle()
            try {
                analyze(frame, id, if (mirror) "Camera trước" else "Camera sau", mirror, now)
            } finally {
                frame.recycle()
            }
        } catch (e: Exception) {
            fail(id, "Không xử lý được hình ảnh từ camera.", e)
        } finally {
            proxy.close()
        }
    }

    private fun analyze(frame: Bitmap, id: Int, source: String, mirror: Boolean, time: Long,
                        file: Boolean = false, photo: Boolean = false, finished: Boolean = false) {
        val raw = load().analyze(frame, still = photo, live = !file, time = time)
        if (generation != id) return
        if (since == 0L && !file) since = time
        val fps = analysisRate.tick(SystemClock.elapsedRealtime())
        lastFrame = time
        val state = tracker.update(raw.observation, time, continuous = !photo)
        // The preview and saved overlays must follow the same filtered signals.
        val marks = raw.copy(observation = raw.observation.copy(head = raw.observation.head?.copy(
            eyesClosed = Behavior.EyesClosed in state.signals,
            yawning = Behavior.Yawning in state.signals
        )))
        var saved = false
        var failed = false
        if (!photo) {
            val frames = replay.sample(frame, marks, mirror, time, state.confirmed.isNotEmpty())
            for (event in state.confirmed) {
                if (generation != id) return
                try {
                    val record = history.save(event, source, frames)
                    saved = true
                    val activeSettings = settings
                    val allowSource = source != "Video" || activeSettings.telegramForVideos
                    if (allowSource && activeSettings.telegramConfigured) {
                        telegram.sendEventAsync(
                            activeSettings.telegramToken,
                            activeSettings.telegramChatId,
                            event,
                            source,
                            record.at,
                            history.file(record),
                        )
                    }
                } catch (e: Exception) {
                    Log.e("Driver", "Save evidence", e)
                    failed = true
                }
            }
        }
        val reading = Reading(marks, if (file) frame else null, mirror, source, state, time - since,
            fps, saved, failed, finished || photo, cameraFps)
        ui.execute { if (generation == id) result(reading) }
    }

    fun open(uri: Uri) {
        stop()
        val id = generation
        worker.execute {
            if (id != generation) return@execute
            try {
                val type = context.contentResolver.getType(uri).orEmpty()
                if (type.startsWith("video/")) video(uri, id) else {
                    val frame = readImage(uri)
                    analyze(frame, id, "Ảnh", false, 0, file = true, photo = true)
                }
            } catch (e: Exception) {
                fail(id, "Tệp bị lỗi hoặc định dạng chưa được hỗ trợ.", e)
            }
        }
    }

    private fun readImage(uri: Uri): Bitmap {
        val resolver = context.contentResolver
        val opts = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        resolver.openInputStream(uri)!!.use { BitmapFactory.decodeStream(it, null, opts) }
        require(opts.outWidth > 0 && opts.outHeight > 0)
        while (maxOf(opts.outWidth, opts.outHeight) / opts.inSampleSize.coerceAtLeast(1) > 1280) {
            opts.inSampleSize = opts.inSampleSize.coerceAtLeast(1) * 2
        }
        opts.inJustDecodeBounds = false
        val src = resolver.openInputStream(uri)!!.use { BitmapFactory.decodeStream(it, null, opts) }!!
        val exif = runCatching { resolver.openInputStream(uri)!!.use { ExifInterface(it) } }.getOrNull()
        val transform = Matrix().apply {
            if (exif?.isFlipped == true) postScale(-1f, 1f)
            postRotate((exif?.rotationDegrees ?: 0).toFloat())
        }
        return Bitmap.createBitmap(src, 0, 0, src.width, src.height, transform, true)
    }

    private fun video(uri: Uri, id: Int) {
        val reader = MediaMetadataRetriever()
        try {
            reader.setDataSource(context, uri)
            val length = reader.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull() ?: 0
            require(length > 0)
            val start = SystemClock.elapsedRealtime()
            val step = if (settings.lowMemory) 350L else 220L
            var position = 0L
            while (generation == id && position < length) {
                val frame = if (Build.VERSION.SDK_INT >= 27)
                    reader.getScaledFrameAtTime(position * 1000, MediaMetadataRetriever.OPTION_CLOSEST, 720, 720)
                else reader.getFrameAtTime(position * 1000, MediaMetadataRetriever.OPTION_CLOSEST)
                requireNotNull(frame)
                val scale = minOf(1f, 720f / maxOf(frame.width, frame.height))
                val small = if (scale >= 1f) frame else Bitmap.createScaledBitmap(frame,
                    (frame.width * scale).toInt(), (frame.height * scale).toInt(), true)
                if (small !== frame) frame.recycle()
                analyze(small, id, "Video", false, position, file = true, finished = position + step >= length)
                position += step
                val wait = start + position - SystemClock.elapsedRealtime()
                if (wait > 0) SystemClock.sleep(wait)
            }
        } finally {
            reader.release()
        }
    }

    override fun close() {
        stop()
        worker.execute {
            vision?.close()
            telegram.close()
            history.close()
        }
        worker.shutdown()
    }
}
