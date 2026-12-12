#!/usr/bin/env python3
"""Importa centros como lugares permanentes, nunca como eventos."""
import argparse
import csv
import json
import re
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.sources import CENTRES
from src.text import decode_text
import os
import tempfile

FIELDS = ["ndp", "barrio", "estado", "codigo_interno", "elementos", "anio","id", "nombre", "tipo", "municipio", "direccion", "distrito", "latitud", "longitud",
          "accesibilidad", "equipamiento", "telefono", "email", "horario", "url_fuente", "dataset_fuente"]

def normalize_centres(source):
    with source.open(encoding="cp1252", newline="") as handle:
        reader = csv.DictReader(handle, delimiter=";")
        if not {"PK", "NOMBRE", "CONTENT-URL", "LOCALIDAD"}.issubset(reader.fieldnames or []):
            raise ValueError("Columnas de centros no válidas")
        places = []
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError("Fila de centros incompleta")
            row = {k: decode_text(v) if k in {"NOMBRE", "LOCALIDAD", "CLASE-VIAL", "NOMBRE-VIA", "DISTRITO"} else v for k, v in row.items()}
            if not row["PK"] or not row["NOMBRE"]:
                continue
            places.append(dict(
                id="centro-" + row["PK"], nombre=row["NOMBRE"], tipo="Centro municipal de mayores",
                municipio=row["LOCALIDAD"].strip().title() or "Madrid",
                direccion=" ".join(filter(None, (row.get("CLASE-VIAL"), row.get("NOMBRE-VIA"), row.get("NUM")))),
                distrito=row.get("DISTRITO", "").title(), latitud=row.get("LATITUD", ""), longitud=row.get("LONGITUD", ""),
                accesibilidad="Indicada en la fuente (código 1)" if "1" in row.get("ACCESIBILIDAD", "").split(",") else "Sin confirmar",
                equipamiento=row.get("EQUIPAMIENTO", ""), telefono=row.get("TELEFONO", ""), email=row.get("EMAIL", ""),
                horario=row.get("HORARIO", ""), url_fuente=row["CONTENT-URL"] or CENTRES, dataset_fuente=CENTRES))
    return places


def write_places(output, places):
    if not places:
        raise ValueError("Cero lugares válidos: se conserva el archivo anterior")
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="", dir=output.parent, delete=False) as handle:
            temporary = Path(handle.name)
            writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(places)
        os.replace(temporary, output)
    finally:
        if temporary and temporary.exists():
            temporary.unlink()
    return len(places)

AREA_SOURCES = {
    "areas": ("200637-0-areas-mayores", "senior_areas_raw.csv", "Área para mayores"),
    "equipment": ("300395-0-mobiliario-urbano-mayores", "senior_equipment_raw.csv", "Equipamiento para mayores"),
    "sports": ("300390-0-areas-deportivas", "sports_areas_raw.csv", "Área deportiva"),
}

def normalize_areas(source, key, year="sin indicar"):
    dataset, _, place_type = AREA_SOURCES[key]
    dataset_url = "https://datos.madrid.es/dataset/" + dataset
    with source.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, delimiter=";")
        required = {"ID", "DESC_CLASIFICACION", "DISTRITO", "NDP", "LATITUD", "LONGITUD"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f"Columnas de lugares no válidas: {source}")
        places = []
        for row in reader:
            if None in row or any(v is None for v in row.values()):
                raise ValueError(f"Fila de lugares incompleta: {source}")
            row = {k: decode_text(v) if k in {"DESC_CLASIFICACION", "TIPO_VIA", "NOM_VIA", "DIRECCION_AUX", "DISTRITO", "BARRIO"} else v for k, v in row.items()}
            if not row["ID"]: continue
            address = " ".join(filter(None, (row.get("TIPO_VIA"), row.get("NOM_VIA"), row.get("NUM_VIA"))))
            address = address or row.get("DIRECCION_AUX", "")
            places.append(dict(id=key + "-" + row["ID"], nombre=row["DESC_CLASIFICACION"] + " · " + (address or row["ID"]),
                tipo=place_type, municipio="Madrid", direccion=address, distrito=row["DISTRITO"].title(),
                barrio=row.get("BARRIO", "").title(), latitud=row["LATITUD"], longitud=row["LONGITUD"],
                accesibilidad="Sin publicar en esta fuente", equipamiento=row.get("MODELO", ""),
                elementos=row.get("TOTAL_ELEM", ""), estado=row.get("ESTADO", ""),
                ndp=row["NDP"], codigo_interno=row.get("CODIGO_INTERNO", ""), anio=year,
                telefono="", email="", horario="", url_fuente=dataset_url, dataset_fuente=dataset_url))
    return places

def convert(source, output, data_dir=None):
    data_dir = data_dir or ROOT / "data"
    places = normalize_centres(source)
    if not places: raise ValueError("Cero centros válidos: se conserva el catálogo anterior")
    manifest_path = data_dir / "downloads.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    for key, (_, filename, _) in AREA_SOURCES.items():
        year = re.search(r"\b20\d{2}\b", manifest.get(filename, {}).get("description", ""))
        additional = normalize_areas(data_dir / filename, key, year.group() if year else "sin indicar")
        if not additional: raise ValueError(f"Cero registros de {key}: se conserva el catálogo anterior")
        places.extend(additional)
    return write_places(output, places)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "data" / "senior_centres_raw.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "places.csv")
    args = parser.parse_args()
    print(f"Importados {convert(args.input, args.output)} lugares")
