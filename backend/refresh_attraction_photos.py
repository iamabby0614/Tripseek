"""Refresh public Wikimedia photo metadata, without downloading image files or using API keys.

Run manually from backend: python refresh_attraction_photos.py
The website reads the committed manifest; page visits do not make metadata API requests.
"""
import html
import json
import re
import sys
import time
from urllib.error import HTTPError
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

SHARED = Path(__file__).resolve().parent.parent / 'shared'
BASE = [
    'Osaka Castle|Dōtonbori|Kuromon Ichiba Market',
    'Gyeongbokgung|Bukchon Hanok Village|N Seoul Tower',
    'Grand Palace|Wat Arun|Chao Phraya River',
    'My Khe Beach|Marble Mountains (Vietnam)|Sơn Trà Peninsula',
    'Gardens by the Bay|Merlion Park|Chinatown, Singapore',
    'Petronas Towers|Merdeka Square, Kuala Lumpur|Batu Caves',
    'Intramuros|Rizal Park|National Museum of the Philippines',
    'Ubud|Tanah Lot|Uluwatu Temple',
    'Victoria Peak|Victoria Harbour|Ngong Ping',
    'Sydney Opera House|Sydney Harbour Bridge|Bondi Beach',
    'Eiffel Tower|Louvre|Montmartre',
    'British Museum|Westminster Abbey|Tower Bridge',
    'Griffith Observatory|Santa Monica State Beach|Getty Center',
    'Stanley Park|Granville Island|Gastown',
    'Giza pyramid complex|Egyptian Museum|Khan el-Khalili',
    'Table Mountain|Victoria & Alfred Waterfront|Cape of Good Hope',
    'Römerberg|Main (river)|Städel',
    'Colosseum|Roman Forum|Trevi Fountain',
    'Museo del Prado|Parque del Buen Retiro, Madrid|Royal Palace of Madrid',
    'Canals of Amsterdam|Rijksmuseum|Van Gogh Museum',
    'Lake Zurich|Altstadt (Zürich)|Lindenhof hill',
    'Schönbrunn Palace|St. Stephen\'s Cathedral, Vienna|Belvedere, Vienna',
    'Charles Bridge|Prague Castle|Old Town Square',
    'Sky Tower (Auckland)|Auckland War Memorial Museum|Waiheke Island',
    'Humayun\'s Tomb|Qutb Minar|India Gate',
    'Hagia Sophia|Topkapı Palace|Bosphorus',
    'Burj Khalifa|Al Fahidi Historical Neighbourhood|Jumeirah Beach',
    'Belém Tower|Jerónimos Monastery|Alfama',
]
PHOTO_SEARCHES = {
    '32-7': '"Edge of the World" Riyadh',
    '1-2': 'Kuromon Ichiba Osaka -Kadoma -Lalaport', '2-2': 'N Seoul Tower',
    '4-0': 'My Khe beach Da Nang', '4-2': 'Son Tra peninsula', '4-5': 'Hoi An old town',
    '24-3': 'Mount Eden crater', '27-1': 'Al Fahidi historical neighbourhood',
    '27-3': 'Dubai Mall exterior', '28-4': 'Praca do Comercio Lisbon',
}

def get_json(url):
    for attempt in range(2):
        try:
            with urlopen(Request(url, headers={'User-Agent': 'TripSeekPortfolio/1.0 (public attraction photo metadata)'}), timeout=12) as response:
                return json.load(response)
        except HTTPError as error:
            if error.code != 429 or attempt:
                raise
            delay = max(60, int(error.headers.get('Retry-After', '60')))
            print(f'Rate limited; respecting retry delay of {delay}s', flush=True)
            time.sleep(delay)

