"""Plan de siete días: proximidad, diversidad, sesiones reales y condiciones externas."""
import math
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from .catalog import normalize, as_bool
from .identity import event_key
from .recommender import compatible, moment
from .accessibility import step_free_access
from .storage import backend, district_boundaries


def coordinates(row):
    try:
        lat, lon = float(row['latitud']), float(row['longitud'])
        if math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180:
            return lat, lon
    except (ValueError, TypeError, KeyError): pass
    return None


def distance(origin, point):
    # NumPy participa en el análisis geográfico (Haversine sobre esfera).
    import numpy as np
    lat1, lon1, lat2, lon2 = np.radians([*origin, *point])
    a = np.sin((lat2-lat1)/2)**2 + np.cos(lat1)*np.cos(lat2)*np.sin((lon2-lon1)/2)**2
    return float(6371.0088 * 2 * np.arcsin(np.sqrt(np.clip(a, 0, 1))))


def outdoor(row):
    value = normalize(row.get('aire_libre', ''))
    if value in ('si', 'no'): return value == 'si', 'declarado'
    text = normalize(row.get('centro', '') + ' ' + row.get('nombre', ''))
    if any(x in text for x in ('parque ', 'jardin', 'aire libre', 'paseo guiado', 'ruta sender')):
        return True, 'inferido'
    if any(x in text for x in ('biblioteca', 'centro cultural', 'auditorio', 'teatro', 'museo', 'centro de mayores')):
        return False, 'inferido'
    return None, 'desconocido'


def point_in_polygon(origin, raw):
    points = [tuple(map(float, p.split(','))) for p in raw.split()]
    lat, lon = origin
    inside = False
    for (a,b), (c,d) in zip(points, points[1:] + points[:1]):
        if (b > lon) != (d > lon) and lat < (c-a)*(lon-b)/(d-b)+a: inside = not inside
    return inside


def applicable_alerts(alerts, origin, row):
    if not alerts or alerts.get('status') not in ('live','cache'): return []
    instant = datetime.fromisoformat(row['fecha']+'T'+row['hora_inicio']).replace(tzinfo=ZoneInfo('Europe/Madrid'))
    result = []
    for a in (alerts.get('data') or {}).get('alerts', []):
        try:
            start, end = datetime.fromisoformat(a['start']), datetime.fromisoformat(a['end'])
            if not start <= instant <= end: continue
            if normalize(a.get('level')) not in ('amarillo','naranja','rojo') and a.get('severity') not in ('Moderate','Severe','Extreme'): continue
            if a.get('polygons'):
                applies = any(point_in_polygon(origin, p) for p in a['polygons'])
            else:
                applies = 'metropolitana y henares' in normalize(a.get('area',''))
            if applies: result.append(a)
        except (ValueError, TypeError, KeyError): continue
    return result

