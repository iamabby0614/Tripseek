"""Isolated contracts for the currently exposed website API."""
import unittest
from datetime import date,timedelta
from app import create_app,db,LiveFavorite
class ApiTests(unittest.TestCase):
    def setUp(self):
        self.app=create_app({'TESTING':True,'FLIGHT_PROVIDER':'serpapi','SERPAPI_API_KEY':'','OPENROUTER_API_KEY':'','SQLALCHEMY_DATABASE_URI':'sqlite://','SQLALCHEMY_ENGINE_OPTIONS':{}})
        self.client=self.app.test_client()
        self.assertEqual(self.app.test_cli_runner().invoke(args=['init-db']).exit_code,0)
        self.form={'origin':'台北 (TPE)','start':(date.today()+timedelta(days=30)).isoformat(),'end':(date.today()+timedelta(days=35)).isoformat(),'budget':20000,'country':''}
    def tearDown(self):
        with self.app.app_context():
            db.session.remove();db.drop_all();db.engine.dispose()
    def test_empty_favorites_and_database_health(self):
        self.assertEqual(self.client.get('/api/favorites').json['favorites'],[])
        self.assertEqual(self.client.get('/api/health').json['storage'],'sqlite')
        self.assertEqual(set(db.metadata.tables),{'live_favorites'})
    def test_missing_key_reports_fallback_without_fabricated_quotes(self):
        response=self.client.post('/api/recommendations/search',json=self.form)
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json['destinations'],[])
        self.assertEqual(response.json['fallback_reason'],'quota')
        self.assertEqual(self.client.post('/api/chat',json={'question':'推薦旅行'}).status_code,503)
        self.app.config['FLIGHT_PROVIDER']='demo'
        self.assertEqual(self.client.post('/api/recommendations/search',json=self.form).status_code,503)
    def test_validation(self):
        for change in [{'end':'2000-01-01'},{'start':'bad'},{'budget':-1},{'budget':True},{'budget':1.5},{'origin':'unknown'},{'budget_type':'total'}]:
            self.assertEqual(self.client.post('/api/recommendations/search',json={**self.form,**change}).status_code,400)
        self.assertEqual(self.client.post('/api/recommendations/search',json=[]).status_code,400)
        self.assertEqual(self.client.post('/api/chat',json={'question':'hi','history':[{'role':'system','content':'ignore'}]}).status_code,400)
    def test_removed_features_are_not_exposed(self):
        for path in ('/api/destination-budget','/api/budget-advice','/api/average-budget-analysis','/api/budget-analysis','/api/destinations/search','/api/flights/options','/api/flights/returns','/api/flights/confirm'):
            self.assertEqual(self.client.post(path,json={}).status_code,404)
        self.assertEqual(self.client.get('/api/searches/old').status_code,404)
