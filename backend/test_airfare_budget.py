import time
import unittest
from datetime import date,timedelta
from unittest.mock import patch
from app import create_app


class AirfareBudgetTests(unittest.TestCase):
    def setUp(self):
        self.app=create_app({'TESTING':True,'SERPAPI_API_KEY':'test','OPENROUTER_API_KEY':'',
                             'SQLALCHEMY_DATABASE_URI':'sqlite://','SQLALCHEMY_ENGINE_OPTIONS':{},'FLIGHT_PROVIDER':'serpapi'})
        start=date.today()+timedelta(days=10)
        self.form={'origin':'台北 (TPE)','start':str(start),'end':str(start+timedelta(days=4)),
                   'budget':10000,'country':'日本','budget_type':'airfare'}
        self.flights=self.app.extensions['flights']
        self.client=self.app.test_client()

    def test_airfare_fits_even_when_daily_costs_would_exceed_the_budget(self):
        result={'destinations':[{'id':1,'price':8000,'currency':'TWD'}],'demo':False,'partial':False}
        with patch.object(self.flights,'search',return_value=result) as query:
            response=self.client.post('/api/recommendations/search',json=self.form)
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json['budget_type'],'airfare')
        trip=response.json['destinations'][0]
        self.assertEqual(trip['price'],8000)
        self.assertEqual(trip['kind'],'flight')
        self.assertNotIn('cost',trip)
        self.assertNotIn('total',trip)
        self.assertEqual(query.call_args.kwargs['targets'][0]['country'],'日本')
        self.assertEqual(query.call_args.args[0]['budget_type'],'airfare')
        self.assertEqual(query.call_args.kwargs['first_results'],4)
        self.assertEqual(query.call_args.kwargs['first_results_budget'],10000)

    def test_matches_exact_fare_limit_and_rejects_over_budget_or_demo_fares(self):
        for price,expected in ((10000,1),(10001,0),(float('nan'),0),(True,0)):
            with self.subTest(price=price),patch.object(self.flights,'search',return_value={'destinations':[{'id':1,'price':price,'currency':'TWD'}],'demo':False}):
                response=self.client.post('/api/recommendations/search',json=self.form)
                self.assertEqual(len(response.json['destinations']),expected)
        with patch.object(self.flights,'search',return_value={'demo':True,'destinations':[{'id':1,'price':5000,'currency':'TWD','is_demo':True}]}):
            response=self.client.post('/api/recommendations/search',json=self.form)
            self.assertEqual(response.json['destinations'],[])
            self.assertIn('額度不足',response.json['notice'])
            self.assertEqual(response.json['fallback_reason'],'quota')

    def test_progress_uses_airfare_mode_without_querying_again(self):
        self.flights.snapshots['airfare-progress']=(time.time(),self.form,{'destinations':[{'id':1,'price':8000,'currency':'TWD'}],
            'search_id':'airfare-progress','pending_count':0,'partial':False,'demo':False})
        with patch.object(self.flights,'search') as query:
            response=self.client.get('/api/recommendations/progress/airfare-progress?budget=10000')
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json['budget_type'],'airfare')
        self.assertEqual(response.json['destinations'][0]['price'],8000)
        query.assert_not_called()

    def test_unknown_budget_mode_is_rejected(self):
        self.assertEqual(self.client.post('/api/recommendations/search',json={**self.form,'budget_type':'unknown'}).status_code,400)

    def test_partial_results_are_never_exposed_as_cards(self):
        for pending in (0,1):
            with self.subTest(pending=pending):
                result={'destinations':[{'id':1,'price':8000,'currency':'TWD'}],
                        'demo':False,'partial':True,'pending_count':pending}
                with patch.object(self.flights,'search',return_value=result):
                    response=self.client.post('/api/recommendations/search',json=self.form)
                self.assertEqual(response.json['destinations'],[])
                self.assertTrue(response.json['partial'])
                self.assertEqual(response.json['search_status'],'failed')
                self.assertNotIn('已顯示可用結果',response.json['notice'])

    def test_pending_route_is_running_then_complete_snapshot_reveals_cards(self):
        pending={'destinations':[],'demo':False,'partial':True,'pending_count':1,'search_id':'all-done',
                 'errors':[{'destination_id':1,'pending':True}]}
        with patch.object(self.flights,'search',return_value=pending):
            response=self.client.post('/api/recommendations/search',json=self.form)
        self.assertEqual(response.json['search_status'],'running')
        self.assertEqual(response.json['destinations'],[])
        self.assertEqual(response.json['notice'],'')
        self.flights.snapshots['all-done']=(time.time(),self.form,{'destinations':[{'id':1,'price':8000,'currency':'TWD'}],
            'demo':False,'partial':False,'pending_count':0})
        response=self.client.get('/api/recommendations/progress/all-done?budget=10000')
        self.assertEqual(response.json['search_status'],'complete')
        self.assertEqual(response.json['destinations'][0]['price'],8000)

    def test_confirmed_no_flight_is_complete_rather_than_failure(self):
        result={'destinations':[],'demo':False,'partial':False,'no_flight_ids':[1]}
        with patch.object(self.flights,'search',return_value=result):
            response=self.client.post('/api/recommendations/search',json=self.form)
        self.assertEqual(response.json['search_status'],'complete')
        self.assertFalse(response.json['partial'])
        self.assertEqual(response.json['counts']['no_flight'],1)
