import json
import unittest
from pathlib import Path
from scripts.build_centre_tags import clean, enrich

class CentreTagTests(unittest.TestCase):
    def labels(self,text):
        return {t['id'] for t in enrich({'nombre':'Centro','equipamiento':text})['tags']}
    def test_cleaning_and_synonyms(self):
        self.assertEqual(clean(' Cafetería &amp;ndash;  WIFI '),'Cafetería – WIFI')
        self.assertTrue({'comedor','wifi','intergeneracional'} <= self.labels('Ccmedor; Wi-Fi; actividades intergeneracioneles.'))
    def test_no_invented_facilities(self):
        tags=self.labels('Talleres de ejercicio físico y actividades culturales.')
        self.assertIn('ejercicio',tags)
        self.assertNotIn('gimnasio',tags)
        self.assertNotIn('comedor',tags)
    def test_negations_and_social_context(self):
        self.assertNotIn('cafeteria',self.labels('No dispone de cafetería. Biblioteca.'))
        self.assertNotIn('comedor',self.labels('Comedor cerrado.'))
        self.assertIn('intergeneracional',self.labels('Actividades intergeneracionales para abordar la soledad no deseada.'))
    def test_catalogue_coverage_and_evidence(self):
        data=json.loads((Path(__file__).resolve().parents[1]/'web/centre-tags.json').read_text(encoding='utf-8'))['centres']
        self.assertEqual(len(data),94)
        for centre in data.values():
            self.assertTrue(centre['tags'])
            self.assertEqual(len(centre['tags']),len({t['id'] for t in centre['tags']}))
            for tag in centre['tags']: self.assertIn(tag['evidence'],centre['descripcion'])
