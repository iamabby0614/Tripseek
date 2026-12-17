import json
import unittest
from pathlib import Path
from unittest.mock import patch
from datetime import date,timedelta
from app import create_app
from destination_catalog import recommended_catalog

class PopularCountryTests(unittest.TestCase):
    def test_sourced_thirty_country_selection_preserves_archived_ids(self):
        shared=Path(__file__).parent.parent/'shared'
        catalog=json.loads((shared/'explore.json').read_text(encoding='utf-8'))
        countries=recommended_catalog(catalog)
        self.assertEqual(len(countries),30)
        self.assertEqual(len({d['country'] for d in countries}),30)
        self.assertEqual([d['country'] for d in countries[:2]],['法國','西班牙'])
        self.assertEqual([d['popularity_rank'] for d in countries],list(range(1,31)))
        self.assertNotIn('香港',{d['country'] for d in countries})
        self.assertNotIn('新加坡',{d['country'] for d in countries})
        self.assertEqual(next(d['city'] for d in catalog if d['id']==5),'新加坡')
        for country in countries:self.assertTrue(country['image'])

    def test_budget_recommendations_only_query_the_selected_countries(self):
        app=create_app({'TESTING':True,'SERPAPI_API_KEY':'test','OPENROUTER_API_KEY':'','SQLALCHEMY_DATABASE_URI':'sqlite://','SQLALCHEMY_ENGINE_OPTIONS':{}})
        start=date.today()+timedelta(days=10)
        payload={'origin':'台北 (TPE)','start':str(start),'end':str(start+timedelta(days=3)),'budget':1000000,'country':''}
        with patch.object(app.extensions['flights'],'search',return_value={'destinations':[],'demo':False}) as search:
            result=app.test_client().post('/api/recommendations/search',json=payload)
            self.assertEqual(result.status_code,200)
            targets=search.call_args.kwargs['targets']
            self.assertEqual(len(targets),30)
            self.assertNotIn('香港',{d['country'] for d in targets})
            self.assertEqual(len(result.json['comparisons']),30)
            response=app.test_client().post('/api/recommendations/search',json={**payload,'country':'香港'})
            self.assertEqual(response.status_code,400)
