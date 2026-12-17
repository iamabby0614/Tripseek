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


class UsageUnavailable(Exception):
    """The quota store is unavailable; model calls must remain blocked."""


class RedisDailyUsage:
    # One atomic operation: concurrent workers cannot exceed the shared limit.
    SCRIPT = """
    local used = tonumber(redis.call('GET', KEYS[1]) or '0')
    if used >= tonumber(ARGV[1]) then return 0 end
    redis.call('INCR', KEYS[1])
    redis.call('EXPIRE', KEYS[1], 172800)
    return 1
    """

    def __init__(self, url, token, limit):
        from urllib.parse import urlsplit
        parsed = urlsplit(url)
        if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError('Configure an HTTPS quota-store URL without credentials in the URL.')
        if not token:
            raise ValueError('Configure the quota-store token.')
        self.url = url.rstrip('/')
        self.token = token
        self.limit = max(0, int(limit))

    def reserve(self):
        import json
        from urllib.request import Request, urlopen
        day = datetime.now(timezone(timedelta(hours=8))).date().isoformat()
        command = ['EVAL', self.SCRIPT, '1', 'tripseek:ai:daily:' + day, str(self.limit)]
        request = Request(self.url, data=json.dumps(command).encode(), method='POST',
                          headers={'Authorization': 'Bearer ' + self.token, 'Content-Type': 'application/json'})
        try:
            with urlopen(request, timeout=5) as response:
                result = json.load(response)
            if type(result.get('result')) is not int or result['result'] not in (0, 1) or result.get('error'):
                raise ValueError('Unexpected quota-store response')
            return result['result'] == 1
        except Exception:
            # Do not include provider responses, URLs or tokens in the error.
            raise UsageUnavailable('Quota store unavailable') from None
