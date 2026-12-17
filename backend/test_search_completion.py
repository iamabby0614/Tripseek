import json
import time
import unittest
from datetime import date,timedelta
from pathlib import Path
from threading import Event
from unittest.mock import Mock,patch
from app import create_app
from flights import FlightSearch


class SearchCompletionTests(unittest.TestCase):
    def setUp(self):
        root=Path(__file__).parent.parent
        self.catalog=json.loads((root/'shared/explore.json').read_text(encoding='utf-8'))[:2]
        start=date.today()+timedelta(days=30)
        self.form={'origin':'台北 (TPE)','country':'','start':str(start),'end':str(start+timedelta(days=2)),'budget':50000}

    def await_completion(self,flights,identifier):
        until=time.monotonic()+2
        while time.monotonic()<until:
            _,snapshot=flights.snapshot(identifier)
            if not snapshot['pending_count']:return snapshot
            time.sleep(.005)
        self.fail('background snapshot did not complete')

    def test_late_flight_updates_same_snapshot_without_a_second_search(self):
        release=Event()
        flights=FlightSearch('test',self.catalog)
        def route(destination,form):
            if destination['id']==2:release.wait(2)
            return {**destination,'price':8000,'currency':'TWD'},False
        flights.route=Mock(side_effect=route)
        try:
            first=flights.search(self.form,deadline=.03)
            self.assertEqual(first['pending_count'],1)
            self.assertEqual(len(first['destinations']),1)
            release.set()
            final=self.await_completion(flights,first['search_id'])
            self.assertEqual(len(final['destinations']),2)
            self.assertFalse(final['partial'])
            self.assertEqual(flights.route.call_count,2)
            self.assertEqual(len(first['destinations']),1)
        finally:release.set()

    def test_confirmed_empty_and_pending_are_different_states(self):
        release=Event()
        flights=FlightSearch('test',self.catalog)
        def route(destination,form):
            if destination['id']==2:release.wait(2)
            return None,False
        flights.route=Mock(side_effect=route)
        try:
            first=flights.search(self.form,deadline=.03)
            self.assertEqual(first['no_flight_ids'],[1])
            self.assertEqual(first['pending_count'],1)
            release.set()
            final=self.await_completion(flights,first['search_id'])
            self.assertEqual(sorted(final['no_flight_ids']),[1,2])
            self.assertFalse(final['partial'])
        finally:release.set()

    def test_progress_endpoint_reads_completed_work_without_querying_provider(self):
        app=create_app({'TESTING':True,'SQLALCHEMY_DATABASE_URI':'sqlite://','SQLALCHEMY_ENGINE_OPTIONS':{},'FLIGHT_PROVIDER':'serpapi'})
        flights=app.extensions['flights']
        flights.snapshots['completion-test']=(time.time(),self.form,{
            'search_id':'completion-test','destinations':[{'id':1,'price':8000,'currency':'TWD'}],
            'no_flight_ids':[d['id'] for d in flights.catalog if d['id']!=1],'pending_count':0,'partial':False,'demo':False})
        with patch.object(flights,'search') as query:
            response=app.test_client().get('/api/recommendations/progress/completion-test?budget=50000')
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json['counts']['fits'],1)
            self.assertEqual(response.json['counts']['no_flight'],29)
            self.assertEqual(response.json['pending_count'],0)
            query.assert_not_called()
