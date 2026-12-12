#!/usr/bin/env python3
"""Convierte la agenda oficial del Ayuntamiento al formato del MVP."""
import argparse
import csv
import json
import os
import re
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.identity import event_key
from src.text import decode_text
from src.catalog import normalize

DEFAULT_CULTURAL = ROOT / "data" / "madrid_cultural_raw.csv"
CULTURAL_DATASET = "https://datos.madrid.es/dataset/206974-0-agenda-eventos-culturales-100"
DEFAULT_INPUT = ROOT / "data" / "madrid_agenda_raw.csv"
DEFAULT_OUTPUT = ROOT / "data" / "activities_real.csv"
SOURCE_DATASET = "https://datos.madrid.es/dataset/300107-0-agenda-actividades-eventos"

FIELDS = [
    "id", "nombre", "descripcion", "categoria", "municipio", "distrito", "barrio",
    "centro", "direccion", "codigo_postal", "latitud", "longitud", "fecha",
    "dia_semana", "hora_inicio", "hora_fin", "intereses", "accesibilidad",
    "telefono", "url_fuente", "dataset_fuente", "fecha_actualizacion",
    "requiere_confirmacion", "es_demo", "precio", "gratuito", "provenance_json", "clasificacion_origen",
    "publico_objetivo",
]
DAYS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]


def classify(row):
    text = " ".join((row.get("TITULO", ""), row.get("TIPO", ""))).lower()
    rules = [
        (("paseo", "ruta", "sender", "parque"), "movimiento", ["movimiento", "naturaleza"]),
        (("baile", "danza"), "movimiento", ["movimiento", "conversacion"]),
        (("taller", "curso", "charla", "conferencia"), "aprendizaje", ["aprendizaje", "conversacion"]),
        (("cine", "teatro", "museo", "expos", "concierto", "música", "musica"), "cultura", ["cultura"]),
        (("salud", "bienestar", "mindfulness", "memoria"), "bienestar", ["bienestar", "aprendizaje"]),
    ]
    for words, category, interests in rules:
        if any(word in text for word in words):
            return category, interests
    return "cultura", ["cultura", "conversacion"]


def is_senior_candidate(row):
    audience = row.get('AUDIENCIA', '').lower()
    venue_title = (row.get('NOMBRE-INSTALACION','')+' '+row.get('TITULO','')).lower()
    # Un centro de mayores puede albergar una actividad infantil: el público explícito prevalece.
    if any(x in audience for x in ('niños','ninos','joven','infantil')) and 'mayores' not in audience:
        return False
    return ('mayores' in audience or any(x in venue_title for x in ('centro de mayores','centros de mayores','personas mayores','tercera edad')))


def eligible_audience(row):
    """Mayores primero; también oferta general, sin afirmar adecuación individual."""
    audience = normalize(row.get('AUDIENCIA', ''))
    title = normalize(decode_text(row.get('TITULO', '')))
    general = 'poblaciongeneral' in audience or 'poblacion general' in audience
    senior = is_senior_candidate(row)
    if any(x in audience for x in ('ninos', 'joven', 'infantil')) and not (general or 'mayores' in audience):
        return None
    # La sede no basta para convertir una sesión infantil en oferta para mayores.
    if re.search(r'\b(infantil(?:es)?|ninos|ninas|bebes|peques|juvenil|escolares)\b', title) and not (general or 'mayores' in audience):
        return None
    if senior:
        return 'mayores'
    if general:
        return 'general'
    # No eliminar por edad toda la oferta sin audiencia publicada, ni ocultar esa ausencia.
    if not audience:
        return 'no_especificado'
    return None

