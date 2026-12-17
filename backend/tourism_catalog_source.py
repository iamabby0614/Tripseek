"""Public-source annual catalog builder. No SerpApi or LLM calls.

UN Tourism arrivals are distributed by Our World in Data's documented Grapher
CSV API. A calendar year must be over AND reporting coverage must pass the
gate below; sparse/partial years never replace the published catalog.
"""
import csv
import html
import io
import json
import math
import re
import time
from datetime import date
from urllib.parse import quote, urlencode, urlparse
from urllib.request import Request, urlopen

CHART = 'https://ourworldindata.org/grapher/international-tourist-trips'
COUNTRIES = 'https://raw.githubusercontent.com/mledoze/countries/master/countries.json'
AIRPORTS = 'https://davidmegginson.github.io/ourairports-data/airports.csv'
VALUE = 'Arrivals of tourists from abroad'
ALLOWED = {'ourworldindata.org', 'raw.githubusercontent.com', 'davidmegginson.github.io',
           'en.wikipedia.org',
           'zh.wikipedia.org', 'commons.wikimedia.org'}


def plain(value):
    value = re.sub(r'<(script|style)\b[^>]*>.*?</\1>', ' ', value, flags=re.I|re.S)
    return re.sub(r'\s+', ' ', html.unescape(re.sub('<[^>]*>', ' ', value))).strip()


def country_iso2(destination):
    value = destination.get('iso2') or destination['flag']
    if re.fullmatch('[A-Z]{2}', value):
        return value
    if len(value) == 2 and all(0x1F1E6 <= ord(c) <= 0x1F1FF for c in value):
        return ''.join(chr(ord(c)-0x1F1E6+65) for c in value)
    raise ValueError('Invalid country flag/code')


def select_year(rows, countries, current_year, now_year):
    valid = {c['cca3'] for c in countries if c.get('independent') is True}
    annual = {}
    for row in rows:
        try:
            year, count = int(row['Year']), float(row[VALUE])
            code = row['Code']
            if code not in valid or not math.isfinite(count) or count <= 0 or year >= now_year:
                continue
            if code in annual.setdefault(year, {}):
                raise ValueError('Duplicate annual country observation')
            annual[year][code] = count
        except (KeyError, TypeError):
            raise ValueError('Statistical schema changed') from None
    candidates = [year for year in annual if current_year < year < now_year]
    if not candidates:
        return None
    year = max(candidates)
    observations = annual[year]
    # Broad reporting + full coverage of the prior 50 leaders. Never fill gaps
    # using another year's figures, estimates, aggregates or dependent areas.
    if len(observations) < 150:
        raise ValueError('Incomplete annual reporting coverage')
    older = [y for y in annual if y < year and len(annual[y]) >= 150]
    if not older:
        raise ValueError('No comparable prior annual coverage')
    prior = annual[max(older)]
    leaders = sorted(prior, key=lambda code: (-prior[code], code))[:50]
    if not set(leaders).issubset(observations):
        raise ValueError('Prior major destination is missing')
    return year, sorted(observations, key=lambda code: (-observations[code], code))[:30], observations




