import unittest,time,json
from unittest.mock import Mock,patch
from concurrent.futures import ThreadPoolExecutor
from response_cache import ResponseCache
from travel_web import TravelWeb
from gemini import GeminiAssistant

class PerformanceWebTests(unittest.TestCase):
    def setUp(self):
        p=patch('official_advisories.search',return_value={'sources':[]});p.start();self.addCleanup(p.stop)
    def test_personal_safety_question_searches_destination(self):
        fetch=Mock(return_value={'organic_results':[{'title':'Iran travel advice','link':'https://www.gov.uk/foreign-travel-advice/iran','snippet':'Avoid all travel'}]})
        TravelWeb(fetch).search('我是一個女生，現在去伊朗旅遊安全嗎？')
        queries=[c.args[0]['q'] for c in fetch.call_args_list]
        self.assertTrue(all(q.startswith('伊朗 ') for q in queries))
        self.assertTrue(any('site:boca.gov.tw' in q for q in queries))
    def test_answers_cache_same_context_only(self):
        a=GeminiAssistant('test');a._answer=Mock(return_value={'answer':'ok'})
        a.answer('hi',[],{'budget':1});a.answer('hi',[],{'budget':1})
        self.assertEqual(a._answer.call_count,1)
        a.answer('hi',[],{'budget':2})
        self.assertEqual(a._answer.call_count,2)
    def test_flight_progress_arrives_before_slowest_route(self):
        from flights import FlightSearch
        from threading import Event
        release=Event();f=FlightSearch('test',[{'id':1},{'id':2}]);seen=[]
        def route(d,form):
            if d['id']==2:self.assertTrue(release.wait(2))
            return {'id':d['id'],'price':100,'currency':'TWD'},False
        f.route=route
        def progress(r):
            seen.append(r)
            self.assertEqual(f.snapshot(r['search_id'])[1],r)
            release.set()
        result=f.search({'budget':1000},progress)
        self.assertEqual(len(seen[0]['destinations']),1)
        self.assertEqual(len(result['destinations']),2)
        self.assertEqual(seen[0]['search_id'],result['search_id'])
    def test_single_flight_and_copy(self):
        cache=ResponseCache(); call=Mock(side_effect=lambda:(time.sleep(.05) or {'a':[1]}))
        with ThreadPoolExecutor(max_workers=4) as pool:
            values=list(pool.map(lambda _:cache.get('same',call),range(4)))
        self.assertEqual(call.call_count,1)
        values[0]['a'].append(2)
        self.assertEqual(cache.get('same',call),{'a':[1]})
    def test_failed_request_not_cached(self):
        cache=ResponseCache(); call=Mock(side_effect=[ValueError(),{'ok':True}])
        with self.assertRaises(ValueError):cache.get('x',call)
        self.assertEqual(cache.get('x',call),{'ok':True})
    def test_expiration(self):
        cache=ResponseCache(ttl=0);call=Mock(return_value=1)
        cache.get('x',call);cache.get('x',call)
        self.assertEqual(call.call_count,2)
    def test_web_sources_safe_deduplicated_cached(self):
        call=Mock(return_value={'organic_results':[{'title':'Advice','link':'https://www.gov.uk/foreign-travel-advice/iran','snippet':'Avoid travel'},{'link':'javascript:bad'}]})
        web=TravelWeb(call);a=web.search('伊朗現在可以去嗎');b=web.search('伊朗現在可以去嗎')
        self.assertEqual(len(a['sources']),1);self.assertEqual(call.call_count,2)
        self.assertEqual(a['retrieved_at'],b['retrieved_at'])
    def test_google_obfuscated_link_uses_explicit_about_url(self):
        call=Mock(return_value={'organic_results':[{'title':'Iran','link':'/goto?url=opaque','about_page_link':'https://www.google.com/search?q=About+https%3A%2F%2Fwww.gov.uk%2Fforeign-travel-advice%2Firan'}]})
        result=TravelWeb(call).search('伊朗現在可以去旅遊嗎？')
        self.assertEqual(result['sources'][0]['url'],'https://www.gov.uk/foreign-travel-advice/iran')
    def test_answer_includes_live_evidence_and_sources(self):
        a=GeminiAssistant('test','openrouter/free')
        a.web_search=Mock();a.web_search.search.return_value={'sources':[{'title':'Official','url':'https://www.gov.uk/foreign-travel-advice/iran','snippet':'Avoid travel'}],'retrieved_at':'test','notice':'摘要'}
        a.fetch=Mock(return_value={'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':json.dumps({'answer':'建議暫緩 [1]'})}]}}]})
        r=a.answer('伊朗現在可以旅遊嗎',[],{})
        self.assertEqual(len(r['sources']),1)
        self.assertIn('Avoid travel',a.fetch.call_args.args[0]['messages'][0]['content'])
        self.assertEqual(r['searched_at'],'test')
        self.assertFalse(r['safety_checked'])

if __name__=='__main__':unittest.main()