def repair_encoding_artifacts(text):
    """Corrige los signos '?' producidos por errores de codificación cp1252/UTF-8."""
    if not text:
        return text
    # 1. Apóstrofos dentro de palabras (ej. "O?Gorman", "d?Ors", "l?Hospitalet")
    text = re.sub(r"(?<=[A-Za-zÁÉÍÓÚÜÑáéíóúüñ])\?(?=[A-Za-zÁÉÍÓÚÜÑáéíóúüñ])", "'", text)
    # 2. Incisos entre rayas convertidos a ?... ? (ej. " ?hoy vanadio? ")
    text = re.sub(r"(?<=\s)\?([^?]{2,80}?)\?(?=[\s.,;:])", r"—\1—", text)
    # 3. Comillas o rayas sueltas antes de palabra tras espacio/inicio sin cierre de pregunta
    text = re.sub(r"(^|[\s(])\?(?=[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9])", r"\1«", text)
    return text


# --- Patrones para extraer metadatos incrustados en DESCRIPCION -------------
_CAP = r"[A-ZÁÉÍÓÚÜÑ][\wÁÉÍÓÚÜÑáéíóúüñ.'’-]*"
_PARTICLES = {"de", "del", "la", "las", "van", "von", "di", "da", "le", "el", "y", "e"}
# Palabras que suelen abrir la sinopsis justo después del nombre del director.
_SENTENCE_STARTERS = {
    "despues", "tras", "cuando", "en", "el", "la", "los", "las", "un", "una", "unos",
    "unas", "durante", "con", "por", "para", "al", "ante", "esta", "este", "como",
    "si", "sin", "desde", "hacia", "entre", "cuatro", "tres", "dos", "mientras",
    # etiquetas administrativas que pueden seguir a un nombre
    "entrada", "actividad", "aforo", "inscripcion", "fecha", "fechas", "horario",
    "precio", "publico", "no", "titulo", "localizacion", "lugar",
}
_LABEL = (
    r"(?:Localizaci[oó]n|Lugar|(?-i:PONENTES?)|P[ÚU]BLICO|DESTINATARIOS?|DIRIGIDO\s+A|"
    r"FECHAS?|HORARIO|AFORO(?:\s+limitado)?|PRECIO|INSCRIPCI[OÓ]N)\s*:"
)
_FILM_START = r"T[ÍI]TULO\s+ORIGINAL\b"
_STREET_WORDS = (r"(?:(?:C/|C\.|Cl\.|Pza\.|Pº|P\.º|Av\.|Avda\.)(?=\s)|"
                 r"(?:Calle|Plaza|Pza|Paseo|Avenida|Avda|Camino|Ronda|Glorieta|Travesía|Carrera|Bulevar|Cuesta)\b)")
_STREET_START = re.compile(r"^" + _STREET_WORDS, re.IGNORECASE)
_PLACEHOLDER_CENTER = "Ubicación indicada en la ficha oficial"


def _strip_accents(text):
    return normalize(text)


def _take_name(text):
    """Toma el nombre propio (2-4 palabras capitalizadas) al inicio de `text`.

    Devuelve (nombre, resto). Se detiene ante una palabra que suele abrir la
    sinopsis o una etiqueta (Después, Tras, Entrada...), que también van en mayúscula."""
    tokens = text.split()
    n = 0
    for tok in tokens:
        bare = tok.strip(",;")
        low = _strip_accents(bare)
        if n >= 4 or (low in _SENTENCE_STARTERS and low not in _PARTICLES):
            break
        if re.fullmatch(_CAP, bare) or (n and low in _PARTICLES):
            n += 1
            if tok.endswith((",", ";")):
                break
        else:
            break
    while n and _strip_accents(tokens[n - 1].strip(",;")) in _PARTICLES:
        n -= 1
    return " ".join(tokens[:n]).strip(" ,;"), " ".join(tokens[n:])


_ABBREVIATIONS = {"c", "cl", "av", "avda", "pza", "pl", "pº", "p", "ctra", "nº", "n", "s", "dr", "dra", "sr", "sra", "sta", "sto"}


