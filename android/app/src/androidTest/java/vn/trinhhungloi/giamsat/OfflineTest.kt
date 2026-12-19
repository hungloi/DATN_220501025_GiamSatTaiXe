package vn.trinhhungloi.giamsat

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class OfflineTest {
    private val context = InstrumentationRegistry.getInstrumentation().targetContext

    @Test fun bundledModelsRunAndBlankFramesDoNotTriggerAlerts() {
        val settings = Settings(context)
        val photo = InstrumentationRegistry.getInstrumentation().context.assets.open("face-in-landscape.png").use {
            BitmapFactory.decodeStream(it, null, BitmapFactory.Options().apply { inSampleSize = 2 })
        }!!
        Vision(context, settings).use { engine ->
            val result = engine.analyze(photo, still = true)
            assertNull(result.warning)
            assertNotNull("Expected a face in the landscape test image", result.bounds)
            assertTrue(result.bounds!!.centerX() in photo.width * .25f..photo.width * .40f)
            assertTrue(result.bounds.centerY() in photo.height * .09f..photo.height * .28f)
            assertTrue(result.eyes.all { it.size >= 4 })
            val eyes = result.eyes.flatten()
            assertTrue("Eye contours should match the photo, not a clipped tile",
                eyes.map { it.y }.average() / photo.height in .156.. .202)
            assertTrue(result.mouth.map { it.y }.average() / photo.height in .214.. .252)
            assertTrue(result.mouth.size > 5)
            val blank = Bitmap.createBitmap(640, 480, Bitmap.Config.ARGB_8888)
            blank.eraseColor(Color.GRAY)
            val empty = engine.analyze(blank)
            assertNull(empty.warning)
            assertNull(empty.bounds)
            assertTrue(empty.observation.actions.isEmpty())
            assertTrue(empty.boxes.isEmpty())
        }
    }

    @Test fun replayCanBeSavedReadAndRemoved() {
        val image = Bitmap.createBitmap(320, 240, Bitmap.Config.ARGB_8888)
        val marks = Marks(320, 240, null, emptyList(), emptyList(), emptyList(),
            Observation(null, emptySet()), null)
        val replay = Replay(true)
        for (i in 0..9) replay.sample(image, marks, false, i * 500L, false)
        val frames = replay.sample(image, marks, false, 5000L, true)
        assertTrue(frames.size in 2..12)
        val db = History(context)
        try {
            val record = db.save(Evidence(Behavior.Yawning, 2000), "Video", frames)
            try {
                assertEquals(record, db.list(limit = 1).first())
                assertEquals(frames.size, db.timing(record).size)
                assertEquals(320, db.bitmap(record)!!.width)
            } finally {
                db.remove(record)
            }
            assertFalse(db.file(record).exists())
        } finally {
            // On API 24 SQLiteOpenHelper has close() but does not implement AutoCloseable.
            db.close()
        }
    }
}
