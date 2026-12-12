import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from src.planner import build_plan
from src.walking import walking_distances, point_key
from test_proposal import row, BODY


class WalkingTests(unittest.TestCase):
    def routing(self, values):
        return {'status':'live','data':{'routes':values}}

    def test_walking_filter_uses_route_not_straight_distance(self):
        event=row(offset=1,latitud='40.43')
        key=point_key((40.43,-3.7))
        result=build_plan([event],[],{**BODY,'modo_distancia':'walking'},{},{},routing=self.routing({key:{'distance_km':2.4,'duration_minutes':31}}))
        self.assertEqual(result['count'],0)
        result=build_plan([event],[],{**BODY,'modo_distancia':'walking'},{},{},routing=self.routing({key:{'distance_km':1.8,'duration_minutes':24}}))
        self.assertEqual(result['count'],1)
        selected=result['days'][1]['activities'][0]
        self.assertEqual(selected['distance_km'],1.8)
        self.assertEqual(selected['walking_minutes'],24)
        self.assertEqual(selected['distance_mode'],'walking')

    def test_missing_and_stale_routes_never_become_walking_estimates(self):
        for routing in (None,{'status':'unavailable'},{'status':'stale','data':{'routes':{point_key((40.42,-3.7)):{'distance_km':1,'duration_minutes':10}}}}):
            result=build_plan([row(offset=1)],[],{**BODY,'modo_distancia':'walking'},{},{},routing=routing)
            self.assertEqual(result['count'],0)

    def test_nearest_centre_uses_walking_distance_even_outside_radius(self):
        places=[{'nombre':'A','tipo':'Centro municipal de mayores','latitud':'40.42','longitud':'-3.70'},
                {'nombre':'B','tipo':'Centro municipal de mayores','latitud':'40.43','longitud':'-3.70'}]
        routes={point_key((40.42,-3.7)):{'distance_km':4,'duration_minutes':50},point_key((40.43,-3.7)):{'distance_km':3,'duration_minutes':40}}
        result=build_plan([],places,{**BODY,'modo_distancia':'walking'},{},{},routing=self.routing(routes))
        self.assertEqual(result['nearest_centre']['nombre'],'B')

    def test_table_lon_lat_order_and_unreachable_destination(self):
        rows=[row(offset=1),row(2,offset=1,latitud='40.43')]
        data={'code':'Ok','distances':[[1200,None]],'durations':[[900,None]],'sources':[{'distance':0}], 'destinations':[{'distance':0},{'distance':0}]}
        with tempfile.TemporaryDirectory() as folder,patch('src.services.CACHE',Path(folder)),patch('src.walking.request',return_value=data) as request:
            result=walking_distances(rows,[],BODY)
        self.assertEqual(result['status'],'live')
        self.assertIn('/routed-foot/table/v1/foot/-3.700000,40.420000;',request.call_args.args[0])
        self.assertEqual(result['data']['routes'][point_key((40.42,-3.7))]['duration_minutes'],15)
        self.assertIsNone(result['data']['routes'][point_key((40.43,-3.7))])

    def test_bad_mode_is_rejected_before_services(self):
        with self.assertRaises(ValueError):
            build_plan([],[],{**BODY,'modo_distancia':'car'},{},{})

class AudienceFilterTests(unittest.TestCase):
    def test_weekly_audience_does_not_mix_unspecified_with_general(self):
        rows=[row(i,offset=1,publico_objetivo=audience) for i,audience in enumerate(('mayores','general','no_especificado'))]
        for audience in ('mayores','general','no_especificado'):
            result=build_plan(rows,[],{**BODY,'publico':audience},{},{})
            self.assertEqual(result['count'],1)
            self.assertEqual(result['days'][1]['activities'][0]['publico_objetivo'],audience)
        with self.assertRaises(ValueError):build_plan(rows,[],{**BODY,'publico':'inventado'},{},{})

    def test_catalogue_audience_filters_recommendations_and_alternatives(self):
        from test_incremental import event
        from src.recommender import recommendation_results
        rows=[event(id=str(i),nombre=str(i),publico_objetivo=a) for i,a in enumerate(('general','mayores','no_especificado'))]
        selected,other=recommendation_results(rows,'Madrid',['cultura'],audience='general')
        self.assertEqual(len(selected),1)
        self.assertEqual(other,[])
        self.assertEqual(selected[0]['publico_objetivo'],'general')
