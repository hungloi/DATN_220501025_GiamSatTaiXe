from dataclasses import dataclass


@dataclass
class Candidate:
    started: float
    last_seen: float
    peak: float | None
    confirmed: bool = False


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

    def update(self, signals, time):
        for kind, state in list(self.states.items()):
            expired = time - state.last_seen >= self.release_seconds
            interrupted = not state.confirmed and kind not in signals
            if expired or interrupted:
                del self.states[kind]

        for kind, score in signals.items():
            if kind not in self.durations:
                continue
            state = self.states.setdefault(kind, Candidate(time, time, score))
            state.last_seen = time
            if score is not None:
                state.peak = score if state.peak is None else max(state.peak, score)

            duration = time - state.started
            if not state.confirmed and duration >= self.durations[kind]:
                state.confirmed = True
                yield ConfirmedEvent(kind, duration, state.peak)