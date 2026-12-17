"""A sourced country selection, with stable IDs for archived favorites."""
import json
from pathlib import Path

def recommended_catalog(catalog):
    source=json.loads((Path(__file__).resolve().parent.parent/'shared/popular_countries.json').read_text(encoding='utf-8'))
    by_id={destination['id']:destination for destination in catalog}
    return [{**by_id[row['destination_id']], 'popularity_rank':row['country_rank'], 'ranking_year':source['year']}
            for row in source['destinations']]
