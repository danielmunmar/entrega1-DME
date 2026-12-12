import unittest
from src.accessibility import step_free_access
from src.planner import build_plan
from test_proposal import row, BODY, TODAY
from datetime import timedelta


class AccessWeatherTests(unittest.TestCase):
    def test_general_accessibility_is_not_step_free_confirmation(self):
        self.assertFalse(step_free_access({'accesibilidad':'si','descripcion':'Lugar accesible'})['confirmed'])
        result=build_plan([row(offset=1)],[],{**BODY,'solo_sin_escalones':True},{},{})
        self.assertEqual(result['count'],0)
        self.assertEqual(result['search_counts']['accessibility'],1)
        self.assertEqual(result['search_counts']['step_free'],0)

    def test_step_free_needs_explicit_positive_evidence(self):
        for text in ('Entrada sin escalones','Acceso a nivel de calle'):
            access=step_free_access({'descripcion':text,'url_fuente':'https://example.org'})
            self.assertTrue(access['confirmed']);self.assertEqual(access['evidence'],text)
        for text in ('No dispone de entrada sin escalones','No hay acceso a cota cero','Sin entrada sin escaleras',
                     'Entrada sin escalones no disponible', 'Está prevista una entrada sin escalones'):
            self.assertFalse(step_free_access({'descripcion':text})['confirmed'])

    def test_strict_step_free_filter_keeps_only_attested_entries(self):
        rows=[row(1,offset=1,descripcion='Entrada sin escalones'),row(2,offset=1)]
        result=build_plan(rows,[],{**BODY,'solo_sin_escalones':True},{},{})
        self.assertEqual(result['count'],1)
        self.assertEqual(result['days'][1]['activities'][0]['id'],'1')

    def test_strict_step_free_filter_also_applies_to_nearest_centre(self):
        nearest = {**row(1), 'tipo': 'Centro Municipal de Mayores',
                   'latitud': BODY['lat'], 'longitud': BODY['lon']}
        confirmed = {**nearest, 'id': '2', 'descripcion': 'Entrada sin escalones',
                     'latitud': BODY['lat'] + 0.001}
        body = {**BODY, 'solo_sin_escalones': True}
        self.assertIsNone(build_plan([], [nearest], body, {}, {})['nearest_centre'])
        self.assertEqual(build_plan([], [nearest, confirmed], body, {}, {})['nearest_centre']['id'], '2')

    def test_weekly_plan_excludes_explicitly_child_focused_events(self):
        children = row(1, offset=1, publico_objetivo='infantil')
        general = row(2, offset=1, publico_objetivo='general')
        result = build_plan([children, general], [], BODY, {}, {})
        self.assertEqual([event['id'] for event in result['days'][1]['activities']], ['2'])

    def test_rain_exclusion_links_only_same_day_selected_indoor_alternatives(self):
        day=(TODAY+timedelta(days=1)).isoformat()
        rain={'status':'live','data':{'days':[{'date':day,'rain_probability':80}]}}
        rows=[row(1,offset=1,centro='Parque El Retiro'),row(2,offset=1),row(3,offset=2)]
        result=build_plan(rows,[],BODY,rain,{})
        self.assertEqual([r['id'] for r in result['excluded'][0]['indoor_alternatives']],['2'])
        self.assertEqual(result['excluded'][0]['fecha'],day)
