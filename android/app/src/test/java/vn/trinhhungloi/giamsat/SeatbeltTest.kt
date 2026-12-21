package vn.trinhhungloi.giamsat

import org.junit.Assert.*
import org.junit.Test

class SeatbeltTest {
    private val tracker = BeltTracker()
    private fun sample(time: Long, score: Float) = tracker.update(time, false, score) { false }

    @Test fun alternatingScoresNeverConfirm() {
        repeat(20) { assertEquals(Belt.UNKNOWN, sample(it * 250L, if (it % 2 == 0) .9f else 0f)) }
    }

    @Test fun repeatedFramesAndBriefDropouts() {
        repeat(12) { assertEquals(Belt.UNKNOWN, sample(it * 30L, .87f)) }
        sample(500, .9f)
        assertEquals(Belt.VISIBLE, sample(750, .9f))
        assertEquals(Belt.VISIBLE, sample(1000, 0f))
        assertEquals(Belt.VISIBLE, sample(1500, 0f))
        assertEquals(Belt.UNKNOWN, sample(2000, 0f))
        tracker.reset()
        assertEquals(Belt.UNKNOWN, sample(2100, .99f))
    }

    @Test fun diagonalOnlySuggestsAStrap() {
        for (side in listOf(-1, 1)) {
            val pattern = shoulderStripe(320, 240, 160f, 80f, 96f) { x, y ->
                if (kotlin.math.abs(x - 160 - side * (84 - (y - 80) / 2)) <= 15) 0 else 0xffffff
            }
            assertTrue(pattern)
            assertEquals(Belt.POSSIBLE, tracker.update(0, true, .21f) { pattern })
        }
        assertFalse(shoulderStripe(320, 240, 160f, 80f, 96f) { _, _ -> 0 })
        assertFalse(shoulderStripe(320, 240, 160f, 196f, 96f) { _, _ -> error("cropped") })
        assertEquals(Belt.VISIBLE, tracker.update(0, true, .88f) { error("unnecessary") })
    }
}
