"""AI selects catalog IDs; fixture fares always remain application-owned."""
import json
from pathlib import Path
from gemini import GeminiError

FARES = json.loads((Path(__file__).resolve().parent.parent / 'shared/demo_airfares.json').read_text(encoding='utf-8'))

def eligible_destinations(catalog, payload):
    return [{**d, 'price': FARES[str(d['id'])]} for d in catalog
            if str(d['id']) in FARES and FARES[str(d['id'])] <= payload['budget']
            and (not payload.get('country') or payload['country'] in (d['country'], d.get('region')))]

def recommend(assistant, candidates, payload):
    language = 'English' if payload.get('locale') == 'en' else '繁體中文'
    rows = [{k:d.get(k) for k in ('id','country','city','tagline','price')} for d in candidates]
    result = assistant.fetch({'fast':True, 'request_timeout':40, 'max_tokens':1600,
        'messages':[{'role':'system','content':
            'You select travel destinations from an allowed catalog. Reply ONLY with JSON: '
            '{"recommendations":[{"id":1,"reason":"short explanation"}]}. '
            'Choose up to 12 suitable destinations, best fit first. Use only supplied integer IDs, once each. '
            'Consider origin, dates, season and trip length. Prices are fictional round-trip airfare display fixtures, '
            'NOT live quotes, total travel budgets, or verified availability. Never invent prices, safety, entry rules or current events. '
            'Do not discuss airfare or costs in the reason. Use destination attractions and trip pace instead. Write each reason in '+language+', at most 100 characters.'},
            {'role':'user','content':json.dumps({'trip':payload,'allowed_destinations':rows},ensure_ascii=False)}]})
    try:
        text = result['candidates'][0]['content']['parts'][0]['text'].strip()
        if text.startswith('```'):
            text = text.split('\n',1)[1].rsplit('```',1)[0].strip()
        # Some free models append a redundant closing brace or explanation.
        # Decode the first JSON object, then strictly validate every selected ID.
        selected = json.JSONDecoder().raw_decode(text[text.index('{'):])[0]['recommendations']
        if not isinstance(selected,list) or not 1 <= len(selected) <= min(12,len(candidates)):
            raise ValueError()
        allowed={d['id'] for d in candidates}
        seen=set()
        for row in selected:
            if not isinstance(row,dict) or type(row.get('id')) is not int or row['id'] not in allowed or row['id'] in seen:
                raise ValueError()
            if not isinstance(row.get('reason'),str) or not 1 <= len(row['reason'].strip()) <= 180:
                raise ValueError()
            seen.add(row['id'])
        return [{'id':r['id'],'reason':r['reason'].strip()} for r in selected]
    except (KeyError,IndexError,TypeError,ValueError):
        raise GeminiError('AI 推薦暫時無法完成，請稍後重試。') from None
