import tempfile
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from daily_usage import DailyUsage, RedisDailyUsage, UsageUnavailable
from app import create_app

class DailyUsageTests(unittest.TestCase):
    def test_concurrent_requests_and_restarts_keep_the_shared_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'usage.sqlite3'
            usage=DailyUsage(path,3)
            with ThreadPoolExecutor(max_workers=8) as pool:
                accepted=list(pool.map(lambda _:usage.reserve(),range(12)))
            self.assertEqual(sum(accepted),3)
            self.assertFalse(DailyUsage(path,3).reserve())

    def test_quota_blocks_both_chat_and_guides_before_model_calls(self):
        with tempfile.TemporaryDirectory() as directory:
            app=create_app({'TESTING':True,'AI_DAILY_LIMIT':1,'AI_USAGE_PATH':str(Path(directory)/'usage.sqlite3'),
                'SQLALCHEMY_DATABASE_URI':'sqlite://','SQLALCHEMY_ENGINE_OPTIONS':{},
                'FRONTEND_ORIGINS':'https://example.github.io'})
            client=app.test_client()
            with patch.object(app.extensions['assistant'],'answer',return_value={'answer':'Real model response','demo':False}) as answer:
                self.assertEqual(client.post('/api/chat',json={'question':'推薦日本景點'}).status_code,200)
                self.assertEqual(client.post('/api/chat',json={'question':'其他景點'},headers={'Accept':'application/x-ndjson'}).status_code,429)
                self.assertEqual(client.post('/api/guides',json={'country':'日本'}).status_code,429)
                self.assertEqual(answer.call_count,1)
            allowed=client.options('/api/chat',headers={'Origin':'https://example.github.io','Access-Control-Request-Method':'POST'})
            self.assertEqual(allowed.headers['Access-Control-Allow-Origin'],'https://example.github.io')
            denied=client.options('/api/chat',headers={'Origin':'https://other.example'})
            self.assertNotIn('Access-Control-Allow-Origin',denied.headers)


class RedisDailyUsageTests(unittest.TestCase):
    def test_quota_and_allowed_responses(self):
        import io
        import json
        usage = RedisDailyUsage('https://example.upstash.io', 'private-token', 20)
        for result in (0, 1):
            with patch('urllib.request.urlopen', return_value=io.BytesIO(json.dumps({'result': result}).encode())) as call:
                self.assertEqual(usage.reserve(), bool(result))
                command = json.loads(call.call_args.args[0].data)
                self.assertEqual(command[0], 'EVAL')
                self.assertEqual(command[-1], '20')

    def test_store_failure_blocks_model_and_does_not_leak_secrets(self):
        app = create_app({'TESTING': True, 'AI_DAILY_LIMIT': 20, 'AI_USAGE_BACKEND': 'redis',
            'UPSTASH_REDIS_REST_URL': 'https://example.upstash.io', 'UPSTASH_REDIS_REST_TOKEN': 'private-token',
            'SQLALCHEMY_DATABASE_URI': 'sqlite://', 'SQLALCHEMY_ENGINE_OPTIONS': {}})
        with patch('urllib.request.urlopen', side_effect=OSError('private-token')), patch.object(app.extensions['assistant'], 'answer') as answer:
            response = app.test_client().post('/api/chat', json={'question': '推薦日本景點'})
            self.assertEqual(response.status_code, 503)
            self.assertNotIn('private-token', response.get_data(as_text=True))
            answer.assert_not_called()

    def test_invalid_store_response_is_not_an_allowance(self):
        import io
        usage = RedisDailyUsage('https://example.upstash.io', 'private-token', 20)
        for payload in (b'{"error":"limit reached"}', b'{"result":true}', b'bad-json'):
            with patch('urllib.request.urlopen', return_value=io.BytesIO(payload)):
                with self.assertRaises(UsageUnavailable):
                    usage.reserve()

    def test_liveness_does_not_require_mysql(self):
        app = create_app({'TESTING': True, 'SQLALCHEMY_DATABASE_URI': 'sqlite://', 'SQLALCHEMY_ENGINE_OPTIONS': {}})
        self.assertEqual(app.test_client().get('/api/live').json, {'status': 'ok'})
