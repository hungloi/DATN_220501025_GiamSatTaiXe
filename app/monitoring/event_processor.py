from dataclasses import dataclass


@dataclass
class Candidate:
    started: float
    last_seen: float
    peak: float | None
    confirmed: bool = False
    missing_since: float | None = None
    skipped: float = 0.0


@dataclass(frozen=True)
class ConfirmedEvent:
    kind: str
    duration: float
    confidence: float | None


class EventProcessor:
    def __init__(self, durations, release_seconds):
        self.durations = durations
        self.release_seconds = release_seconds
        self.states = {}

    def reset(self):
        self.states.clear()

    def update(self, signals, time, *, mouth_open=False):
        for kind, state in list(self.states.items()):
            # Decimal frame timestamps can subtract to just below 1.2 s.
            expired = round(time - state.last_seen, 9) >= self.release_seconds
            if expired:
                del self.states[kind]
                continue
            if state.confirmed:
                continue
            # Bridge brief occlusions, but never count missing samples as evidence.
            grace = 0
            if kind in ("PhoneUse", "Smoking"):
                grace = .25
            elif kind == "HeadTurn":
                grace = .30
            elif kind == "Drinking" and "Yawning" not in signals:
                grace = .32
            elif kind == "Yawning" and mouth_open:
                grace = .75
            if kind not in signals and state.missing_since is None:
                state.missing_since = time
            if state.missing_since is not None:
                gap = time - state.missing_since
                if not grace or gap > grace:
                    del self.states[kind]
                elif kind in signals:
                    state.skipped += gap
                    state.missing_since = None

        for kind, score in signals.items():
            if kind not in self.durations:
                continue
            state = self.states.setdefault(kind, Candidate(time, time, score))
            state.last_seen = time
            if score is not None:
                state.peak = score if state.peak is None else max(state.peak, score)

            duration = round(time - state.started - state.skipped, 9)
            if not state.confirmed and state.skipped > self.durations[kind] * .6:
                self.states[kind] = Candidate(time, time, score)
                continue
            if not state.confirmed and duration >= self.durations[kind]:
                state.confirmed = True
                yield ConfirmedEvent(kind, duration, state.peak)
