import copy
import json
import tempfile
import threading
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import Mock, patch

from annual_catalog import AnnualCatalog, seed_bundle, validate_bundle
from tourism_catalog_source import TourismSource, select_year, country_iso2, VALUE


def next_bundle():
    bundle = seed_bundle()
    bundle['selection'].update(year=2025, provisional=False, coverage_verified=True)
    # Simulate a newly admitted country, with all eight bilingual cards/photos.
    destination = copy.deepcopy(bundle['catalog'][0])
    destination.update(id=10001, flag='XX', country='測試國', country_en='Test country', city='測試城', city_en='Test city')
    bundle['catalog'].append(destination)
    bundle['selection']['destinations'][0]['destination_id'] = destination['id']
    bundle['details']['10001'] = copy.deepcopy(bundle['details']['1'])
    for i in range(8):
        bundle['photos'][f'10001-{i}'] = copy.deepcopy(bundle['photos'][f'1-{i}'])
    bundle['destination_photos']['10001'] = copy.deepcopy(bundle['destination_photos']['1'])
    return bundle


class AnnualCatalogTests(unittest.TestCase):
    def test_success_publishes_all_content_and_preserves_archived_favorites(self):
        with tempfile.TemporaryDirectory() as directory:
            manager = AnnualCatalog(directory, source=Mock(build=Mock(return_value=next_bundle())), automatic=False)
            self.assertTrue(manager.refresh())
            bundle = manager.snapshot()
            self.assertEqual(bundle['selection']['year'], 2025)
            self.assertEqual(len(bundle['details']['10001']), 8)
            self.assertEqual(len([k for k in bundle['photos'] if k.startswith('10001-')]), 8)
            self.assertTrue(any(d['id'] == 5 for d in bundle['catalog']))
            self.assertEqual(AnnualCatalog(directory, automatic=False).snapshot()['selection']['year'], 2025)
            self.assertFalse((Path(directory) / 'current.tmp').exists())

    def test_failed_enrichment_or_source_keeps_previous_bundle_and_year(self):
        for broken in ('details', 'photos', 'source'):
            with self.subTest(broken=broken), tempfile.TemporaryDirectory() as directory:
                manager = AnnualCatalog(directory, automatic=False)
                manager._write('current.json', seed_bundle())
                manager.source = Mock()
                candidate = next_bundle()
                if broken == 'details': candidate['details']['10001'].pop()
                elif broken == 'photos': del candidate['photos']['10001-7']
                manager.source.build = Mock(side_effect=OSError('provider unavailable')) if broken == 'source' else Mock(return_value=candidate)
                before = (Path(directory) / 'current.json').read_bytes()
                self.assertFalse(manager.refresh())
                self.assertEqual(manager.snapshot()['selection']['year'], 2024)
                self.assertEqual(before, (Path(directory) / 'current.json').read_bytes())
                self.assertEqual(manager.public()['update_status']['state'], 'fallback')

    def test_running_worker_observes_cli_publication_without_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            running = AnnualCatalog(directory, automatic=False)
            writer = AnnualCatalog(directory, source=Mock(build=Mock(return_value=next_bundle())), automatic=False)
            self.assertTrue(writer.refresh())
            self.assertEqual(running.snapshot()['selection']['year'], 2025)
            self.assertEqual(running.public()['update_status']['state'], 'updated')

    def test_no_new_year_skips_content_enrichment_and_paid_services(self):
        fetch = Mock(return_value=json.dumps({'chart': {'citation': 'UN Tourism (2025)'}, 'columns': {VALUE: {'timespan': '1995-2024'}}}))
        self.assertIsNone(TourismSource(fetch).build(seed_bundle()))
        self.assertEqual(fetch.call_count, 1)

    def test_rejects_identity_changes_and_current_partial_calendar_year(self):
        candidate = next_bundle()
        candidate['catalog'][0]['city'] = 'Changed'
        with self.assertRaises(ValueError): validate_bundle(candidate, seed_bundle())
        candidate = next_bundle()
        candidate['selection']['year'] = date.today().year
        with self.assertRaises(ValueError): validate_bundle(candidate, seed_bundle())

    def test_disk_failure_does_not_publish_half_update(self):
        manager = AnnualCatalog(source=Mock(build=Mock(return_value=next_bundle())), automatic=False)
        with patch.object(manager, '_write', side_effect=OSError('Disk unavailable')):
            self.assertFalse(manager.refresh())
        self.assertEqual(manager.snapshot()['selection']['year'], 2024)

    def test_corrupt_snapshot_uses_bundled_valid_version(self):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory)/'current.json').write_text('{broken', encoding='utf-8')
            self.assertEqual(AnnualCatalog(directory, automatic=False).snapshot()['selection']['year'], 2024)

    def test_background_checks_are_nonblocking_and_deduplicated(self):
        started, release, finished = threading.Event(), threading.Event(), threading.Event()
        def build(_):
            started.set(); release.wait(2); finished.set(); return None
        manager = AnnualCatalog(source=Mock(build=Mock(side_effect=build)))
        manager.maybe_refresh()
        self.assertTrue(started.wait(1))
        manager.maybe_refresh()
        self.assertEqual(manager.public()['selection']['year'], 2024)
        self.assertEqual(manager.public()['update_status']['state'], 'checking')
        self.assertEqual(manager.source.build.call_count, 1)
        release.set(); self.assertTrue(finished.wait(1))

    def test_public_api_serves_complete_bundle_without_querying_flights(self):
        from app import create_app
        app = create_app({'TESTING': True, 'SERPAPI_API_KEY': '', 'OPENROUTER_API_KEY': '',
                          'SQLALCHEMY_DATABASE_URI': 'sqlite://', 'SQLALCHEMY_ENGINE_OPTIONS': {}})
        with patch.object(app.extensions['flights'], 'search', side_effect=AssertionError('No flight queries')):
            result = app.test_client().get('/api/catalog')
        self.assertEqual(result.status_code, 200)
        self.assertEqual(len(result.json['selection']['destinations']), 30)
        self.assertNotIn('API_KEY', result.get_data(as_text=True))


