import io
import json
import unittest
from threading import Event
from unittest.mock import Mock, patch
from app import create_app
from gemini import GeminiAssistant, GeminiError, AssistantQuotaError


def completion(text='回答完成'):
    return {'candidates': [{'finishReason': 'STOP', 'content': {'parts': [{'text': text}]}}]}


class ChatStreamTests(unittest.TestCase):
    def test_internal_stream_failure_has_a_safe_fallback_status(self):
        app = create_app({'TESTING':True,'SQLALCHEMY_DATABASE_URI':'sqlite://','SQLALCHEMY_ENGINE_OPTIONS':{}})
        with patch.object(app.extensions['assistant'],'answer',side_effect=RuntimeError('private diagnostic')):
            response=app.test_client().post('/api/chat',json={'question':'Hi'},headers={'Accept':'application/x-ndjson'})
            event=json.loads(response.get_data(as_text=True).strip())
        self.assertEqual(event['status'],503)
        self.assertEqual(event['code'],'assistant_unavailable')
        self.assertNotIn('private diagnostic',str(event))
    def test_provider_stream_emits_only_visible_text_before_final_completion(self):
        wire = (': keepalive\n\n'
                'data: {"choices":[{"delta":{"reasoning":"private reasoning"}}]}\n\n'
                'data: {"choices":[{"delta":{"content":"Hello "}}]}\n\n'
                'data: {"choices":[{"delta":{"content":"世界"}}]}\n\n'
                'data: {"choices":[{"delta":null,"finish_reason":"stop"}]}\n\n'
                'data: [DONE]\n\n').encode()
        assistant = GeminiAssistant('test-key')
        chunks = []
        with patch('gemini.urlopen', return_value=io.BytesIO(wire)) as network:
            result = assistant.fetch({'messages': [{'role': 'user', 'content': 'Hi'}], 'fast': True, 'on_delta': chunks.append})
        self.assertEqual(chunks, ['Hello ', '世界'])
        self.assertEqual(result['candidates'][0]['content']['parts'][0]['text'], 'Hello 世界')
        sent = json.loads(network.call_args.args[0].data)
        self.assertTrue(sent['stream'])
        self.assertEqual(sent['provider']['sort'], 'latency')
        self.assertFalse(sent['reasoning']['enabled'])

    def test_interrupted_stream_is_not_reported_as_complete(self):
        assistant = GeminiAssistant('test-key')
        wire = io.BytesIO(b'data: {"choices":[{"delta":{"content":"partial"}}]}\n\n')
        with patch('gemini.urlopen', return_value=wire):
            with self.assertRaisesRegex(GeminiError, '中斷'):
                assistant.fetch({'messages': [{'role': 'user', 'content': 'Hi'}], 'on_delta': lambda text: None})

    def test_streamed_quota_error_keeps_the_existing_cooldown(self):
        assistant = GeminiAssistant('test-key')
        with patch('gemini.urlopen', return_value=io.BytesIO(b'data: {"error":{"code":429}}\n\n')):
            with self.assertRaises(AssistantQuotaError):
                assistant.fetch({'messages': [{'role': 'user', 'content': 'Hi'}], 'on_delta': lambda text: None})
        self.assertGreater(assistant.quota_until, 0)

    def test_regular_attractions_skip_search_but_current_safety_visa_weather_do_not(self):
        assistant = GeminiAssistant('test-key')
        assistant.fetch = Mock(return_value=completion())
        assistant.web_search = Mock()
        assistant.web_search.search.return_value = {'sources': [], 'notice': 'No sources'}
        assistant.answer('大阪推薦哪些景點？', [], {})
        assistant.web_search.search.assert_not_called()
        for question in ['現在去伊朗安全嗎？', 'Japan visa requirements', 'Tokyo weather today']:
            assistant.answer(question, [], {})
        self.assertEqual(assistant.web_search.search.call_count, 3)

    def test_endpoint_flushes_text_before_generation_finishes(self):
        app = create_app({'TESTING': True, 'SQLALCHEMY_DATABASE_URI': 'sqlite://', 'SQLALCHEMY_ENGINE_OPTIONS': {}})
        release = Event()
        def answer(question, history, context, safety, on_delta):
            on_delta('先顯示這段')
            if not release.wait(3): raise RuntimeError('test timed out')
            return {'answer': '先顯示這段，回答完成', 'demo': False}
        with patch.object(app.extensions['assistant'], 'answer', side_effect=answer):
            response = app.test_client().post('/api/chat', json={'question': 'Hi'}, headers={'Accept': 'application/x-ndjson'}, buffered=False)
            try:
                first = next(response.response)
                self.assertIn('先顯示這段', first.decode())
                self.assertNotIn('done', first.decode())
            finally: release.set()
            remaining = b''.join(response.response).decode()
        self.assertIn('"done": true', remaining)
        self.assertIn('回答完成', remaining)


if __name__ == '__main__': unittest.main()
