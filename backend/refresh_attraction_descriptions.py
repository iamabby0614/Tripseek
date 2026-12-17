"""Build local bilingual Wikipedia extracts. No paid APIs, no visitor-time fetches.

Public source responses are checkpointed in ignored instance/. Output is split
by destination so opening one city does not download every country's article.
"""
import json
import re
import time
from functools import lru_cache
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen
from refresh_attraction_photos import BASE

SHARED = Path(__file__).resolve().parent.parent / 'shared'
CACHE = Path(__file__).resolve().parent / 'instance' / 'description_sources'


def read(path, default=None):
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else default


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


@lru_cache(maxsize=1)
def chinese_converter():
    from opencc import OpenCC
    return OpenCC('s2twp')


def article_text(wikitext, language):
    import mwparserfromhell
    wikitext=re.split(r'\n={2,}\s*(?:參考|参考|註釋|注释|外部|參見|参见|References|External links|See also|Notes)[^\n]*',wikitext,maxsplit=1,flags=re.I)[0]
    code=mwparserfromhell.parse(wikitext)
    for node in list(code.filter_templates(recursive=False)):
        name=str(node.name).strip().lower()
        value=''
        if name in ('lang','lang-en'):
            field=2 if name=='lang' else 1
            if node.has(field): value=str(node.get(field).value)
        elif name in ('nowrap','nobr') and node.has(1):
            value=str(node.get(1).value)
        elif name=='convert' and node.has(1) and node.has(2):
            value=str(node.get(1).value)+' '+str(node.get(2).value)
        code.replace(node,value)
    for node in list(code.filter_tags(recursive=False)):
        if str(node.tag).lower() in ('ref','table','gallery','timeline','score','math'):
            code.remove(node)
    for node in list(code.filter_wikilinks(recursive=False)):
        if re.match(r'(?:file|image|category|檔案|文件|圖像|分類):',str(node.title).strip(),re.I):
            code.remove(node)
    for node in list(code.filter_headings(recursive=False)):
        code.remove(node)
    text=code.strip_code(normalize=True,collapse=True)
    text=re.sub(r'\[https?://[^\s\]]+\s*([^\]]*)\]',r'\1',text)
    text=re.sub(r'-\{[^{}]*?(?:zh-tw|zh-hant):([^;}]*?)(?:;[^{}]*)?\}-',r'\1',text)
    if language=='zh': text=chinese_converter().convert(text)
    return text


def get_pages(language, titles, full=False, links_only=False):
    params = dict(action='query', format='json', formatversion=2, redirects=1,
                  prop='langlinks' if links_only else 'extracts|langlinks', explaintext=1, lllang='zh', lllimit=500,
                  titles='|'.join(titles), exsectionformat='plain')
    if not full:
        params['exintro'] = 1
    else:
        params=dict(action='query',format='json',formatversion=2,redirects=1,
                    prop='revisions',rvprop='content',rvslots='main',titles='|'.join(titles))
    if language == 'zh':
        params.update(variant='zh-tw', converttitles=1)
    url = f'https://{language}.wikipedia.org/w/api.php?'+urlencode(params)
    for attempt in range(2):
        try:
            with urlopen(Request(url, headers={'User-Agent':'TripSeek/1.0 (public educational attraction descriptions)'}), timeout=25) as response:
                result = json.load(response)
            break
        except HTTPError as error:
            if error.code != 429 or attempt:
                raise
            delay = max(60, int(error.headers.get('Retry-After', '60')))
            print(f'Rate limit: waiting {delay}s; previous batches are saved.', flush=True)
            time.sleep(delay)
    if result.get('error'):
        raise ValueError('Wikipedia request failed')
    query = result.get('query', {})
    aliases = {r['from']:r['to'] for name in ('normalized','converted','redirects') for r in query.get(name, [])}
    pages = {p['title']:p for p in query.get('pages', [])}
    if full:
        for p in pages.values():
            raw=p.pop('revisions',[{}])[0].get('slots',{}).get('main',{}).get('content','')
            p['extract']=article_text(raw,language)
    output = {}
    for original in titles:
        title, seen = original, set()
        while title in aliases and title not in seen:
            seen.add(title); title = aliases[title]
        output[original] = pages.get(title, {})
    return output


