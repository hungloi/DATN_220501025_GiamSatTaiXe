import sqlite3
from contextlib import closing
from pathlib import Path


class EventStore:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.database = self.root / "events.sqlite"

        schema_path = Path(__file__).with_name("schema.sql")
        schema = schema_path.read_text(encoding="utf-8-sig")
        with closing(self.connect()) as connection:
            connection.executescript(schema)

    def connect(self):
        connection = sqlite3.connect(self.database, timeout=5)
        connection.row_factory = sqlite3.Row
        return connection

    def write(self, sql, parameters):
        with closing(self.connect()) as connection, connection:
            connection.execute(sql, parameters)

    def add(self, row):
        self.write("""
            INSERT INTO events (
                id, occurred_at, kind, source, position, duration,
                confidence, photo, clip, telegram
            ) VALUES (
                :id, :occurred_at, :kind, :source, :position, :duration,
                :confidence, :photo, :clip, :telegram
            )
        """, row)

    def set_clip(self, event_id, path):
        self.write(
            "UPDATE events SET clip = ? WHERE id = ?",
            (path, event_id),
        )

    def set_telegram(self, event_id, status):
        self.write(
            "UPDATE events SET telegram = ? WHERE id = ?",
            (status, event_id),
        )

    def get(self, event_id):
        with closing(self.connect()) as connection:
            row = connection.execute(
                "SELECT * FROM events WHERE id = ?",
                (event_id,),
            ).fetchone()
        return dict(row) if row is not None else None

    def query(self, start=None, end=None, kind=None, source=None, limit=None):
        clauses = []
        parameters = []

        for clause, value in (
            ("occurred_at >= ?", start),
            ("occurred_at < ?", end),
            ("kind = ?", kind),
            ("source = ?", source),
        ):
            if value is not None:
                clauses.append(clause)
                parameters.append(value)

        sql = "SELECT * FROM events"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY occurred_at DESC, rowid DESC"

        if limit is not None:
            sql += " LIMIT ?"
            parameters.append(limit)

        with closing(self.connect()) as connection:
            return [dict(row) for row in connection.execute(sql, parameters)]

    def media_path(self, relative):
        if not relative:
            return None

        path = (self.root / relative).resolve()
        if path.is_relative_to(self.root) and path.is_file():
            return path
        return None