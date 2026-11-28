from collections import deque


class AttentionTracker:
    def __init__(self, settings):
        self.settings = settings
        self.turns = deque()
        self.neutral_seen = False

    def update(self, face, distraction_score, time):
        if face is None:
            self.turns.clear()
            self.neutral_seen = False
            return {}

        signals = {}
        if face.ear < self.settings["ear"]:
            signals["EyesClosed"] = None
        if face.mar > self.settings["mar"]:
            signals["Yawning"] = None

        yaw, pitch = face.yaw, face.pitch
        if yaw is None or pitch is None:
            self.turns.clear()
            self.neutral_seen = False
            return signals

        yaw_limit = self.settings["yaw"]
        large_turn = abs(yaw) >= yaw_limit or abs(pitch) >= self.settings["pitch"]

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