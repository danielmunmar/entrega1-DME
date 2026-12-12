import csv
import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch
from urllib.request import urlopen
from urllib.error import HTTPError

import test_api
from scripts.import_madrid_agenda import (convert, normalize_agenda, merge_agendas,
    SOURCE_DATASET, CULTURAL_DATASET)
from scripts.import_places import normalize_areas, convert as convert_places
from src.catalog import load_activities, load_places, load_workshops, municipality_groups
from src.identity import event_key
from src.recommender import recommendation_results
from src.sources import source_inventory


def event(**changes):
    row = dict(id="one", nombre="Cine para mayores", fecha=date.today().isoformat(), hora_inicio="17:00",
        hora_fin="", municipio="Madrid", intereses_lista=["cultura"], categoria="cultura", centro="Centro A",
        demo=False, accesible=True, gratuito="si", fecha_actualizacion=date.today().isoformat(),
        requiere_confirmacion_bool=True)
    row.update(changes)
    return row


class MatchingTests(unittest.TestCase):
    def test_free_filter_requires_explicit_flag(self):
        rows = [event(id=str(i), nombre=f"Evento {i}", gratuito=value, precio="")
                for i, value in enumerate(["si", "no", "", "desconocido"])]
        selected, additional = recommendation_results(rows, "Madrid", ["cultura"], free_only=True)
        self.assertEqual([r["gratuito"] for r in selected + additional], ["si"])

    def test_additional_keeps_conflicts_excludes_selected_and_filters(self):
        rows = [event(), event(id="two", nombre="Teatro", hora_inicio="17:30"),
                event(id="three", nombre="Fuera", municipio="Getafe"),
                event(id="four", nombre="Otro interés", intereses_lista=["naturaleza"])]
        selected, additional = recommendation_results(rows, "Madrid", ["cultura"])
        self.assertEqual(len(selected), 1)
        self.assertEqual(len(additional), 1)
        self.assertFalse({event_key(r) for r in selected} & {event_key(r) for r in additional})

    def test_plan_never_exceeds_three(self):
        rows = [event(id=str(i), nombre=str(i), fecha=(date.today()+timedelta(days=i)).isoformat()) for i in range(6)]
        selected, additional = recommendation_results(rows, "Madrid", ["cultura"], limit=10)
        self.assertEqual((len(selected), len(additional)), (3, 3))

    def test_annual_municipalities_and_places_are_not_events(self):
        groups = municipality_groups(load_activities(), load_workshops())
        self.assertIn("Madrid", groups["municipios_con_eventos"])
        self.assertIn("Alcalá De Henares", groups["municipios_solo_anuales"])
        self.assertNotIn("Online", groups["municipios"])
        self.assertNotIn("Getafe", groups["municipios"])
        self.assertFalse(set(groups["municipios_solo_anuales"]) & set(groups["municipios_con_eventos"]))
        places = load_places()
        self.assertEqual(len({p["tipo"] for p in places}), 4)
        self.assertTrue(all("fecha" not in p and p["url_fuente"] for p in places))
        self.assertFalse({p["id"] for p in places} & {r["id"] for r in load_activities()})
        self.assertTrue(any(p["equipamiento_en_direccion"] for p in places if p["tipo"] == "Área para mayores"))

    def test_source_states_follow_runtime_records(self):
        inventory = source_inventory(load_activities(), load_workshops(), load_places())
        self.assertEqual(len(inventory), 7)
        self.assertTrue(all(s["estado"] == "integrated" for s in inventory))
        self.assertTrue(all(s["estado"] == "planned" for s in source_inventory([], [], [])))


class ImportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def raw(self, name, rows):
        path = self.root / name
        fields = ["ID-EVENTO", "TITULO", "FECHA", "FECHA-FIN", "HORA", "LARGA-DURACION", "NOMBRE-INSTALACION", "AUDIENCIA", "GRATUITO", "CONTENT-URL", "DIAS-SEMANA", "DIAS-EXCLUIDOS"]
        with path.open("w", encoding="cp1252", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fields, delimiter=";"); writer.writeheader(); writer.writerows(rows)
        return path

    def valid(self, **changes):
        row = {"ID-EVENTO":"1", "TITULO":"Café y música", "FECHA":"2026-10-16", "FECHA-FIN":"2026-10-16", "HORA":"17:00", "LARGA-DURACION":"0", "NOMBRE-INSTALACION":"Centro de Mayores A", "AUDIENCIA":"Mayores", "GRATUITO":"1", "CONTENT-URL":"https://www.madrid.es/evento"}
        row.update(changes); return row

    def test_cross_agenda_dedup_uses_normalized_content_and_retains_provenance(self):
        general = self.raw("general.csv", [self.valid()])
        cultural = self.raw("culture.csv", [self.valid(**{"ID-EVENTO":"another", "TITULO":" CAFE  Y MUSICA! ", "NOMBRE-INSTALACION":"centro de mayores a"})])
        output = self.root / "out.csv"
        self.assertEqual(convert(general, output, date(2026,10,15), 50, cultural), 1)
        row = load_activities(output)[0]
        self.assertEqual({p["dataset"] for p in row["provenance"]}, {SOURCE_DATASET, CULTURAL_DATASET})
        other_venue = self.raw("other.csv", [self.valid(**{"NOMBRE-INSTALACION":"Centro de Mayores B"})])
        self.assertEqual(convert(general, output, date(2026,10,15), 50, other_venue), 2)

    def test_failed_or_empty_agenda_preserves_previous_catalogue(self):
        general = self.raw("general.csv", [self.valid()])
        empty = self.raw("empty.csv", [])
        broken = self.root / "broken.csv"; broken.write_text("wrong;columns\na;b\n")
        output = self.root / "out.csv"; output.write_bytes(b"previous valid catalogue")
        for cultural in [empty, broken, self.root / "missing.csv"]:
            with self.assertRaises((ValueError, OSError)):
                convert(general, output, date(2026,10,15), 50, cultural)
            self.assertEqual(output.read_bytes(), b"previous valid catalogue")

    def test_shared_date_time_senior_and_recurrence_safeguards(self):
        invalid = [{"HORA":""}, {"HORA":"25:00"}, {"FECHA":"invalid"}, {"FECHA":"2026-10-14"},
            {"LARGA-DURACION":"1"}, {"FECHA-FIN":"2026-10-19"}, {"DIAS-SEMANA":"L,M"},
            {"TITULO":"Teatro infantil", "AUDIENCIA":"", "NOMBRE-INSTALACION":"Centro cultural"}]
        source = self.raw("test.csv", [self.valid()] + [self.valid(**x) for x in invalid])
        for dataset in [SOURCE_DATASET, CULTURAL_DATASET]:
            self.assertEqual(len(normalize_agenda(source, date(2026,10,15), dataset)), 1)

    def test_general_and_unspecified_audiences_are_imported_with_explicit_labels(self):
        source = self.raw('public.csv', [
            self.valid(**{'ID-EVENTO':'general', 'TITULO':'Concierto', 'AUDIENCIA':'/usuario/PoblaciónGeneral', 'NOMBRE-INSTALACION':'Auditorio'}),
            self.valid(**{'ID-EVENTO':'unknown', 'TITULO':'Visita al museo', 'AUDIENCIA':'', 'NOMBRE-INSTALACION':'Museo'}),
            self.valid(**{'ID-EVENTO':'children', 'AUDIENCIA':'/usuario/Niños'}),
            self.valid(**{'ID-EVENTO':'child-title', 'TITULO':'Taller infantil', 'AUDIENCIA':''}),
            self.valid(**{'ID-EVENTO':'midnight', 'HORA':'00:00'}),
        ])
        rows = normalize_agenda(source, date(2026,10,15), SOURCE_DATASET)
        self.assertEqual({r['id']:r['publico_objetivo'] for r in rows}, {'general':'general', 'unknown':'no_especificado'})

    def test_unknown_price_is_not_imported_as_free(self):
        source = self.raw("test.csv", [self.valid(GRATUITO="")])
        self.assertEqual(normalize_agenda(source, date(2026,10,15), SOURCE_DATASET)[0]["gratuito"], "desconocido")

    def test_conflicting_free_flags_are_conservative(self):
        a = normalize_agenda(self.raw("a.csv", [self.valid()]), date(2026,10,15), SOURCE_DATASET)
        b = normalize_agenda(self.raw("b.csv", [self.valid(GRATUITO="0")]), date(2026,10,15), CULTURAL_DATASET)
        self.assertEqual(merge_agendas(a+b)[0]["gratuito"], "desconocido")

    def test_places_failure_preserves_catalogue(self):
        output=self.root / "places.csv"; output.write_text("previous")
        with self.assertRaises(OSError): convert_places(self.root/"missing.csv", output)
        self.assertEqual(output.read_text(), "previous")


class IncrementalApiTests(test_api.ApiTests):
    def test_sources_and_places_endpoints(self):
        inventory=json.load(urlopen(self.url + "/api/sources"))["sources"]
        self.assertEqual(len(inventory), 7)
        self.assertTrue(all(all(s.get(k) for k in ["nombre","organismo","cobertura","papel","estado","url"]) for s in inventory))
        places=json.load(urlopen(self.url + "/api/places?municipio=Madrid"))["places"]
        events=json.load(urlopen(self.url + "/api/activities?municipio=Madrid"))["activities"]
        self.assertFalse({p["id"] for p in places} & {e["id"] for e in events})
        self.assertEqual(len({p["tipo"] for p in places}), 4)

    def test_annual_response_has_explanation_and_no_weekly_events(self):
        result=self.post({"municipio":"Alcalá de Henares", "intereses":["cultura"]})
        self.assertEqual(result["mode"], "annual")
        self.assertEqual(result["recommendations"], [])
        self.assertEqual(result["additional_matches"], [])
        self.assertTrue(all(w["anio"] == "2024" for w in result["workshops"]))
        self.assertIn("ayuntamiento", result["note"])

    def test_free_filter_validated_and_applied_to_both_lists(self):
        for value in ["true", 1, None, []]:
            with self.assertRaises(HTTPError) as error:
                self.post({"municipio":"Madrid", "intereses":["cultura"], "solo_gratuitas":value})
            self.assertEqual(error.exception.code, 400)
        with patch("app.application_activities", return_value=[event(), event(id="paid", nombre="Pago", gratuito="no")]):
            result=self.post({"municipio":"Madrid", "intereses":["cultura"], "solo_gratuitas":True})
        self.assertTrue(all(r["gratuito"] == "si" for r in result["recommendations"]+result["additional_matches"]))
        self.assertEqual(result["count"], 1)

if __name__ == "__main__": unittest.main()
