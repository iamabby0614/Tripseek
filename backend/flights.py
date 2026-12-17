"""Real flight search, bounded cache and server-owned search snapshots."""
import copy
import hashlib
import gzip
import json
import math
import os
import ssl
import time
import tempfile
import uuid
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError as FutureTimeout
from datetime import datetime, timezone, timedelta
from threading import BoundedSemaphore, Lock, local
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

import certifi
from response_cache import ResponseCache


class FlightError(Exception):
    pass

class FlightQuotaError(FlightError):
    pass


class FlightTemporaryError(FlightError):
    """A connection or provider failure eligible for one bounded retry."""
    pass






def valid_outbound(segments, params, now=None):
    if not isinstance(segments, list) or not segments or not all(isinstance(segment, dict) for segment in segments):
        return False
    departure = segments[0].get('departure_airport') or {}
    arrival = segments[-1].get('arrival_airport') or {}
    if not isinstance(departure, dict) or not isinstance(arrival, dict): return False
    if departure.get('id') and departure['id'] != params['departure_id']: return False
    if arrival.get('id') and arrival['id'] != params['arrival_id']: return False
    stamp = departure.get('time')
    # Date-less provider records cannot be time-validated; do not invent a date.
    if not isinstance(stamp, str) or len(stamp) < 10: return True
    try: scheduled = datetime.fromisoformat(stamp)
    except ValueError: return False
    if scheduled.date().isoformat() != params['outbound_date']: return False
    # The currently supported origins TPE and KHH both use Taiwan local time.
    if scheduled.tzinfo is None: scheduled = scheduled.replace(tzinfo=timezone(timedelta(hours=8)))
    return scheduled > (now or datetime.now(timezone.utc))


