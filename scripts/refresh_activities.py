"""Actualiza las dos agendas de Madrid y publica las actividades en MongoDB."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from zoneinfo import ZoneInfo

from scripts.download_official import DATASETS, download
from scripts.import_madrid_agenda import convert
from scripts.seed_mongodb import write_generation
from src.catalog import load_activities
from src.identity import event_key
from src.storage import active_catalogue, configured_database


def merge_archive(current, fresh, today):
    """Conserva sesiones pasadas y retira sesiones futuras ausentes en la fuente."""
    previous = {event_key(row): row for row in current}
    merged = []
    for row in fresh:
        old = previous.pop(event_key(row), None)
        if old and {**row, 'fecha_actualizacion': old['fecha_actualizacion']} == old:
            row = old
        merged.append(row)
    merged.extend(row for row in previous.values() if row['fecha'] < today.isoformat())
    return merged


def download_activities(today):
    with TemporaryDirectory(prefix='vivetumunicipio-agenda-') as directory:
        staging = Path(directory)
        for source in ('general', 'cultural'):
            download(source, staging)
        output = staging / 'activities.csv'
        convert(staging / DATASETS['general'][1], output, today, 10000,
                staging / DATASETS['cultural'][1])
        metadata = json.loads((staging / 'downloads.json').read_text(encoding='utf-8'))
        return load_activities(output), metadata


def refresh(db, today):
    active = active_catalogue(db)
    generations = active.get('catalogue_generations', {})
    current_generation = generations.get('activities', active['generation'])
    current = [doc['record'] for doc in db.activities.find(
        {'generation': current_generation}, {'_id': 0, 'record': 1}
    ).sort('position', 1)]

    fresh, metadata = download_activities(today)
    updated = merge_archive(current, fresh, today)

    checked_at = datetime.now(timezone.utc)
    if updated == current:
        db.catalogue_state.update_one(
            {'_id': 'active', 'generation': active['generation']},
            {'$set': {'activities_checked_at': checked_at, 'agenda_downloads': metadata}},
        )
        print(f'Agenda sin cambios ({len(updated)} actividades).')
        return
    generation = uuid4().hex
    write_generation(db.activities, generation, updated)
    result = db.catalogue_state.update_one(
        {'_id': 'active', 'generation': active['generation']},
        {'$set': {
            'generation': generation,
            'catalogue_generations': {
                **{kind: active['generation'] for kind in active['counts']},
                **generations,
                'activities': generation,
            },
            'counts.activities': len(updated),
            'published_at': checked_at,
            'activities_checked_at': checked_at,
            'agenda_downloads': metadata,
        }},
    )
    if not result.matched_count:
        raise RuntimeError('Otro proceso publicó una versión durante la descarga. Vuelve a ejecutar la actualización.')
    print(f'Agenda publicada: {len(updated)} actividades.')


if __name__ == '__main__':
    argparse.ArgumentParser(description=__doc__).parse_args()
    refresh(configured_database(), datetime.now(ZoneInfo('Europe/Madrid')).date())
