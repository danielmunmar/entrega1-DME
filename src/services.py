"""Wrappers externos con caché persistente, límites y estado de frescura explícito."""
import csv
import hashlib
import io
import json
import os
import re
import threading
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

CACHE = Path(__file__).resolve().parents[1] / 'data' / 'cache'
LOCK = threading.Lock()
LAST_GEOCODE = 0

class ServiceError(Exception):
    pass

def fetch(url, raw=False, timeout=8):
    req = Request(url, headers={'User-Agent': 'ViveTuMunicipio/2.0 academic local prototype', 'Accept': '*/*'})
    with urlopen(req, timeout=timeout) as response:
        content = response.read(20_000_001)
    if len(content) > 20_000_000:
        raise ServiceError('Respuesta demasiado grande')
    if raw:
        return content
    for encoding in ('utf-8-sig', 'latin-1'):
        try:
            return json.loads(content.decode(encoding))
        except (UnicodeDecodeError, json.JSONDecodeError):
            pass
    raise ServiceError('Respuesta no válida')

def cached(key, ttl, loader):
    path = CACHE / (hashlib.sha256(key.encode()).hexdigest() + '.json')
    with LOCK:
        old = None
        try:
            old = json.loads(path.read_text())
            age = time.time() - old['timestamp']
            if age < ttl:
                return {**old, 'status': 'cache', 'age_seconds': round(age)}
        except (OSError, ValueError, KeyError, TypeError):
            old = None
        try:
            value = loader()
            item = {'data': value, 'timestamp': time.time(), 'retrieved_at': datetime.now(timezone.utc).isoformat()}
            CACHE.mkdir(parents=True, exist_ok=True)
            temp = path.with_suffix('.tmp')
            temp.write_text(json.dumps(item, ensure_ascii=False))
            temp.replace(path)
            return {**item, 'status': 'live', 'age_seconds': 0}
        except Exception:
            if old:
                return {**old, 'status': 'stale', 'age_seconds': round(time.time() - old['timestamp']), 'warning': 'Servicio no disponible; copia caducada, no usar como previsión vigente'}
            return {'data': None, 'status': 'unavailable', 'warning': 'Servicio no disponible o no configurado'}

def geocode(address):
    if not isinstance(address, str) or not 3 <= len(address.strip()) <= 200:
        raise ValueError('Dirección entre 3 y 200 caracteres')
    base = os.getenv('GEOCODER_URL', 'https://photon.komoot.io/api/')
    # Exigir el portal solicitado: 50 no es 505 ni 506.
    numbers = re.findall(r'\b(\d{1,4}[a-zA-Z]?)\b', address)
    requested_number = numbers[-1].lower() if numbers else None
    def load():
        global LAST_GEOCODE
        delay = max(0, 1.1 - (time.monotonic() - LAST_GEOCODE))
        if delay: time.sleep(delay)
        LAST_GEOCODE = time.monotonic()
        result = fetch(base + '?' + urlencode({'q': address, 'limit': 10, 'lat': 40.4168, 'lon': -3.7038, 'bbox': '-3.9,40.3,-3.5,40.65'}))
        candidates = []
        for f in result.get('features', []):
            lon, lat = f['geometry']['coordinates']
            p = f['properties']
            if p.get('city') != 'Madrid': continue
            if not (40.3 <= lat <= 40.65 and -3.9 <= lon <= -3.5): continue
            house = str(p.get('housenumber','')).strip().lower()
            if requested_number and house != requested_number: continue
            candidates.append({'lat': lat, 'lon': lon, 'approximate': not bool(house),
                               'label': ', '.join(str(p[x]) for x in ('name', 'street', 'housenumber', 'postcode', 'city') if p.get(x))})
        return candidates
    return cached('geocode:madrid:v3:' + base + ':' + address.strip().lower(), 30*86400, load)

def aemet_download(endpoint, raw=False):
    key = os.getenv('AEMET_API_KEY')
    if not key: raise ServiceError('Falta AEMET_API_KEY')
    meta = fetch('https://opendata.aemet.es/opendata/api/' + endpoint + '?' + urlencode({'api_key': key}))
    url = meta.get('datos', '')
    if meta.get('estado') != 200 or urlparse(url).hostname not in {'opendata.aemet.es', 'www.aemet.es'}:
        raise ServiceError('AEMET no devuelve datos válidos')
    return fetch(url, raw=raw)

def weather():
    def load():
        raw = aemet_download('prediccion/especifica/municipio/diaria/28079')
        days = []
        for d in raw[0]['prediccion']['dia']:
            rain = [float(x['value']) for x in d.get('probPrecipitacion', []) if x.get('value') not in ('', None)]
            days.append({'date': d['fecha'][:10], 'rain_probability': max(rain) if rain else None,
                         'temperature_max': d.get('temperatura', {}).get('maxima')})
        return {'source': 'AEMET OpenData, Madrid 28079', 'days': days}
    return cached('aemet:28079', 3*3600, load)

