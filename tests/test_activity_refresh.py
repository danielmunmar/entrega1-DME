import unittest
from datetime import date

from scripts.refresh_activities import merge_archive


def activity(name, day, imported='2026-11-19'):
    return {
        'nombre': name, 'fecha': day, 'hora_inicio': '12:00',
        'centro': 'Centro', 'fecha_actualizacion': imported,
    }


class ActivityRefreshTests(unittest.TestCase):
    def test_preserves_past_and_replaces_future_from_fresh_feed(self):
        past = activity('Pasada', '2026-11-19')
        ongoing = activity('Vigente', '2026-11-21')
        withdrawn = activity('Retirada', '2026-11-22')
        new = activity('Nueva', '2026-11-23', '2026-11-20')
        fresh = [{**ongoing, 'fecha_actualizacion': '2026-11-20'}, new]

        result = merge_archive([past, ongoing, withdrawn], fresh, date(2026, 11, 20))

        self.assertEqual(result, [ongoing, new, past])


class PortableRefreshTests(unittest.TestCase):
    def test_refresh_publishes_once_per_slot_and_keeps_last_copy_on_error(self):
        from datetime import datetime, timedelta
        import json
        import os
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch

        from scripts.refresh_demo import MADRID, refresh_if_due
        from src.storage import demo_agenda_manifest
        from src.catalog import load_activities

        now = datetime(2026, 11, 20, 8, tzinfo=MADRID)
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'activities.csv'
            old = activity('Pasada', '2026-11-19')
            new = activity('Nueva', '2026-11-21')
            metadata = {'madrid_agenda_raw.csv': {'downloaded_at': now.isoformat()}}
            with patch('scripts.refresh_demo.file_records', return_value=[old]), patch(
                'scripts.refresh_demo.download_activities', return_value=([new], metadata)
            ) as download:
                self.assertTrue(refresh_if_due(now, path))
                manifest = demo_agenda_manifest(path)
                self.assertEqual(json.loads(manifest.read_text()), metadata)
                os.utime(manifest, (now.timestamp(), now.timestamp()))
                self.assertFalse(refresh_if_due(now, path))
                download.assert_called_once()
            self.assertEqual([row['nombre'] for row in load_activities(path)], ['Nueva', 'Pasada'])
            contents = path.read_bytes()
            previous_manifest = manifest.read_bytes()
            with patch('scripts.refresh_demo.download_activities', side_effect=OSError), self.assertRaises(OSError):
                refresh_if_due(now + timedelta(days=1), path)
            self.assertEqual(path.read_bytes(), contents)
            self.assertEqual(manifest.read_bytes(), previous_manifest)


class SourceMetadataTests(unittest.TestCase):
    def test_refreshed_agendas_take_precedence_over_bundled_dates(self):
        from src.sources import CENTRES, CULTURE, GENERAL, source_inventory

        original = {card['url']: card for card in source_inventory([], [], [])}
        current = {
            'general.csv': {'dataset': GENERAL, 'downloaded_at': '2026-11-20T05:00:02+00:00'},
            'cultural.csv': {'dataset': CULTURE, 'downloaded_at': '2026-11-20T05:00:04+00:00',
                             'source_modified': '2026-11-19'},
        }
        sources = {card['url']: card for card in source_inventory([], [], [], current)}
        self.assertEqual(sources[GENERAL]['descargado_el'], current['general.csv']['downloaded_at'])
        self.assertEqual(sources[CULTURE]['actualizado_en_origen'], '2026-11-19')
        self.assertEqual(sources[CENTRES], original[CENTRES])
