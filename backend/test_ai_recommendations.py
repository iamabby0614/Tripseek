import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from app import create_app

def model_result(rows):
    return {'candidates':[{'content':{'parts':[{'text':json.dumps({'recommendations':rows})}]}}]}

class RecommendationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.app=create_app({'TESTING':True,'AI_DAILY_LIMIT':1,'AI_USAGE_BACKEND':'sqlite',
            'AI_USAGE_PATH':str(Path(self.temp.name)/'usage.sqlite3'),
            'SQLALCHEMY_DATABASE_URI':'sqlite://','SQLALCHEMY_ENGINE_OPTIONS':{},
            'FRONTEND_ORIGINS':'https://example.github.io'})
        self.client=self.app.test_client()
        self.form={'origin':'台北 (TPE)','start':'2099-12-01','end':'2099-12-06','budget':10000,'country':'日本','locale':'zh-TW'}
        self.assistant=self.app.extensions['assistant']

    def test_real_selection_preserves_sample_price_and_reuses_cache(self):
        with patch.object(self.assistant,'fetch',return_value=model_result([{'id':1,'reason':'適合短期城市旅行'}])) as fetch:
            first=self.client.post('/api/recommendations/ai',json=self.form)
            self.assertEqual(first.status_code,200)
            self.assertEqual(first.json['recommendation_source'],'openrouter')
            self.assertEqual(first.json['airfare_source'],'demo-catalog')
            self.assertNotIn('price',first.json['recommendations'][0])
            self.assertEqual(self.client.post('/api/recommendations/ai',json=self.form).json,first.json)
            self.assertEqual(fetch.call_count,1)
            self.assertIn('9800',fetch.call_args.args[0]['messages'][1]['content'])
            with patch.object(self.assistant,'answer') as answer:
                self.assertEqual(self.client.post('/api/chat',json={'question':'推薦日本'}).status_code,429)
                self.assertEqual(self.client.post('/api/guides',json={'country':'日本'}).status_code,429)
                answer.assert_not_called()

    def test_chat_exhaustion_also_blocks_recommendations(self):
        with patch.object(self.assistant,'answer',return_value={'answer':'hello','demo':False}):
            self.assertEqual(self.client.post('/api/chat',json={'question':'推薦日本'}).status_code,200)
        with patch.object(self.assistant,'fetch') as fetch:
            self.assertEqual(self.client.post('/api/recommendations/ai',json=self.form).status_code,429)
            fetch.assert_not_called()

    def test_no_budget_matches_does_not_spend_quota(self):
        with patch.object(self.assistant,'fetch') as fetch:
            response=self.client.post('/api/recommendations/ai',json={**self.form,'budget':1})
            self.assertEqual(response.json['recommendations'],[])
            fetch.assert_not_called()

    def test_rejects_unknown_duplicate_and_overbudget_model_ids(self):
        for rows in ([{'id':999,'reason':'bad'}],[{'id':11,'reason':'over budget'}],
                     [{'id':1,'reason':'a'},{'id':1,'reason':'b'}]):
            app=create_app({'TESTING':True,'SQLALCHEMY_DATABASE_URI':'sqlite://','SQLALCHEMY_ENGINE_OPTIONS':{}})
            with patch.object(app.extensions['assistant'],'fetch',return_value=model_result(rows)):
                self.assertEqual(app.test_client().post('/api/recommendations/ai',json=self.form).status_code,503)

    def test_validation_and_cors(self):
        self.assertEqual(self.client.post('/api/recommendations/ai',json={**self.form,'budget':True}).status_code,400)
        response=self.client.options('/api/recommendations/ai',headers={'Origin':'https://example.github.io'})
        self.assertEqual(response.headers['Access-Control-Allow-Origin'],'https://example.github.io')

    def test_tolerates_trailing_model_text_without_accepting_unknown_ids(self):
        result=model_result([{'id':1,'reason':'適合城市旅行'}])
        result['candidates'][0]['content']['parts'][0]['text'] += '\n}'
        with patch.object(self.assistant,'fetch',return_value=result):
            response=self.client.post('/api/recommendations/ai',json=self.form)
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json['recommendations'][0]['id'],1)
