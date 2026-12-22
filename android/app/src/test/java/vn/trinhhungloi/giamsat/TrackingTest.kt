package vn.trinhhungloi.giamsat

import org.junit.Assert.*
import org.junit.Test

class TrackingTest {
    @Test fun adaptiveEyeLimitResetsAndRespectsOpenProbability() {
        val open = Head(false, false, 0f, 0f, ear = .31f)
        val low = open.copy(ear = .21f)
        for (i in 0..12) tracker.update(Observation(open, emptySet()), i * 150L)
        fun closed(head: Head, time: Long) = Behavior.EyesClosed in
            tracker.update(Observation(head, emptySet()), time).signals
        assertTrue(closed(low, 2000))
        assertFalse(closed(low.copy(allowAdaptive = false), 2100))
        tracker.update(missing, 2200)
        assertFalse(closed(low, 2300))
    }

    @Test fun shortObjectDropoutDoesNotCountAsEvidence() {
        for (kind in listOf(Behavior.PhoneUse, Behavior.Smoking)) {
            tracker.reset()
            val obs = Observation(null, setOf(kind))
            for (t in listOf(0L, 700L, 900L, 1100L, 2000L))
                assertTrue(tracker.update(if (t == 900L) missing else obs, t).confirmed.isEmpty())
            assertEquals(kind, tracker.update(obs, 2200).confirmed.single().kind)
        }
    }

    @Test fun yawnHoldNeedsRepeatedOpenReadingsAndExpires() {
        fun active(t: Long, mar: Float): Boolean {
            val head = Head(false, mar > .36f, 0f, 0f, ear = .3f, mar = mar)
            return Behavior.Yawning in tracker.update(Observation(head, emptySet()), t).signals
        }
        assertFalse(active(0, .33f))
        for (t in listOf(100L, 210L, 330L)) assertTrue(active(t, .38f))
        assertTrue(active(490, .33f))
        assertFalse(active(1050, .33f))
        assertFalse(active(1100, .1f))
        assertFalse(active(1200, .33f))
    }

    @Test fun narrowEyesAndShortBlinkDoNotConfirm() {
        for (i in 0..50) {
            val blink = i in 20..22
            val head = Head(blink, false, 0f, 0f, if (blink) .12f else .23f, .12f)
            assertTrue(tracker.update(Observation(head, emptySet()), i * 100L).confirmed.isEmpty())
        }
    }

    @Test fun borderlineEarMustFollowClosureAndCannotRenewItself() {
        fun low(t: Long, ear: Float, mar: Float = .1f, allow: Boolean = true): Boolean {
            val head = Head(ear < .19f, false, 0f, 0f, ear, mar, allow)
            return Behavior.EyesClosed in tracker.update(Observation(head, emptySet()), t).signals
        }
        assertFalse(low(0, .215f))
        for (t in 100L..500L step 100L) assertTrue(low(t, .13f))
        assertTrue(low(620, .215f))
        assertFalse(low(900, .215f))
        for (t in 1000L..1400L step 100L) assertTrue(low(t, .13f))
        assertFalse(low(1500, .215f, allow = false))
        assertFalse(low(1600, .30f))
    }

    @Test fun mouthOpeningPreventsExtraEyeTolerance() {
        for (t in 0L..400L step 100L)
            tracker.update(Observation(Head(true, true, 0f, 0f, .1f, .42f), emptySet()), t)
        val borderline = Observation(Head(false, false, 0f, 0f, .215f, .15f), emptySet())
        assertFalse(Behavior.EyesClosed in tracker.update(borderline, 500).signals)
    }

    @Test fun measuredRateCountsOnlyDeliveredFrames() {
        for (hz in listOf(7, 15, 30)) {
            val meter = FrameRate()
            assertEquals(0f, meter.tick(0), .01f)
            for (i in 1 until hz) meter.tick(i * 1000L / hz)
            assertEquals(hz.toFloat(), meter.tick(1000), .01f)
        }
    }

    private val tracker = Tracker(Limits(
        Behavior.entries.associateWith { if (it == Behavior.RepeatedHeadTurns) 0L else 2000L },
        1200, 30.0, 25.0, 20.0, 16.0, 10000, 3
    ))
    private val sleepy = Observation(Head(true, false, 0f, 0f), emptySet())
    private val missing = Observation(null, emptySet())