def build_plan(rows, places, body, weather, air, alerts=None, routing=None):
    now = datetime.now(ZoneInfo('Europe/Madrid'))
    today = now.date()
    try:
        lat, lon = float(body['lat']), float(body['lon'])
        radius = float(body.get('radio_km', 2))
        start = date.fromisoformat(body.get('semana_inicio') or today.isoformat())
    except (ValueError, TypeError, KeyError):
        raise ValueError('Coordenadas, radio o fecha no válidos')
    if not all(math.isfinite(x) for x in (lat, lon, radius)) or not (39.8 <= lat <= 41.3 and -4.6 <= lon <= -3 and .1 <= radius <= 30):
        raise ValueError('Ubicación fuera de la Comunidad de Madrid o radio fuera de 0,1–30 km')
    boundary = district_boundaries()
    if boundary is not None:
        features = boundary['features']
        rings = []
        for f in features:
            g = f['geometry']
            polygons = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
            rings.extend(p for p in polygons)
        def in_ring(ring):
            return point_in_polygon((lat,lon), ' '.join(f'{y},{x}' for x,y in ring))
        if not any(in_ring(poly[0]) and not any(in_ring(h) for h in poly[1:]) for poly in rings):
            raise ValueError('La ubicación debe estar dentro del municipio de Madrid')
    if start < today: raise ValueError('La fecha no puede estar en el pasado')
    mode = body.get('modo_distancia', 'straight')
    if mode not in ('straight', 'walking'): raise ValueError('Elige distancia a pie o en línea recta')
    audience = body.get('publico', 'todos')
    if audience not in ('todos','mayores','general','no_especificado'): raise ValueError('Público no válido')
    routes = (routing.get('data') or {}).get('routes', {}) if routing and routing.get('status') in ('live','cache') else {}
    def walking_route(point):
        return routes.get(','.join(f'{v:.6f}' for v in point))
    daily_limit = body.get('por_dia', 2)
    if type(daily_limit) is not int or daily_limit not in (1, 2): raise ValueError('Elige una o dos actividades al día')
    interests = body.get('intereses', [])
    if not isinstance(interests, list) or not all(isinstance(i, str) for i in interests): raise ValueError('Intereses no válidos')
    for flag in ('solo_accesibles', 'solo_gratuitas', 'solo_sin_escalones'):
        if type(body.get(flag, False)) is not bool: raise ValueError('Filtros no válidos')
    origin = lat, lon
    forecast = {d['date']: d for d in (weather.get('data') or {}).get('days', [])} if weather.get('status') in ('live','cache') else {}
    seen, candidates, excluded = set(), [], []
    counts = {key: 0 for key in ('week','location','distance','audience','accessibility','step_free','price','interests','time','missing_route','weather')}
    for r in rows:
        try:
            when = date.fromisoformat(r['fecha'])
            datetime.strptime(r['hora_inicio'], '%H:%M')
        except (KeyError, ValueError, TypeError): continue
        if r.get('demo') or not start <= when < start + timedelta(days=7): continue
        if when == today and r['hora_inicio'] <= now.strftime('%H:%M'): continue
        key = event_key(r)
        if key in seen: continue
        seen.add(key)
        counts['week'] += 1
        point = coordinates(r)
        if not point: continue
        counts['location'] += 1
        km = distance(origin, point)
        straight_km = km
        route = walking_route(point) if mode == 'walking' else None
        if mode == 'walking':
            if straight_km > radius + .2: continue
            if not route:
                counts['missing_route'] += 1
                continue
            km = route['distance_km']
        if km > radius: continue
        counts['distance'] += 1
        event_audience = r.get('publico_objetivo')
        if event_audience == 'infantil' or (audience != 'todos' and event_audience != audience): continue
        counts['audience'] += 1
        if body.get('solo_accesibles') and not r.get('accesible'): continue
        counts['accessibility'] += 1
        access = step_free_access(r)
        if body.get('solo_sin_escalones') and not access['confirmed']: continue
        counts['step_free'] += 1
        if body.get('solo_gratuitas') and not as_bool(r.get('gratuito', '')): continue
        counts['price'] += 1
        if interests and not {normalize(i) for i in interests} & {normalize(i) for i in r.get('intereses_lista', [])}: continue
        counts['interests'] += 1
        if body.get('momento', 'cualquiera') not in ('cualquiera', moment(r['hora_inicio'])): continue
        counts['time'] += 1
        outside, classification = outdoor(r)
        conditions, reasons = forecast.get(r['fecha'], {}), []
        if outside is not False:
            for alert in applicable_alerts(alerts, point, r):
                reasons.append('Aviso AEMET: ' + alert['event'] + ' (' + (alert.get('level') or alert.get('severity','')) + ')')
            if conditions.get('rain_probability') is not None and conditions['rain_probability'] >= 60: reasons.append('Probabilidad de lluvia ≥60 %')
            if conditions.get('temperature_max') is not None and conditions['temperature_max'] >= 35: reasons.append('Máxima prevista ≥35 °C (regla propia, no aviso oficial)')
            if when == today and air.get('status') in ('live','cache') and (air.get('data') or {}).get('precaution'): reasons.append('Precaución por mediciones municipales de aire de hoy')
        item = {**r, 'distance_km': round(km, 3), 'outdoor': outside, 'outdoor_origin': classification,
                'weather': conditions or None, 'warnings': [], 'distance_mode': mode,
                'straight_distance_km': round(straight_km,3),
                'step_free_access': access,
                'walking_minutes': route['duration_minutes'] if route else None}
        if r.get('publico_objetivo') == 'no_especificado':
            item['warnings'].append('No se indica para qué edades es. Pregunta al centro si puedes participar.')
        if reasons:
            counts['weather'] += 1
            excluded.append({**item, 'exclusion_reasons': reasons})
            continue
        if outside is not False and (not alerts or alerts.get('status') not in ('live','cache')): item['warnings'].append('Sin avisos oficiales vigentes disponibles')
        if outside is None: item['warnings'].append('No consta si es interior; confirmar con el organizador')
        if outside is not False and not conditions: item['warnings'].append('Sin previsión vigente para esta fecha; no se ha verificado la meteorología')
        if outside is not False and (when != today or air.get('status') not in ('live','cache')): item['warnings'].append('Sin medición de aire aplicable a esta fecha')
        candidates.append(item)
    selected, used_places, used_types = [], set(), set()
    for offset in range(7):
        day = (start + timedelta(days=offset)).isoformat()
        choices = [r for r in candidates if r['fecha'] == day]
        for _ in range(daily_limit):
            choices.sort(key=lambda r: (r.get('publico_objetivo') != 'mayores', r.get('centro') in used_places, r.get('categoria') in used_types, r['distance_km'], r['hora_inicio']))
            chosen = next((r for r in choices if compatible(r, selected)), None)
            if chosen is None: break
            selected.append(chosen)
            choices.remove(chosen)
            used_places.add(chosen.get('centro'))
            used_types.add(chosen.get('categoria'))
    centres = []
    for p in places:
        if normalize(p.get('tipo')) != 'centro municipal de mayores': continue
        if body.get('solo_accesibles') and 'indicada' not in normalize(p.get('accesibilidad', '')): continue
        access = step_free_access(p)
        if body.get('solo_sin_escalones') and not access['confirmed']: continue
        point = coordinates(p)
        if point:
            route = walking_route(point) if mode == 'walking' else None
            if mode == 'walking' and not route: continue
            centres.append({**p, 'distance_km': round(route['distance_km'] if route else distance(origin, point), 3),
                            'distance_mode': mode, 'walking_minutes': route['duration_minutes'] if route else None,
                            'step_free_access': access})
    centre = min(centres, key=lambda p: p['distance_km']) if centres else None
    for rejected in excluded:
        # Alternativas ya elegidas, el mismo día, sin desplazar las sesiones oficiales.
        rejected['indoor_alternatives'] = [
            {key: item.get(key) for key in ('id','nombre','fecha','hora_inicio','url_fuente')}
            for item in selected if item['fecha'] == rejected['fecha'] and item['outdoor'] is False
        ]
    return {'origin': {'lat': lat, 'lon': lon}, 'radio_km': radius, 'distance_mode': mode,
            'distance_type': 'recorrido a pie (OSRM / OpenStreetMap)' if mode == 'walking' else 'en línea recta (Haversine)',
            'days': [{'date': (start + timedelta(days=i)).isoformat(), 'activities': sorted([r for r in selected if r['fecha'] == (start + timedelta(days=i)).isoformat()], key=lambda r:r['hora_inicio'])} for i in range(7)],
            'nearest_centre': centre, 'excluded': excluded, 'count': len(selected), 'search_counts': counts, 'storage_backend': backend(),
            'services': {'weather': weather, 'air': air, 'alerts': alerts, 'walking': routing} if mode == 'walking' else {'weather': weather, 'air': air, 'alerts': alerts},
            'note': 'Hasta dos actividades al día, sin inventar sesiones. No se cambian las fechas oficiales. La diversidad es una preferencia; si falta hora de fin se reserva el día completo.'}