def _location_end(text, start):
    """Índice donde termina el valor de «Localización:», sin tragarse texto ajeno.

    Corta en lo primero que ocurra de: código postal (+ «Madrid»), siguiente etiqueta,
    fin de frase real (ignorando abreviaturas como «C.» o «Av.») o 220 caracteres."""
    limit = min(len(text), start + 220)
    ends = [limit]
    cp = re.search(r"\b28\d{3}\b(?:\s+Madrid)?", text[start:limit])
    if cp:
        ends.append(start + cp.end())
    nxt = re.search(rf"\s*(?:{_LABEL}|{_FILM_START})", text[start:limit])
    if nxt:
        ends.append(start + nxt.start())
    for dot in re.finditer(r"\.(?=\s|$)", text[start:limit]):
        word = re.search(r"([\wº]+)$", text[start: start + dot.start()])
        if word and word.group(1).lower() in _ABBREVIATIONS:
            continue
        after = text[start + dot.end():].lstrip()
        # «Centro. C/ Calle, 5. Madrid, 28006 Madrid»: estos puntos no cierran el lugar.
        if re.match(_STREET_WORDS, after, flags=re.IGNORECASE) or re.match(r"Madrid\b", after):
            continue
        ends.append(start + dot.start())
        break
    return min(ends)


def _sentences(text):
    """Divide en frases por «. » sin romper iniciales («José A. Obeso»)."""
    out, last = [], 0
    for m in re.finditer(r"\.\s+(?=[A-ZÁÉÍÓÚÑ])", text):
        before = text[last:m.start()]
        if re.search(r"(?:^|\s)\w$", before):   # inicial suelta: «A.»
            continue
        out.append(text[last:m.end()].strip())
        last = m.end()
    if text[last:].strip():
        out.append(text[last:].strip())
    return out


def _leading_address(text):
    """Dirección sin etiqueta al inicio: «C/ Vitruvio, 5. Madrid, 28006 Madrid ...».

    Devuelve (segmento_consumido, dirección_normalizada, cp) o None."""
    head = text[:200]
    cp = re.search(r"\b(28\d{3})\b(?:\s+Madrid)?", head)
    if not cp:
        return None
    seg = head[: cp.end()]
    if len(seg) > 160 or not re.search(r"(?:^|[\s,])" + _STREET_WORDS, seg, flags=re.IGNORECASE):
        return None
    if re.search(r"\.\s+[A-ZÁÉÍÓÚÑ][^.]{60,}\.", seg):  # hay una frase larga de por medio
        return None
    addr = re.sub(r"\.\s*Madrid\s*,\s*(28\d{3})", r", \1", seg)
    return seg, addr.strip(" ,."), cp.group(1)


def _split_location(raw):
    """Separa 'Centro, calle, nº, barrio, CP Madrid' en (centro, dirección, CP)."""
    raw = raw.strip().rstrip(".")
    postal = ""
    cp = re.search(r"\b(28\d{3})\b", raw)
    if cp:
        postal = cp.group(1)
        # El CP (y la palabra Madrid que le sigue) cierran la dirección.
        raw = raw[: cp.end()] + re.match(r"(?:\s+Madrid)?", raw[cp.end():]).group(0)
    raw = re.sub(r"\.\s*Madrid\s*,\s*(28\d{3})", r", \1", raw)   # «5. Madrid, 28006» -> «5, 28006»
    dotted = re.match(r"^(.+?)\.\s+(" + _STREET_WORDS + r".*)$", raw, flags=re.IGNORECASE)
    if dotted:                                   # «Centro. C/ Calle, 5, 28006 Madrid»
        return dotted.group(1).strip(), dotted.group(2).strip(), postal
    parts = [p.strip() for p in raw.split(",", 1)]
    if len(parts) == 1 or _STREET_START.match(parts[0]):
        # Solo dirección (empieza por calle/plaza...) o sin coma: no hay nombre de centro.
        return ("", raw, postal) if _STREET_START.match(parts[0]) else (raw, "", postal)
    return parts[0], parts[1], postal