def parse_cap(content):
    import xml.etree.ElementTree as ET
    import zipfile
    import tarfile
    files = [content]
    stream = io.BytesIO(content)
    if zipfile.is_zipfile(stream):
        with zipfile.ZipFile(stream) as archive:
            if sum(f.file_size for f in archive.infolist()) > 20_000_000: raise ServiceError('CAP demasiado grande')
            files = [archive.read(f) for f in archive.namelist() if f.lower().endswith(('.xml','.cap'))]
    elif not content.lstrip().startswith(b'<'):
        with tarfile.open(fileobj=io.BytesIO(content)) as archive:
            members = [m for m in archive.getmembers() if m.isfile() and m.name.lower().endswith(('.xml','.cap'))]
            if sum(m.size for m in members) > 20_000_000: raise ServiceError('CAP demasiado grande')
            files = [archive.extractfile(m).read() for m in members]
    ns = {'c': 'urn:oasis:names:tc:emergency:cap:1.2'}
    result = []
    roots = [ET.fromstring(raw) for raw in files]
    superseded = set()
    for root in roots:
        if root.findtext('c:msgType', '', ns) in ('Cancel','Update'):
            for reference in root.findtext('c:references','',ns).split():
                parts = reference.split(',')
                if len(parts)>=2:superseded.add(parts[1])
    for root in roots:
        if root.findtext('c:identifier','',ns) in superseded:continue
        if root.findtext('c:status', '', ns) != 'Actual' or root.findtext('c:msgType', '', ns) == 'Cancel': continue
        for info in root.findall('c:info', ns):
            if not info.findtext('c:language', 'es', ns).startswith('es'): continue
            params = {p.findtext('c:valueName','',ns):p.findtext('c:value','',ns) for p in info.findall('c:parameter',ns)}
            for area in info.findall('c:area', ns):
                result.append({'event':info.findtext('c:event','',ns), 'severity':info.findtext('c:severity','',ns),
                    'level':params.get('AEMET-Meteoalerta nivel', ''),
                    'start':info.findtext('c:onset','',ns) or info.findtext('c:effective','',ns), 'end':info.findtext('c:expires','',ns),
                    'area':area.findtext('c:areaDesc','',ns), 'polygons':[x.text for x in area.findall('c:polygon',ns) if x.text],
                    'description':info.findtext('c:description','',ns)})
    return result

def alerts():
    return cached('aemet:cap:esp', 1800, lambda: {'source':'AEMET Meteoalerta CAP', 'alerts':parse_cap(aemet_download('avisos_cap/ultimoelaborado/area/esp', raw=True))})

def air_quality():
    def load():
        url = 'https://datos.madrid.es/dataset/212531-0-calidad-aire-tiempo-real/resource/212531-2-calidad-aire-tiempo-real/download/212531-2-calidad-aire-tiempo-real.csv'
        content = fetch(url, raw=True).decode('utf-8-sig', errors='replace')
        reader = csv.DictReader(io.StringIO(content), delimiter=';')
        measurements = []
        # Umbrales operativos conservadores; no son un ICA oficial ni una previsión.
        limits = {8: 200, 9: 50, 10: 25, 14: 120}
        now = datetime.now(timezone(timedelta(hours=1)))
        from zoneinfo import ZoneInfo
        now = datetime.now(ZoneInfo('Europe/Madrid'))
        for row in reader:
            try:
                magnitude = int(row['MAGNITUD'])
                if magnitude not in limits: continue
                day = datetime(int(row['ANO']), int(row['MES']), int(row['DIA']), tzinfo=ZoneInfo('Europe/Madrid'))
                for h in range(24, 0, -1):
                    if row.get(f'V{h:02}') != 'V': continue
                    stamp = day + timedelta(hours=h)
                    age = (now - stamp).total_seconds()
                    if not 0 <= age <= 6*3600: continue
                    value = float(row[f'H{h:02}'].replace(',', '.'))
                    measurements.append({'station': row['ESTACION'], 'magnitude': magnitude, 'value': value, 'at': stamp.isoformat(), 'exceeds': value > limits[magnitude]})
                    break
            except (KeyError, ValueError, TypeError): continue
        if not measurements: raise ServiceError('Sin mediciones válidas recientes')
        return {'source': url, 'measurements': measurements, 'precaution': any(m['exceeds'] for m in measurements),
                'scope': 'Precaución municipal si alguna estación supera el umbral; no representa la exposición en el domicilio ni predice días futuros.'}
    return cached('madrid:air', 1800, load)
