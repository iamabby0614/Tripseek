import io
import unittest
from urllib.error import HTTPError
from unittest.mock import patch

from gemini import AssistantQuotaError, GeminiAssistant
from app import create_app


class QuotaTests(unittest.TestCase):
    def test_retired_free_model_switches_once_to_free_router(self):
        import json
        assistant = GeminiAssistant('test-key', 'retired/model:free')
        response = io.BytesIO(json.dumps({'choices': [{'message': {'content': '完成'}, 'finish_reason': 'stop'}]}).encode())
        failure = HTTPError('https://openrouter.ai', 404, 'not found', {}, io.BytesIO(b'{}'))
        with patch('gemini.urlopen', side_effect=[failure, response]) as provider:
            assistant.fetch({'messages': [{'role': 'user', 'content': 'hello'}]})
        self.assertEqual(assistant.model, 'openrouter/free')
        self.assertEqual(provider.call_count, 2)

    def test_quota_response_stops_repeated_provider_calls(self):
        for status in (402, 429, 403):
            with self.subTest(status=status):
                assistant = GeminiAssistant('test-key', 'openrouter/free')
                failure = HTTPError('https://openrouter.ai', status, 'limited',
                                    {'Retry-After': '120'}, io.BytesIO(b'{"error":"credits exhausted"}'))
                with patch('gemini.urlopen', side_effect=failure) as provider:
                    for _ in range(2):
                        with self.assertRaises(AssistantQuotaError):
                            assistant.fetch({'messages': [{'role': 'user', 'content': 'hello'}]})
                    self.assertEqual(provider.call_count, 1)

    def test_chat_returns_safe_frontend_message(self):
        app = create_app({'TESTING': True, 'SQLALCHEMY_DATABASE_URI': 'sqlite://',
                          'SQLALCHEMY_ENGINE_OPTIONS': {},
                          'OPENROUTER_API_KEY': 'test-key'})
        with patch.object(app.extensions['assistant'], 'answer', side_effect=AssistantQuotaError(60)):
            response = app.test_client().post('/api/chat', json={'question': 'hello'})
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json['code'], 'ai_quota_exceeded')
        self.assertIn('額度', response.json['error'])
        self.assertEqual(response.headers['Retry-After'], '60')


if __name__ == '__main__':
    unittest.main()
