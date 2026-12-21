from collections import deque


class AttentionTracker:
    def __init__(self, settings):
        self.settings = settings
        self.turn_side = 0
        self.turns = deque()
        self.neutral_seen = False
        self.eyes = deque(maxlen=180)
        self.open_mouth = deque(maxlen=3)

    def yawning(self, mar, time):
        # Only hold a partial opening after repeated clear readings.
        limit = self.settings["mar"]
        if limit != .36:
            return mar > limit
        now = round(time * 1000)
        if not mar > .30 or (self.open_mouth and now < self.open_mouth[-1]):
            self.open_mouth.clear()
        while self.open_mouth and now - self.open_mouth[0] > 900:
            self.open_mouth.popleft()
        if mar > limit:
            if not self.open_mouth or now - self.open_mouth[-1] >= 100:
                self.open_mouth.append(now)
            return True
        return len(self.open_mouth) == 3

    def eyes_closed(self, ear, time):
        # Sample at most 10 Hz. Do not learn a lower threshold from closed eyes.
        time = round(time * 1000)
        if self.eyes and not 0 <= time - self.eyes[-1][0] < 1200:
            self.eyes.clear()
        while self.eyes and time - self.eyes[0][0] > 15000:
            self.eyes.popleft()
        limit = self.settings["ear"]
        if limit == .19 and len(self.eyes) >= 10:
            values = sorted(v for _, v, _ in self.eyes)
            limit = max(limit, min(.235, .78 * values[int(.8 * len(values))]))
        closed = 0 < ear < limit
        # A short closure fraction only smooths borderline readings.
        smoothed = False
        if self.settings["ear"] == .19 and not closed and limit <= ear < limit + .020:
            recent = [c for t, _, c in self.eyes if time - t <= 1500]
            if len(recent) >= 3 and sum(recent) >= .75 * len(recent):
                smoothed = True
        if 0 < ear < .55 and (not self.eyes or time - self.eyes[-1][0] >= 100):
            self.eyes.append((time, ear, closed))
        return closed or smoothed

    def update(self, face, distraction_score, time):
        if face is None:
            self.eyes.clear()
            self.open_mouth.clear()
            self.turn_side = 0
            self.turns.clear()
            self.neutral_seen = False
            return {}

        signals = {}
        if self.eyes_closed(face.ear, time):
            signals["EyesClosed"] = None
        if self.yawning(face.mar, time):
            signals["Yawning"] = None

        yaw, pitch = face.yaw, face.pitch
        if yaw is None or pitch is None:
            self.turn_side = 0
            self.turns.clear()
            self.neutral_seen = False
            return signals

        yaw_limit = self.settings["yaw"]
        # Require a clear crossing to start a sustained turn. Keep the configured
        # threshold for release and for counting separate left/right turns.
        direction = 1 if yaw > 0 else -1
        margin = 0 if self.turn_side == direction else min(3, .1 * yaw_limit)
        self.turn_side = direction if abs(yaw) >= yaw_limit + margin else 0
        large_turn = self.turn_side != 0 or abs(pitch) >= self.settings["pitch"]

        if large_turn:
            signals["HeadTurn"] = None
        elif distraction_score is not None and (
            abs(yaw) >= self.settings["attention_yaw"]
            or abs(pitch) >= self.settings["attention_pitch"]
        ):
            signals["Distracted"] = distraction_score

        window = self.settings["head_turn_window"]
        while self.turns and time - self.turns[0][0] > window:
            self.turns.popleft()

        if abs(yaw) <= yaw_limit * 0.55:
            self.neutral_seen = True
        elif abs(yaw) >= yaw_limit:
            side = 1 if yaw > 0 else -1
            last_side = self.turns[-1][1] if self.turns else None
            crossed_to_other_side = last_side is not None and side != last_side

            if self.neutral_seen or crossed_to_other_side:
                self.neutral_seen = False
                self.turns.append((time, side))

                enough_turns = len(self.turns) >= self.settings["head_turn_count"]
                both_sides = any(direction != side for _, direction in self.turns)
                if enough_turns and both_sides:
                    signals["RepeatedHeadTurns"] = None
                    self.turns.clear()

        return signals