class FlightSearch:
    def __init__(self, api_key, catalog, cache_dir=None):
        self.api_key = api_key
        self.catalog = catalog
        self.snapshots = {}
        self.route_cache = {}
        self.lock = Lock()
        self.disk_lock = Lock()
        self.route_context = local()
        self.provider_slots = BoundedSemaphore(28)
        self.cache_file = (Path(cache_dir) / ('routes-' + hashlib.sha256(api_key.encode()).hexdigest()[:20] + '.json')) if cache_dir and api_key else None
        self.quota_until=0
        self.ssl_context = ssl.create_default_context(cafile=certifi.where())
        # Share concurrent route requests; the existing route cache owns the TTL.
        self.inflight_routes = ResponseCache(ttl=0, capacity=200)
        self.flight_payloads = ResponseCache(ttl=300, capacity=100)
        self._load_cache()

    def _load_cache(self):
        if not self.cache_file: return
        try:
            data = json.loads(self.cache_file.read_text(encoding='utf-8'))
            if data.get('version') != 2 or not isinstance(data.get('routes'), dict): return
            now = time.time()
            for key, entry in list(data['routes'].items())[-200:]:
                if (isinstance(key, str) and isinstance(entry, list) and len(entry) == 2
                        and type(entry[0]) in (int, float) and 0 <= now - entry[0] < 600
                        and (entry[1] is None or isinstance(entry[1], dict) and entry[1].get('currency') == 'TWD'
                             and type(entry[1].get('price')) in (int, float) and math.isfinite(entry[1]['price']) and entry[1]['price'] > 0
                             and not entry[1].get('is_demo'))):
                    self.route_cache[key] = entry
        except (OSError, ValueError, TypeError, AttributeError): pass

    def _save_cache(self):
        if not self.cache_file: return
        temporary = None
        try:
            with self.disk_lock:
                with self.lock:
                    routes = {k: v for k, v in self.route_cache.items() if 0 <= time.time() - v[0] < 600}
                self.cache_file.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=self.cache_file.parent, delete=False) as output:
                    temporary = output.name
                    json.dump({'version': 2, 'routes': routes}, output, ensure_ascii=False)
                os.replace(temporary, self.cache_file)
        except (OSError, ValueError, TypeError): pass
        finally:
            if temporary:
                try: os.unlink(temporary)
                except OSError: pass

    def fetch(self, params, timeout=25):
        try:
            url = 'https://serpapi.com/search.json?' + urlencode({**params, 'api_key': self.api_key})
            request = Request(url, headers={'Accept': 'application/json', 'Accept-Encoding': 'gzip'})
            with self.provider_slots:
                with urlopen(request, timeout=min(timeout, getattr(self.route_context, 'request_timeout', timeout)), context=self.ssl_context) as response:
                    encoding = getattr(response, 'headers', {}).get('Content-Encoding', '')
                    data = json.load(gzip.GzipFile(fileobj=response) if encoding == 'gzip' else response)
        except HTTPError as exc:
            if exc.code==429:
                self.quota_until=time.time()+60
                raise FlightQuotaError('額度不足，請稍後再試。') from None
            if exc.code in (408, 500, 502, 503, 504):
                raise FlightTemporaryError('航班供應商暫時忙碌，請稍後再試。') from None
            errors = {401: 'SerpApi Key 無效，請檢查後端設定。', 403: '帳號尚無查詢權限。', 429: '查詢額度或速率已達上限，請稍後再試。'}
            raise FlightError(errors.get(exc.code, '航班服務暫時無法提供資料。')) from None
        except (URLError, TimeoutError, OSError):
            raise FlightTemporaryError('航班服務連線失敗或逾時，請稍後再試。') from None
        except ValueError:
            raise FlightTemporaryError('航班供應商回傳資料不完整，請稍後再試。') from None
        if isinstance(data, dict) and params.get('engine') == 'google_flights':
            provider_error = str(data.get('error', '')).lower().replace('’', "'")
            no_results_messages = (
                "google flights hasn't returned any results for this query",
                'no flights found',
                'no flights were found',
            )
            if (not data.get('best_flights') and not data.get('other_flights')
                    and any(message in provider_error for message in no_results_messages)):
                return {'search_metadata': {'status': 'Success'}, 'best_flights': [], 'other_flights': []}
        if not isinstance(data, dict) or data.get('error') or data.get('search_metadata', {}).get('status') != 'Success':
            raise FlightError('供應商未成功完成查詢，請稍後再試或調整日期。')
        if data.get('search_parameters', {}).get('currency', 'TWD') != 'TWD':
            raise FlightError('回傳幣別不符，已停止顯示價格。')
        return data

    def route(self, destination, form):
        key = (destination['id'], form['origin'], form['start'], form['end'], form.get('locale', 'zh-TW'))
        return self.inflight_routes.get(key, lambda: self._route(destination, form))

    def flight_data(self, params):
        # Homepage quotes and the flight picker reuse the same provider response.
        key = (self.api_key, json.dumps(params, sort_keys=True))
        return self.flight_payloads.get(key, lambda: self.fetch(params))

    def route_params(self, destination, form):
        origin = 'TPE' if form['origin'].startswith('台北') else 'KHH'
        iata = destination.get('iata') or {1: 'KIX', 2: 'ICN', 3: 'BKK', 4: 'DAD'}[destination['id']]
        return {'engine': 'google_flights', 'departure_id': origin, 'arrival_id': iata,
                  'outbound_date': form['start'], 'return_date': form['end'], 'type': 1,
                  'adults': 1, 'travel_class': 1, 'currency': 'TWD', 'hl': 'en' if form.get('locale') == 'en' else 'zh-tw', 'gl': 'tw'}
    def _route(self, destination, form):
        params = self.route_params(destination, form)
        origin, iata = params['departure_id'], params['arrival_id']
        key = json.dumps(params, sort_keys=True)
        with self.lock:
            entry = self.route_cache.get(key)
            if entry and time.time() - entry[0] < 600:
                if entry[1] is None or valid_outbound(entry[1].get('segments'), params):
                    return copy.deepcopy(entry[1]), True
                del self.route_cache[key]
                self.flight_payloads.invalidate((self.api_key, key))
        if time.time()<self.quota_until:
            raise FlightQuotaError('額度不足，請稍後再試。')
        started = time.monotonic()
        try:
            data = self.flight_data(params)
        except FlightTemporaryError:
            if getattr(self.route_context, 'fast_mode', False):
                raise
            # Retry only this failed route, keeping already streamed results.
            # Quota and authentication failures must never trigger retries.
            if time.time() < self.quota_until:
                raise FlightQuotaError('額度不足，請稍後再試。') from None
            # A slow timeout has already consumed the useful retry budget.
            if time.monotonic() - started >= 10:
                raise
            time.sleep(0.3)
            data = self.flight_data(params)
        returned = data.get('search_parameters') or {}
        if any(returned.get(field) is not None and str(returned[field]) != str(params[field])
               for field in ('departure_id', 'arrival_id', 'outbound_date', 'return_date')):
            raise FlightError('航班供應商回傳的日期或機場與搜尋條件不符，請重新查詢。')
        offers = (data.get('best_flights') or []) + (data.get('other_flights') or [])
        valid = [o for o in offers if isinstance(o, dict) and type(o.get('price')) in (int, float)
                 and math.isfinite(o['price']) and o['price'] > 0 and valid_outbound(o.get('flights'), params)]
        item = None
        if valid:
            offer = min(valid, key=lambda o: o['price'])
            segments = offer['flights']
            image = destination.get('image', '')
            for airport_group in data.get('airports', []):
                for place in airport_group.get('arrival', []):
                    candidate = place.get('image') or place.get('thumbnail') or ''
                    if not image and urlparse(candidate).scheme == 'https':
                        image = candidate
            item = {**destination, 'image': image, 'price': offer['price'], 'currency': 'TWD', 'locale': form.get('locale', 'zh-TW'),
                    'date': f"{form['start']} → {form['end']}",
                    'days': (datetime.fromisoformat(form['end']) - datetime.fromisoformat(form['start'])).days + 1,
                    'reason': '／'.join(dict.fromkeys(s.get('airline', '') for s in segments)),
                    'source': 'SerpApi / Google Flights', 'source_time': data.get('search_metadata', {}).get('created_at'),
                    'checked_at': datetime.now(timezone.utc).isoformat(), 'origin': origin, 'destination_airport': iata,
                    'departure': segments[0].get('departure_airport', {}).get('time'),
                    'arrival': segments[-1].get('arrival_airport', {}).get('time'), 'stops': len(segments) - 1,
                    'duration': offer.get('total_duration'), 'segments': [{k: s.get(k) for k in
                        ('departure_airport', 'arrival_airport', 'airline', 'flight_number', 'airplane', 'duration', 'travel_class', 'extensions')} for s in segments],
                    'layovers': offer.get('layovers', []), 'fare_features': offer.get('extensions', []),
                    'fare_type': '1 位成人・經濟艙・來回參考價',
                    'price_note': '此為搜尋時的來回參考價。回程組合、行李、退改規則與最後售價，請在售票網站確認。'}
        with self.lock:
            now = time.time()
            self.route_cache = {k: v for k, v in self.route_cache.items() if now - v[0] < 600}
            if len(self.route_cache) >= 200:
                del self.route_cache[next(iter(self.route_cache))]
            self.route_cache[key] = (now, copy.deepcopy(item))
        if not getattr(self.route_context, 'defer_save', False): self._save_cache()
        return item, False

    def search(self, form, progress=None, targets=None, deadline=None, first_results=None, first_results_budget=None):
        targets = targets if targets is not None else [d for d in self.catalog if not form.get('country') or d['country'] == form['country'] or d.get('region') == form['country']]
        if not targets:
            raise FlightError('目前沒有支援這個目的地，請從國家清單選擇。')
        if not self.api_key:
            result = self.unavailable_result(uuid.uuid4().hex)
            result['notice'] = '尚未設定航班 API Key，目前顯示展示參考資料，非即時票價。'
            return result
        no_flight_ids=set()
        def query(d):
            self.route_context.defer_save = True
            self.route_context.fast_mode = deadline is not None
            self.route_context.request_timeout = 15 if first_results is not None else min(8, deadline) if deadline else 25
            try:
                item, cached = self.route(d, form)
                if item is None:
                    with self.lock:no_flight_ids.add(d['id'])
                return item, cached, None
            except FlightError as exc:
                return None, False, {'city': d['city'], 'destination_id':d['id'], 'message': str(exc),
                    'quota': isinstance(exc, FlightQuotaError),
                    'retryable': isinstance(exc, FlightTemporaryError)}
            finally:
                self.route_context.defer_save = False
                self.route_context.fast_mode = False
                self.route_context.request_timeout = 25
        responses=[]
        search_id=uuid.uuid4().hex
        # Cached routes must not wait behind cold network requests in the pool.
        cached_targets, pending_targets = [], []
        for d in targets:
            entry = None
            params = None
            if all(k in form for k in ('origin', 'start', 'end')):
                params = self.route_params(d, form)
                key = json.dumps(params, sort_keys=True)
                with self.lock:
                    entry = self.route_cache.get(key)
            reusable = (entry and time.time()-entry[0] < 600
                        and (entry[1] is None or valid_outbound(entry[1].get('segments'), params)))
            # Departed cached flights need network I/O and must run in the pool,
            # rather than blocking every other destination in the cache loop.
            (cached_targets if reusable else pending_targets).append(d)
        def publish():
            if progress:
                partial={'destinations':sorted([r[0] for r in responses if r[0] and r[0]['price']<=form['budget']],key=lambda d:d['price']),
                    'demo':False,'search_id':search_id,'source':'SerpApi / Google Flights',
                    'checked_at':datetime.now(timezone.utc).isoformat(),'partial':True,
                    'routes_queried':len(responses),'routes_total':len(targets),
                    'notice':f'已查詢 {len(responses)}/{len(targets)} 個目的地，其他結果持續加入中。'}
                with self.lock:self.snapshots[search_id]=(time.time(),dict(form),partial)
                progress(partial)
        for d in cached_targets:
            responses.append(query(d))
            if len(responses) == 4:
                publish()
        if cached_targets:
            publish()
        executor = ThreadPoolExecutor(max_workers=min(28, max(1, len(pending_targets))))
        futures = {executor.submit(query,d):d for d in pending_targets}
        completed = set()
        def page_ready():
            limit = first_results_budget if first_results_budget is not None else form['budget']
            return bool(first_results and sum(bool(r[0] and r[0]['price'] <= limit) for r in responses) >= first_results)
        early_return = page_ready()
        try:
            if not early_return:
                for future in as_completed(futures, timeout=deadline):
                    completed.add(future)
                    responses.append(future.result())
                    publish()
                    if page_ready():
                        early_return = True
                        break
        except FutureTimeout:
            pass
        finally:
            for future, destination in futures.items():
                if future not in completed:
                    responses.append((None,False,{'city':destination['city'],'destination_id':destination['id'],
                        'message':'此目的地暫未完成查詢。','retryable':True,'pending':True}))
                    if not early_return and first_results is None:
                        future.cancel()
            # Do not make the response wait for a slow external request.
            # A ready first page leaves all remaining routes running, including queued ones.
            executor.shutdown(wait=deadline is None and not early_return,
                              cancel_futures=deadline is not None and not early_return and first_results is None)
        if any(not response[1] and response[2] is None for response in responses): self._save_cache()
        errors = [r[2] for r in responses if r[2]]
        if any(e.get('quota') for e in errors) and not any(r[0] for r in responses):
            return self.unavailable_result(search_id)
        if len(errors) == len(targets) and deadline is None:
            raise FlightError(errors[0]['message'])
        items = [r[0] for r in responses if r[0] and r[0]['price'] <= form['budget']]
        with self.lock:confirmed_empty=sorted(no_flight_ids)
        result = {'destinations': sorted(items, key=lambda d: d['price']), 'demo': False,
                  'source': 'SerpApi / Google Flights', 'search_id': search_id,
                  'checked_at': datetime.now(timezone.utc).isoformat(), 'routes_queried': len(targets),
                  'cached_routes': sum(r[1] for r in responses), 'partial': bool(errors), 'errors': errors,
                  'pending_count':sum(bool(e.get('pending')) for e in errors),
                  'no_flight_ids':confirmed_empty,
                  'available_count': sum(r[0] is not None for r in responses),
                  'no_flights': not errors and not any(r[0] for r in responses),
                  'notice': f"已查詢 {len(targets)} 個目的地，{len(items)} 個符合預算。" + (f"其中 {len(errors)} 個查詢失敗，結果未完整。" if errors else '')}
        with self.lock:
            now = time.time()
            self.snapshots = {k: v for k, v in self.snapshots.items() if now - v[0] < 1800}
            if len(self.snapshots) >= 100:
                del self.snapshots[next(iter(self.snapshots))]
            self.snapshots[result['search_id']] = (now, dict(form), result)
        if result['pending_count']:
            def complete_later(future,destination):
                try:
                    item,cached,error=future.result()
                except Exception:
                    item,cached,error=None,False,{'destination_id':destination['id'],'city':destination['city'],
                        'message':'此目的地暫時無法完成查詢。','retryable':True}
                with self.lock:
                    entry=self.snapshots.get(search_id)
                    if not entry:return
                    current=copy.deepcopy(entry[2])
                    if not any(e.get('pending') and e.get('destination_id')==destination['id'] for e in current['errors']):return
                    current['errors']=[e for e in current['errors'] if e.get('destination_id')!=destination['id']]
                    if error:current['errors'].append(error)
                    elif item:
                        current['available_count']+=1
                        if item['price']<=form['budget']:
                            current['destinations']=[d for d in current['destinations'] if d['id']!=item['id']]+[item]
                            current['destinations'].sort(key=lambda d:d['price'])
                    else:
                        current['no_flight_ids']=sorted(set(current.get('no_flight_ids',[]))|{destination['id']})
                    current['cached_routes']+=int(cached)
                    current['pending_count']=sum(bool(e.get('pending')) for e in current['errors'])
                    current['partial']=bool(current['errors'])
                    current['no_flights']=not current['errors'] and not current['destinations']
                    self.snapshots[search_id]=(entry[0],entry[1],current)
                if not current['pending_count']:self._save_cache()
            for future,destination in futures.items():
                if future not in completed:
                    future.add_done_callback(lambda f,d=destination:complete_later(f,d))
        return result

    def unavailable_result(self,search_id):
        # Presentation examples belong to the frontend, never fabricate server quotes.
        return {'destinations':[], 'demo':True, 'search_id':search_id, 'partial':False,
                'source':'unavailable', 'notice':'額度不足，暫時無法確認機票參考價。'}

    def snapshot(self, search_id):
        if not isinstance(search_id, str):
            raise FlightError('請先搜尋航班。')
        with self.lock:
            entry = self.snapshots.get(search_id)
            if not entry or time.time() - entry[0] > 1800:
                raise FlightError('搜尋資料已過期或後端已重啟，請重新搜尋。')
            return entry[1], entry[2]
