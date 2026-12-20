package vn.trinhhungloi.giamsat

import android.content.ContentValues
import android.content.Context
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import java.io.ByteArrayOutputStream
import java.io.File

internal data class Record(
    val id: Long, val at: Long, val kind: Behavior, val duration: Long, val source: String, val frameCount: Int
)

internal data class Shot(val elapsed: Long, val jpeg: ByteArray)

/** Keep a short, bounded sequence of annotated frames in RAM. No audio or continuous disk recording. */
internal class Replay(private val lowMemory: Boolean) {
    private val frames = ArrayDeque<Shot>()
    fun reset() = frames.clear()
    fun sample(bitmap: Bitmap, marks: Marks, mirror: Boolean, now: Long, event: Boolean): List<Shot> {
        val interval = if (lowMemory) 450 else 300
        if (!event && frames.isNotEmpty() && now - frames.last().elapsed < interval) return emptyList()
        val ratio = minOf(1f, (if (lowMemory) 384f else 576f) / maxOf(bitmap.width, bitmap.height))
        val output = Bitmap.createBitmap((bitmap.width * ratio).toInt().coerceAtLeast(1),
            (bitmap.height * ratio).toInt().coerceAtLeast(1), Bitmap.Config.ARGB_8888)
        val canvas = Canvas(output)
        if (mirror) canvas.scale(-1f, 1f, output.width / 2f, 0f)
        canvas.scale(ratio, ratio)
        canvas.drawBitmap(bitmap, 0f, 0f, null)
        marks.draw(canvas, 1.8f / ratio, mirror)
        val bytes = ByteArrayOutputStream()
        output.compress(Bitmap.CompressFormat.JPEG, 80, bytes)
        output.recycle()
        frames.addLast(Shot(now, bytes.toByteArray()))
        while (frames.size > 12 || now - frames.first().elapsed > 3200L) frames.removeFirst()
        return if (event) frames.toList() else emptyList()
    }
}

internal class History(context: Context) : SQLiteOpenHelper(context, "events.db", null, 1) {
    private val directory = File(context.filesDir, "evidence")
    override fun onCreate(db: SQLiteDatabase) {
        db.execSQL("""CREATE TABLE events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, at INTEGER NOT NULL, kind TEXT NOT NULL,
            duration INTEGER NOT NULL, source TEXT NOT NULL, frames INTEGER NOT NULL)""")
    }
    override fun onUpgrade(db: SQLiteDatabase, old: Int, new: Int) = Unit
    private fun directory(id: Long) = File(directory, id.toString())
    fun file(r: Record, index: Int = r.frameCount - 1) = File(directory(r.id), "$index.jpg")
    fun bitmap(record: Record, index: Int = record.frameCount - 1, thumb: Boolean = false): Bitmap? =
        BitmapFactory.decodeFile(file(record, index).path, BitmapFactory.Options().apply { inSampleSize = if (thumb) 4 else 1 })

    fun save(event: Evidence, source: String, frames: List<Shot>, at: Long = System.currentTimeMillis()): Record {
        require(frames.isNotEmpty())
        val db = writableDatabase
        db.beginTransaction()
        var folder: File? = null
        try {
            val id = db.insertOrThrow("events", null, ContentValues().apply {
                put("at", at)
                put("kind", event.kind.name)
                put("duration", event.durationMs)
                put("source", source)
                put("frames", frames.size)
            })
            val record = Record(id, at, event.kind, event.durationMs, source, frames.size)
            folder = directory(id)
            check(folder.mkdirs() || folder.isDirectory)
            frames.forEachIndexed { i, frame -> file(record, i).writeBytes(frame.jpeg) }
            File(folder, "timing.txt").writeText(frames.joinToString(",") { (it.elapsed - frames.first().elapsed).toString() })
            db.setTransactionSuccessful()
            return record
        } catch (e: Exception) {
            folder?.deleteRecursively()
            throw e
        } finally {
            db.endTransaction()
        }
    }
    fun timing(record: Record): List<Long> = runCatching {
        File(directory(record.id), "timing.txt").readText().split(',').map { it.toLong() }
    }.getOrElse { List(record.frameCount) { i -> i * 300L } }

    fun list(since: Long = 0, limit: Int? = null): List<Record> {
        val records = mutableListOf<Record>()
        val suffix = if (limit == null) "" else " LIMIT $limit"
        readableDatabase.rawQuery("SELECT id,at,kind,duration,source,frames FROM events WHERE at >= ? ORDER BY id DESC$suffix",
            arrayOf(since.toString())).use { rows ->
            while (rows.moveToNext()) records += Record(rows.getLong(0), rows.getLong(1),
                Behavior.valueOf(rows.getString(2)), rows.getLong(3), rows.getString(4), rows.getInt(5))
        }
        return records
    }

    fun remove(record: Record) {
        writableDatabase.delete("events", "id=?", arrayOf(record.id.toString()))
        directory(record.id).deleteRecursively()
    }
}
