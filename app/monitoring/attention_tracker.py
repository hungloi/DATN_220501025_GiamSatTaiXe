from app.monitoring.head_pose import RelativePose
from collections import deque


class AttentionTracker:
    def __init__(self, settings, *, continuous=True):
        self.pose = RelativePose() if continuous else None
        self.holding_pitch = False
        self.pending_turn = None
        self.last_pose_time = None
        self.settings = settings
        self.turn_side = 0
        self.turns = deque()
        self.neutral_seen = False
        self.eyes = deque(maxlen=180)
        self.closed_since = self.last_low = None
        self.wide_mouth_at = None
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

    def reset_eyes(self):
        self.eyes.clear()
        self.wide_mouth_at = None
        self.closed_since = self.last_low = None

    def eyes_closed(self, ear, time, mar):
        # Sample at most 10 Hz. Do not learn a lower threshold from closed eyes.
        time = round(time * 1000)
        if self.eyes and not 0 <= time - self.eyes[-1][0] < 1200:
            self.reset_eyes()
        if not 0 < ear < .55:
            self.reset_eyes()
            return False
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
        # A borderline sample cannot start or extend its own hold. Avoid
        # adding tolerance during a yawn, when the eyes can narrow naturally.
        if not mar <= .30:
            self.wide_mouth_at = time
        if closed:
            self.last_low = time
        elif (self.settings["ear"] == .19 and self.closed_since is not None
              and time - self.closed_since >= 300 and self.last_low is not None
              and time - self.last_low <= 360
              and (self.wide_mouth_at is None or time - self.wide_mouth_at > 1000)
              and ear < min(limit + .035, limit * 1.15, .25)):
            smoothed = True
        if closed or smoothed:
            if self.closed_since is None:
                self.closed_since = time
        else:
            self.closed_since = self.last_low = None
        if not self.eyes or time - self.eyes[-1][0] >= 100:
            self.eyes.append((time, ear, closed))
        return closed or smoothed

    def update(self, face, distraction_score, time):
        if face is None:
            if self.pose:
                self.pose.update(None, time)
            self.holding_pitch = False
            self.reset_eyes()
            self.open_mouth.clear()
            self.turn_side = 0
            if self.last_pose_time is None or time-self.last_pose_time > .30:
                self.turns.clear()
            self.pending_turn = None
            self.neutral_seen = False
            return {}

        signals = {}
        if self.eyes_closed(face.ear, time, face.mar):
            signals["EyesClosed"] = None
        if self.yawning(face.mar, time):
            signals["Yawning"] = None

        yaw, pitch = face.yaw, face.pitch
        relative = self.pose is not None and getattr(face, "points", None) is not None
        if relative:
            angles = self.pose.update(face, time)
            if angles is None:
                self.turn_side = 0
                self.holding_pitch = False
                self.turns.clear()
                self.pending_turn = None
                self.neutral_seen = False
                return signals
            yaw, pitch = angles
        if yaw is None or pitch is None:
            self.turn_side = 0
            self.turns.clear()
            self.pending_turn = None
            self.neutral_seen = False
            return signals

        yaw_limit = self.settings["yaw"]
        # Require a clear crossing to start a sustained turn. Keep the configured
        # threshold for release and for counting separate left/right turns.
        direction = 1 if yaw > 0 else -1
        margin = 0 if self.turn_side == direction else min(3, .1 * yaw_limit)
        entry = yaw_limit + margin
        if relative and self.turn_side == direction:
            entry = yaw_limit * .78
        self.turn_side = direction if abs(yaw) >= entry else 0
        limit = self.settings["pitch"] * (.78 if relative and self.holding_pitch else 1)
        self.holding_pitch = abs(pitch) >= limit
        large_turn = self.turn_side != 0 or self.holding_pitch

        if large_turn:
            signals["HeadTurn"] = None
        elif distraction_score is not None and (
            abs(yaw) >= self.settings["attention_yaw"]
            or abs(pitch) >= self.settings["attention_pitch"]
        ):
            signals["Distracted"] = distraction_score

        if relative:
            self.update_turns(signals,time,face.yaw,self.pose.recent[-1][1][0])
        else:
            self.update_turns(signals,time,yaw)
        return signals

    def update_turns(self, signals, time, yaw, x=None):
        """Repeated turns only. x is the signed bridge offset in cheek widths."""
        yaw_limit = self.settings["yaw"]
        window = self.settings["head_turn_window"]
        while self.turns and time - self.turns[0][0] > window:
            self.turns.popleft()

        # Use the camera axis, not the calibrated HeadTurn baseline. A modest
        # yaw is sufficient only with corroborating nose/cheek displacement.
        if x is not None:
            if self.last_pose_time is None or not 0 <= time-self.last_pose_time <= .30:
                self.turns.clear()
                self.pending_turn = None
                self.neutral_seen = False
            self.last_pose_time = time
            direction = 1 if x > 0 else -1
            aligned = direction * yaw
            stable = self.pending_turn is not None and self.pending_turn[0] == direction
            scale = .75 if stable else 1.
            offset = abs(x)*170
            # In profile solvePnP can flip sign while the bridge remains on
            # the same side. Require a large, sustained offset for this path.
            profile = abs(x) >= .32 * scale * yaw_limit/30
            valid = profile or (abs(yaw) <= 85
                     and aligned >= yaw_limit*.32*scale
                     and offset >= yaw_limit*.35*scale
                     and max(aligned, offset*1.6) >= yaw_limit*scale)
            if not valid:
                self.pending_turn = None
                if abs(x)<.08:
                    self.neutral_seen = True
                return signals
            if not stable:
                self.pending_turn = (direction, time)
                return signals
            if time - self.pending_turn[1] < .32:
                return signals
            if self.turns and self.turns[-1][1] == direction:
                return signals
            yaw = direction*yaw_limit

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
