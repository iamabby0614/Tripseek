import unittest
from unittest.mock import patch
from app import create_app, db, LiveFavorite
import json


class LocalFavoriteTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({'TESTING': True, 'SQLALCHEMY_DATABASE_URI': 'sqlite://', 'SQLALCHEMY_ENGINE_OPTIONS': {}})
        self.client = self.app.test_client()
        self.app.test_cli_runner().invoke(args=['init-db'])
        self.trip = {'id': 1, 'country': 'fake', 'city': 'fake', 'price': 6000, 'currency': 'TWD',
                     'date': '2099-12-01 → 2099-12-05', 'days': 100, 'source': 'live',
                     'booking_url': 'https://evil.example/', 'segments': []}

    def tearDown(self):
        with self.app.app_context():
            db.session.remove(); db.drop_all(); db.engine.dispose()

    def test_import_is_archival_validated_idempotent_and_does_not_query_api(self):
        with patch.object(self.app.extensions['flights'], 'fetch') as flights, patch.object(self.app.extensions['assistant'], 'fetch') as llm:
            for _ in range(2):
                response = self.client.post('/api/favorites/import', json={'trip': self.trip})
                self.assertEqual(response.status_code, 200)
            item = response.json['favorite']
            self.assertEqual(item['country'], '日本')
            self.assertEqual(item['city'], '大阪')
            self.assertEqual(item['days'], 5)
            self.assertEqual(item['source'], 'browser-favorite')
            self.assertTrue(item['saved_locally'])
            self.assertNotIn('booking_url',item)
            self.assertEqual(len(self.client.get('/api/favorites').json['favorites']), 1)
            flights.assert_not_called(); llm.assert_not_called()

    def test_demonstration_fares_cannot_be_imported_into_the_database(self):
        for extra in ({'is_demo':True},{'source':'demo-catalog'}):
            response=self.client.post('/api/favorites/import',json={'trip':{**self.trip,**extra}})
            self.assertEqual(response.status_code,400)
        self.assertEqual(self.client.get('/api/favorites').json['favorites'],[])

    def test_import_rejects_invalid_prices_dates_and_destinations(self):
        for overrides in ({'price': -1}, {'price': True}, {'currency': 'USD'}, {'id': 999}, {'date': 'bad'}, {'date': '2026-12-05 → 2026-12-01'}):
            self.assertEqual(self.client.post('/api/favorites/import', json={'trip': {**self.trip, **overrides}}).status_code, 400)
        self.assertEqual(self.client.get('/api/favorites').json['favorites'], [])

    def test_expired_favorites_are_deleted_from_database_and_cannot_be_reimported(self):
        expired={**self.trip,'date':'2000-01-01 → 2000-01-05'}
        with self.app.app_context():
            db.session.add(LiveFavorite(destination_id=1,payload=json.dumps(expired)))
            db.session.add(LiveFavorite(destination_id=2,payload=json.dumps({**self.trip,'id':2})))
            db.session.commit()
        result=self.client.get('/api/favorites')
        self.assertEqual([item['id'] for item in result.json['favorites']],[2])
        with self.app.app_context():
            self.assertIsNone(db.session.get(LiveFavorite,1))
        self.assertEqual(self.client.post('/api/favorites/import',json={'trip':expired}).status_code,400)

    def test_destination_favorite_needs_no_flight_price_or_api(self):
        item={'id':1,'kind':'destination','date':'2099-12-01 → 2099-12-05','country':'fake','price':-1,'booking_url':'https://evil.example/'}
        with patch.object(self.app.extensions['flights'],'fetch') as provider:
            response=self.client.post('/api/favorites/import',json={'trip':item})
            self.assertEqual(response.status_code,200)
            saved=response.json['favorite']
            self.assertEqual(saved['country'],'日本')
            self.assertNotIn('price',saved)
            self.assertNotIn('booking_url',saved)
            self.assertEqual(self.client.get('/api/favorites').json['favorites'][0]['kind'],'destination')
            provider.assert_not_called()


if __name__ == '__main__': unittest.main()
