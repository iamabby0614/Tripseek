import unittest,time
from urllib.error import HTTPError
from unittest.mock import patch
from test_flights import LiveTests

class QuotaTests(unittest.TestCase):
    setUp=LiveTests.setUp
    tearDown=LiveTests.tearDown
    def test_new_env_key_clears_quota_and_old_snapshots(self):
        self.provider.snapshots['old']=(time.time(),self.form,{'destinations':[]})
        self.provider.quota_until=float('inf')
        self.app.config['SERPAPI_RELOAD_ENV']=True
        with patch('app.dotenv_values',return_value={'SERPAPI_API_KEY':'new-test-key'}),patch('flights.FlightSearch.fetch',return_value=self.data):
            result=self.client.post('/api/recommendations/search',json=self.form).json
            self.assertEqual(result['search_status'],'complete')
            self.assertEqual(self.app.extensions['flights'].api_key,'new-test-key')
            self.assertEqual(self.app.extensions['flights'].quota_until,0)
            self.assertNotIn('old',self.app.extensions['flights'].snapshots)
    def test_missing_key_requests_frontend_fallback_without_quotes(self):
        self.provider.api_key=''
        with patch('flights.urlopen') as network:
            result=self.client.post('/api/recommendations/search',json=self.form).json
        self.assertEqual(result['destinations'],[])
        self.assertEqual(result['fallback_reason'],'quota')
        network.assert_not_called()
    def test_quota_fallback_and_recovery(self):
        with patch('flights.urlopen',side_effect=HTTPError('https://serpapi.com',429,'quota',{},None)) as network:
            for _ in range(2):
                result=self.client.post('/api/recommendations/search',json=self.form).json
                self.assertEqual(result['destinations'],[])
                self.assertEqual(result['fallback_reason'],'quota')
            self.assertEqual(network.call_count,1)
        self.provider.quota_until=0
        with patch.object(self.provider,'fetch',return_value=self.data):
            result=self.client.post('/api/recommendations/search',json=self.form).json
        self.assertEqual(result['search_status'],'complete')
        self.assertEqual(result['destinations'][0]['price'],9000)
