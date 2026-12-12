"""Actualización local de las agendas durante la demostración."""
from datetime import datetime, time, timedelta, timezone
import json
import sys
from time import sleep
from zoneinfo import ZoneInfo

from scripts.download_official import atomic_bytes
from scripts.import_madrid_agenda import FIELDS, write_catalogue
from scripts.refresh_activities import download_activities, merge_archive, refresh
from src.catalog import load_activities
from src.storage import DEMO_ACTIVITIES, active_catalogue, backend, configured_database, file_records, demo_agenda_manifest

MADRID = ZoneInfo('Europe/Madrid')
REFRESH_TIME = time(6)


def latest_refresh_slot(now):
    scheduled = datetime.combine(now.date(), REFRESH_TIME, tzinfo=MADRID)
    if now < scheduled:
        scheduled -= timedelta(days=1)
    return scheduled


def refresh_if_due(now, path=DEMO_ACTIVITIES):
    manifest = demo_agenda_manifest(path)
    if path.exists() and manifest.exists() and manifest.stat().st_mtime >= latest_refresh_slot(now).timestamp():
        return False

    current = load_activities(path) if path.exists() else file_records('activities')
    fresh, metadata = download_activities(now.date())
    updated = merge_archive(current, fresh, now.date())
    write_catalogue(path, [{key: row.get(key, '') for key in FIELDS} for row in updated])
    atomic_bytes(manifest, (json.dumps(metadata, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    return True


def refresh_database_if_due(now):
    db = configured_database()
    active = active_catalogue(db)
    checked_at = active.get('activities_checked_at')
    if (not active.get('agenda_downloads') or checked_at is None
            or checked_at.replace(tzinfo=timezone.utc) < latest_refresh_slot(now)):
        refresh(db, now.date())


def refresh_loop():
    update = refresh_database_if_due if backend() == 'mongodb' else refresh_if_due
    while True:
        try:
            if update(datetime.now(MADRID)):
                print('Agendas actualizadas para el demostrador.', flush=True)
        except Exception as exc:
            print(f'No se pudieron actualizar las agendas. Se conserva el catálogo anterior: {exc}',
                  file=sys.stderr, flush=True)
            sleep(3600)
        else:
            sleep(60)
