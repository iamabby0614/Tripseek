"""Non-blocking, all-or-nothing publication of complete annual destination bundles.

Only public sources are used. A failed check never changes the last valid bundle.
Runtime snapshots live in ignored instance/, never in committed shared/ files.
"""
import copy
import json
import logging
import os
import tempfile
import threading
import time
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

SHARED = Path(__file__).resolve().parent.parent / 'shared'


def seed_bundle():
    names = {'catalog': 'explore', 'selection': 'popular_countries',
             'details': 'destination_details',
             'photos': 'attraction_photos', 'destination_photos': 'destination_photos'}
    return {key: json.loads((SHARED / f'{name}.json').read_text(encoding='utf-8'))
            for key, name in names.items()}


def secure_url(value):
    parsed = urlparse(value if isinstance(value, str) else '')
    return parsed.scheme == 'https' and bool(parsed.hostname) and not parsed.username


def validate_bundle(bundle, previous=None):
    selection = bundle['selection']
    year = selection['year']
    if type(year) is not int or not 1995 <= year < date.today().year:
        raise ValueError('Not a completed calendar year')
    if not secure_url(selection['source_url']):
        raise ValueError('Missing statistical source')
    rows = selection['destinations']
    catalog = {d['id']: d for d in bundle['catalog']}
    if len(catalog) != len(bundle['catalog']) or len(rows) != 30:
        raise ValueError('Exactly 30 unique countries are required')
    if len({r['destination_id'] for r in rows}) != 30 or sorted(r['country_rank'] for r in rows) != list(range(1, 31)):
        raise ValueError('Invalid ranking')
    active = [catalog[r['destination_id']] for r in rows]
    if len({d['flag'] for d in active}) != 30:
        raise ValueError('Duplicate country')
    for d in active:
        key = str(d['id'])
        if not all(isinstance(d.get(k), str) and d[k].strip() for k in ('country', 'city', 'flag', 'iata', 'image')):
            raise ValueError('Incomplete destination')
        if len(d['iata']) != 3 or not d['iata'].isalpha():
            raise ValueError('Invalid airport')
        attractions = bundle['details'][key]
        if len(attractions) != 8 or len({a['name_en'] for a in attractions}) != 8:
            raise ValueError('Eight distinct attractions are required')
        for index, item in enumerate(attractions):
            if not all(isinstance(item.get(k), str) and item[k].strip()
                       for k in ('name', 'name_en', 'description', 'description_en')) or not secure_url(item['url']):
                raise ValueError('Missing bilingual attraction content')
            photo = bundle['photos'][f'{key}-{index}']
            if not all(secure_url(photo[k]) for k in ('image', 'source')) or not photo.get('license'):
                raise ValueError('Missing licensed photo')
        main = bundle['destination_photos'][key]
        if not secure_url(main['image']) or not secure_url(main['backup']['image']):
            raise ValueError('Missing destination images')
    if previous:
        if year <= previous['selection']['year']:
            raise ValueError('Annual update must advance the year')
        if selection.get('provisional') is not False or not selection.get('coverage_verified'):
            raise ValueError('Annual coverage not verified')
        # Removed countries remain addressable by old favorites and detail URLs.
        for old in previous['catalog']:
            if old['id'] not in catalog or any(catalog[old['id']].get(k) != old.get(k) for k in ('flag', 'country', 'city', 'iata')):
                raise ValueError('Stable destination identity changed')
    return bundle


class AnnualCatalog:
    def __init__(self, directory=None, source=None, automatic=True, interval=86400):
        self.directory = Path(directory) if directory else None
        self.source = source
        self.automatic = automatic
        self.interval = interval
        self.lock = threading.Lock()
        self.checking = False
        self.last_attempt = 0
        self.status = {'state': 'idle', 'checked_at': None}
        self.disk_signatures = {}
        self.bundle = validate_bundle(seed_bundle())
        if self.directory:
            try:
                candidate = json.loads((self.directory / 'current.json').read_text(encoding='utf-8'))
                validate_bundle(candidate)
                if candidate['selection']['year'] >= self.bundle['selection']['year']:
                    self.bundle = candidate
            except (OSError, ValueError, KeyError, TypeError):
                pass
            try:
                status = json.loads((self.directory / 'status.json').read_text(encoding='utf-8'))
                self.last_attempt = float(status['attempt_time'])
                self.status = {k: status[k] for k in ('state', 'checked_at')}
            except (OSError, ValueError, KeyError, TypeError):
                pass

    def snapshot(self):
        # Published bundles are immutable; callers must not modify them.
        self._sync_disk()
        with self.lock:
            return self.bundle

    def _sync_disk(self):
        """Observe atomic publications from the CLI or another worker."""
        if not self.directory:
            return
        with self.lock:
            for filename in ('current.json', 'status.json'):
                path = self.directory / filename
                try:
                    stat = path.stat()
                    signature = (stat.st_mtime_ns, stat.st_size)
                    if signature == self.disk_signatures.get(filename):
                        continue
                    value = json.loads(path.read_text(encoding='utf-8'))
                    if filename == 'current.json':
                        validate_bundle(value)
                        if value['selection']['year'] >= self.bundle['selection']['year']:
                            self.bundle = value
                    elif float(value['attempt_time']) > self.last_attempt:
                        self.last_attempt = float(value['attempt_time'])
                        self.status = {k: value[k] for k in ('state', 'checked_at')}
                    self.disk_signatures[filename] = signature
                except (OSError, ValueError, KeyError, TypeError):
                    # Incomplete external writes cannot replace valid memory.
                    continue

    def public(self):
        self._sync_disk()
        with self.lock:
            return {**self.bundle, 'update_status': {**self.status, 'state': 'checking' if self.checking else self.status['state']}}

    def maybe_refresh(self):
        if not self.automatic:
            return
        with self.lock:
            if self.checking or time.time() - self.last_attempt < self.interval:
                return
            self.checking = True
        threading.Thread(target=self._refresh, daemon=True, name='annual-catalog').start()

    def refresh(self):
        """Explicit CLI/test entry point; no public write endpoint."""
        with self.lock:
            if self.checking:
                return False
            self.checking = True
        return self._refresh()

    def _write(self, filename, value):
        if not self.directory:
            return
        self.directory.mkdir(parents=True, exist_ok=True)
        path = self.directory / filename
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=self.directory,
                                             prefix=filename+'.', suffix='.tmp', delete=False) as stream:
                temporary = Path(stream.name)
                json.dump(value, stream, ensure_ascii=False, allow_nan=False)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if temporary:
                temporary.unlink(missing_ok=True)

    def _refresh(self):
        state = 'fallback'
        try:
            if self.source is None:
                from tourism_catalog_source import TourismSource
                self.source = TourismSource()
            previous = self.snapshot()
            candidate = self.source.build(copy.deepcopy(previous))
            if candidate is None:
                state = 'up_to_date'
            else:
                validate_bundle(candidate, previous)
                self._write('current.json', candidate)
                with self.lock:
                    self.bundle = candidate
                state = 'updated'
        except Exception as error:
            # Neither provider bodies nor credentials/errors are exposed to visitors.
            logging.getLogger(__name__).warning('Annual catalog retained previous version (%s)', type(error).__name__)
            state = 'fallback'
        finally:
            with self.lock:
                self.last_attempt = time.time()
                self.status = {'state': state, 'checked_at': datetime.now(timezone.utc).isoformat()}
                self.checking = False
                status = {**self.status, 'attempt_time': self.last_attempt}
            try:
                self._write('status.json', status)
            except OSError:
                pass
        return state == 'updated'
