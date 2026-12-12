import csv
import json
from pathlib import Path
from .text import clean_labels
from .accessibility import step_free_access

ROOT = Path(__file__).resolve().parents[1]
REAL_DATA = ROOT / "data" / "activities_real.csv"
DEMO_DATA = ROOT / "tests" / "fixtures" / "activities.csv"
WORKSHOPS_DATA = ROOT / "data" / "workshops_regional.csv"
DATA = REAL_DATA


def normalize(value: str) -> str:
    table = str.maketrans("áéíóúüñÁÉÍÓÚÜÑ", "aeiouunAEIOUUN")
    return str(value or "").translate(table).strip().lower()


def as_bool(value: str) -> bool:
    return normalize(value) in {"si", "s", "true", "1"}


def load_activities(path: Path = DATA) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        rows = [clean_labels(row) for row in csv.DictReader(handle)]
    for row in rows:
        row["intereses_lista"] = [x.strip() for x in row.get("intereses", "").split("|") if x.strip()]
        row["accesible"] = as_bool(row["accesibilidad"])
        row["accesibilidad_estado"] = "indicada" if row["accesible"] else "no_confirmada"
        row['step_free_access'] = step_free_access(row)
        row["demo"] = as_bool(row["es_demo"])
        row["requiere_confirmacion_bool"] = as_bool(row["requiere_confirmacion"])
        row["provenance"] = json.loads(row.get("provenance_json") or "null") or [{
            "dataset": row.get("dataset_fuente", ""), "url": row.get("url_fuente", ""),
            "id": row.get("id", "")}]
        row["clasificacion_origen"] = "inferida_por_importador"
    return rows


def options(rows: list[dict]) -> dict:
    return {
        "municipios": sorted({r["municipio"] for r in rows}),
        "intereses": sorted({i for r in rows for i in r["intereses_lista"]}),
        "momentos": ["manana", "tarde", "cualquiera"],
    }


def load_workshops(path: Path = WORKSHOPS_DATA) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return [clean_labels(row) for row in csv.DictReader(handle)]


def municipality_groups(rows, workshops):
    dated = sorted({r["municipio"] for r in rows if not r["demo"]})
    keys = {normalize(x) for x in dated}
    annual = sorted({r["municipio"] for r in workshops if normalize(r["municipio"]) not in keys and normalize(r["municipio"]) != "online"})
    return {"municipios_con_eventos": dated, "municipios_solo_anuales": annual,
            "municipios": sorted(set(dated + annual))}


def load_places(path=ROOT / "data" / "places.csv"):
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        places = [clean_labels(row) for row in csv.DictReader(handle)]
    equipment = {}
    for place in places:
        if place["tipo"] == "Equipamiento para mayores" and place.get("ndp"):
            key = (place["ndp"], normalize(place["distrito"]))
            equipment.setdefault(key, []).append({k: place[k] for k in ("id", "nombre", "equipamiento", "estado", "url_fuente")})
    for place in places:
        place["equipamiento_en_direccion"] = equipment.get((place.get("ndp"), normalize(place["distrito"])), []) if place["tipo"] == "Área para mayores" else []
    return places
