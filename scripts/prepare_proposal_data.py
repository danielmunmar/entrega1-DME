#!/usr/bin/env python3
"""Descarga originales oficiales y transforma límites KML a GeoJSON. No inventa demografía."""
import argparse
import hashlib
import json
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.territory import district_code

SOURCES = {
 'districts': ('https://geoportal.madrid.es/fsdescargas/IDEAM_WBGEOPORTAL/LIMITES_ADMINISTRATIVOS/Distritos/distritos.kml','districts_raw.kml'),
 'padron': ('https://datos.madrid.es/dataset/200076-0-padron/resource/200076-2-padron-csv/download/200076-2-padron-csv.csv','padron_raw.csv'),
 'solos': ('https://www.madrid.es/UnidadesDescentralizadas/UDCEstadistica/Nuevaweb/Demograf%C3%ADa%20y%20poblaci%C3%B3n/Cifras%20de%20poblaci%C3%B3n/PMH/Caracter%C3%ADsticas/Hogares/C14150926.xlsx','solos_raw.xlsx'),
}

def convert_kml(path):
    ns={'k':'http://www.opengis.net/kml/2.2'}
    root=ET.parse(path).getroot()
    features=[]
    for pm in root.findall('.//k:Placemark',ns):
        values=[pm.findtext('k:name','',ns)]
        values += [x.text or '' for x in pm.findall('.//k:SimpleData',ns)]
        values += [x.text or '' for x in pm.findall('.//k:Data/k:value',ns)]
        code=next((district_code(v) for v in values if district_code(v)),None)
        if not code: raise ValueError('No se puede identificar distrito en KML: '+str(values))
        polygons=[]
        for polygon in pm.findall('.//k:Polygon',ns):
            rings=[]
            for tag in ('outerBoundaryIs','innerBoundaryIs'):
                for raw in polygon.findall('k:'+tag+'/k:LinearRing/k:coordinates',ns):
                    ring=[list(map(float,p.split(',')[:2])) for p in raw.text.split()]
                    if any(not (-5<x<-2 and 39<y<42) for x,y in ring): raise ValueError('KML no está en WGS84 Madrid')
                    if ring[0]!=ring[-1]:ring.append(ring[0])
                    rings.append(ring)
            if rings:polygons.append(rings)
        if not polygons:
            # La distribución actual usa contornos LineString cerrados.
            for raw in pm.findall('.//k:LineString/k:coordinates',ns):
                ring=[list(map(float,p.split(',')[:2])) for p in raw.text.split()]
                if len(ring)<4 or ring[0]!=ring[-1]:raise ValueError('Contorno abierto')
                if any(not (-5<x<-2 and 39<y<42) for x,y in ring):raise ValueError('Coordenadas fuera de WGS84 Madrid')
                polygons.append([ring])
        if polygons:features.append({'type':'Feature','properties':{'codigo_distrito':code},'geometry':{'type':'MultiPolygon','coordinates':polygons}})
    if {f['properties']['codigo_distrito'] for f in features}!={f'{i:02}' for i in range(1,22)}:raise ValueError('Se requieren los 21 distritos')
    target=ROOT/'data'/'districts.geojson'
    temp=target.with_suffix('.tmp');temp.write_text(json.dumps({'type':'FeatureCollection','features':features},ensure_ascii=False));temp.replace(target)
    return target

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('sources',nargs='*',default=[])
    p.add_argument('--kml-local',type=Path)
    args=p.parse_args()
    if args.kml_local:
        print(convert_kml(args.kml_local));return
    failures=[]
    data=ROOT/'data';manifest_path=data/'proposal_downloads.json'
    manifest=json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    for key in (args.sources or list(SOURCES)):
        if key not in SOURCES:p.error('Fuente desconocida: '+key)
        url,name=SOURCES[key]
        try:
            with urlopen(Request(url,headers={'User-Agent':'ViveTuMunicipio/2.0'}),timeout=25) as r:content=r.read(100_000_001)
            if not content or len(content)>100_000_000:raise ValueError('Tamaño no válido')
            if key=='solos' and not content.startswith(b'PK'):raise ValueError('No es un XLSX')
            if key=='padron' and b'COD_DISTRITO' not in content[:4096]:raise ValueError('No es el CSV esperado')
            if key=='districts': ET.fromstring(content)
            target=data/name;temp=target.with_suffix('.download');temp.write_bytes(content)
            # Validar el KML completo antes de reemplazar el original.
            if key=='districts':convert_kml(temp)
            temp.replace(target)
            manifest[name]={'url':url,'downloaded_at':datetime.now(timezone.utc).isoformat(),'sha256':hashlib.sha256(content).hexdigest()}
            manifest_path.write_text(json.dumps(manifest,indent=2,ensure_ascii=False))
            print('OK',name)
        except Exception as exc: failures.append(key);print('ERROR',key,str(exc),file=sys.stderr)
    if failures:sys.exit(1)
if __name__=='__main__':main()