def main():
    extras = json.loads((SHARED / 'attraction_extras.json').read_text(encoding='utf-8'))
    more = json.loads((SHARED / 'attraction_more.json').read_text(encoding='utf-8'))
    extras = {key: rows + more[key] for key, rows in extras.items()}
    tasks = [(f'{i}-{n}', title) for i, titles in enumerate(BASE, 1)
             for n, title in enumerate(titles.split('|') + [row[1] for row in extras[str(i)]])]
    additions=json.loads((SHARED/'catalog_additions.json').read_text(encoding='utf-8'))
    tasks += [(f"{destination['id']}-{index}",row[1]) for destination in additions for index,row in enumerate(destination['attractions'])]
    repair_key = sys.argv[1] if len(sys.argv)>1 else None
    if repair_key and repair_key not in PHOTO_SEARCHES:
        raise ValueError('Unknown photo search key')
    photo_file = SHARED / 'attraction_photos.json'
    photos = json.loads(photo_file.read_text(encoding='utf-8')) if photo_file.exists() else {}
    expected_count=len(tasks)
    all_tasks=dict(tasks)
    tasks=[(key,title) for key,title in tasks if key not in photos]
    if repair_key:
        photos.pop(repair_key, None)
        tasks=[]
    pending = []
    for offset in range(0, len(tasks), 40):
        batch = tasks[offset:offset+40]
        titles = '|'.join(title for _, title in batch)
        data = get_json('https://en.wikipedia.org/w/api.php?action=query&format=json&formatversion=2&redirects=1&prop=pageimages&piprop=thumbnail%7Cname&pilimit=50&pithumbsize=600&titles=' + quote(titles))['query']
        aliases = {row['from']: row['to'] for row in data.get('normalized', []) + data.get('redirects', [])}
        pages = {page['title']: page for page in data['pages']}
        for key, title in batch:
            seen = set()
            while title in aliases and title not in seen:
                seen.add(title)
                title = aliases[title]
            page = pages.get(title, {})
            if page.get('thumbnail') and page.get('pageimage'):
                pending.append((key, title, page['thumbnail']['source'], page['pageimage']))
            else:
                print(f'MISSING {key}: {title}', flush=True)
        print(f'Pages checked: {min(offset+40,len(tasks))}/{len(tasks)}', flush=True)
        time.sleep(2)
    for offset in range(0, len(pending), 40):
        batch = pending[offset:offset+40]
        titles = '|'.join('File:' + filename for _, _, _, filename in batch)
        data = get_json('https://commons.wikimedia.org/w/api.php?action=query&format=json&formatversion=2&redirects=1&prop=imageinfo&iiprop=extmetadata&titles=' + quote(titles))['query']
        metadata = {page['title'].replace('_', ' '): page.get('imageinfo', [{}])[0].get('extmetadata', {}) for page in data['pages']}
        for key, title, image, filename in batch:
            info = metadata.get(('File:' + filename).replace('_', ' '), {})
            plain = lambda value: html.unescape(re.sub('<[^>]+>', '', value)).strip()
            if info.get('LicenseShortName'):
                photos[key] = dict(image=image, source='https://commons.wikimedia.org/wiki/File:' + quote(filename),
                    artist=plain(info.get('Artist', {}).get('value', '')),
                    license=plain(info['LicenseShortName']['value']), license_url=info.get('LicenseUrl', {}).get('value', ''),
                    page='https://en.wikipedia.org/wiki/' + quote(title.replace(' ', '_')))
            else:
                print(f'MISSING license {key}: {title}', flush=True)
        time.sleep(2)
    searches={**{key:title for key,title in all_tasks.items() if key not in photos},**PHOTO_SEARCHES}
    for key, query in searches.items():
        if repair_key and key != repair_key:
            continue
        if key in photos:
            continue
        data = get_json('https://commons.wikimedia.org/w/api.php?action=query&format=json&formatversion=2&generator=search&gsrnamespace=6&gsrlimit=1&prop=imageinfo&iiprop=url%7Cextmetadata&iiurlwidth=600&gsrsearch=' + quote(query + ' filetype:bitmap'))
        page = data.get('query', {}).get('pages', [{}])[0]
        image_info = page.get('imageinfo', [{}])[0]
        info = image_info.get('extmetadata', {})
        if image_info.get('thumburl') and info.get('LicenseShortName'):
            plain = lambda value: html.unescape(re.sub('<[^>]+>', '', value)).strip()
            photos[key] = dict(image=image_info['thumburl'], source=image_info['descriptionurl'],
                artist=plain(info.get('Artist', {}).get('value', '')), license=plain(info['LicenseShortName']['value']),
                license_url=info.get('LicenseUrl', {}).get('value', ''), page=image_info['descriptionurl'])
            print(f'PHOTO {key}: {page["title"]}', flush=True)
        time.sleep(1)
    for item in photos.values():
        item['image'] = item['image'].split('?')[0]
        item['license_url'] = item['license_url'].replace('http://', 'https://', 1)
    if len(photos) != expected_count:
        raise ValueError(f'Photo metadata incomplete: {len(photos)}/{expected_count}')
    (SHARED / 'attraction_photos.json').write_text(json.dumps(photos, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    write_destination_photos(photos)
    print(f'Photo metadata: {len(photos)}/{expected_count}', flush=True)

def write_destination_photos(photos):
    catalog_path=SHARED/'explore.json'
    catalog=json.loads(catalog_path.read_text(encoding='utf-8'))
    manifest=SHARED/'destination_photos.json'
    previous=json.loads(manifest.read_text(encoding='utf-8')) if manifest.exists() else {}
    destinations={str(row['id']):{**photos[f"{row['id']}-0"], 'backup':photos[f"{row['id']}-1"]} for row in catalog}
    for row in catalog:
        key=str(row['id'])
        if not row.get('image') or row['image']==previous.get(key,{}).get('image'):
            row['image']=destinations[key]['image']
    manifest.write_text(json.dumps(destinations,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    catalog_path.write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

if __name__ == '__main__':
    main()
