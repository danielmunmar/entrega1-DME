import unittest
from datetime import date
from src.catalog import DEMO_DATA, load_activities
from src.recommender import freshness_points, recommend


class RecommenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = load_activities(DEMO_DATA)

    def test_recommends_local_matching_activity_first(self):
        result = recommend(self.rows, "Getafe", ["cultura", "conversacion"], "tarde", 3, today=date(2026, 10, 15), include_demo=True)
        self.assertEqual(result[0]["nombre"], "Club de cine y conversación")

    def test_accessibility_filter(self):
        result = recommend(self.rows, "Mostoles", ["naturaleza"], accessible_only=True, limit=10, today=date(2026, 10, 15), include_demo=True)
        self.assertTrue(all(item["accesible"] for item in result))

    def test_freshness(self):
        self.assertEqual(freshness_points("2026-10-14", date(2026, 10, 15)), 10)
        self.assertEqual(freshness_points("not-a-date", date(2026, 10, 15)), 0)
        self.assertEqual(freshness_points("2027-01-01", date(2026, 10, 15)), 0)

    def real_row(self, **changes):
        row = dict(self.rows[1], demo=False, fecha="2026-10-17", hora_inicio="17:00", hora_fin="18:30")
        row.update(changes)
        return row

    def plan(self, rows, **kwargs):
        return recommend(rows, "Getafe", ["cultura"], today=date(2026, 10, 15), **kwargs)

    def test_hard_filters(self):
        valid = self.real_row()
        invalid = [self.real_row(municipio="Madrid"), self.real_row(fecha="2026-10-14"),
                   self.real_row(fecha="2026-10-22"), self.real_row(fecha="invalid"),
                   self.real_row(intereses_lista=["naturaleza"]), self.real_row(demo=True)]
        self.assertEqual(len(self.plan([valid] + invalid)), 1)
        self.assertEqual(self.plan([valid], preferred_moment="manana"), [])
        self.assertEqual(self.plan([valid], days=[0]), [])

    def test_overlap_and_unknown_end(self):
        first = self.real_row()
        second = self.real_row(id="other", hora_inicio="18:00", hora_fin="19:00")
        self.assertEqual(len(self.plan([first, second])), 1)
        second["hora_inicio"] = "19:00"
        second["hora_fin"] = "20:00"
        self.assertEqual(len(self.plan([first, second])), 2)
        first["hora_fin"] = ""
        self.assertEqual(len(self.plan([first, second])), 1)

    def test_deduplication_and_missing_accessibility(self):
        row = self.real_row(accesible=False)
        self.assertEqual(len(self.plan([row, row])), 1)
        self.assertEqual(self.plan([row], accessible_only=True), [])


if __name__ == "__main__":
    unittest.main()