class AnnualSourceTests(unittest.TestCase):
    def test_existing_emoji_flags_match_iso_country_registry(self):
        self.assertEqual(country_iso2({'flag':'🇯🇵'}), 'JP')
        self.assertEqual(country_iso2({'flag':'🇫🇷'}), 'FR')
        self.assertEqual(country_iso2({'flag':'JP'}), 'JP')

    def test_builder_stages_new_country_with_complete_content(self):
        from tourism_catalog_source import CHART, COUNTRIES, AIRPORTS
        previous = seed_bundle()
        countries = [dict(cca2=country_iso2(d), cca3=country_iso2(d)+'X', independent=True,
                          name={'common': d['country']}) for d in previous['catalog']]
        countries += [dict(cca2='IS', cca3='ISL', independent=True, name={'common':'Iceland'})]
        countries += [dict(cca2=f'Z{i}', cca3=f'Z{i:02}', independent=True, name={'common':f'Country {i}'}) for i in range(130)]
        lines = ['Entity,Code,Year,'+VALUE]
        for year in (2024, 2025):
            for i,c in enumerate(countries):
                count = 2000000 if year == 2025 and c['cca3'] == 'ISL' else 1000000-i
                lines.append(f"Country,{c['cca3']},{year},{count}")
        now = datetime.now(timezone.utc)
        def fetch(url):
            if url == CHART+'.metadata.json': return json.dumps({'chart':{'citation':'UN Tourism','title':'Annual arrivals'},'columns':{VALUE:{'timespan':'1995-2025'}}})
            if url == CHART+'.csv': return '\n'.join(lines)
            if url == COUNTRIES: return json.dumps(countries)
            if url == AIRPORTS: return 'iso_country,iata_code\n'
            raise AssertionError('Unexpected provider URL: '+url)
        provider = TourismSource(fetch)
        def enrich(country,bundle,airports):
            fixture = next_bundle()
            destination = fixture['catalog'][-1]
            destination.update(flag='🇮🇸',iso2='IS',iso3='ISL')
            bundle['catalog'].append(destination)
            bundle['details']['10001'] = fixture['details']['10001']
            bundle['photos'].update({k:v for k,v in fixture['photos'].items() if k.startswith('10001-')})
            bundle['destination_photos']['10001'] = fixture['destination_photos']['10001']
            return destination
        with patch.object(provider,'enrich',side_effect=enrich) as enrich_call, patch('tourism_catalog_source.time.sleep'):
            candidate = provider.build(copy.deepcopy(previous))
        validate_bundle(candidate, previous)
        self.assertEqual(enrich_call.call_count,1)
        self.assertEqual(candidate['selection']['destinations'][0]['iso3'],'ISL')
        self.assertEqual(candidate['selection']['destinations'][0]['destination_id'],10001)
        self.assertEqual(candidate['selection']['year'],2025)
    def setUp(self):
        self.countries = [dict(cca3=f'{i:03}', independent=True) for i in range(160)]
        self.rows = [dict(Code=c['cca3'], Year=str(y), **{VALUE: str(1000000-i)})
                     for y in (2024, 2025) for i, c in enumerate(self.countries)]

    def test_full_same_year_ranking_and_excludes_current_year(self):
        year, codes, observations = select_year(self.rows + [dict(Code='000', Year='2026', **{VALUE: '99999999'})], self.countries, 2024, 2026)
        self.assertEqual(year, 2025); self.assertEqual(len(codes), 30)
        self.assertEqual(observations['000'], 1000000)

    def test_rejects_sparse_year_and_missing_prior_leader(self):
        for rows in ([r for r in self.rows if r['Year'] == '2024' or int(r['Code']) < 67],
                     [r for r in self.rows if not (r['Year'] == '2025' and r['Code'] == '000')]):
            with self.assertRaises(ValueError): select_year(rows, self.countries, 2024, 2026)

    def test_regions_and_dependencies_cannot_enter_country_ranking(self):
        countries = self.countries + [dict(cca3='HKG', independent=False)]
        rows = self.rows + [dict(Code=c, Year='2025', **{VALUE: '999999999'}) for c in ('HKG','OWID_WRL')]
        _, codes, _ = select_year(rows, countries, 2024, 2026)
        self.assertNotIn('HKG', codes); self.assertNotIn('OWID_WRL', codes)

