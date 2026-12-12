#!/usr/bin/env python3
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.catalog import load_activities, normalize
from src.recommender import recommend


def main():
    parser = argparse.ArgumentParser(description="Recomendador local de ViveTuMunicipio")
    parser.add_argument("--municipio", required=True)
    parser.add_argument("--intereses", nargs="+", required=True)
    parser.add_argument("--momento", choices=["manana", "tarde", "cualquiera"], default="cualquiera")
    parser.add_argument("--limite", type=int, default=3)
    args = parser.parse_args()

    municipality = normalize(args.municipio)
    interests = {normalize(x) for x in args.intereses}
    rows = load_activities()
    ranked = recommend(rows, municipality, list(interests), args.momento, args.limite)

    print(f"Plan recomendado para {args.municipio}\n")
    for row in ranked:
        print(f"{row['dia_semana'].title()} {row['hora_inicio']} — {row['nombre']} ({row['score']}/100)")
        print(f"  {row['centro']} · {row['municipio']}")
        print("  Porque " + "; ".join(row["reasons"]) + ".")
        if row["requiere_confirmacion_bool"]:
            print("  ⚠ Confirma fecha y horario con la entidad organizadora.")
        if row["demo"]:
            print("  DEMO: este registro es ficticio.")
        print()


if __name__ == "__main__":
    main()
