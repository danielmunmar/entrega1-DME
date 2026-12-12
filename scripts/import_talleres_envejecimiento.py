#!/usr/bin/env python3
"""Normaliza la oferta anual regional; estos registros no son sesiones fechadas."""
import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data" / "talleres_envejecimiento.csv"
DEFAULT_OUTPUT = ROOT / "data" / "workshops_regional.csv"
SOURCE = "https://datos.comunidad.madrid/dataset/talleres_envejecimiento_activo"
FIELDS = ["municipio_codigo", "municipio", "taller", "talleres_asignados", "anio",
          "tipo_registro", "url_fuente"]


def convert(source: Path, output: Path) -> int:
    with source.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"municipio_codigo", "municipio_nombre", "taller_denominacion",
                    "taller_adjudicados_numero", "Año"}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError("El CSV no contiene las columnas esperadas del conjunto regional")
        rows = {}
        for raw in reader:
            municipality_id = (raw.get("municipio_codigo") or "").strip()
            municipality = (raw.get("municipio_nombre") or "").strip().title()
            workshop = (raw.get("taller_denominacion") or "").strip()
            year = (raw.get("Año") or "").strip()
            try:
                count = int(raw.get("taller_adjudicados_numero") or "")
                year_number = int(year)
                if not municipality_id or not municipality or not workshop or count < 0 or year_number < 2000:
                    continue
            except ValueError:
                continue
            key = (municipality_id, workshop.casefold(), year_number)
            if key in rows:
                rows[key]["talleres_asignados"] += count
            else:
                rows[key] = {
                    "municipio_codigo": municipality_id.zfill(4), "municipio": municipality,
                    "taller": workshop, "talleres_asignados": count, "anio": year_number,
                    "tipo_registro": "oferta_anual_sin_fecha_hora_lugar", "url_fuente": SOURCE,
                }
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(sorted(rows.values(), key=lambda row: (row["municipio"], row["taller"], row["anio"])))
    return len(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    print(f"Normalizados {convert(args.input, args.output)} registros de oferta anual en {args.output}")
