"""Atomic, persistent application-wide daily allowance; no visitor data stored."""
import sqlite3
from contextlib import closing
from datetime import datetime, timezone, timedelta
from pathlib import Path

class DailyUsage:
    def __init__(self, path, limit):
        self.path = str(path)
        self.limit = max(0, int(limit))
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as connection:
            connection.execute('CREATE TABLE IF NOT EXISTS daily_usage (day TEXT PRIMARY KEY, used INTEGER NOT NULL)')

    def reserve(self):
        day = datetime.now(timezone(timedelta(hours=8))).date().isoformat()
        with closing(sqlite3.connect(self.path, timeout=10)) as connection:
            connection.execute('BEGIN IMMEDIATE')
            connection.execute('INSERT OR IGNORE INTO daily_usage VALUES (?,0)', (day,))
            used = connection.execute('SELECT used FROM daily_usage WHERE day=?', (day,)).fetchone()[0]
            if used >= self.limit:
                return False
            connection.execute('UPDATE daily_usage SET used=used+1 WHERE day=?', (day,))
            connection.execute('DELETE FROM daily_usage WHERE day < ?', (day,))
            connection.commit()
        return True
