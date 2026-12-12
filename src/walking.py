"""Recorridos peatonales OSRM/FOSSGIS sobre OpenStreetMap; sin rutas inventadas."""
import math
import os
import threading
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from urllib.parse import urlencode
from . import services
from .catalog import normalize
from .planner import coordinates, distance

BASE = 'https://routing.openstreetmap.de/routed-foot'
REQUEST_LOCK = threading.Lock()
LAST_REQUEST = 0


def point_key(point):
    return ','.join(f'{float(v):.6f}' for v in point)


def request(url):
    global LAST_REQUEST
    with REQUEST_LOCK:
        delay = 1.1 - (time.monotonic() - LAST_REQUEST)
        if delay > 0:
            time.sleep(delay)
        LAST_REQUEST = time.monotonic()
        return services.fetch(url, timeout=25)


def base_url():
    return os.getenv('WALKING_ROUTER_URL', BASE).rstrip('/')


def walking_distances(rows, places, body):
    origin = float(body['lat']), float(body['lon'])
    radius = float(body.get('radio_km', 2))
    start = body.get('semana_inicio') or datetime.now(ZoneInfo('Europe/Madrid')).date().isoformat()
    end = (datetime.fromisoformat(start) + timedelta(days=7)).date().isoformat()
    points = {}
    for row in rows:
        p = coordinates(row)
        if p and start <= row.get('fecha', '') < end and distance(origin, p) <= radius + .2:
            points[point_key(p)] = p
    for row in places:
        if normalize(row.get('tipo')) != 'centro municipal de mayores':
            continue
        if body.get('solo_accesibles') and 'indicada' not in normalize(row.get('accesibilidad', '')):
            continue
        p = coordinates(row)
        if p:
            points[point_key(p)] = p
    ordered = sorted(points.items())
    base = base_url()
    def load():
        result = {}
        for offset in range(0, len(ordered), 60):
            chunk = ordered[offset:offset+60]
            coords = ';'.join(f'{lon:.6f},{lat:.6f}' for lat, lon in [origin, *(p for _, p in chunk)])
            query = urlencode({'sources': '0', 'destinations': ';'.join(str(i) for i in range(1,len(chunk)+1)),
                               'annotations': 'distance,duration'})
            data = request(f'{base}/table/v1/foot/{coords}?{query}')
            if data.get('code') != 'Ok':
                raise services.ServiceError('No se pudo calcular la distancia peatonal')
            distances, durations = data['distances'][0], data['durations'][0]
            if len(distances) != len(chunk) or len(durations) != len(chunk):
                raise services.ServiceError('Respuesta peatonal incompleta')
            for index, ((key,_), metres, seconds) in enumerate(zip(chunk, distances, durations)):
                if metres is None or seconds is None or data.get('sources',[{}])[0].get('distance',0)>100 or data.get('destinations',[{}]*len(chunk))[index].get('distance',0)>100:
                    result[key] = None
                elif all(isinstance(v,(int,float)) and math.isfinite(v) and v >= 0 for v in (metres,seconds)):
                    result[key] = {'distance_km': metres/1000, 'duration_minutes': math.ceil(seconds/60)}
                else:
                    raise services.ServiceError('Distancia peatonal no válida')
        return {'source': 'OSRM / FOSSGIS · © OpenStreetMap contributors', 'provider_url': base,
                'mode': 'walking', 'routes': result,
                'note': 'Distancia del recorrido peatonal recomendado y duración orientativa. No garantiza ausencia de escalones ni accesibilidad. Los puntos se ajustan a la red hasta 100 m.'}
    key = 'walking-table:v1:' + base + ':' + point_key(origin) + ':' + ';'.join(k for k,_ in ordered)
    return services.cached(key, 7*86400, load)


def route(origin, destination):
    for point in (origin, destination):
        if not all(math.isfinite(v) for v in point) or not (39.8 <= point[0] <= 41.3 and -4.6 <= point[1] <= -3):
            raise ValueError('Coordenadas fuera del ámbito de Madrid')
    base = base_url()
    def load():
        coords = ';'.join(f'{lon:.6f},{lat:.6f}' for lat,lon in (origin,destination))
        data = request(f'{base}/route/v1/foot/{coords}?overview=full&geometries=geojson&steps=false&radiuses=100;100')
        if data.get('code') != 'Ok' or not data.get('routes'):
            raise services.ServiceError('Sin recorrido peatonal disponible')
        result = data['routes'][0]
        return {'geometry': result['geometry'], 'distance_km': result['distance']/1000,
                'duration_minutes': math.ceil(result['duration']/60),
                'source': 'OSRM / FOSSGIS · © OpenStreetMap contributors'}
    return services.cached('walking-route:v1:'+base+':'+point_key(origin)+':'+point_key(destination),7*86400,load)
