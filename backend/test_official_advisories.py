import unittest
from unittest.mock import Mock,patch
from official_advisories import parse_rows,search
from gemini import GeminiAssistant,GeminiError
class OfficialTests(unittest.TestCase):
    def test_region_not_lost(self):
        rows=parse_rows('<tr><td><a href="/sp-trwa-content-1-test-1.html">伊朗 Iran</a></td><td>伊朗邊境</td><td><span></span>第四級：紅色儘速離境</td></tr>')
        with patch('official_advisories.cache.get',return_value=(rows,'now')):result=search('我是女生，去伊朗安全嗎')
        self.assertEqual(result['sources'][0]['scope'],'伊朗邊境')
    def test_model_failure_keeps_official_data(self):
        a=GeminiAssistant('test');a.fetch=Mock(side_effect=GeminiError('unavailable'))
        result=a.grounded_fetch({}, {'sources':[{'official_current':True,'scope':'伊朗','level':'第四級：紅色儘速離境'}],'retrieved_at':'now'})
        self.assertTrue(result['_official_only'])
        self.assertIn('紅色',result['candidates'][0]['content']['parts'][0]['text'])
