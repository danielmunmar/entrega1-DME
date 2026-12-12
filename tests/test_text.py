import unittest
from src.text import decode_text, clean_labels
from src.catalog import load_places

class TextTests(unittest.TestCase):
    def test_nested_entities_and_accents(self):
        self.assertEqual(decode_text("CA&amp;Ntilde;O &aacute; &#233; &#xF1;"), "CA\u00d1O \u00e1 \u00e9 \u00f1")
        self.assertEqual(decode_text("Pen\u0303a"), "Pe\u00f1a")

    def test_preserves_urls_and_correct_spelling(self):
        row = {"nombre": "Pe\u00f1a", "direccion": "CA&amp;Ntilde;O", "url_fuente": "https://example.test/?a=1&copy;=2"}
        cleaned = clean_labels(row)
        self.assertEqual(cleaned["url_fuente"], row["url_fuente"])
        self.assertEqual(cleaned["nombre"], row["nombre"])
        self.assertEqual(decode_text(cleaned["direccion"]), cleaned["direccion"])

    def test_catalogue_streets(self):
        places = {p["id"]: p for p in load_places()}
        self.assertEqual(places["centro-11697"]["direccion"], "TRAVESIA CA\u00d1O 7")
        self.assertEqual(places["centro-11707"]["direccion"], "CALLE PE\u00d1A GORBEA 22")
        for place in places.values():
            self.assertNotIn("&amp;", place["direccion"])
            self.assertNotIn("\ufffd", place["direccion"])
