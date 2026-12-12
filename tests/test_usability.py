import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from src import services
from src.planner import build_plan
from test_proposal import row, BODY


class UsabilityTests(unittest.TestCase):
    def test_house_number_is_not_a_prefix_match(self):
        def feature(house, lat=40.42):
            return {'geometry':{'coordinates':[-3.7,lat]},'properties':{'city':'Madrid','street':'Calle de Alcalá','housenumber':house}}
        with tempfile.TemporaryDirectory() as folder,patch('src.services.CACHE',Path(folder)),patch('src.services.fetch',return_value={'features':[feature('506'),feature('50'),feature('505')]}),patch('src.services.time.sleep'):
            result=services.geocode('Calle de Alcalá 50, Madrid')
        self.assertEqual(len(result['data']),1)
        self.assertIn('50, Madrid',result['data'][0]['label'])
        self.assertFalse(result['data'][0]['approximate'])

    def test_wrong_house_numbers_produce_no_selectable_matches(self):
        feature={'geometry':{'coordinates':[-3.7,40.42]},'properties':{'city':'Madrid','street':'Calle de Alcalá','housenumber':'506'}}
        with tempfile.TemporaryDirectory() as folder,patch('src.services.CACHE',Path(folder)),patch('src.services.fetch',return_value={'features':[feature]}),patch('src.services.time.sleep'):
            self.assertEqual(services.geocode('Calle de Alcalá 50, Madrid')['data'],[])

    def test_place_without_house_number_is_explicitly_approximate(self):
        feature={'geometry':{'coordinates':[-3.7,40.42]},'properties':{'city':'Madrid','name':'Plaza de ejemplo'}}
        with tempfile.TemporaryDirectory() as folder,patch('src.services.CACHE',Path(folder)),patch('src.services.fetch',return_value={'features':[feature]}),patch('src.services.time.sleep'):
            self.assertTrue(services.geocode('Plaza de ejemplo, Madrid')['data'][0]['approximate'])

    def test_empty_search_reports_audience_instead_of_claiming_no_offer(self):
        result=build_plan([row(offset=1,publico_objetivo='general')],[],{**BODY,'publico':'mayores'},{},{})
        self.assertEqual(result['count'],0)
        self.assertEqual(result['search_counts']['week'],1)
        self.assertEqual(result['search_counts']['distance'],1)
        self.assertEqual(result['search_counts']['audience'],0)

    def test_accessibility_diagnosis_preserves_other_search_options(self):
        result=build_plan([row(offset=1,accesible=False)],[],{**BODY,'solo_accesibles':True},{},{})
        self.assertEqual(result['search_counts']['audience'],1)
        self.assertEqual(result['search_counts']['accessibility'],0)
        self.assertEqual(result['count'],0)

    def test_date_and_distance_failures_are_distinct(self):
        empty=build_plan([],[],BODY,{},{})
        distant=build_plan([row(offset=1,longitud='-3.9')],[],BODY,{},{})
        self.assertEqual(empty['search_counts']['week'],0)
        self.assertEqual(distant['search_counts']['week'],1)
        self.assertEqual(distant['search_counts']['distance'],0)
