import unittest
from unittest.mock import patch
from datetime import date, timedelta
from app import create_app, db
from flights import FlightError

class LiveTests(unittest.TestCase):
    def setUp(self):
        self.app=create_app({'TESTING':True,'FLIGHT_PROVIDER':'serpapi','SERPAPI_API_KEY':'test-secret','OPENROUTER_API_KEY':'','SQLALCHEMY_DATABASE_URI':'sqlite://','SQLALCHEMY_ENGINE_OPTIONS':{}})
        self.client=self.app.test_client()
        self.assertEqual(self.app.test_cli_runner().invoke(args=['init-db']).exit_code,0)
        self.form={'origin':'台北 (TPE)','start':(date.today()+timedelta(days=30)).isoformat(),'end':(date.today()+timedelta(days=35)).isoformat(),'country':'韓國','budget':20000}
        self.provider=self.app.extensions['flights']
        self.data={'search_metadata':{'status':'Success','created_at':'2026-09-08 00:00:00 UTC'},'best_flights':[{'price':9000,'total_duration':150,'flights':[{'airline':'Test airline','departure_airport':{'time':'10:00'},'arrival_airport':{'time':'13:30'}}]}]}
    def completed(self,form):
        import time
        result=self.client.post('/api/recommendations/search',json=form).json
        until=time.monotonic()+2
        while result.get('pending_count') and time.monotonic()<until:
            time.sleep(.005)
            result=self.client.get('/api/recommendations/progress/'+result['search_id']+'?budget='+str(form['budget'])).json
        self.assertEqual(result.get('pending_count'),0)
        return result
    def tearDown(self):
        with self.app.app_context():
            db.session.remove(); db.drop_all(); db.engine.dispose()
    def test_live_search_parameters_and_server_snapshot_favorite(self):
        with patch.object(self.provider,'fetch',return_value=self.data) as fetch:
            response=self.client.post('/api/recommendations/search',json=self.form)
            self.assertEqual(response.status_code,200)
            item=response.json['destinations'][0]
            self.assertEqual(item['price'],9000)
            self.assertEqual(item['city'],'首爾')
            params=fetch.call_args.args[0]
            self.assertEqual(params['arrival_id'],'ICN'); self.assertEqual(params['currency'],'TWD'); self.assertEqual(params['type'],1)
            sid=response.json['search_id']
            self.assertEqual(self.client.post('/api/favorites',json={'destination_id':2,'search_id':sid,'price':1}).status_code,200)
            self.assertEqual(self.client.get('/api/favorites').json['favorites'][0]['price'],9000)
            with patch.object(self.app.extensions['assistant'],'answer',return_value={'answer':'LLM response'}) as llm:
                reply=self.client.post('/api/chat',json={'question':'首爾','search_id':sid,'budget':1})
                self.assertEqual(reply.status_code,200)
                context=llm.call_args.args[2]
                self.assertEqual(context['search_form']['budget'],20000)
                self.assertEqual(context['live_results'][0]['price'],9000)
            self.assertEqual(fetch.call_count,1)
            self.assertEqual(self.client.delete('/api/favorites/2').status_code,200)
            self.assertEqual(self.client.get('/api/favorites').json['favorites'],[])
    def test_empty_is_not_demo(self):
        with patch.object(self.provider,'fetch',return_value={'search_metadata':{'status':'Success'}}):
            response=self.client.post('/api/recommendations/search',json=self.form)
            self.assertEqual(response.json['destinations'],[]); self.assertFalse(response.json['demo'])
    def test_error_does_not_fallback(self):
        with patch.object(self.provider,'fetch',side_effect=FlightError('quota reached')):
            response=self.client.post('/api/recommendations/search',json=self.form)
            self.assertEqual(response.status_code,200); self.assertEqual(response.json['search_status'],'failed'); self.assertEqual(response.json['destinations'],[])
    def test_missing_key_and_invalid_snapshot(self):
        self.provider.api_key=''
        response=self.client.post('/api/recommendations/search',json=self.form)
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json['destinations'],[])
        self.assertEqual(response.json['fallback_reason'],'quota')
        self.assertEqual(self.client.post('/api/chat',json={'question':'便宜','search_id':'madeup'}).status_code,503)
        self.assertNotIn('test-secret',str(response.json))
    def test_invalid_dates_do_not_call_provider(self):
        with patch.object(self.provider,'fetch') as fetch:
            self.assertEqual(self.client.post('/api/recommendations/search',json={**self.form,'end':self.form['start']}).status_code,400)
            fetch.assert_not_called()
    def test_catalog_routes_cache_budget_filter_and_snapshot_restore(self):
        form={**self.form,'country':''}
        with patch.object(self.provider,'fetch',return_value=self.data) as fetch:
            result=self.completed(form)
            self.assertEqual(len(result['destinations']),30)
            self.assertEqual(fetch.call_count,30)
            restored_form,restored=self.provider.snapshot(result['search_id'])
            self.assertEqual(len(restored['destinations']),30)
            filtered=self.client.post('/api/recommendations/search',json={**form,'budget':8000}).json
            self.assertEqual(filtered['destinations'],[])
            self.assertEqual(self.provider.snapshot(filtered['search_id'])[1]['cached_routes'],30)
            self.assertEqual(fetch.call_count,30)
            self.client.post('/api/recommendations/search',json={**self.form,'end':(date.today()+timedelta(days=36)).isoformat()})
            self.assertEqual(fetch.call_count,31)
    def test_partial_failure_returns_only_real_successes(self):
        def response(params):
            if params['arrival_id']=='ICN':
                raise FlightError('temporarily unavailable')
            return self.data
        with patch.object(self.provider,'fetch',side_effect=response):
            result=self.completed({**self.form,'country':''})
            self.assertTrue(result['partial'])
            self.assertEqual(result['destinations'],[])
            self.assertEqual(result['counts']['unavailable'],1)
            self.assertNotIn(2,[d['id'] for d in result['destinations']])
    def test_africa_selects_countries_and_new_airports(self):
        with patch.object(self.provider,'fetch',return_value=self.data) as fetch:
            result=self.completed({**self.form,'country':'非洲'})
            self.assertEqual({d['country'] for d in result['destinations']},{'埃及','摩洛哥'})
            self.assertEqual({c.args[0]['arrival_id'] for c in fetch.call_args_list},{'CAI','RAK'})
