PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS events (
    id TEXT PRIMARY KEY,
    occurred_at TEXT NOT NULL,
    kind TEXT NOT NULL,
    source TEXT NOT NULL,
    position REAL,
    duration REAL NOT NULL CHECK (duration >= 0),
    confidence REAL CHECK (confidence BETWEEN 0 AND 1),
    photo TEXT,
    clip TEXT,
    telegram TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS events_occurred_at_idx
    ON events (occurred_at DESC);

CREATE INDEX IF NOT EXISTS events_kind_time_idx
    ON events (kind, occurred_at DESC);