def extract_metadata_from_description(
    desc, start_time_str, current_center, current_address, current_audience,
    current_free="desconocido", current_confirm="si"
):
    """Extrae ubicación, duración, público y condiciones de DESCRIPCION y limpia el texto.

    Devuelve un dict con: descripcion, centro, direccion, codigo_postal, hora_fin,
    audiencia, gratuito, confirmacion, ponente.

    Principio de seguridad: cada patrón está acotado (nunca borra «hasta el final»).
    Si un campo no se puede delimitar con fiabilidad, el texto se deja como está.
    """
    meta = {
        "descripcion": desc, "centro": current_center, "direccion": current_address,
        "codigo_postal": "", "hora_fin": "", "audiencia": current_audience,
        "gratuito": current_free, "confirmacion": current_confirm, "ponente": "",
    }
    if not desc:
        return meta

    text = re.sub(r"\s+", " ", repair_encoding_artifacts(desc)).strip()
    # 1. Localización / Lugar ------------------------------------------------
    m = re.search(r"(?:Localizaci[oó]n|Lugar)\s*:\s*", text, flags=re.IGNORECASE)
    if m:
        start = m.end()
        end = _location_end(text, start)
        value = text[start:end]
        if len(value.strip()) >= 3:
            center, address, postal = _split_location(value)
            no_place = not current_center or current_center == _PLACEHOLDER_CENTER
            if no_place or not current_address:
                meta["centro"] = center or (current_center if not no_place else "")
                meta["direccion"] = address or current_address
            meta["codigo_postal"] = postal
            text = text[: m.start()] + " " + text[end:]

    # 1b. Dirección sin etiqueta al principio (p. ej. «C/ Vitruvio, 5. Madrid, 28006 Madrid»)
    if not m and not meta["direccion"]:
        lead_addr = _leading_address(text)
        if lead_addr:
            seg, address, postal = lead_addr
            center, address2, _ = _split_location(address)
            meta["direccion"] = address2 or address
            if center and (not meta["centro"] or meta["centro"] == _PLACEHOLDER_CENTER):
                meta["centro"] = center
            meta["codigo_postal"] = postal
            text = text[len(seg):].lstrip(" .,")

    # 2. Duración -> hora de fin ---------------------------------------------
    dur_re = (r"Duraci[oó]n\s*:?\s*(?:(\d+)\s*h(?:oras?)?\.?)?\s*(?:y\s*)?"
              r"(?:(\d+)\s*(?:min(?:utos?)?\.?|'))?")
    for dm in re.finditer(dur_re, text, flags=re.IGNORECASE):
        if dm.group(1) or dm.group(2):
            total = int(dm.group(1) or 0) * 60 + int(dm.group(2) or 0)
            if total > 0 and start_time_str:
                try:
                    start = datetime.strptime(start_time_str, "%H:%M")
                    meta["hora_fin"] = (start + timedelta(minutes=total)).strftime("%H:%M")
                except ValueError:
                    pass
            break

    # 3. Ficha técnica de cine (Título original ... Año ... Duración ... País ... Dirección X)
    film = re.search(
        r"T[íi]tulo\s+original\s+.{1,120}?\s+A[ñn]o\s+\d{4}\s+Duraci[oó]n\s+\d+\s*min\.?"
        r"\s+Pa[ií]s(?:es)?\s+.{1,80}?\s+Direcci[oó]n\s+",
        text, flags=re.IGNORECASE)
    if film:
        _, rest = _take_name(text[film.end():])
        text = text[: film.start()] + " " + rest.lstrip()
    else:
        # Fallback: ficha parcial, se elimina solo lo que se reconoce con certeza.
        text = re.sub(r"\bA[ñn]o\s+\d{4}\s+Duraci[oó]n\s+\d+\s*min\.?", " ", text, flags=re.IGNORECASE)
    text = re.sub(dur_re, lambda mm: " " if (mm.group(1) or mm.group(2)) else mm.group(0),
                  text, flags=re.IGNORECASE)

    # 4. Público / Destinatarios -------------------------------------------------
    pm = re.search(r"(?:P[ÚU]BLICO|DESTINATARIOS?|DIRIGIDO\s+A)\s*:\s*([^.]{2,120})\.?", text, flags=re.IGNORECASE)
    if pm:
        pub = _strip_accents(pm.group(1))
        if meta["audiencia"] in ("no_especificado", "general"):
            if "publico general" in pub or "todos los publicos" in pub:
                meta["audiencia"] = "general"
            elif re.search(r"\b(infantil|ninos|ninas|bebes|primaria|eso|escolar(?:es)?|familias?)\b", pub):
                meta["audiencia"] = "infantil"
            elif "personas mayores" in pub or "tercera edad" in pub or re.search(r"\bmayores\b(?!\s+de\s+\d)", pub):
                meta["audiencia"] = "mayores"
            elif re.search(r"(?:mayores\s+de|a\s+partir\s+de)\s+(?:16|18)\b|\b(?:adultos?|jovenes)\b", pub):
                meta["audiencia"] = "adultos_y_jovenes"
        text = text.replace(pm.group(0), " ", 1)

    # 5. Cabeceras escolares sin etiqueta (comportamiento original) --------
    lead = re.match(
        r"^(?:[ºª\d.\-\s]*\b(?:Primaria|ESO|Bachillerato|Ciclos\s+Formativos|Infantil)\b[^.]*?mayores\s+de\s+\d+\s+a[ñn]os\s*)",
        text, flags=re.IGNORECASE)
    if lead:
        if meta["audiencia"] == "no_especificado" and "público general" in lead.group(0).lower():
            meta["audiencia"] = "general"
        text = text[lead.end():]
    else:
        sm = re.search(
            r"(?:Centros\s+educativos\s+de\s+)?[^.]*?\b(?:\d+[ºª]?\s*(?:o\s*\d+[ºª]?\s*)?(?:de\s+)?(?:Primaria|ESO|Bachillerato|Infantil))\b[^.]*\.?",
            text, flags=re.IGNORECASE)
        if sm:
            if meta["audiencia"] in ("no_especificado", "general"):
                meta["audiencia"] = "infantil"
            text = text.replace(sm.group(0), " ", 1)

    # 6. Gratuidad e inscripción -----------------------------------------------
    if re.search(r"\b(?:Actividad|Asistencia|Entrada)\s+gratuita\b|\bEntrada\s+libre\b", text, flags=re.IGNORECASE) \
            and meta["gratuito"] == "desconocido":
        meta["gratuito"] = "si"
    if re.search(r"\bNo\s+requiere\s+inscripci[oó]n(?:\s+previa)?\b", text, flags=re.IGNORECASE):
        meta["confirmacion"] = "no"

    # 7. Bloques administrativos residuales (todos acotados) -------------------
    residual = [
        r"Fechas?\s*:\s*[^.]{1,120}\.?",
        r"Horario\s*:\s*[^.]{1,120}\.?",
        r"Aforo(?:\s+limitado)?\s*:\s*[^.]{1,120}\.?",
        r"(?:Actividad|Asistencia|Entrada)\s+(?:gratuita|libre)(?:\s+hasta\s+completar\s+aforo)?\.?",
        r"Entrada\s+libre(?:\s+hasta\s+completar\s+aforo)?\.?",
        # Solo se elimina «No requiere inscripción». Si se NECESITA inscripción, la frase
        # se conserva en la descripción: es información que el usuario debe ver.
        r"No\s+requiere\s+inscripci[oó]n(?:\s+previa)?\.?",
    ]
    for pattern in residual:
        text = re.sub(pattern, " ", text, flags=re.IGNORECASE)
    text = re.sub(r"\s{2,}", " ", text).strip()

    # 8. Ponente (cabecera) ------------------------------------------------------
    # Solo «PONENTE: Nombre» en MAYÚSCULAS (cabecera administrativa): se toma el nombre.
    # Cualquier otra forma («Ponente: …», «Ponente/s: …», biografías) NO se toca.
    speaker = ""
    for pon in re.finditer(r"Ponentes?(?:/s)?\s*:\s*", text, flags=re.IGNORECASE):
        tail = text[pon.end():]
        if re.match(r"PONENTES?", pon.group(0)):
            name, rest = _take_name(tail)
            if name:
                speaker, text = name, text[: pon.start()] + " " + rest
                break
            continue
        # «Ponente/s: Nombre · Entidad…» y biografías se dejan tal cual: no hay forma
        # fiable de saber dónde acaba la afiliación y empieza la sinopsis.
        continue

    text = re.sub(r"\s*\.\s*\.", ".", text)
    text = re.sub(r"\s{2,}", " ", text).strip(" .:-,")
    if text and not text.endswith((".", "!", "?", "»", ")", '"')):
        text += "."
    # La información del ponente no se pierde: pasa al final si no aparece ya en el texto.
    if speaker and _strip_accents(speaker.split("·")[0].strip()) not in _strip_accents(text):
        text = (text + " " if text else "") + f"Ponente: {speaker}."
    meta["ponente"] = speaker
    meta["descripcion"] = text or desc
    return meta