class TourismSource:
    def __init__(self, fetch=None):
        self.fetch = fetch or self.download
        self.last_wiki = 0

    @staticmethod
    def download(url):
        if urlparse(url).scheme != 'https' or urlparse(url).hostname not in ALLOWED:
            raise ValueError('Unapproved public source')
        req = Request(url, headers={'User-Agent': 'Mozilla/5.0 TripSeek/1.0 (educational travel catalog)'})
        with urlopen(req, timeout=25) as response:
            if urlparse(response.url).hostname not in ALLOWED:
                raise ValueError('Unexpected source redirect')
            data = response.read(16_000_001)
        if len(data) > 16_000_000:
            raise ValueError('Source too large')
        return data.decode('utf-8-sig')

    def json(self, url):
        return json.loads(self.fetch(url))

    def wiki(self, language='en', **params):
        # Back off on rate limits by failing this attempt; the scheduler retries
        # the following day, rather than repeatedly hitting public services.
        time.sleep(max(0, 1.1 - (time.monotonic() - self.last_wiki)))
        self.last_wiki = time.monotonic()
        data = self.json(f'https://{language}.wikipedia.org/w/api.php?' + urlencode({
            'action': 'query', 'format': 'json', 'formatversion': 2, 'redirects': 1, **params}))
        if 'error' in data:
            raise ValueError('Wikipedia source unavailable')
        return data.get('query', {}).get('pages', [])

    def bilingual_place(self, title):
        pages = self.wiki(titles=title, prop='coordinates|langlinks', lllang='zh', lllimit=1)
        page = pages[0]
        zh = page.get('langlinks', [{}])[0].get('title')
        if not zh:
            raise ValueError('Chinese place label unavailable')
        translated = self.wiki('zh', titles=zh, prop='info', variant='zh-tw', converttitles=1)[0]['title']
        return translated, page

    def enrich(self, country, bundle, airports):
        capital = (country.get('capital') or [None])[0]
        if not capital:
            raise ValueError('Missing representative capital')
        country_en = country['name']['common']
        country_zh, _ = self.bilingual_place(country_en)
        city_zh, city_page = self.bilingual_place(capital)
        coord = city_page.get('coordinates', [{}])[0]
        lat, lon = coord['lat'], coord['lon']
        nearby = []
        for a in airports:
            if a['iso_country'] != country['cca2'] or a['scheduled_service'] != 'yes' or a['type'] not in ('large_airport', 'medium_airport') or not re.fullmatch('[A-Z]{3}', a['iata_code']):
                continue
            distance = math.hypot((float(a['latitude_deg'])-lat)*111, (float(a['longitude_deg'])-lon)*111*math.cos(math.radians(lat)))
            if distance <= 150:
                nearby.append((a['type'] != 'large_airport', distance, a['iata_code']))
        if not nearby:
            raise ValueError('No verified airport near representative city')
        # Stable deterministic identity for newly encountered ISO3 countries.
        identifier = 1000 + sum((ord(c)-65)*26**(2-i) for i, c in enumerate(country['cca3']))
        if any(d['id'] == identifier for d in bundle['catalog']):
            raise ValueError('Destination identity collision')
        pages = self.wiki(generator='geosearch', ggscoord=f'{lat}|{lon}', ggsradius=10000,
                          ggslimit=50, ggsnamespace=0, prop='extracts|langlinks|pageimages|categories',
                          exintro=1, explaintext=1, exsentences=2, lllang='zh', lllimit=500,
                          piprop='thumbnail|name', pithumbsize=640, cllimit=50)
        candidates = []
        attraction_words = re.compile(r'museum|palace|temple|cathedral|castle|monument|garden|park|mosque|tourist attraction|historic site|art gallery', re.I)
        for page in sorted(pages, key=lambda p: (p.get('index', 999), p.get('pageid', 0))):
            labels = page.get('title', '') + ' ' + ' '.join(c['title'] for c in page.get('categories', []))
            if attraction_words.search(labels) and page.get('extract') and page.get('thumbnail') and page.get('pageimage') and page.get('langlinks'):
                candidates.append(page)
        if len(candidates) < 8:
            raise ValueError('Not enough sourced bilingual attractions')
        details, photos = [], {}
        for page in candidates:
            if len(details) == 8:
                break
            zh = self.wiki('zh', titles=page['langlinks'][0]['title'], prop='extracts', exintro=1,
                           explaintext=1, exsentences=2, variant='zh-tw', converttitles=1)[0]
            if not zh.get('extract'):
                continue
            commons = self.json('https://commons.wikimedia.org/w/api.php?' + urlencode({
                'action': 'query', 'format': 'json', 'formatversion': 2,
                'titles': 'File:'+page['pageimage'], 'prop': 'imageinfo', 'iiprop': 'extmetadata'}))
            meta = commons['query']['pages'][0].get('imageinfo', [{}])[0].get('extmetadata', {})
            if not meta.get('LicenseShortName') or not meta.get('Artist'):
                continue
            url = 'https://en.wikipedia.org/wiki/'+quote(page['title'].replace(' ', '_'))
            details.append(dict(name=zh['title'], name_en=page['title'], description=plain(zh['extract'])[:350],
                                description_en=plain(page['extract'])[:600], url=url,
                                text_license='CC BY-SA', text_source=url))
            photos[f'{identifier}-{len(details)-1}'] = dict(image=page['thumbnail']['source'],
                source='https://commons.wikimedia.org/wiki/File:'+quote(page['pageimage']),
                artist=plain(meta['Artist']['value']), license=plain(meta['LicenseShortName']['value']),
                license_url=meta.get('LicenseUrl', {}).get('value', '').replace('http://', 'https://', 1), page=url)
        if len(details) != 8:
            raise ValueError('Attraction photos or translations incomplete')
        first, second = photos[f'{identifier}-0'], photos[f'{identifier}-1']
        flag = ''.join(chr(ord(c)-65+0x1F1E6) for c in country['cca2'])
        destination = dict(id=identifier, flag=flag, iso2=country['cca2'], iso3=country['cca3'], country=country_zh,
                           country_en=country_en, city=city_zh, city_en=capital, iata=sorted(nearby)[0][2],
                           region='非洲' if country.get('region') == 'Africa' else country.get('region', ''),
                           tagline=f'探索{city_zh}的景點與文化', tagline_en=f'Explore the sights and culture of {capital}',
                           image=first['image'], themes=['文化'])
        bundle['catalog'].append(destination)
        bundle['details'][str(identifier)] = details
        bundle['photos'].update(photos)
        bundle['destination_photos'][str(identifier)] = {**first, 'backup': second}
        return destination

    def build(self, previous):
        metadata = self.json(CHART+'.metadata.json')
        column = metadata['columns'][VALUE]
        if 'UN Tourism' not in metadata['chart']['citation']:
            raise ValueError('Statistical provider changed')
        last_year = int(column['timespan'].split('-')[-1])
        if last_year <= previous['selection']['year']:
            return None
        countries = self.json(COUNTRIES)
        result = select_year(list(csv.DictReader(io.StringIO(self.fetch(CHART+'.csv')))), countries,
                             previous['selection']['year'], date.today().year)
        if result is None:
            return None
        year, codes, observations = result
        registry = {c['cca3']: c for c in countries}
        iso_by_flag = {c['cca2']: c['cca3'] for c in countries}
        by_flag = {country_iso2(d): d for d in previous['catalog']}
        previous_ids = {r['destination_id'] for r in previous['selection']['destinations']}
        if any(iso_by_flag.get(country_iso2(d)) not in observations for d in previous['catalog'] if d['id'] in previous_ids):
            raise ValueError('Previously selected major country is missing')
        airports = None
        selected = []
        for index, code in enumerate(codes):
            c = registry[code]
            destination = by_flag.get(c['cca2'])
            if destination is None:
                if airports is None:
                    airports = list(csv.DictReader(io.StringIO(self.fetch(AIRPORTS))))
                destination = self.enrich(c, previous, airports)
            selected.append(dict(destination_id=destination['id'], country_rank=index+1,
                                 source_rank=index+1, arrivals=observations[code], iso3=code))
            time.sleep(.3)
        previous['selection'] = dict(version=2, year=year, reviewed_at=date.today().isoformat(), publisher='UN Tourism via Our World in Data',
            publication=metadata['chart']['title'], source_url=CHART, metric='international-tourist-arrivals',
            provisional=False, coverage_verified=True, coverage_count=len(observations),
            coverage_rule='At least 150 sovereign countries and all prior complete-year top 50; same calendar year only',
            destinations=selected)
        return previous
