#!/usr/bin/env python3
"""Cruza padrón detallado con tabla revisada de mayores solos; conserva procedencia."""
import argparse
import csv
import json
import sys
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.territory import district_code,validate_demographics

POP_URL='https://datos.madrid.es/dataset/200076-0-padron'
SOLO_URL='https://datos.madrid.es/dataset/300431-0-personas-viven-solas'

def load_padron(path):
    try: frame=pd.read_csv(path,sep=';',encoding='utf-8-sig',dtype=str)
    except UnicodeDecodeError:frame=pd.read_csv(path,sep=';',encoding='latin-1',dtype=str)
    frame.columns=frame.columns.str.strip()
    required=['COD_DISTRITO','COD_EDAD_INT','ESPANOLESHOMBRES','ESPANOLESMUJERES','EXTRANJEROSHOMBRES','EXTRANJEROSMUJERES']
    if not set(required)<=set(frame.columns):raise ValueError('Faltan columnas oficiales en padrón')
    ages=pd.to_numeric(frame.COD_EDAD_INT,errors='coerce')
    frame=frame[(ages>=65)&(ages<=120)].copy()
    if frame.empty:raise ValueError('Sin registros de 65 años o más')
    # Solo validar el detalle utilizado. El original contiene algunos menores sin sección.
    if 'COD_DIST_SECCION' in frame:
        codes=frame['COD_DIST_SECCION'].fillna('').str.strip()
        if codes.eq('').any() or codes.eq('0').any():raise ValueError('Mayores sin sección: revisar antes de agregar')
    keys=[k for k in ('COD_DISTRITO','COD_DIST_BARRIO','COD_DIST_SECCION','COD_EDAD_INT') if k in frame]
    if frame.duplicated(subset=keys).any():raise ValueError('Claves demográficas repetidas: revisar antes de sumar')
    counts=frame[required[2:]].apply(lambda c:pd.to_numeric(c.str.strip(),errors='raise'))
    if counts.isna().any().any() or (counts<0).any().any():raise ValueError('Recuentos ausentes o negativos')
    frame['mayores_65']=counts.sum(axis=1).astype(int)
    frame['codigo_distrito']=frame.COD_DISTRITO.map(district_code)
    if frame.codigo_distrito.isna().any():raise ValueError('Código desconocido')
    return frame.groupby('codigo_distrito',as_index=False).mayores_65.sum()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--padron',type=Path,default=ROOT/'data/padron_raw.csv')
    p.add_argument('--solos',type=Path,help='CSV revisado: codigo_distrito,mayores_solos_65')
    p.add_argument('--fecha-padron',required=False,help='Fecha del padrón YYYY-MM-DD')
    p.add_argument('--fecha-solos',required=False,help='Fecha de mayores solos YYYY-MM-DD')
    p.add_argument('--inspect-xlsx',type=Path,help='Muestra hojas y celdas del original para revisar encabezados')
    p.add_argument('--solos-mapping',type=Path,help='JSON con sheet, filas {codigo: numero_fila_Excel}, columnas [letras] de 65+ TOTAL ambos sexos')
    p.add_argument('--xlsx',type=Path,default=ROOT/'data/solos_raw.xlsx')
    args=p.parse_args()
    if args.inspect_xlsx:
        import openpyxl
        book=openpyxl.load_workbook(args.inspect_xlsx,data_only=True,read_only=True)
        for sheet in book:
            print('HOJA',sheet.title)
            for row in sheet.iter_rows():
                cells=['%s=%s'%(c.coordinate,c.value) for c in row if c.value is not None]
                if cells:print(' | '.join(cells))
        return
    if not args.fecha_padron or not args.fecha_solos or not (args.solos or args.solos_mapping):p.error('Se requieren --fecha-padron, --fecha-solos y --solos o --solos-mapping')
    pop=load_padron(args.padron)
    dates=pd.read_csv(args.padron,sep=';',encoding='utf-8-sig',usecols=['FX_DATOS_INI'],dtype=str).FX_DATOS_INI.unique().tolist()
    if dates != [args.fecha_padron]:raise ValueError('La fecha declarada no coincide con FX_DATOS_INI del padrón')
    if args.solos:
        alone=pd.read_csv(args.solos,dtype={'codigo_distrito':str})
    else:
        import openpyxl
        from openpyxl.utils import column_index_from_string
        mapping=json.loads(args.solos_mapping.read_text())
        book=openpyxl.load_workbook(args.xlsx,data_only=True,read_only=True)
        sheet=book[mapping['sheet']]
        values=[]
        for code,row in mapping['filas'].items():
            counts=[sheet.cell(int(row),column_index_from_string(col)).value for col in mapping['columnas']]
            if not counts or any(type(v) not in (int,float) or v<0 or int(v)!=v for v in counts):raise ValueError('Celdas no numéricas: revisar selección del Excel')
            values.append({'codigo_distrito':code,'mayores_solos_65':sum(counts)})
        alone=pd.DataFrame(values)
    alone['codigo_distrito']=alone.codigo_distrito.map(district_code)
    if alone.codigo_distrito.isna().any() or alone.codigo_distrito.duplicated().any():raise ValueError('Distritos solos desconocidos o duplicados')
    joined=pop.merge(alone,on='codigo_distrito',validate='one_to_one')
    joined['fecha_referencia']=args.fecha_padron;joined['fecha_padron']=args.fecha_padron;joined['fecha_solos']=args.fecha_solos;joined['url_padron']=POP_URL;joined['url_solos']=SOLO_URL
    valid=validate_demographics(joined.to_dict('records'))
    if len(valid)!=21:raise ValueError('Se requieren 21 distritos completos')
    target=ROOT/'data/demographics.csv';temp=target.with_suffix('.tmp')
    pd.DataFrame(valid).to_csv(temp,index=False);temp.replace(target)
    print('Integrados 21 distritos:',target)
if __name__=='__main__':main()
