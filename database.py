import sqlite3
import os
from typing import Optional

DB_PATH = "med_bot.db"

class Database:
    def __init__(self):
        self.conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._create_tables()

    def _create_tables(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS medications (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                name        TEXT NOT NULL,
                times       TEXT NOT NULL,
                date_start  TEXT NOT NULL,
                date_end    TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS taken_log (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                med_id      INTEGER NOT NULL,
                date        TEXT NOT NULL,
                time        TEXT NOT NULL,
                taken_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(med_id, date, time)
            );

            CREATE TABLE IF NOT EXISTS settings (
                key   TEXT PRIMARY KEY,
                value TEXT
            );
        """)
        self.conn.commit()

    # ─── Settings ────────────────────────────────────────────

    def get_setting(self, key: str) -> Optional[str]:
        row = self.conn.execute(
            "SELECT value FROM settings WHERE key = ?", (key,)
        ).fetchone()
        return row["value"] if row else None

    def set_setting(self, key: str, value: str):
        self.conn.execute(
            "INSERT OR REPLACE INTO settings(key, value) VALUES (?, ?)",
            (key, str(value))
        )
        self.conn.commit()

    # ─── Medications ─────────────────────────────────────────

    def add_medication(self, name: str, times: str, date_start: str, date_end: str) -> int:
        cur = self.conn.execute(
            "INSERT INTO medications(name, times, date_start, date_end) VALUES (?, ?, ?, ?)",
            (name, times, date_start, date_end)
        )
        self.conn.commit()
        return cur.lastrowid

    def get_all_medications(self) -> list:
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM medications ORDER BY id"
        ).fetchall()]

    def get_medication(self, med_id: int) -> Optional[dict]:
        row = self.conn.execute(
            "SELECT * FROM medications WHERE id = ?", (med_id,)
        ).fetchone()
        return dict(row) if row else None

    def get_medications_for_date(self, date_str: str) -> list:
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM medications WHERE date_start <= ? AND date_end >= ?",
            (date_str, date_str)
        ).fetchall()]

    def delete_medication(self, med_id: int):
        self.conn.execute("DELETE FROM medications WHERE id = ?", (med_id,))
        self.conn.execute("DELETE FROM taken_log WHERE med_id = ?", (med_id,))
        self.conn.commit()

    # ─── Taken log ───────────────────────────────────────────

    def mark_taken(self, med_id: int, date_str: str, time_str: str):
        self.conn.execute(
            "INSERT OR IGNORE INTO taken_log(med_id, date, time) VALUES (?, ?, ?)",
            (med_id, date_str, time_str)
        )
        self.conn.commit()

    def is_taken(self, med_id: int, date_str: str, time_str: str) -> bool:
        row = self.conn.execute(
            "SELECT 1 FROM taken_log WHERE med_id = ? AND date = ? AND time = ?",
            (med_id, date_str, time_str)
        ).fetchone()
        return row is not None

    def get_taken_for_date(self, date_str: str) -> list:
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM taken_log WHERE date = ?", (date_str,)
        ).fetchall()]
