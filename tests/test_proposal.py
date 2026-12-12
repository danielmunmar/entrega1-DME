import copy
import json
import tempfile
import unittest
from datetime import datetime,timedelta
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo
from src.planner import build_plan,distance,applicable_alerts
from src.services import cached,parse_cap
from src.territory import territory,validate_demographics

TODAY=datetime.now(ZoneInfo('Europe/Madrid')).date()
BODY={'lat':40.42,'lon':-3.70,'semana_inicio':TODAY.isoformat(),'radio_km':2}
def row(i=1,offset=0,**kwargs):
    return {'id':str(i),'nombre':'Taller '+str(i),'fecha':(TODAY+timedelta(days=offset)).isoformat(),'hora_inicio':'10:00','hora_fin':'11:00','latitud':'40.42','longitud':'-3.70','municipio':'Madrid','centro':'Centro de mayores '+str(i),'direccion':'Calle '+str(i),'categoria':'cultura','intereses_lista':['cultura'],'demo':False,'accesible':True,**kwargs}
class FixedDatetime(datetime):
    @classmethod
    def now(cls,tz=None): return datetime.now(tz).replace(hour=8,minute=0,second=0,microsecond=0)
class ProposalTests(unittest.TestCase):
    def setUp(self):
        patcher=patch('src.planner.datetime',FixedDatetime);patcher.start();self.addCleanup(patcher.stop)

    def test_distance_and_radius(self):
        self.assertEqual(distance((40.42,-3.7),(40.42,-3.7)),0)
        self.assertTrue(1<distance((40.42,-3.7),(40.43,-3.7))<1.2)
        result=build_plan([row(),row(2,longitud='-3.9')],[],BODY,{}, {})
        self.assertEqual(result['count'],1)
    def test_seven_days_two_per_day_and_real_dates(self):
        rows=[]
        for d in range(7):
            rows.extend([row(d*3+1,d),row(d*3+2,d,hora_inicio='13:00',hora_fin='14:00'),row(d*3+3,d,hora_inicio='17:00',hora_fin='18:00')])
        r=build_plan(rows,[],BODY,{}, {})
        self.assertEqual(len(r['days']),7)
        self.assertEqual(r['count'],14)
        self.assertTrue(all(len(d['activities'])==2 for d in r['days']))
    def test_no_invented_sessions_and_missing_end_conflicts(self):
        r=build_plan([row(hora_fin=''),row(2,hora_inicio='16:00')],[],BODY,{}, {})
        self.assertEqual(r['count'],1)
        self.assertEqual(build_plan([],[],BODY,{}, {})['count'],0)
    def test_rain_excludes_outdoor_but_not_indoor(self):
        weather={'status':'live','data':{'days':[{'date':TODAY.isoformat(),'rain_probability':90,'temperature_max':20}]}}
        r=build_plan([row(1,centro='Parque El Retiro'),row(2)],[],BODY,weather,{})
        self.assertEqual(r['count'],1)
        self.assertEqual(len(r['excluded']),1)
        weather['status']='stale'
        r=build_plan([row(1,centro='Parque El Retiro')],[],BODY,weather,{})
        self.assertEqual(r['count'],1)
        self.assertTrue(r['days'][0]['activities'][0]['warnings'])
    def test_today_air_does_not_predict_tomorrow(self):
        air={'status':'live','data':{'precaution':True}}
        r=build_plan([row(1,centro='Parque '),row(2,1,centro='Parque ')],[],BODY,{},air)
        self.assertEqual(r['count'],1)
        self.assertEqual(r['days'][1]['activities'][0]['id'],'2')
    def test_nearest_centre_ignores_other_places(self):
        places=[{'tipo':'Área para mayores','latitud':40.42,'longitud':-3.7}, {'tipo':'Centro municipal de mayores','latitud':40.43,'longitud':-3.7,'nombre':'Centro'}]
        r=build_plan([],places,BODY,{}, {})
        self.assertEqual(r['nearest_centre']['nombre'],'Centro')
    def test_senior_priority_keeps_general_offer_and_unknown_audience_warning(self):
        rows = [row(1,publico_objetivo='general'),row(2,publico_objetivo='mayores')]
        result = build_plan(rows,[],{**BODY,'por_dia':1},{},{})
        self.assertEqual(result['days'][0]['activities'][0]['id'],'2')
        result = build_plan([row(publico_objetivo='no_especificado')],[],BODY,{},{})
        self.assertTrue(any('para qué edades' in w for w in result['days'][0]['activities'][0]['warnings']))
    def test_bad_input(self):
        for change in ({'lat':'nan'},{'radio_km':0},{'por_dia':3},{'intereses':'cultura'},{'solo_accesibles':'yes'}):
            with self.assertRaises(ValueError):build_plan([],[],{**BODY,**change},{},{})
    def test_cache_fresh_and_stale_failure(self):
        with tempfile.TemporaryDirectory() as d,patch('src.services.CACHE',Path(d)):
            self.assertEqual(cached('a',30,lambda:[1])['status'],'live')
            self.assertEqual(cached('a',30,lambda:1/0)['status'],'cache')
            self.assertEqual(cached('a',-1,lambda:1/0)['status'],'stale')
            self.assertEqual(cached('b',30,lambda:1/0)['status'],'unavailable')
    def test_territory_zero_is_distinct_from_missing_population(self):
        with patch('src.territory.records',side_effect=lambda k:[row(distrito='Centro')] if k=='activities' else []),patch('src.territory.demographics',return_value=[]):
            r=territory({'inicio':[TODAY.isoformat()]})
        self.assertEqual(len(r['districts']),21)
        self.assertEqual(r['districts'][0]['actividades'],1)
        self.assertIsNone(r['districts'][0]['actividades_por_1000'])
        self.assertIsNone(r['districts'][1]['indice_necesidad'])
    def test_demographic_join_and_invalid_data(self):
        demo=[{'codigo_distrito':f'{i:02}','mayores_65':1000,'mayores_solos_65':100+i,'fecha_referencia':'2026-01-01','url_padron':'official','url_solos':'official'} for i in range(1,22)]
        with patch('src.territory.records',side_effect=lambda k:[row(distrito='Centro')] if k=='activities' else []),patch('src.territory.demographics',return_value=demo):
            r=territory({'inicio':[TODAY.isoformat()]})
        self.assertTrue(r['demographics_complete'])
        self.assertEqual(r['districts'][0]['actividades_por_1000'],1)
        self.assertTrue(all(0<=x['indice_necesidad']<=100 for x in r['districts']))
        with self.assertRaises(ValueError):validate_demographics([demo[0],demo[0]])
        with self.assertRaises(ValueError):validate_demographics([{**demo[0],'mayores_solos_65':1001}])
    def test_cap_polygon_date_and_official_warning(self):
        xml=f'''<alert xmlns="urn:oasis:names:tc:emergency:cap:1.2"><status>Actual</status><msgType>Alert</msgType><info><language>es-ES</language><event>Temperaturas máximas</event><severity>Moderate</severity><onset>{TODAY}T00:00:00+01:00</onset><expires>{TODAY}T23:59:00+01:00</expires><area><areaDesc>Madrid</areaDesc><polygon>40,-4 41,-4 41,-3 40,-3 40,-4</polygon></area></info></alert>'''.encode()
        cap={'status':'live','data':{'alerts':parse_cap(xml)}}
        self.assertEqual(len(applicable_alerts(cap,(40.42,-3.7),row())),1)
        self.assertEqual(len(applicable_alerts(cap,(42,-3.7),row())),0)
        r=build_plan([row(centro='Parque ')],[],BODY,{}, {},cap)
        self.assertEqual(r['count'],0)
        self.assertIn('Aviso AEMET',r['excluded'][0]['exclusion_reasons'][0])
    def test_real_demographic_totals_match_official_workbook(self):
        import csv,openpyxl
        root=Path(__file__).resolve().parents[1]
        rows=list(csv.DictReader((root/'data/demographics.csv').open()))
        self.assertEqual(len(validate_demographics(rows)),21)
        sheet=openpyxl.load_workbook(root/'data/solos_raw.xlsx',data_only=True)['AMBOS SEXOS']
        self.assertEqual(sum(int(r['mayores_solos_65']) for r in rows),sum(sheet.cell(8,c).value for c in range(14,22)))
    def test_child_event_in_senior_centre_is_not_senior_offer(self):
        from scripts.import_madrid_agenda import is_senior_candidate
        self.assertFalse(is_senior_candidate({'AUDIENCIA':'/usuario/Niños','NOMBRE-INSTALACION':'Centro de Mayores A'}))
        self.assertFalse(is_senior_candidate({'TITULO':'Concierto Plaza Mayor'}))
if __name__=='__main__':unittest.main()
