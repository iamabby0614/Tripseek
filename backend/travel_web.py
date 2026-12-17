"""Live Google search snippets via the existing SerpApi subscription."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from urllib.parse import urlparse,parse_qs
from flights import FlightError
from response_cache import ResponseCache
import re

class TravelWeb:
    def __init__(self,fetch):
        self.fetch=fetch
        self.cache=ResponseCache(ttl=300,capacity=60)

    def search(self,question,previous='',locale='zh-TW'):
        query=(previous[-120:]+' '+question).strip()
        return self.cache.get((query,locale),lambda:self._lookup(query,locale))

    def _lookup(self,query,locale):
        if '攻略' not in query:
            try:
                from official_advisories import search
                official=search(query)
                if official['sources']:return official
            except Exception:pass
        return self._search(query,locale)

    def _search(self,query,locale='zh-TW'):
        # Extract destination from natural questions; keep personal context in the LLM prompt.
        match=re.search(r'(?:前往|想去|去)([^，,。？！?\s]{1,30}?)(?:旅遊|旅行|觀光|安全|危險|玩)',query)
        if match:query=match.group(1)
        keywords=re.sub(r'請問|請幫我|幫我|現在|目前|可以去|能不能去|能去|適不適合|去旅遊|去旅行|旅遊嗎|旅行嗎|嗎|呢|[？?，,。]',' ',query).strip()
        keywords=re.sub(r'旅遊|旅行',' ',keywords)
        keywords=re.sub(r'\s+',' ',keywords).strip() or query
        topic=keywords.replace('攻略','').strip()
        queries=[topic+' travel advice site:gov.uk',topic+(' 自由行 景點 交通 攻略' if '攻略' in keywords else ' 旅遊警示 site:boca.gov.tw/sp-trwa')]
        if locale == 'en':
            queries=[topic+' travel advice site:gov.uk',topic+(' travel guide attractions transport' if '攻略' in keywords or 'guide' in keywords.lower() else ' travel advisory site:travel.state.gov')]
        def run(q):
            try:
                return self.fetch({'engine':'google','q':q,'hl':'en' if locale == 'en' else 'zh-tw','num':5}).get('organic_results',[])[:5],None
            except FlightError:
                return [],'部分網路搜尋失敗，不能將缺少結果解讀為沒有風險。'
        sources=[];seen=set();errors=[]
        with ThreadPoolExecutor(max_workers=2) as pool:
            for rows,error in pool.map(run,queries):
                if error:errors.append(error)
                for row in rows:
                    url=row.get('link','')
                    if url.startswith('/goto?'):
                        about=parse_qs(urlparse(row.get('about_page_link','')).query).get('q',[''])[0]
                        url=about.removeprefix('About ') if about.startswith('About https://') else ''
                    if urlparse(url).scheme!='https' or url in seen or urlparse(url).hostname in ('www.facebook.com','www.instagram.com','www.tiktok.com'):continue
                    seen.add(url)
                    sources.append({'title':str(row.get('title',''))[:200],'url':url,
                        'snippet':str(row.get('snippet',''))[:1000],'date':str(row.get('date',''))[:80]})
        if not sources:
            raise FlightError('網路搜尋暫時沒有可用資料，請稍後重新查詢。')
        return {'sources':sources,'retrieved_at':datetime.now(timezone.utc).isoformat(),
            'notice':'這些是搜尋引擎摘要，並非已讀取網頁全文。'+''.join(set(errors))}