    @Test fun yawnBridgesPartialClosureWithoutCountingTheGap() {
        val open = Observation(Head(false, true, 0f, 0f, mar = .8f), setOf(Behavior.Drinking))
        val partial = Observation(Head(false, false, 0f, 0f, mar = .35f), emptySet())
        assertFalse(Behavior.Drinking in tracker.update(open, 0).signals)
        tracker.update(open, 900)
        tracker.update(partial, 1000)
        tracker.update(open, 1600)
        assertTrue(tracker.update(open, 2100).confirmed.isEmpty())
        assertEquals(Behavior.Yawning, tracker.update(open, 2600).confirmed.single().kind)
    }

    @Test fun drinkingNeedsEnoughVisibleTime() {
        val cup = Observation(Head(false, false, 0f, 0f), setOf(Behavior.Drinking))
        tracker.update(cup, 0)
        tracker.update(cup, 900)
        tracker.update(missing, 1000)
        tracker.update(cup, 1200)
        assertTrue(tracker.update(cup, 2000).confirmed.isEmpty())
        assertEquals(Behavior.Drinking, tracker.update(cup, 2200).confirmed.single().kind)
    }

    @Test fun sustainedTurnRequiresClearCrossing() {
        fun pose(yaw: Float) = Observation(Head(false, false, yaw, 0f), emptySet())
        assertFalse(Behavior.HeadTurn in tracker.update(pose(31f), 0).signals)
        assertTrue(Behavior.HeadTurn in tracker.update(pose(35f), 100).signals)
        assertTrue(Behavior.HeadTurn in tracker.update(pose(31f), 200).signals)
        assertFalse(Behavior.HeadTurn in tracker.update(pose(29f), 300).signals)
    }

    @Test fun slowFramesConfirmOnce() {
        assertTrue(tracker.update(sleepy, 0).confirmed.isEmpty())
        assertTrue(tracker.update(sleepy, 1050).confirmed.isEmpty())
        assertEquals(Behavior.EyesClosed, tracker.update(sleepy, 2150).confirmed.single().kind)
        assertTrue(tracker.update(sleepy, 3000).confirmed.isEmpty())
    }
    @Test fun interruptedSignalsAndMissingFramesDoNotConfirm() {
        tracker.update(sleepy, 0)
        tracker.update(sleepy, 800)
        tracker.update(missing, 1000)
        assertTrue(tracker.update(sleepy, 2000).confirmed.isEmpty())
        tracker.update(sleepy, 2900)
        assertTrue(tracker.update(sleepy, 4400).confirmed.isEmpty())
    }
    @Test fun sourceChangeResetsState() {
        tracker.update(sleepy, 0)
        tracker.update(sleepy, 1050)
        tracker.reset()
        assertTrue(tracker.update(sleepy, 2100).confirmed.isEmpty())
    }
    @Test fun repeatedTurnsNeedBothDirections() {
        val events = listOf(0f, 35f, 0f, 38f, 0f, 40f, -35f).flatMapIndexed { index, turn ->
            tracker.update(Observation(Head(false, false, turn, 0f), emptySet()), index * 400L).confirmed
        }
        assertEquals(Behavior.RepeatedHeadTurns, events.single().kind)
    }
    @Test fun singleImageCannotConfirmDuration() {
        assertTrue(tracker.update(Observation(null, setOf(Behavior.PhoneUse)), 0).confirmed.isEmpty())
    }
    @Test fun distractionNeedsHeadEvidence() {
        val signal = setOf(Behavior.Distracted)
        assertTrue(tracker.update(Observation(null, signal), 10).signals.isEmpty())
        assertEquals(signal, tracker.update(Observation(Head(false, false, 22f, 0f), signal), 40).signals)
    }
    @Test fun decodeLetterboxAndSuppressDuplicates() {
        val raw = arrayOf(floatArrayOf(160f, 162f, 100f), floatArrayOf(160f, 161f, 90f),
            floatArrayOf(40f, 40f, 20f), floatArrayOf(20f, 20f, 10f),
            floatArrayOf(.95f, .86f, .42f), floatArrayOf(.01f, .01f, .01f))
        val labels = listOf("PhoneUse", "Smoking")
        val p = decode(raw, labels, 640, 320, 320, floatArrayOf(.5f, .45f), .45f).single()
        assertEquals(Box("PhoneUse", .95f, 280f, 140f, 360f, 180f), p)
        val q = decode(raw, labels, 320, 640, 320, floatArrayOf(.5f, .45f), .45f).single()
        assertEquals(120f, q.l)
        assertEquals(300f, q.t)
    }
    @Test fun rejectSpuriousFullFramePhoneBox() {
        assertTrue(Box("PhoneUse", .98f, 0f, 0f, 640f, 460f).invalidPhone(640, 480))
        assertFalse(Box("Seatbelt", .98f, 0f, 0f, 640f, 460f).invalidPhone(640, 480))
    }
    @Test fun formatTelegramAlertContainsDetails() {
        val msg = TelegramNotifier.formatEventMessage("Dùng điện thoại", "Camera trước", 0L)
        assertTrue(msg.contains("Dùng điện thoại"))
        assertTrue(msg.contains("Nguồn: Camera trước"))
    }

