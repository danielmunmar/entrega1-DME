"""Acceso sin escalones: solo evidencia explícita, separado de accesibilidad general."""
import html
import re


def step_free_access(row):
    texts = [row.get(key,'') for key in ('descripcion','equipamiento','DESCRIPCION-ENTIDAD','DESCRIPCION','EQUIPAMIENTO')]
    for raw in texts:
        text = html.unescape(re.sub(r'<[^>]+>', ' ', str(raw)))
        for sentence in re.split(r'[.!?;\n]', text):
            positive = re.search(r'\b(?:acceso|entrada)\s+(?:sin escalones|sin escaleras|a nivel de calle|a cota cero)\b',sentence,re.I)
            if not positive:
                continue
            prefix = sentence[max(0,positive.start()-60):positive.start()]
            if re.search(r'\b(?:no|sin)\b',prefix,re.I):
                continue
            if re.search(r'previst|proyect|pendiente|posibilidad|podr[ií]|se estudiar',prefix,re.I):
                continue
            suffix = sentence[positive.end():positive.end()+60]
            if re.match(r'\s*[,:(-]?\s*(?:no\s+(?:disponible|confirmad|garantiz|habilitad)|pendiente)',suffix,re.I):
                continue
            return {'confirmed':True,'evidence':sentence.strip(),'source_url':row.get('url_fuente','')}
    return {'confirmed':False,'evidence':None,'source_url':row.get('url_fuente','')}