def normalize_agenda(source, today, dataset):
    with source.open(encoding="cp1252", newline="") as handle:
        rows = csv.DictReader(handle, delimiter=";")
        required = {"ID-EVENTO", "TITULO", "FECHA", "HORA", "LARGA-DURACION", "NOMBRE-INSTALACION", "AUDIENCIA"}
        if not rows.fieldnames or not required.issubset({k.strip() for k in rows.fieldnames}):
            raise ValueError(f"Columnas de agenda no válidas: {source}")
        converted = []
        for row in rows:
            if None in row or any(v is None for v in row.values()):
                raise ValueError(f"Fila de agenda incompleta: {source}")
            row = {str(key).strip(): decode_text(value.strip()) if key.strip() in {"TITULO", "NOMBRE-INSTALACION", "CLASE-VIAL-INSTALACION", "NOMBRE-VIA-INSTALACION", "DISTRITO-INSTALACION", "BARRIO-INSTALACION"} else value.strip() for key, value in row.items()}
            try:
                event_date = datetime.strptime(row["FECHA"][:10], "%Y-%m-%d").date()
                datetime.strptime(row.get("HORA", "")[:5], "%H:%M")
            except (ValueError, TypeError, KeyError):
                continue
            audience = eligible_audience(row)
            if event_date < today or not row.get("HORA") or audience is None:
                continue
            if row['HORA'][:5] == '00:00':
                continue
            # Rangos y recurrencias necesitan expansión con sus días excluidos.
            # No se convierten en una sesión puntual sin verificar esa semántica.
            if (row.get("LARGA-DURACION") != "0" or row.get("DIAS-SEMANA") or row.get("DIAS-EXCLUIDOS")
                    or (row.get("FECHA-FIN") and row["FECHA-FIN"][:10] != row["FECHA"][:10])
                    or not row.get("TITULO") or not row.get("ID-EVENTO")) :
                continue
            category, interests = classify(row)
            access_codes = {x.strip() for x in row.get("ACCESIBILIDAD-INSTALACION", "").split(",")}
            street = " ".join(filter(None, [row.get("CLASE-VIAL-INSTALACION", "").title(), row.get("NOMBRE-VIA-INSTALACION", "").title(), row.get("NUM-INSTALACION", "")]))
            raw_center = row.get("NOMBRE-INSTALACION", "").strip()
            raw_desc = row.get("DESCRIPCION", "").strip() or row.get("TITULO-ACTIVIDAD", "").strip() or "Actividad publicada en la agenda municipal."
            start_time = row["HORA"][:5]

            # Extraer datos incrustados y limpiar descripción
            raw_free = "si" if row.get("GRATUITO") == "1" else "no" if row.get("GRATUITO") == "0" else "desconocido"
            meta = extract_metadata_from_description(
                raw_desc, start_time, raw_center, street, audience, raw_free, "si"
            )
            converted.append({
                "id": row["ID-EVENTO"], "nombre": row["TITULO"].strip(),
                "descripcion": meta["descripcion"],
                "categoria": category, "municipio": "Madrid", "distrito": row.get("DISTRITO-INSTALACION", "").title(),
                "barrio": row.get("BARRIO-INSTALACION", "").title(), "centro": meta["centro"] or "Ubicación indicada en la ficha oficial",
                "direccion": meta["direccion"], "codigo_postal": row.get("CODIGO-POSTAL-INSTALACION", "") or meta["codigo_postal"],
                "latitud": row.get("LATITUD", ""), "longitud": row.get("LONGITUD", ""),
                "fecha": event_date.isoformat(), "dia_semana": DAYS[event_date.weekday()],
                "hora_inicio": row["HORA"][:5], "hora_fin": meta["hora_fin"], "intereses": "|".join(interests),
                "accesibilidad": "si" if "1" in access_codes else "desconocida", "telefono": "",
                "url_fuente": row.get("CONTENT-URL", "") or row.get("URL-ACTIVIDAD", "") or dataset,
                "dataset_fuente": dataset, "fecha_actualizacion": today.isoformat(),
                "requiere_confirmacion": meta["confirmacion"], "precio": row.get("PRECIO", ""),
                "gratuito": meta["gratuito"],
                "clasificacion_origen": "inferida_por_importador",
                "publico_objetivo": meta["audiencia"],
                "provenance_json": json.dumps([{"dataset": dataset, "url": row.get("CONTENT-URL") or row.get("URL-ACTIVIDAD") or dataset, "id": row["ID-EVENTO"]}], ensure_ascii=False),
            })
    return converted


