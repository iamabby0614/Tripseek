import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import Mock
from unittest.mock import patch, MagicMock
import json
import gzip
import io
import tempfile
import time
from threading import Barrier
from flights import FlightSearch, FlightTemporaryError, FlightQuotaError, FlightError

class FlightSpeedTests(unittest.TestCase):
    def test_ready_page_returns_before_slow_routes_and_all_background_routes_finish(self):
        for warm in (False, True):
            with self.subTest(warm=warm):
                catalog = [{'id': i, 'iata': f'A{i:02}', 'country': 'test', 'city': str(i)} for i in range(34)]
                flights = FlightSearch('test', catalog)
                form = {'origin': '台北 (TPE)', 'start': '2099-12-20', 'end': '2099-12-25', 'budget': 10000000}
                release = Event()
                def quote(destination):
                    return {**destination, 'price': 9000, 'currency': 'TWD', 'segments': [{'airline': 'Test'}]}
                if warm:
                    for destination in catalog[:4]:
                        key = json.dumps(flights.route_params(destination, form), sort_keys=True)
                        flights.route_cache[key] = (time.time(), quote(destination))
                def route(destination, form):
                    if destination['id'] >= 4:
                        if not release.wait(4):
                            raise FlightTemporaryError('test route was not released')
                    return quote(destination), warm and destination['id'] < 4
                flights.route = Mock(side_effect=route)
                with ThreadPoolExecutor(max_workers=1) as pool:
                    task = pool.submit(flights.search, form, deadline=3, first_results=4, first_results_budget=10000)
                    try:
                        result = task.result(timeout=2)
                        self.assertEqual(len(result['destinations']), 4)
                        self.assertEqual(result['pending_count'], 30)
                    finally:
                        release.set()
                    end = time.monotonic() + 3
                    while time.monotonic() < end:
                        _, updated = flights.snapshot(result['search_id'])
                        if not updated['pending_count']:
                            break
                        time.sleep(.01)
                self.assertEqual(updated['pending_count'], 0)
                self.assertEqual(len(updated['destinations']), 34)
                self.assertEqual(updated['errors'], [])
                self.assertEqual(flights.route.call_count, 34)

    def test_expensive_fast_routes_do_not_count_towards_the_ready_page(self):
        catalog = [{'id': i, 'city': str(i)} for i in range(5)]
        flights = FlightSearch('test', catalog)
        flights.route = Mock(side_effect=lambda d, form: ({**d, 'price': 20000 if d['id'] < 4 else 9000}, False))
        result = flights.search({'budget': 10000000}, deadline=3, first_results=4, first_results_budget=10000)
        self.assertEqual(result['pending_count'], 0)
        self.assertEqual(len(result['destinations']), 5)

    def test_initial_wait_deadline_does_not_cancel_queued_homepage_routes(self):
        catalog = [{'id': i, 'city': str(i)} for i in range(34)]
        flights = FlightSearch('test', catalog)
        release = Event()
        def route(destination, form):
            if not release.wait(3):
                raise FlightTemporaryError('test route was not released')
            return {**destination,'price':9000},False
        flights.route = Mock(side_effect=route)
        try:
            result = flights.search({'budget':20000},deadline=.02,first_results=4)
            self.assertEqual(result['pending_count'],34)
        finally:
            release.set()
        end=time.monotonic()+3
        while time.monotonic()<end:
            _,updated=flights.snapshot(result['search_id'])
            if not updated['pending_count']:break
            time.sleep(.01)
        self.assertEqual(flights.route.call_count,34)
        self.assertEqual(updated['pending_count'],0)
        self.assertEqual(updated['errors'],[])
        self.assertEqual(len(updated['destinations']),34)

    def test_departed_cached_routes_refresh_in_parallel(self):
        catalog = [{'id': i, 'iata': f'A{i:02}', 'country': 'test', 'city': str(i)} for i in range(4)]
        f = FlightSearch('test', catalog)
        form = {'origin': '台北 (TPE)', 'start': '2026-12-20', 'end': '2026-12-25', 'budget': 20000}
        for destination in catalog:
            key = json.dumps(f.route_params(destination, form), sort_keys=True)
            f.route_cache[key] = (time.time(), {'segments': [{'departure_airport': {'time': '2000-01-01 08:00'}}]})
        barrier = Barrier(4)
        def fetch(params):
            barrier.wait(timeout=3)
            return {'best_flights': [{'price': 9000, 'flights': [{'airline': 'Test'}]}]}
        f.fetch = Mock(side_effect=fetch)
        result = f.search(form)
        self.assertEqual(len(result['destinations']), 4)
        self.assertEqual(result['cached_routes'], 0)
        self.assertEqual(f.fetch.call_count, 4)

    def test_gzip_provider_payload_is_requested_and_decoded(self):
        f = FlightSearch('test', [])
        response = io.BytesIO(gzip.compress(json.dumps({'search_metadata': {'status': 'Success'}, 'best_flights': []}).encode()))
        response.headers = {'Content-Encoding': 'gzip'}
        with patch('flights.urlopen', return_value=response) as network:
            result = f.fetch({'engine': 'google_flights'})
        self.assertEqual(result['best_flights'], [])
        self.assertEqual(network.call_args.args[0].get_header('Accept-encoding'), 'gzip')

    def test_batch_persists_the_cache_once_instead_of_per_route(self):
        catalog = [{'id': i, 'iata': f'A{i:02}', 'country': 'test', 'city': str(i)} for i in range(28)]
        f = FlightSearch('test', catalog)
        f.fetch = Mock(return_value={'best_flights': [{'price': 9000, 'flights': [{'airline': 'Test'}]}]})
        with patch.object(f, '_save_cache') as save:
            result = f.search({'origin': '台北 (TPE)', 'start': '2026-12-20', 'end': '2026-12-25', 'budget': 20000})
        self.assertEqual(len(result['destinations']), 28)
        self.assertEqual(save.call_count, 1)

    def test_all_28_routes_can_start_without_waiting_for_an_earlier_batch(self):
        catalog = [{'id': i, 'iata': f'A{i:02}', 'country': 'test', 'city': str(i)} for i in range(28)]
        f = FlightSearch('test', catalog)
        barrier = Barrier(28)
        def fetch(params):
            barrier.wait(timeout=4)
            return {'best_flights': [{'price': 9000, 'flights': [{'airline': 'Test'}]}]}
        f.fetch = Mock(side_effect=fetch)
        result = f.search({'origin': '台北 (TPE)', 'start': '2026-12-01', 'end': '2026-12-06', 'budget': 20000})
        self.assertEqual(len(result['destinations']), 28)
        self.assertEqual(f.fetch.call_count, 28)

    def test_slow_timeout_is_not_repeated_for_another_full_wait(self):
        f = FlightSearch('test', [])
        f.fetch = Mock(side_effect=FlightTemporaryError('timeout'))
        with patch('flights.time.monotonic', side_effect=[100, 125]):
            with self.assertRaises(FlightTemporaryError):
                f.route({'id': 2, 'iata': 'ICN'}, {'origin': '台北 (TPE)', 'start': '2026-12-01', 'end': '2026-12-06'})
        self.assertEqual(f.fetch.call_count, 1)

    def test_real_cache_survives_restart_and_respects_ttl_language_and_key(self):
        destination = {'id': 2, 'iata': 'ICN'}
        form = {'origin': '台北 (TPE)', 'start': '2026-12-01', 'end': '2026-12-06'}
        quote = {'best_flights': [{'price': 9000, 'flights': [{'airline': 'Test'}]}]}
        with tempfile.TemporaryDirectory() as directory:
            f = FlightSearch('private-test-key', [], cache_dir=directory)
            f.fetch = Mock(return_value=quote)
            f.route(destination, form)
            self.assertNotIn('private-test-key', f.cache_file.read_text(encoding='utf-8'))
            again = FlightSearch('private-test-key', [], cache_dir=directory)
            again.fetch = Mock(return_value=quote)
            self.assertTrue(again.route(destination, form)[1])
            again.fetch.assert_not_called()
            again.route(destination, {**form, 'locale': 'en'})
            self.assertEqual(again.fetch.call_count, 1)
            changed = FlightSearch('another-key', [], cache_dir=directory)
            changed.fetch = Mock(return_value=quote)
            self.assertFalse(changed.route(destination, form)[1])
            data = json.loads(f.cache_file.read_text(encoding='utf-8'))
            for entry in data['routes'].values(): entry[0] = time.time() - 601
            f.cache_file.write_text(json.dumps(data), encoding='utf-8')
            expired = FlightSearch('private-test-key', [], cache_dir=directory)
            expired.fetch = Mock(return_value=quote)
            self.assertFalse(expired.route(destination, form)[1])

    def test_empty_provider_result_is_not_a_search_failure(self):
        f = FlightSearch('test', [{'id': 2, 'iata': 'ICN', 'city': '首爾', 'country': '韓國'}])
        form = {'origin': '台北 (TPE)', 'start': '2026-12-01', 'end': '2026-12-06', 'budget': 20000, 'country': '韓國'}
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({
            'search_metadata': {'status': 'Error'},
            'error': "Google Flights hasn't returned any results for this query."
        }).encode()
        with patch('flights.urlopen', return_value=response) as network:
            result = f.search(form)
        self.assertTrue(result['no_flights'])
        self.assertFalse(result['partial'])
        self.assertEqual(result['errors'], [])
        self.assertEqual(network.call_count, 1)
        f.fetch = Mock(side_effect=AssertionError('Should reuse cached empty result'))
        self.assertTrue(f.search({**form, 'country': ''})['no_flights'])

    def test_over_budget_is_distinct_from_no_flights(self):
        f = FlightSearch('test', [{'id': 2, 'iata': 'ICN', 'city': '首爾', 'country': '韓國'}])
        f.fetch = Mock(return_value={'best_flights': [{'price': 9000, 'flights': [{'airline': 'Test'}]}]})
        result = f.search({'origin': '台北 (TPE)', 'start': '2026-12-01', 'end': '2026-12-06', 'budget': 1000})
        self.assertEqual(result['destinations'], [])
        self.assertFalse(result['no_flights'])
        self.assertEqual(result['available_count'], 1)

    def test_temporary_failure_retries_then_caches_recovered_quote(self):
        f = FlightSearch('test', [{'id': 2, 'iata': 'ICN', 'city': '首爾', 'country': '韓國'}])
        form = {'origin': '台北 (TPE)', 'start': '2026-12-01', 'end': '2026-12-06', 'budget': 20000}
        quote = {'best_flights': [{'price': 9000, 'flights': [{'airline': 'Test'}]}]}
        f.fetch = Mock(side_effect=[FlightTemporaryError('timeout'), quote])
        result = f.search(form)
        self.assertFalse(result['partial'])
        self.assertEqual(result['destinations'][0]['price'], 9000)
        f.search(form)
        self.assertEqual(f.fetch.call_count, 2)

    def test_permanent_failure_is_not_retried(self):
        f = FlightSearch('test', [{'id': 2, 'iata': 'ICN', 'city': '首爾', 'country': '韓國'}])
        f.fetch = Mock(side_effect=FlightError('invalid key'))
        form = {'origin': '台北 (TPE)', 'start': '2026-12-01', 'end': '2026-12-06', 'budget': 20000}
        with self.assertRaises(FlightError):
            f.search(form)
        self.assertEqual(f.fetch.call_count, 1)

    def test_quota_failure_keeps_successful_real_results(self):
        f = FlightSearch('test', [{'id': 1, 'city': '大阪'}, {'id': 2, 'city': '首爾'}])
        def route(destination, form):
            if destination['id'] == 2:
                raise FlightQuotaError('額度已用完')
            return {'id': 1, 'price': 9000, 'currency': 'TWD'}, False
        f.route = Mock(side_effect=route)
        result = f.search({'budget': 20000})
        self.assertFalse(result['demo'])
        self.assertEqual(len(result['destinations']), 1)
        self.assertTrue(result['partial'])
        self.assertTrue(result['errors'][0]['quota'])

    def test_four_cached_cards_arrive_before_cold_routes(self):
        catalog = [{'id': i, 'iata': f'A{i:02}', 'city': str(i), 'country': 'test'} for i in range(16)]
        f = FlightSearch('test', catalog)
        form = {'origin': '台北 (TPE)', 'start': '2026-11-01', 'end': '2026-11-06', 'budget': 20000}
        f.fetch = Mock(return_value={'best_flights': [{'price': 9000, 'flights': [{'airline': 'Test'}]}]})
        for d in catalog[-4:]:
            f.route(d, form)
        first_batch, release = Event(), Event()
        def cold(params):
            self.assertTrue(release.wait(3))
            return {'best_flights': [{'price': 10000, 'flights': [{'airline': 'Test'}]}]}
        f.fetch = Mock(side_effect=cold)
        def progress(result):
            if len(result['destinations']) == 4:
                first_batch.set()
        with ThreadPoolExecutor(max_workers=1) as pool:
            task = pool.submit(f.search, form, progress)
            try:
                self.assertTrue(first_batch.wait(2), 'First page waited for cold routes')
                self.assertFalse(task.done())
            finally:
                release.set()
            result = task.result(timeout=5)
        self.assertEqual(len(result['destinations']), 16)
        self.assertEqual(result['cached_routes'], 4)
        self.assertEqual(f.fetch.call_count, 12)

    def test_budget_change_reuses_actual_route_quotes(self):
        f = FlightSearch('test', [{'id': 2, 'iata': 'ICN', 'city': '首爾', 'country': '韓國'}])
        f.fetch = Mock(return_value={'search_metadata': {'status': 'Success'}, 'best_flights': [{'price': 9000, 'flights': [{'airline': 'Test'}]}]})
        form = {'origin': '台北 (TPE)', 'start': '2026-11-01', 'end': '2026-11-06', 'budget': 8000}
        self.assertEqual(f.search(form)['destinations'], [])
        result = f.search({**form, 'budget': 20000})
        self.assertEqual(result['destinations'][0]['price'], 9000)
        self.assertFalse(result['demo'])
        self.assertEqual(f.fetch.call_count, 1)

    def test_parallel_identical_routes_use_one_provider_request_and_cache(self):
        f = FlightSearch('test', [])
        entered, release = Event(), Event()
        def fetch(params):
            entered.set()
            self.assertTrue(release.wait(3))
            return {'search_metadata': {'status': 'Success'}}
        f.fetch = Mock(side_effect=fetch)
        d = {'id': 2, 'iata': 'ICN'}
        form = {'origin': '台北 (TPE)', 'start': '2026-11-01', 'end': '2026-11-06'}
        with ThreadPoolExecutor(max_workers=4) as pool:
            tasks = [pool.submit(f.route, d, form) for _ in range(4)]
            self.assertTrue(entered.wait(3))
            release.set()
            for task in tasks:
                self.assertIsNone(task.result()[0])
        f.route(d, form)
        self.assertEqual(f.fetch.call_count, 1)
        f.route(d, {**form, 'end': '2026-11-07'})
        self.assertEqual(f.fetch.call_count, 2)
