package vn.trinhhungloi.giamsat

import android.util.Log
import org.json.JSONObject
import java.io.DataOutputStream
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.UUID
import java.util.concurrent.Executors

internal class TelegramNotifier : AutoCloseable {
    private val executor = Executors.newSingleThreadExecutor()

    fun sendEventAsync(
        token: String,
        chatId: String,
        event: Evidence,
        source: String,
        atMillis: Long,
        photo: File?,
    ) {
        val cleanToken = token.trim()
        val cleanChat = chatId.trim()
        if (cleanToken.isEmpty() || cleanChat.isEmpty()) return
        val text = formatEventMessage(event.kind.title, source, atMillis)
        executor.execute {
            runCatching {
                val (ok, msg) = if (photo != null && photo.isFile) {
                    postPhoto(cleanToken, cleanChat, text, photo)
                } else {
                    postMessage(cleanToken, cleanChat, text)
                }
                if (!ok) Log.w("Driver", "Telegram alert failed: $msg")
            }.onFailure { Log.w("Driver", "Telegram alert error", it) }
        }
    }

    override fun close() {
        executor.shutdown()
    }

    companion object {
        fun formatEventMessage(title: String, source: String, atMillis: Long): String {
            val stamp = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ssXXX", Locale.ROOT).format(Date(atMillis))
            return "$title\n$stamp\nNguồn: $source"
        }

        private fun postMessage(token: String, chatId: String, text: String): Pair<Boolean, String> {
            val url = URL("https://api.telegram.org/bot$token/sendMessage")
            val body = "chat_id=${URLEncoder.encode(chatId, "UTF-8")}&text=${URLEncoder.encode(text, "UTF-8")}"
                .toByteArray(Charsets.UTF_8)
            val conn = (url.openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                connectTimeout = 5000
                readTimeout = 8000
                doOutput = true
                setRequestProperty("Content-Type", "application/x-www-form-urlencoded; charset=UTF-8")
            }
            return try {
                conn.outputStream.use { it.write(body) }
                parseResponse(conn)
            } finally {
                conn.disconnect()
            }
        }

        private fun postPhoto(token: String, chatId: String, caption: String, photo: File): Pair<Boolean, String> {
            val boundary = "----DriverMonitor${UUID.randomUUID().toString().replace("-", "")}"
            val url = URL("https://api.telegram.org/bot$token/sendPhoto")
            val conn = (url.openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                connectTimeout = 5000
                readTimeout = 12000
                doOutput = true
                setRequestProperty("Content-Type", "multipart/form-data; boundary=$boundary")
            }
            return try {
                DataOutputStream(conn.outputStream).use { out ->
                    fun writeField(name: String, value: String) {
                        out.writeBytes("--$boundary\r\n")
                        out.writeBytes("Content-Disposition: form-data; name=\"$name\"\r\n\r\n")
                        out.write(value.toByteArray(Charsets.UTF_8))
                        out.writeBytes("\r\n")
                    }
                    writeField("chat_id", chatId)
                    writeField("caption", caption)
                    out.writeBytes("--$boundary\r\n")
                    out.writeBytes("Content-Disposition: form-data; name=\"photo\"; filename=\"snapshot.jpg\"\r\n")
                    out.writeBytes("Content-Type: image/jpeg\r\n\r\n")
                    photo.inputStream().use { it.copyTo(out) }
                    out.writeBytes("\r\n--$boundary--\r\n")
                    out.flush()
                }
                parseResponse(conn)
            } finally {
                conn.disconnect()
            }
        }

        private fun parseResponse(conn: HttpURLConnection): Pair<Boolean, String> {
            val code = conn.responseCode
            val stream = if (code in 200..299) conn.inputStream else conn.errorStream
            val raw = stream?.bufferedReader(Charsets.UTF_8)?.use { it.readText() }.orEmpty()
            return try {
                val json = JSONObject(raw)
                if (code in 200..299 && json.optBoolean("ok")) {
                    true to "Đã gửi thành công."
                } else {
                    val desc = json.optString("description").ifBlank { "HTTP $code" }
                    false to "Telegram từ chối: $desc"
                }
            } catch (_: Exception) {
                false to "Phản hồi từ Telegram không hợp lệ (HTTP $code)."
            }
        }
    }
}
