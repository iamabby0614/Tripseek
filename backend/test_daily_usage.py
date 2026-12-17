import tempfile
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from daily_usage import DailyUsage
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
