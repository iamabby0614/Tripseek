import unittest
from unittest.mock import Mock, patch

from app import create_app
from gemini import GeminiAssistant
from flights import FlightSearch
from travel_web import TravelWeb
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from urllib.parse import parse_qs, urlparse


def completion(text='Travel advice', finish='STOP'):
    return {'candidates': [{'finishReason': finish, 'content': {'parts': [{'text': text}]}}]}


class LanguageTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({'TESTING': True, 'SQLALCHEMY_DATABASE_URI': 'sqlite://',
                               'SQLALCHEMY_ENGINE_OPTIONS': {}, 'OPENROUTER_API_KEY': 'test-key'})

    def test_routes_forward_locale_and_default_to_chinese(self):
        assistant = self.app.extensions['assistant']
        with patch.object(assistant, 'answer', return_value={'answer': 'Advice'}) as answer:
            client = self.app.test_client()
            for locale, expected in [('en', 'en'), ('zh-TW', 'zh-TW'), ('unknown', 'zh-TW')]:
                self.assertEqual(client.post('/api/chat', json={'question': 'Travel advice', 'locale': locale}).status_code, 200)
                self.assertEqual(answer.call_args.args[2]['response_locale'], expected)
                self.assertEqual(client.post('/api/guides', json={'country': 'Japan', 'locale': locale}).status_code, 200)
                self.assertEqual(answer.call_args.args[2]['response_locale'], expected)
            client.post('/api/chat', json={'question': 'Advice'})
            self.assertEqual(answer.call_args.args[2]['response_locale'], 'zh-TW')

    def test_language_specific_prompts_and_separate_cached_answers(self):
        assistant = GeminiAssistant('test-key')
        assistant.fetch = Mock(return_value=completion())
        for locale in ['en', 'zh-TW', 'en']:
            assistant.answer('Travel tips', [], {'response_locale': locale})
        self.assertEqual(assistant.fetch.call_count, 2)
        self.assertIn('使用 English 回答', assistant.fetch.call_args_list[0].args[0]['messages'][0]['content'])
        self.assertIn('使用 繁體中文 回答', assistant.fetch.call_args_list[1].args[0]['messages'][0]['content'])

    def test_english_guide_and_shortened_retry_stay_english(self):
        assistant = GeminiAssistant('test-key')
        assistant.fetch = Mock(side_effect=[completion('Partial', 'MAX_TOKENS'), completion()])
        assistant.answer('Japan guide', [], {'response_locale': 'en', 'guide_request': {'country': 'Japan'}})
        prompt = assistant.fetch.call_args_list[0].args[0]['messages'][0]['content']
        self.assertIn('直接輸出 English 攻略', prompt)
        self.assertNotIn('純繁體中文', prompt)
        self.assertIn('in English', assistant.fetch.call_args.args[0]['messages'][-1]['content'])

    def test_flight_route_language_and_cache_separation(self):
        flight = FlightSearch('test-key', [])
        destination = {'id': 1, 'iata': 'KIX', 'country': '日本', 'city': '大阪'}
        form = {'origin': '台北 (TPE)', 'start': '2026-12-20', 'end': '2026-12-25'}
        def response(params):
            name = 'Kansai International Airport' if params['hl'] == 'en' else '關西國際機場'
            return {'best_flights': [{'price': 9000, 'flights': [{'airline': 'Test', 'arrival_airport': {'name': name}}]}]}
        flight.fetch = Mock(side_effect=response)
        chinese, _ = flight.route(destination, form)
        english, _ = flight.route(destination, {**form, 'locale': 'en'})
        again, cached = flight.route(destination, {**form, 'locale': 'en'})
        self.assertEqual(flight.fetch.call_count, 2)
        self.assertEqual(chinese['segments'][0]['arrival_airport']['name'], '關西國際機場')
        self.assertEqual(english['segments'][0]['arrival_airport']['name'], 'Kansai International Airport')
        self.assertTrue(cached)
        self.assertEqual(again['price'], 9000)
        self.assertEqual(english['currency'], 'TWD')
        self.assertEqual(english['city'], '大阪')  # Keep identifiers stable for filters and favorites.

    def test_concurrent_languages_are_not_coalesced(self):
        flight = FlightSearch('test-key', [])
        destination = {'id': 1, 'iata': 'KIX', 'country': '日本', 'city': '大阪'}
        form = {'origin': '台北 (TPE)', 'start': '2026-12-20', 'end': '2026-12-25'}
        barrier = Barrier(2)
        def response(params):
            barrier.wait(timeout=3)
            return {'best_flights': [{'price': 9000, 'flights': [{'airline': params['hl']}]}]}
        flight.fetch = Mock(side_effect=response)
        with ThreadPoolExecutor(max_workers=2) as pool:
            a = pool.submit(flight.route, destination, form)
            b = pool.submit(flight.route, destination, {**form, 'locale': 'en'})
            self.assertEqual(a.result()[0]['segments'][0]['airline'], 'zh-tw')
            self.assertEqual(b.result()[0]['segments'][0]['airline'], 'en')


    def test_english_web_search_and_cache_separation(self):
        fetch = Mock(return_value={'organic_results': [{'title': 'Travel guide', 'link': 'https://example.com/guide', 'snippet': 'Advice'}]})
        web = TravelWeb(fetch)
        with patch('official_advisories.search', return_value={'sources': []}):
            web.search('Japan travel guide', locale='en')
            web.search('Japan travel guide', locale='en')
            self.assertEqual(fetch.call_count, 2)
            self.assertTrue(all(c.args[0]['hl'] == 'en' for c in fetch.call_args_list))
            web.search('Japan travel guide')
        self.assertEqual(fetch.call_count, 4)
        self.assertEqual(fetch.call_args.args[0]['hl'], 'zh-tw')


if __name__ == '__main__':
    unittest.main()
