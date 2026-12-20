package vn.trinhhungloi.giamsat

import android.text.InputType
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.Switch
import android.widget.TextView
import androidx.activity.ComponentActivity
import org.json.JSONObject
import java.util.Locale

internal class SettingsScreen(
    private val host: ComponentActivity,
    private val monitor: Monitor,
) {
    private fun input(value: String, integerOnly: Boolean = false, numeric: Boolean = false, password: Boolean = false, hintText: String = ""): EditText =
        with(host) {
            EditText(this).apply {
                setText(value)
                hint = hintText
                setHintTextColor(MUTED)
                setTextColor(INK)
                textSize = 14f
                background = round(BG, 10, BORDER)
                pad(12, 10)
                minHeight = dp(44)
                inputType = when {
                    password -> InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
                    integerOnly -> InputType.TYPE_CLASS_NUMBER
                    numeric -> InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_FLAG_DECIMAL
                    else -> InputType.TYPE_CLASS_TEXT
                }
            }
        }

    private fun fmt(v: Double): String = if (v == v.toLong().toDouble()) v.toLong().toString()
        else String.format(Locale.ROOT, "%.3f", v).trimEnd('0').trimEnd('.')

    private fun field(parent: LinearLayout, caption: String, edit: EditText) = with(host) {
        parent.gap(10)
        parent.put(txt(caption, 13, MUTED, true))
        parent.gap(4)
        parent.put(edit)
    }

    fun render(page: LinearLayout) = with(host) {
        val current = monitor.currentSettings()
        val cfg = JSONObject(current.cfg.toString())

        page.gap(6)
        page.put(txt("Cài đặt hệ thống", 23, INK, true))
        page.gap(6)
        val feedback = page.put(txt("", 13, MUTED))

        page.gap(12)
        val tgCard = page.put(card(16))
        val tgHeader = tgCard.put(row())
        tgHeader.put(txt("Thông báo Telegram API", 17, INK, true), 0, WRAP, 1f)
        val tgStatus = tgHeader.put(
            txt(
                if (current.telegramConfigured) "● Đã cấu hình" else "○ Chưa cấu hình",
                12,
                if (current.telegramConfigured) GOOD else MUTED,
                true,
            ),
            WRAP,
        )

        val tokenEdit = input(current.telegramToken, password = true, hintText = "Ví dụ: 123456789:AA...")
        var tokenVisible = false
        tgCard.gap(10)
        tgCard.put(txt("Bot Token", 13, MUTED, true))
        tgCard.gap(4)
        val tokenRow = tgCard.put(row())
        tokenRow.put(tokenEdit, 0, WRAP, 1f)
        tokenRow.gap(8)
        lateinit var toggleBtn: TextView
        toggleBtn = action("Hiện") {
            tokenVisible = !tokenVisible
            val pos = tokenEdit.selectionEnd
            tokenEdit.inputType = if (tokenVisible) {
                InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD
            } else {
                InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
            }
            if (pos >= 0) tokenEdit.setSelection(pos.coerceAtMost(tokenEdit.text.length))
            toggleBtn.text = if (tokenVisible) "Ẩn" else "Hiện"
        }
        tokenRow.put(toggleBtn, dp(72))

        val chatEdit = input(current.telegramChatId, hintText = "Ví dụ: 123456789 hoặc -100...")
        field(tgCard, "Chat ID", chatEdit)

        tgCard.gap(10)
        val videoSwitch = Switch(this).apply {
            text = "Gửi Telegram khi phân tích video"
            textSize = 14f
            setTextColor(INK)
            isChecked = current.telegramForVideos
            minHeight = dp(42)
        }
        tgCard.put(videoSwitch)

        tgCard.gap(6)
        tgCard.put(txt("Thông tin Bot Token chỉ lưu cục bộ trên máy này.", 12, MUTED))

        page.gap(14)
        val detectCard = page.put(card(16))
        detectCard.put(txt("Ngưỡng nhận diện chung", 17, INK, true))
        val confEdit = input(fmt(cfg.getDouble("confidence")), numeric = true)
        val iouEdit = input(fmt(cfg.getDouble("iou")), numeric = true)
        val earEdit = input(fmt(cfg.getDouble("ear")), numeric = true)
        val marEdit = input(fmt(cfg.getDouble("mar")), numeric = true)
        field(detectCard, "Độ tin cậy chung (confidence, 0–1)", confEdit)
        field(detectCard, "Ngưỡng chồng lặp (IoU, 0–1)", iouEdit)
        field(detectCard, "EAR nhắm mắt (0–2)", earEdit)
        field(detectCard, "MAR ngáp (0–2)", marEdit)

        page.gap(14)
        val poseCard = page.put(card(16))
        poseCard.put(txt("Góc đầu & thời gian", 17, INK, true))
        val yawEdit = input(fmt(cfg.getDouble("yaw")), numeric = true)
        val pitchEdit = input(fmt(cfg.getDouble("pitch")), numeric = true)
        val attYawEdit = input(fmt(cfg.getDouble("attention_yaw")), numeric = true)
        val attPitchEdit = input(fmt(cfg.getDouble("attention_pitch")), numeric = true)
        val windowEdit = input(fmt(cfg.getDouble("head_turn_window")), numeric = true)
        val countEdit = input(cfg.getInt("head_turn_count").toString(), integerOnly = true)
        val releaseEdit = input(fmt(cfg.getDouble("release_seconds")), numeric = true)
        field(poseCard, "Góc quay đầu yaw (°)", yawEdit)
        field(poseCard, "Góc cúi đầu pitch (°)", pitchEdit)
        field(poseCard, "Yaw mất chú ý (°)", attYawEdit)
        field(poseCard, "Pitch mất chú ý (°)", attPitchEdit)
        field(poseCard, "Cửa sổ quay đầu (giây)", windowEdit)
        field(poseCard, "Số lần quay đầu (≥ 2)", countEdit)
        field(poseCard, "Giữ trạng thái (release_seconds)", releaseEdit)

        page.gap(14)
        val confirmCard = page.put(card(16))
        confirmCard.put(txt("Thời gian xác nhận từng hành vi (giây)", 17, INK, true))
        val confirmObj = cfg.getJSONObject("confirm_seconds")
        val confirmEdits = linkedMapOf<Behavior, EditText>()
        for (kind in Behavior.entries) {
            val edit = input(fmt(confirmObj.getDouble(kind.name)), numeric = true)
            confirmEdits[kind] = edit
            field(confirmCard, kind.title, edit)
        }

        fun loadJson(source: JSONObject) {
            confEdit.setText(fmt(source.getDouble("confidence")))
            iouEdit.setText(fmt(source.getDouble("iou")))
            earEdit.setText(fmt(source.getDouble("ear")))
            marEdit.setText(fmt(source.getDouble("mar")))
            yawEdit.setText(fmt(source.getDouble("yaw")))
            pitchEdit.setText(fmt(source.getDouble("pitch")))
            attYawEdit.setText(fmt(source.getDouble("attention_yaw")))
            attPitchEdit.setText(fmt(source.getDouble("attention_pitch")))
            windowEdit.setText(fmt(source.getDouble("head_turn_window")))
            countEdit.setText(source.getInt("head_turn_count").toString())
            releaseEdit.setText(fmt(source.getDouble("release_seconds")))
            videoSwitch.isChecked = source.optBoolean("telegram_for_videos", false)
            val srcConfirm = source.getJSONObject("confirm_seconds")
            for ((kind, edit) in confirmEdits) {
                edit.setText(fmt(srcConfirm.getDouble(kind.name)))
            }
        }

        fun parseDouble(edit: EditText, name: String, low: Double, high: Double, strictLow: Boolean = true): Double {
            val value = edit.text.toString().trim().replace(',', '.').toDoubleOrNull()
                ?: throw IllegalArgumentException("$name không hợp lệ.")
            val okLow = if (strictLow) value > low else value >= low
            if (!okLow || value > high) {
                val left = if (strictLow) "(" else "["
                throw IllegalArgumentException("$name phải nằm trong khoảng $left$low, $high].")
            }
            return value
        }

        page.gap(16)
        val actions = page.put(row())
        actions.put(action("Mặc định") {
            loadJson(Settings.defaults(this))
            feedback.text = "Đã nạp thông số mặc định. Nhấn Lưu để áp dụng."
            feedback.setTextColor(MUTED)
        }, 0, WRAP, 1f)
        actions.gap(10)
        actions.put(action("Lưu cài đặt", true) {
            try {
                val updated = JSONObject(cfg.toString())
                updated.put("confidence", parseDouble(confEdit, "Độ tin cậy chung", 0.0, 1.0))
                updated.put("iou", parseDouble(iouEdit, "IoU", 0.0, 1.0))
                updated.put("ear", parseDouble(earEdit, "EAR", 0.0, 2.0))
                updated.put("mar", parseDouble(marEdit, "MAR", 0.0, 2.0))
                updated.put("yaw", parseDouble(yawEdit, "Yaw", 0.0, 90.0))
                updated.put("pitch", parseDouble(pitchEdit, "Pitch", 0.0, 90.0))
                updated.put("attention_yaw", parseDouble(attYawEdit, "Yaw mất chú ý", 0.0, 90.0))
                updated.put("attention_pitch", parseDouble(attPitchEdit, "Pitch mất chú ý", 0.0, 90.0))
                updated.put("head_turn_window", parseDouble(windowEdit, "Cửa sổ quay đầu", 0.0, 60.0))
                val turnCount = countEdit.text.toString().trim().toIntOrNull()
                    ?: throw IllegalArgumentException("Số lần quay đầu không hợp lệ.")
                if (turnCount < 2) throw IllegalArgumentException("Số lần quay đầu phải từ 2 trở lên.")
                updated.put("head_turn_count", turnCount)
                updated.put("release_seconds", parseDouble(releaseEdit, "Giữ trạng thái", 0.0, 10.0, strictLow = false))
                val updatedConfirm = JSONObject(updated.getJSONObject("confirm_seconds").toString())
                for ((kind, edit) in confirmEdits) {
                    updatedConfirm.put(kind.name, parseDouble(edit, kind.title, 0.0, 30.0, strictLow = false))
                }
                updated.put("confirm_seconds", updatedConfirm)

                val saved = Settings.save(
                    this,
                    updated,
                    tokenEdit.text.toString(),
                    chatEdit.text.toString(),
                    videoSwitch.isChecked,
                )
                monitor.updateSettings(saved)
                tgStatus.text = if (saved.telegramConfigured) "● Đã cấu hình" else "○ Chưa cấu hình"
                tgStatus.setTextColor(if (saved.telegramConfigured) GOOD else MUTED)
                feedback.text = "Đã lưu và áp dụng cài đặt thành công."
                feedback.setTextColor(GOOD)
            } catch (e: IllegalArgumentException) {
                feedback.text = e.message ?: "Giá trị không hợp lệ."
                feedback.setTextColor(CAUTION)
            }
        }, 0, WRAP, 1.3f)
        page.gap(16)
    }
}
