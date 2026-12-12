"""Cruce distrital de catálogos CSV mediante pandas."""
import json
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from .catalog import normalize
from .storage import backend, district_boundaries, records
from .identity import event_key

from .districts import NAMES, district_code


def demographics():
    return records('demographics')


def validate_demographics(rows):
    seen, valid = set(), []
    for row in rows:
        code = district_code(row.get('codigo_distrito'))
        if code is None or code in seen: raise ValueError('Distrito desconocido o duplicado en demografía')
        pop, alone = int(row['mayores_65']), int(row['mayores_solos_65'])
        if pop <= 0 or not 0 <= alone <= pop: raise ValueError('Población mayor o mayores solos incoherentes')
        if not row.get('fecha_referencia') or not row.get('url_padron') or not row.get('url_solos'): raise ValueError('Falta fecha o procedencia demográfica')
        date.fromisoformat(row['fecha_referencia'])
        for field in ('fecha_padron','fecha_solos'):
            if row.get(field):date.fromisoformat(row[field])
        seen.add(code)
        valid.append({**row, 'codigo_distrito':code, 'mayores_65':pop, 'mayores_solos_65':alone})
    dates = {r['fecha_referencia'] for r in valid}
    if len(dates) > 1: raise ValueError('No mezclar fechas demográficas en una comparación')
    return valid

def territory(query):
    today = datetime.now(ZoneInfo('Europe/Madrid')).date()
    start = date.fromisoformat(query.get('inicio', [today.isoformat()])[0])
    end = date.fromisoformat(query.get('fin', [(start + timedelta(days=30)).isoformat()])[0])
    if not start < end or (end-start).days > 366: raise ValueError('Periodo entre 1 y 366 días; fin exclusivo')
    import pandas as pd
    ids, events, unmapped = set(), [], 0
    for r in records('activities'):
        if r.get('demo') or not start.isoformat() <= r.get('fecha','') < end.isoformat(): continue
        key = event_key(r)
        if key in ids: continue
        ids.add(key)
        code = district_code(r.get('distrito'))
        if not code: unmapped += 1; continue
        events.append({'codigo_distrito':code})
    centres = [{'codigo_distrito':district_code(p.get('distrito'))} for p in records('places') if normalize(p.get('tipo')) == 'centro municipal de mayores']
    frame = pd.DataFrame({'codigo_distrito':[f'{i:02}' for i in range(1,22)], 'distrito':NAMES})
    for name, rows in [('actividades',events), ('centros',centres)]:
        counts = pd.DataFrame(rows, columns=['codigo_distrito']).groupby('codigo_distrito').size()
        frame[name] = frame['codigo_distrito'].map(counts).fillna(0).astype(int)
    demo = validate_demographics(demographics())
    if demo:
        frame = frame.merge(pd.DataFrame(demo), on='codigo_distrito', how='left')
        frame['actividades_por_1000'] = (1000 * frame.actividades / frame.mayores_65).round(3)
        frame['centros_por_1000'] = (1000 * frame.centros / frame.mayores_65).round(3)
        frame['porcentaje_solos'] = (100 * frame.mayores_solos_65 / frame.mayores_65).round(3)
        # 0..100: déficit relativo de eventos y centros (25 % cada uno), soledad (50 %).
        def scaled(s):
            low, high = s.min(), s.max()
            return (s-low)/(high-low) if high > low else s*0
        frame['indice_necesidad'] = (25*(1-scaled(frame.actividades_por_1000)) + 25*(1-scaled(frame.centros_por_1000)) + 50*scaled(frame.porcentaje_solos)).round(2)
    else:
        for key in ('mayores_65','mayores_solos_65','actividades_por_1000','centros_por_1000','porcentaje_solos','indice_necesidad'):
            frame[key] = None
    district_rows = json.loads(frame.to_json(orient='records', force_ascii=False))
    features = district_boundaries()
    engine = 'pandas (MongoDB)' if backend() == 'mongodb' else 'pandas (CSV)'
    return {'districts': district_rows, 'geojson': features, 'analysis_engine':engine,
            'period':{'start':start.isoformat(),'end_exclusive':end.isoformat()},
            'demographics_dates':{'padron':sorted({r.get('fecha_padron',r['fecha_referencia']) for r in demo}), 'solos':sorted({r.get('fecha_solos',r['fecha_referencia']) for r in demo})},
            'demographics_complete':len(demo)==21, 'unmapped_events':unmapped,
            'method':'Índice exploratorio relativo 0–100: 25 % déficit de actividades/1000 + 25 % déficit de centros/1000 + 50 % proporción de mayores solos. Min–max entre distritos con datos; no mide causalidad ni necesidad clínica.',
            'limitations':['La agenda es una muestra y no un censo completo de oferta.', 'Vivir solo no equivale a soledad no deseada.', 'Las fechas del padrón y de mayores solos pueden diferir: sus tasas son aproximaciones y deben interpretarse con sus dos fechas.', 'Sin población oficial no se calculan tasas ni índice.', 'Con variables constantes su componente no discrimina entre distritos.']}