def excerpt(text, language):
    text=text[:6000 if language=='zh' else 10000]
    paragraphs = [re.sub(r'\[[\d,\s]+\]', '', p).strip() for p in text.splitlines()]
    paragraphs = [p for p in paragraphs if p and not p.startswith('==') and len(p)>12]
    if language=='zh':
        paragraphs=[chinese_converter().convert(p) for p in paragraphs]
        paragraphs=[p for p in paragraphs if len(re.findall(r'[\u3400-\u9fff]',p))>=8]
    value = '\n\n'.join(paragraphs)
    value=re.sub(r'[（(]\s*[，,、;；\s]+', '（', value)
    value=re.sub(r'[（(]\s*[）)]', '', value)
    value=re.sub(r'([，,])\1+',r'\1',value)
    limit = 650 if language == 'zh' else 1900
    if len(value) <= limit:
        return value
    candidate = value[:limit]
    endings = [m.end() for m in re.finditer(r'[。！？]' if language == 'zh' else r'[.!?](?:\s|$)', candidate)]
    return candidate[:endings[-1]].strip() if endings and endings[-1]>limit//2 else candidate.rsplit(' ',1)[0].strip()


def collect(language, titles, full=False, links_only=False):
    kind='links' if links_only else 'article' if full else 'intro'
    path = CACHE / f'{language}-{kind}.json'
    cache = read(path, {})
    missing = sorted(set(titles)-cache.keys())
    for offset in range(0, len(missing), 15):
        batch = missing[offset:offset+15]
        cache.update(get_pages(language, batch, full, links_only))
        save(path, cache)
        print(f'{language} {kind}: {min(offset+15,len(missing))}/{len(missing)}', flush=True)
        time.sleep(3.5)
    return cache


def main():
    details = read(SHARED/'destination_details.json')
    extras, more = read(SHARED/'attraction_extras.json'), read(SHARED/'attraction_more.json')
    tasks = {f'{i}-{n}':title for i, titles in enumerate(BASE,1)
             for n,title in enumerate(titles.split('|')+[r[1] for r in extras[str(i)]+more[str(i)]])}
    for d in read(SHARED/'catalog_additions.json'):
        tasks.update({f"{d['id']}-{i}":r[1] for i,r in enumerate(d['attractions'])})
    english = collect('en', tasks.values())
    links = collect('en', tasks.values(), links_only=True)
    chinese_titles = {key:links[title].get('langlinks',[{}])[0].get('title') for key,title in tasks.items()}
    chinese = collect('zh', [t for t in chinese_titles.values() if t])
    short_zh = [t for t,p in chinese.items() if len(re.findall(r'[\u3400-\u9fff]', p.get('extract',''))) < 230]
    full_zh = collect('zh', short_zh, full=True)
    short_en = [t for t,p in english.items() if len(p.get('extract','')) < 650]
    full_en = collect('en', short_en, full=True)
    editorial=read(SHARED/'attraction_editorial_descriptions.json',{})
    grouped, weak = {}, []
    for key,title in tasks.items():
        identifier,index=key.split('-')
        place=details[identifier][int(index)]
        en_page=english[title]
        zh_title=chinese_titles[key]
        zh_page=full_zh.get(zh_title) if full_zh.get(zh_title,{}).get('extract') else chinese.get(zh_title,{})
        en_text=excerpt((full_en.get(title) if full_en.get(title,{}).get('extract') else en_page).get('extract',''),'en')
        zh_text=excerpt(zh_page.get('extract',''),'zh')
        record=dict(name_en=place['name_en'],license='CC BY-SA 4.0',license_url='https://creativecommons.org/licenses/by-sa/4.0/')
        if re.search(r'\bmay refer to\b',en_text[:180],re.I):
            en_text=''
        if en_text and len(en_text)>len(place['description_en']):
            record.update(en=en_text,source_en='https://en.wikipedia.org/wiki/'+quote(en_page['title'].replace(' ','_')))
        if len(re.findall(r'[\u3400-\u9fff]',zh_text))>=60:
            record.update(zh=zh_text,source_zh='https://zh.wikipedia.org/zh-tw/'+quote(zh_page['title'].replace(' ','_')))
        entry=editorial.get(key,{})
        record.update(entry)
        if entry.get('source_name') and entry.get('en') and not entry.get('zh'):
            record['source_name_en']=record.pop('source_name')
        if record.get('zh') and len(record['zh'])<160 and key not in editorial and place['description'] not in record['zh']:
            record['zh']=place['description']+'\n\n'+record['zh']
        if record.get('zh') and not record.get('source_zh'):
            record['source_zh']=record.get('source_en') or place['url']
        if len(record.get('zh',''))<200:
            weak.append(dict(key=key,name=place['name'],name_en=place['name_en'],characters=len(record.get('zh',''))))
        grouped.setdefault(identifier,{})[key]=record
    for identifier,records in grouped.items():
        save(SHARED/'attraction_descriptions'/f'{identifier}.json',records)
    save(CACHE/'needs_editorial.json',weak)
    print(json.dumps({'total':len(tasks),'at_least_200_characters':len(tasks)-len(weak),'shorter_records':len(weak)},ensure_ascii=True),flush=True)


if __name__=='__main__':
    main()