def write_catalogue(output, rows):
    if not rows:
        raise ValueError("Cero registros válidos: se conserva el catálogo anterior")
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="", dir=output.parent, delete=False) as handle:
            temporary = Path(handle.name)
            writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        os.replace(temporary, output)
    finally:
        if temporary and temporary.exists():
            temporary.unlink()
    return len(rows)


def merge_agendas(rows):
    merged = {}
    for row in rows:
        key = event_key(row)
        if key not in merged:
            merged[key] = dict(row)
        else:
            existing = merged[key]
            provenance = json.loads(existing["provenance_json"])
            for origin in json.loads(row["provenance_json"]):
                if origin not in provenance:
                    provenance.append(origin)
            existing["provenance_json"] = json.dumps(provenance, ensure_ascii=False)
            # Conflicting free flags must never make a paid/unknown event free.
            if existing["gratuito"] != row["gratuito"]:
                existing["gratuito"] = "desconocido"
    return list(merged.values())


def convert(source, output, today, limit, cultural_source=None):
    if limit < 1:
        raise ValueError("El límite debe ser positivo")
    general = normalize_agenda(source, today, SOURCE_DATASET)
    cultural = normalize_agenda(cultural_source, today, CULTURAL_DATASET) if cultural_source else []
    # Each requested source must succeed before any output is replaced.
    if not general or (cultural_source and not cultural):
        raise ValueError("Una agenda no tiene registros válidos: se conserva el catálogo anterior")
    return write_catalogue(output, merge_agendas(general + cultural)[:limit])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--cultural-input", type=Path, default=DEFAULT_CULTURAL)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--limit", type=int, default=10000)
    parser.add_argument("--today", type=date.fromisoformat, default=date.today())
    args = parser.parse_args()
    count = convert(args.input, args.output, args.today, args.limit, args.cultural_input)
    print(f"Importadas {count} actividades reales en {args.output}")