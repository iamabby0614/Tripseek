"""Read current BOCA country and regional advisories without a search API key."""
import re,html,ssl
from urllib.request import urlopen
from datetime import datetime,timezone
import certifi
from response_cache import ResponseCache

URL='https://www.boca.gov.tw/sp-trwa-list-1.html'
cache=ResponseCache(ttl=300,capacity=1)
def clean(value):return html.unescape(re.sub('<[^>]+>',' ',value)).strip()
def parse_rows(body):
    rows=[]
    for row in re.findall(r'<tr\b[^>]*>.*?</tr>',body,re.S|re.I):
        cells=re.findall(r'<td\b[^>]*>(.*?)</td>',row,re.S|re.I)
        if len(cells)!=3:continue
        link=re.search(r'href="(/sp-trwa-content-[^"]+\.html)"',cells[0])
        if not link:continue
        country,scope,level=[re.sub(r'\s+',' ',clean(v)) for v in cells]
        rows.append({'country':country,'scope':scope,'level':level,'url':'https://www.boca.gov.tw'+link[1]})
    return rows
def load():
    with urlopen(URL,timeout=12,context=ssl.create_default_context(cafile=certifi.where())) as r:
        rows=parse_rows(r.read(2000000).decode('utf-8'))
    if not rows:raise ValueError('官方警示格式暫時無法辨識')
    return rows,datetime.now(timezone.utc).isoformat()
def search(question):
    rows,stamp=cache.get('boca',load)
    matches=[]
    for row in rows:
        chinese=re.match(r'[\u4e00-\u9fff]+',row['country'])
        english=re.sub(r'^[^A-Za-z]+','',row['country']).strip()
        if (chinese and chinese[0] in question) or (english and re.search(r'\b'+re.escape(english)+r'\b',question,re.I)):
            matches.append({'title':'外交部旅遊警示：'+row['scope'],'url':row['url'],'date':'',
                'snippet':'官方現行清單；適用地區：'+row['scope']+'；警示等級：'+row['level'],
                'official_current':True,'scope':row['scope'],'level':row['level']})
    return {'sources':matches,'retrieved_at':stamp,'notice':'直接讀取外交部現行旅遊警示清單，快取最多五分鐘。各項等級僅適用於列出的國家或地區，抓取時間不是公告發布日期。'}
