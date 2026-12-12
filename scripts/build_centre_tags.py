"""Build auditable, local centre tags. Run from any working directory."""
import csv
import html
import json
import re
import unicodedata
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def clean(text):
    text = str(text or '')
    for _ in range(3):
        decoded = html.unescape(text)
        if decoded == text: break
        text = decoded
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]*>', ' ', text)).strip()

def normalized(text):
    return ''.join(c for c in unicodedata.normalize('NFD', text.lower()) if unicodedata.category(c) != 'Mn')

# Specific facilities before generic activities. No accessibility or free-price inference.
RULES = [
 ('comedor','Comedor','meal',r'\b(?:comedor|ccmedor)\b'),
 ('cafeteria','Cafetería','coffee',r'\bcafeteria\b'),
 ('gimnasio','Gimnasio','move',r'\bgimnasio\b'),
 ('biblioteca','Biblioteca','book',r'\bbiblioteca\b'),
 ('lectura','Sala de lectura','book',r'\bsala de lecturas?\b'),
 ('informatica','Informática y tecnología','screen',r'\b(?:informatica\w*|tecnologic\w*|tecnologias|educacion digital)\b'),
 ('manualidades','Arte y manualidades','art',r'\b(?:manuales|manualidades|plastic\w*|artistic\w*)\b'),
 ('ejercicio','Actividad física','move',r'\b(?:deportiv\w*|fisic\w*|gerontogimnasia|gimnasia)\b'),
 ('wifi','Wi-Fi','wifi',r'\bwi[ -]?fi\b'),
 ('peluqueria','Peluquería','scissors',r'\bpeluqueria\b'),
 ('podologia','Podología','care',r'\bpodologia\b'),
 ('fisioterapia','Fisioterapia preventiva','care',r'\bfisioterapia preventiva\b'),
 ('senderismo','Senderismo','move',r'\bsenderismo\b'),
 ('baile','Baile','music',r'\bbailes?\b'),
 ('excursiones','Excursiones y visitas','pin',r'\b(?:excursiones|visitas culturales|visitas a museos|viajes)\b'),
 ('juegos','Juegos de mesa','games',r'\bjuegos de mesa\b'),
 ('intergeneracional','Encuentros intergeneracionales','people',r'\bintergeneracion(?:ales|eles)\b'),
 ('voluntariado','Voluntariado','people',r'\bvoluntariado\b'),
 ('club-lectura','Club de lectura','book',r'\bclub de lectura\b'),
 ('memoria','Memoria · consultar condiciones','care',r'\b(?:memoria|estimulacion cognitiva)\b'),
 ('ocupacional','Terapia ocupacional','care',r'\bterapia ocupacional\b'),
 ('juridica','Orientación jurídica','book',r'\borientacion juridica\b'),
 ('cultura','Actividades culturales','music',r'\b(?:culturales|socioculturales)\b'),
 ('prensa','Prensa','book',r'\bprensa\b'),
]

def enrich(row):
    description = clean(row.get('equipamiento'))
    tags = []
    for key, label, icon, pattern in RULES:
        for clause in re.split(r'[.;\n]|[–—]', description):
            text = normalized(clause).replace('soledad no deseada', 'soledad involuntaria')
            match = re.search(pattern, text)
            if not match: continue
            # Conservative handling of negative/closed/unavailable statements.
            if re.search(r'\b(?:no|sin|cerrad\w*|suspendid\w*|no disponible)\b',text): continue
            tags.append(dict(id=key,label=label,icon=icon,evidence=clause.strip()))
            break
    return dict(nombre=clean(row['nombre']), descripcion=description, tags=tags)

def main():
    rows = list(csv.DictReader((ROOT/'data/places.csv').open(encoding='utf-8')))
    centres = [r for r in rows if r['tipo']=='Centro municipal de mayores']
    data = {r['id']:enrich(r) for r in centres}
    (ROOT/'web/centre-tags.json').write_text(json.dumps({'method':'Extracción local por vocabulario, con evidencia textual; no verifica disponibilidad actual.', 'centres':data},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    changed = sum(clean(r['equipamiento']) != r['equipamiento'] or clean(r['nombre']) != r['nombre'] for r in centres)
    print(f'{len(centres)} centros; {changed} registros limpiados; '+str(sum(not c['tags'] for c in data.values()))+' sin etiquetas.')
if __name__=='__main__': main()
