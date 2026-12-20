package vn.trinhhungloi.giamsat

import android.Manifest
import android.content.pm.PackageManager
import android.content.res.Configuration
import android.graphics.Color
import android.media.MediaPlayer
import android.net.Uri
import android.os.*
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.widget.*
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.enableEdgeToEdge
import androidx.camera.view.PreviewView
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import java.util.Locale

class MainActivity : ComponentActivity() {
    private lateinit var history: History
    private lateinit var monitor: Monitor
    private lateinit var reports: Reports
    private lateinit var settingsScreen: SettingsScreen
    private lateinit var body: LinearLayout
    private val nav = mutableListOf<LinearLayout>()
    private lateinit var preview: PreviewView
    private lateinit var picture: ImageView
    private lateinit var overlay: Overlay
    private lateinit var badge: TextView
    private lateinit var metrics: TextView
    private lateinit var technical: TextView
    private lateinit var status: TextView
    private lateinit var message: TextView
    private lateinit var playback: TextView
    private lateinit var recent: LinearLayout
    private lateinit var swap: LinearLayout
    private val prefs by lazy { getSharedPreferences("monitor", MODE_PRIVATE) }
    private var front = true
    private var sound = true
    private var player: MediaPlayer? = null
    private var active = false
    private var visible = false
    private var tab = -1
    private var resumeTab = 0
    private var paused = false
    private var selected: Uri? = null
    private var askOnce = true
    private var lastAlarm = 0L
    private val handler = Handler(Looper.getMainLooper())
    private val permission = registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (tab == 0 && !granted) showError("Hãy cấp quyền camera hoặc chọn ảnh, video trên máy.")
        if (granted && tab == 0 && visible) begin()
    }
    private val picker = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) {
            selected = uri
            paused = false
            if (tab == 0 && visible) begin()
        } else if (visible && tab == 0 && !paused) begin()
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val state = savedInstanceState
        enableEdgeToEdge()
        front = prefs.getBoolean("front", true)
        sound = prefs.getBoolean("sound", true)
        history = History(this)
        reports = Reports(this, history) { switch(it) }
        monitor = Monitor(this, history, ::render, ::showError)
        settingsScreen = SettingsScreen(this, monitor)
        resumeTab = state?.getInt("tab")?.coerceIn(0, 3) ?: 0
        paused = state?.getBoolean("paused") ?: false
        askOnce = state == null
        val root = col()
        root.setBackgroundColor(BG)
        ViewCompat.setOnApplyWindowInsetsListener(root) { view, insets ->
            val safe = insets.getInsets(WindowInsetsCompat.Type.systemBars() or
                WindowInsetsCompat.Type.displayCutout() or WindowInsetsCompat.Type.ime())
            view.setPadding(safe.left, safe.top, safe.right, safe.bottom)
            insets
        }
        val intro = root.put(col(), MATCH, 0, 1f)
        intro.gravity = Gravity.CENTER
        intro.setBackgroundColor(Color.BLACK)
        intro.put(ImageView(this).apply {
            adjustViewBounds = true
            scaleType = ImageView.ScaleType.FIT_CENTER
            contentDescription = "Giám sát tài xế • Trịnh Hưng Lợi"
            setImageResource(R.drawable.driver_icon)
        }, MATCH, minOf(dp(320), resources.displayMetrics.heightPixels / 2))
        intro.put(ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply {
            isIndeterminate = true
            indeterminateTintList = android.content.res.ColorStateList.valueOf(0xff32deff.toInt())
        }, dp(180), dp(18))
        setContentView(root)
        monitor.warmUp()
        handler.postDelayed({
            root.removeAllViews()
            header(root)
            body = root.put(col(), MATCH, 0, 1f)
            navigation(root)
            switch(resumeTab)
        }, if (state == null) 1200 else 0)
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                when {
                    tab > 0 -> switch(0)
                    tab == 0 && selected != null -> camera()
                    else -> finish()
                }
            }
        })
    }

    private fun header(root: LinearLayout) {
        val bar = root.put(row())
        bar.setBackgroundColor(Color.WHITE)
        bar.pad(16, 10)
        bar.put(ImageView(this).apply { setImageResource(R.drawable.driver_icon) }, dp(34), dp(34))
        bar.gap(10)
        bar.put(txt("Giám sát tài xế", 19, INK, true), 0, WRAP, 1f)
        bar.put(TextClock(this).apply {
            format12Hour = "HH:mm:ss"
            format24Hour = "HH:mm:ss"
            textSize = 15f
            setTextColor(MUTED)
        }, WRAP)
    }

    private fun navigation(root: LinearLayout) {
        val strip = root.put(row())
        strip.setBackgroundColor(Color.WHITE)
        strip.pad(8, 5)
        listOf("Giám sát" to Glyph.Camera, "Thống kê" to Glyph.Stats, "Tra cứu" to Glyph.Search, "Cài đặt" to Glyph.Settings)
            .forEachIndexed { i, (title, icon) ->
                val button = strip.put(col(), 0, WRAP, 1f)
                button.gravity = Gravity.CENTER
                button.pad(2, 6)
                button.put(Symbol(this, icon, MUTED), dp(23), dp(23))
                button.gap(3)
                button.put(txt(title, 12, MUTED, true), WRAP)
                button.contentDescription = title
                button.isFocusable = true
                button.setOnClickListener { if (tab != i) switch(i) }
                nav.add(button)
            }
    }

    private fun switch(index: Int) {
        end()
        tab = index
        selected = null
        nav.forEachIndexed { i, button ->
            val color = if (i == index) PURPLE else MUTED
            button.isSelected = i == index
            button.background = touch(if (i == index) PALE else Color.WHITE)
            (button.getChildAt(0) as Symbol).apply { ink = color; invalidate() }
            (button.getChildAt(2) as TextView).setTextColor(color)
        }
        body.removeAllViews()
        val scroll = body.put(ScrollView(this).apply { isFillViewport = true }, MATCH, 0, 1f)
        val page = col().apply { pad(14, 12) }
        scroll.addView(page, FrameLayout.LayoutParams(MATCH, WRAP))
        when (index) {
            0 -> monitorPage(page)
            1 -> reports.stats(page)
            2 -> reports.search(page)
            3 -> settingsScreen.render(page)
        }
    }

    private fun monitorPage(page: LinearLayout) {
        val landscape = resources.configuration.orientation == Configuration.ORIENTATION_LANDSCAPE
        val wide = resources.configuration.screenWidthDp >= 620
        val split = landscape || wide
        val content = if (split) page.put(row().apply { gravity = Gravity.TOP }) else page
        val left = if (split) content.put(col(), 0, WRAP, 1.25f) else page
        if (split) content.gap(14)
        val right = if (split) content.put(col(), 0, WRAP, 1f) else page
        val title = left.put(row())
        title.put(txt("Camera tài xế", 19, INK, true), 0, WRAP, 1f)
        title.put(Switch(this).apply {
            text = "Âm báo  "
            textSize = 13f
            isChecked = sound
            minHeight = dp(42)
            setOnCheckedChangeListener { _, enabled ->
                sound = enabled
                prefs.edit().putBoolean("sound", enabled).apply()
                if (!enabled) player?.pause()
            }
        }, WRAP)
        left.gap(6)
        val cameraCard = left.put(card(0))
        val frame = FrameLayout(this).apply {
            background = round(0xff101324.toInt(), 16)
            clipToOutline = true
        }
        val height = if (landscape) dp(228) else
            (resources.displayMetrics.heightPixels * .455f).toInt().coerceIn(dp(232), dp(500))
        cameraCard.put(frame, MATCH, height)
        preview = PreviewView(this).apply {
            implementationMode = PreviewView.ImplementationMode.COMPATIBLE
            scaleType = PreviewView.ScaleType.FIT_CENTER
        }
        frame.addView(preview, MATCH, MATCH)
        picture = ImageView(this).apply { scaleType = ImageView.ScaleType.FIT_CENTER }
        frame.addView(picture, MATCH, MATCH)
        overlay = Overlay(this)
        frame.addView(overlay, MATCH, MATCH)
        fun place(v: View, at: Int, size: Int = WRAP) {
            frame.addView(v, FrameLayout.LayoutParams(size, size, at).apply { setMargins(dp(10), dp(10), dp(10), dp(10)) })
        }
        fun tag(value: String) = txt(value, 12, Color.WHITE, true).apply {
            pad(10, 6)
            background = round(0x9a0c1125.toInt(), 9)
        }
        badge = tag("Đang nạp…")
        metrics = tag("00:00")
        place(badge, Gravity.TOP or Gravity.START)
        place(metrics, Gravity.BOTTOM or Gravity.START)
        swap = iconButton(Glyph.Swap, "Đổi camera") {
            front = !front
            prefs.edit().putBoolean("front", front).apply()
            camera()
        }
        place(swap, Gravity.BOTTOM or Gravity.END, dp(46))
        val line = cameraCard.put(col())
        line.pad(14, 12)
        status = line.put(txt("Đang khởi động…", 17, INK, true))
        line.gap(5)
        message = line.put(txt("Trịnh Hưng Lợi", 13, MUTED))
        technical = line.put(txt("", 13, MUTED))
        technical.visibility = View.GONE
        val toggle = tag("Thông số")
        fun updateDetails() {
            val on = prefs.getBoolean("details", false)
            toggle.text = if (on) "Ẩn thông số" else "Thông số"
            technical.visibility = if (on) View.VISIBLE else View.GONE
        }
        toggle.setOnClickListener {
            prefs.edit().putBoolean("details", !prefs.getBoolean("details", false)).apply()
            updateDetails()
        }
        place(toggle, Gravity.TOP or Gravity.END)
        updateDetails()
        left.gap(12)
        val controls = left.put(row())
        playback = controls.put(action("Tạm dừng") {
            when {
                selected != null -> camera()
                active -> { paused = true; end(); resting() }
                else -> { paused = false; askOnce = true; begin() }
            }
        }, 0, WRAP, 1f)
        controls.gap(10)
        controls.put(action("Mở ảnh / video", true) {
            end()
            picker.launch(arrayOf("image/*", "video/*"))
        }, 0, WRAP, 1.15f)
        if (!split) right.gap(16)
        recent = right.put(card())
        refreshRecent()
        if (paused) resting() else if (visible) begin()
    }

    private fun refreshRecent() {
        recent.removeAllViews()
        val title = recent.put(row())
        title.put(txt("Sự kiện gần đây", 17, INK, true), 0, WRAP, 1f)
        title.put(txt("Xem tất cả  →", 13, PURPLE, true).apply {
            minHeight = dp(36)
            setOnClickListener { switch(2) }
        }, WRAP)
        val data = history.list(limit = 4)
        if (data.isEmpty()) {
            recent.gap(7)
            recent.put(txt("Chưa có cảnh báo. Ảnh và diễn biến sự kiện sẽ được lưu trên máy.", 14, MUTED))
        }
        data.forEach { reports.item(recent, it) { refreshRecent() } }
    }

    private fun camera() {
        end()
        selected = null
        askOnce = true
        paused = false
        begin()
    }
    private fun begin() {
        if (tab != 0 || !visible || paused || active) return
        active = true
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        technical.text = ""
        overlay.marks = null
        overlay.invalidate()
        picture.setImageDrawable(null)
        val file = selected
        preview.visibility = if (file == null) View.VISIBLE else View.INVISIBLE
        swap.visibility = if (file == null) View.VISIBLE else View.GONE
        playback.text = if (file == null) "Tạm dừng" else "Về camera"
        status.text = if (file == null) "Đang mở camera…" else "Đang phân tích…"
        status.setTextColor(INK)
        message.text = "Đang nạp mô hình nhận diện"
        badge.text = "Đang nạp…"
        metrics.text = "00:00"
        if (file != null) {
            monitor.open(file)
        } else if (checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) {
            monitor.start(preview, front)
        } else {
            end()
            if (askOnce) {
                askOnce = false
                permission.launch(Manifest.permission.CAMERA)
            } else showError("Cần quyền camera. Bạn có thể cấp trong Cài đặt hoặc mở một tệp.")
        }
    }
    private fun end() {
        if (active) monitor.stop()
        active = false
        player?.pause()
        window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
    }
    private fun resting() {
        preview.visibility = View.INVISIBLE
        technical.text = ""
        overlay.marks = null
        overlay.invalidate()
        badge.text = "Đã dừng"
        metrics.text = "–"
        status.text = "Đã tạm dừng"
        status.setTextColor(MUTED)
        message.text = "Camera đang tắt"
        playback.text = "Tiếp tục"
    }

    private fun showError(reason: String) {
        end()
        resting()
        status.text = "Chưa thể giám sát"
        status.setTextColor(CAUTION)
        message.text = reason
        playback.text = if (selected != null) "Về camera" else "Thử lại"
    }

    private fun render(r: Reading) {
        if (!active || tab != 0) return
        overlay.marks = r.marks
        overlay.mirror = r.mirror
        overlay.invalidate()
        if (r.picture != null) picture.setImageBitmap(r.picture)
        val live = r.picture == null
        badge.text = when {
            live -> "●  Trực tiếp"
            r.finished -> "Đã phân tích"
            else -> "Đang phân tích"
        }
        if (live) front = r.mirror
        val secs = r.elapsed / 1000
        val duration = String.format(Locale.ROOT, "%02d:%02d", secs / 60, secs % 60)
        fun rate(f: Float) = if (f > 0) kotlin.math.round(f).toInt().toString() else "–"
        metrics.text = if (live) "$duration  ·  Cam ${rate(r.cameraFps)} FPS  ·  Mặt ${rate(r.fps)}/s"
            else if (r.source == "Ảnh") "Ảnh" else duration
        val signal = r.state.signals.firstOrNull()
        val head = r.marks.observation.head
        fun ratio(v: Float) = if (v.isFinite()) String.format(Locale.ROOT, "%.2f", v) else "—"
        technical.text = if (head == null) "" else
            "EAR ${ratio(head.ear)}   MAR ${ratio(head.mar)}   Yaw ${head.yaw.toInt()}°   Pitch ${head.pitch.toInt()}°"
        status.text = when {
            signal == Behavior.EyesClosed -> "Dấu hiệu nhắm mắt"
            signal == Behavior.HeadTurn -> "Quay hoặc cúi đầu"
            signal != null -> signal.title
            r.marks.warning != null -> r.marks.warning
            head == null -> "Chưa thấy khuôn mặt"
            else -> "Chưa phát hiện bất thường"
        }
        status.setTextColor(when {
            signal != null || r.marks.warning != null -> CAUTION
            head == null -> MUTED
            else -> GOOD
        })
        val info = when {
            r.saveError -> "Không lưu được minh chứng"
            r.marks.warning != null -> "Nhận diện bị giới hạn"
            head == null -> "Đưa khuôn mặt vào khung hình"
            r.marks.boxes.any { it.label == "Seatbelt" } -> "Đã thấy dây an toàn"
            else -> "Đang theo dõi mắt và miệng"
        }
        message.text = "${r.source}  ·  $info"
        if (r.eventSaved) refreshRecent()
        if (live && r.state.confirmed.isNotEmpty() && sound) alert()
        if (r.finished) window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
    }

    @Suppress("DEPRECATION")
    private fun alert() {
        val time = SystemClock.elapsedRealtime()
        if (time - lastAlarm < 2500L) return
        lastAlarm = time
        runCatching {
            val audio = player ?: MediaPlayer().also { p ->
                assets.openFd("alert.mp3").use { p.setDataSource(it.fileDescriptor, it.startOffset, it.length) }
                p.prepare()
                player = p
            }
            audio.seekTo(0)
            audio.start()
        }
        runCatching { getSystemService(Vibrator::class.java).vibrate(350L) }
    }

    override fun onResume() {
        super.onResume()
        visible = true
        if (tab == 0 && !paused) begin()
    }
    override fun onPause() {
        visible = false
        end()
        super.onPause()
    }
    override fun onSaveInstanceState(outState: Bundle) {
        outState.putInt("tab", tab)
        outState.putBoolean("paused", paused)
        super.onSaveInstanceState(outState)
    }
    override fun onDestroy() {
        handler.removeCallbacksAndMessages(null)
        player?.release()
        monitor.close()
        super.onDestroy()
    }
}
