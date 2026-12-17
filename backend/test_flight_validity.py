import unittest
from datetime import datetime, timezone
from unittest.mock import Mock, patch
from flights import FlightSearch, FlightError, valid_outbound


class FlightValidityTests(unittest.TestCase):
    def setUp(self):
        self.params = {'departure_id': 'TPE', 'arrival_id': 'YVR', 'outbound_date': '2026-12-01', 'return_date': '2026-12-06'}
        self.form = {'origin': '台北 (TPE)', 'start': '2026-12-01', 'end': '2026-12-06', 'budget': 50000}
        self.destination = {'id': 14, 'iata': 'YVR', 'country': '加拿大', 'city': '溫哥華'}
        self.segments = [
            {'flight_number': 'UA 852', 'departure_airport': {'id': 'TPE', 'time': '2026-12-01 23:20'}, 'arrival_airport': {'id': 'SFO', 'time': '2026-12-01 19:00'}},
            {'flight_number': 'UA 2421', 'departure_airport': {'id': 'SFO', 'time': '2026-12-02 10:15'}, 'arrival_airport': {'id': 'YVR', 'time': '2026-12-02 13:43'}},
        ]

    def test_reported_quote_is_rejected_after_2320_taiwan_departure(self):
        self.assertTrue(valid_outbound(self.segments, self.params, datetime(2026, 12, 1, 14, 49, tzinfo=timezone.utc)))
        self.assertFalse(valid_outbound(self.segments, self.params, datetime(2026, 12, 1, 15, 27, tzinfo=timezone.utc)))

    def test_other_dates_and_airports_are_rejected(self):
        now = datetime(2026, 12, 1, 14, 49, tzinfo=timezone.utc)
        self.assertFalse(valid_outbound(self.segments, {**self.params, 'outbound_date': '2026-12-02'}, now))
        self.assertFalse(valid_outbound(self.segments, {**self.params, 'arrival_id': 'SEA'}, now))
        self.assertFalse(valid_outbound(self.segments, {**self.params, 'departure_id': 'KHH'}, now))

    def test_cheapest_departed_quote_is_skipped_for_a_valid_offer(self):
        future = [{**self.segments[0], 'departure_airport': {'id': 'TPE', 'time': '2026-12-01 23:50'}, 'arrival_airport': {'id': 'YVR'}}]
        flight = FlightSearch('test-key', [self.destination])
        flight.fetch = Mock(return_value={'best_flights': [{'price': 6000, 'flights': self.segments}, {'price': 7500, 'flights': future}]})
        with patch('flights.datetime', wraps=datetime) as clock:
            clock.now.return_value = datetime(2026, 12, 1, 15, 27, tzinfo=timezone.utc)
            first, cached = flight.route(self.destination, self.form)
            self.assertEqual(first['price'], 7500)
            self.assertFalse(cached)
            clock.now.return_value = datetime(2026, 12, 1, 15, 55, tzinfo=timezone.utc)
            second, cached = flight.route(self.destination, self.form)
            self.assertIsNone(second)
            self.assertFalse(cached)
            self.assertEqual(flight.fetch.call_count, 2)

    def test_all_departed_is_no_flights_instead_of_a_demo_price(self):
        flight = FlightSearch('test-key', [self.destination])
        flight.fetch = Mock(return_value={'best_flights': [{'price': 26429, 'flights': self.segments}]})
        with patch('flights.datetime', wraps=datetime) as clock:
            clock.now.return_value = datetime(2026, 12, 1, 15, 27, tzinfo=timezone.utc)
            result = flight.search(self.form)
        self.assertEqual(result['destinations'], [])
        self.assertTrue(result['no_flights'])
        self.assertFalse(result['demo'])

    def test_mismatched_return_date_is_not_used_as_a_real_quote(self):
        flight = FlightSearch('test-key', [self.destination])
        flight.fetch = Mock(return_value={'search_parameters': {**self.params, 'return_date': '2026-12-07'}, 'best_flights': []})
        with self.assertRaisesRegex(FlightError, '搜尋條件不符'):
            flight.route(self.destination, self.form)


if __name__ == '__main__': unittest.main()