    private fun sample(t: Long, y: Float, p: Float = 0f, offset: Offset? = null) =
        tracker.update(Observation(Head(false, false, y, p, offset = offset), emptySet()), t, true)

    @Test fun relativePoseLearnsObliqueCameraAndResets() {
        for (i in 0..25) assertFalse(Behavior.HeadTurn in sample(i*100L, 42f).signals)
        assertTrue(Behavior.HeadTurn in sample(2800L, -10f).signals)
        tracker.reset()
        assertFalse(Behavior.HeadTurn in sample(3000L, -10f).signals)
    }

    @Test fun contourBacksUpPitchAndBothYawDirections() {
        for (offset in listOf(Offset(.25f,.5f), Offset(-.25f,.5f), Offset(0f,.66f))) {
            tracker.reset()
            for (i in 0..20) sample(i*100L, 0f, offset = Offset(0f,.5f))
            val alerts = (21..55).flatMap { sample(it*100L, 0f, offset = offset).confirmed }
            assertEquals(1, alerts.count { it.kind == Behavior.HeadTurn })
        }
    }

    @Test fun shortVisitsAndSpikesDoNotCountAsRepeatedTurns() {
        for (i in 0..20) sample(i*100L, 0f)
        for (i in 21..45) {
            val yaw = if (i % 2 == 0) 49f else -49f
            assertFalse(Behavior.RepeatedHeadTurns in sample(i*100L, yaw).signals)
        }
        assertFalse(Behavior.RepeatedHeadTurns in sample(4600L, 77f, 150f).signals)
    }

    @Test fun repeatedTurnsRequireStableSides() {
        for (i in 0..20) sample(i*100L, 0f)
        val result = (21..41).flatMap {
            sample(it*100L, if (it in 28..34) -40f else 40f).confirmed
        }
        assertEquals(1, result.count { it.kind == Behavior.RepeatedHeadTurns })
    }

    @Test fun shortPoseGapDoesNotContributeToDuration() {
        for (i in 0..20) sample(i*100L, 0f)
        val confirmed = (21..50).filter {
            val state = if (it in 30..31) tracker.update(missing, it*100L, true)
                        else sample(it*100L, 40f)
            state.confirmed.any { e -> e.kind == Behavior.HeadTurn }
        }
        assertEquals(listOf(44), confirmed)
    }

    private fun alternating(offset: Float, gap: Int = 0, flip: Boolean = false,
                            sides: List<Int> = listOf(1,-1,1)): Int {
        tracker.reset()
        var t = 0L
        repeat(21) { sample(t, 0f, offset = Offset(0f,.5f)); t += 100 }
        var count = 0
        sides.forEachIndexed { index, side ->
            if (index == 1) repeat(gap) { tracker.update(missing,t,true); t += 100 }
            repeat(7) { i ->
                val yaw = if (flip) (if (i%2==0) 70f else -70f) else side*19f
                val result = sample(t,yaw,offset = Offset(offset*side,.5f))
                count += result.confirmed.count { it.kind == Behavior.RepeatedHeadTurns }
                t += 100
            }
        }
        return count
    }

    @Test fun moderateYawWithContour() = assertEquals(1, alternating(.16f))
    @Test fun stableProfileWithUnstableYaw() = assertEquals(1, alternating(.38f,flip=true))
    @Test fun sameSideDoesNotAddTurns() = assertEquals(0, alternating(.16f,sides=listOf(1,1,-1)))
    @Test fun turnHistoryOnlySurvivesBriefLoss() {
        assertEquals(1, alternating(.16f,gap=2))
        assertEquals(0, alternating(.16f,gap=4))
    }
}
