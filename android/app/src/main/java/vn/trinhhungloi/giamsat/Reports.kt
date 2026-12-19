package vn.trinhhungloi.giamsat

import android.app.AlertDialog
import android.content.Intent
import android.graphics.Color
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.View
import android.widget.*
import androidx.activity.ComponentActivity
import androidx.core.content.FileProvider
import androidx.core.widget.doAfterTextChanged
import java.text.Normalizer
import java.text.SimpleDateFormat
import java.util.Calendar
import java.util.Date
import java.util.Locale

internal class Reports(
    private val host: ComponentActivity, private val db: History, private val switch: (Int) -> Unit
) {
    private val date = SimpleDateFormat("HH:mm:ss  ·  dd/MM/yyyy", Locale.forLanguageTag("vi-VN"))
    private fun startOfDay(offset: Int) = Calendar.getInstance().apply {
        add(Calendar.DAY_OF_YEAR, offset)
        set(Calendar.HOUR_OF_DAY, 0)
        set(Calendar.MINUTE, 0)
        set(Calendar.SECOND, 0)
        set(Calendar.MILLISECOND, 0)
    }.timeInMillis

    fun item(parent: LinearLayout, record: Record, refresh: () -> Unit) = with(host) {
        val line = parent.put(row())
        line.pad(0, 9)
        line.background = touch(Color.WHITE)
        line.isFocusable = true
        line.setOnClickListener { detail(record, refresh) }
        line.put(ImageView(this).apply {
            scaleType = ImageView.ScaleType.CENTER_CROP
            background = round(BG, 10)
            clipToOutline = true
            setImageBitmap(db.bitmap(record, thumb = true))
        }, dp(66), dp(52))
        line.gap(12)
        val labels = line.put(col(), 0, WRAP, 1f)
        labels.put(txt(record.kind.title, 15, INK, true))
        labels.gap(5)
        labels.put(txt(date.format(Date(record.at)), 12, MUTED))
        line.put(Symbol(this, Glyph.More, MUTED), dp(18), dp(18))
        parent.put(View(this).apply { setBackgroundColor(BORDER) }, MATCH, dp(1))
        Unit
    }

    fun stats(page: LinearLayout) = with(host) {
        page.gap(6)
        page.put(txt("Thống kê giám sát", 23, INK, true))
        page.gap(14)
        val filters = page.put(row())
        val summary = page.put(col())
        val periods = listOf("Hôm nay" to 1, "7 ngày" to 7, "30 ngày" to 30)
        fun draw(days: Int) {
            filters.removeAllViews()
            summary.removeAllViews()
            periods.forEachIndexed { i, pair ->
                if (i > 0) filters.gap(8)
                filters.put(action(pair.first, days == pair.second) { draw(pair.second) }, 0, WRAP, 1f)
            }
            val events = db.list(startOfDay(1 - days))
            summary.gap(14)
            val totals = summary.put(card()).put(row())
            listOf("Sự kiện" to events.size, "Camera" to events.count { it.source.startsWith("Camera") },
                "Video" to events.count { it.source == "Video" }).forEachIndexed { i, (name, value) ->
                if (i > 0) {
                    totals.put(View(this).apply { setBackgroundColor(BORDER) }, dp(1), dp(42))
                    totals.gap(10)
                }
                val unit = totals.put(col(), 0, WRAP, 1f)
                unit.put(txt(name, 13, MUTED))
                unit.gap(4)
                unit.put(txt(value.toString(), 25, INK, true))
            }
            summary.gap(14)
            val panel = summary.put(card(16))
            panel.put(txt("Sự kiện theo hành vi", 17, INK, true))
            val counts = events.groupingBy { it.kind }.eachCount().toList().sortedByDescending { it.second }
            if (counts.isEmpty()) {
                panel.gap(16)
                panel.put(txt("Không có sự kiện trong thời gian này.", 14, MUTED))
            }
            for ((kind, count) in counts) {
                panel.gap(14)
                val line = panel.put(row())
                line.put(txt(kind.title), 0, WRAP, 1f)
                line.put(txt(count.toString(), 14, PURPLE, true), WRAP)
                panel.gap(5)
                val bar = panel.put(row(), MATCH, dp(8))
                bar.background = round(PALE, 4)
                bar.weightSum = counts.first().second.toFloat()
                bar.put(View(this).apply { background = round(PURPLE, 4) }, 0, MATCH, count.toFloat())
            }
            summary.gap(14)
            val last = summary.put(card())
            last.put(txt("Lịch sử sự kiện", 17, INK, true))
            last.gap(8)
            events.take(5).forEach { item(last, it) { draw(days) } }
            last.put(action("Tra cứu sự kiện") { switch(2) })
        }
        draw(7)
    }

    private fun normalized(s: String) = Normalizer.normalize(s.lowercase(Locale.ROOT), Normalizer.Form.NFD)
        .replace(Regex("\\p{Mn}+"), "").replace('đ', 'd').trim()

    fun search(page: LinearLayout) = with(host) {
        page.gap(6)
        page.put(txt("Tra cứu sự kiện", 23, INK, true))
        page.gap(14)
        val input = page.put(EditText(this).apply {
            hint = "Nhập hành vi, nguồn hoặc ngày…"
            setHintTextColor(MUTED)
            setTextColor(INK)
            textSize = 15f
            background = round(Color.WHITE, 12, BORDER)
            setSingleLine()
            pad(14, 14)
        })
        page.gap(12)
        val filters = page.put(row())
        page.gap(14)
        val list = page.put(card())
        var data = db.list()
        var source = ""
        var limit = 15
        fun draw() {
            list.removeAllViews()
            val query = normalized(input.text.toString())
            val subset = data.filter { r ->
                r.source.startsWith(source) && (query.isBlank() ||
                    normalized("${r.kind.title} ${r.source} ${date.format(Date(r.at))}").contains(query))
            }
            list.put(txt("Kết quả (${subset.size})", 17, INK, true))
            list.gap(8)
            if (subset.isEmpty()) list.put(txt("Không tìm thấy sự kiện phù hợp.", 14, MUTED))
            subset.take(limit).forEach { item(list, it) { data = db.list(); draw() } }
            if (subset.size > limit) list.put(action("Xem thêm") { limit += 15; draw() })
        }
        fun choose(filter: String) {
            source = filter
            limit = 15
            filters.removeAllViews()
            listOf("", "Camera", "Video").forEachIndexed { index, name ->
                if (index > 0) filters.gap(8)
                filters.put(action(name.ifBlank { "Tất cả" }, source == name) { choose(name) }, 0, WRAP, 1f)
            }
            draw()
        }
        input.doAfterTextChanged { limit = 15; draw() }
        choose("")
    }

    private fun detail(record: Record, refresh: () -> Unit) = with(host) {
        val column = col().apply { pad(16) }
        column.put(txt(record.kind.title, 20, INK, true))
        column.gap(6)
        column.put(txt(date.format(Date(record.at)), 14, MUTED))
        column.gap(12)
        val image = column.put(ImageView(this).apply {
            background = round(0xff111323.toInt())
            clipToOutline = true
            scaleType = ImageView.ScaleType.FIT_CENTER
        }, MATCH, dp(244))
        val timeline = column.put(SeekBar(this).apply { max = record.frameCount - 1 })
        val handler = Handler(Looper.getMainLooper())
        val offsets = db.timing(record)
        var playing = false
        var position = record.frameCount - 1
        fun show(i: Int) {
            position = i
            image.setImageBitmap(db.bitmap(record, i))
            timeline.progress = i
        }
        show(position)
        val play = column.put(action("Xem diễn biến") {})
        play.visibility = if (position > 0) View.VISIBLE else View.GONE
        timeline.visibility = play.visibility
        fun stop() {
            handler.removeCallbacksAndMessages(null)
            playing = false
            play.text = "Xem diễn biến"
        }
        fun tick() {
            if (position >= record.frameCount - 1) return stop()
            val delay = (offsets[position + 1] - offsets[position]).coerceIn(70, 1200)
            handler.postDelayed({ show(position + 1); tick() }, delay)
        }
        play.setOnClickListener {
            if (playing) stop() else {
                if (position == record.frameCount - 1) show(0)
                playing = true
                play.text = "Tạm dừng"
                tick()
            }
        }
        timeline.setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
            override fun onProgressChanged(bar: SeekBar, i: Int, user: Boolean) { if (user) show(i) }
            override fun onStartTrackingTouch(bar: SeekBar) = stop()
            override fun onStopTrackingTouch(bar: SeekBar) = Unit
        })
        column.gap(10)
        val duration = String.format(Locale.forLanguageTag("vi-VN"), "%.1f", record.duration / 1000f)
        column.put(txt("${record.source}   ·   Duy trì $duration giây", 14, MUTED))
        column.gap(12)
        column.put(action("Chia sẻ ảnh đang xem", true) {
            stop()
            val uri = FileProvider.getUriForFile(host, "$packageName.evidence", db.file(record, position))
            val share = Intent(Intent.ACTION_SEND).apply {
                type = "image/jpeg"
                putExtra(Intent.EXTRA_STREAM, uri)
                putExtra(Intent.EXTRA_TEXT, "${record.kind.title} • ${date.format(Date(record.at))}")
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            }
            startActivity(Intent.createChooser(share, "Chia sẻ minh chứng"))
        })
        val dialog = AlertDialog.Builder(this).setView(ScrollView(this).apply { addView(column) })
            .setPositiveButton("Đóng", null).setNeutralButton("Xóa", null).create()
        dialog.setOnDismissListener { stop() }
        dialog.show()
        dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener {
            stop()
            AlertDialog.Builder(this).setTitle("Xóa sự kiện này?")
                .setMessage("Ảnh và diễn biến của sự kiện cũng sẽ được xóa khỏi máy.")
                .setNegativeButton("Hủy", null).setPositiveButton("Xóa") { _, _ ->
                    db.remove(record)
                    dialog.dismiss()
                    refresh()
                }.show()
        }
    }
}
