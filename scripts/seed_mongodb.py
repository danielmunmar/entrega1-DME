"""Carga los catálogos normalizados y publica una versión completa en MongoDB."""
import argparse
from datetime import datetime, timezone
from uuid import uuid4

from src.storage import LOADERS, configured_database, file_records
from src.territory import validate_demographics


def write_generation(collection, generation, rows):
    collection.create_index([('generation', 1), ('position', 1)], unique=True)
    collection.insert_many([
        {'generation': generation, 'position': position, 'record': row}
        for position, row in enumerate(rows)
    ])


def seed(db):
    records = {kind: file_records(kind) for kind in (*LOADERS, 'demographics', 'boundaries')}
    for kind, rows in records.items():
        if not rows:
            raise ValueError(f'Catálogo vacío: {kind}')
    if len(validate_demographics(records['demographics'])) != 21:
        raise ValueError('La demografía debe cubrir los 21 distritos')
    if len(records['boundaries'][0]['features']) != 21:
        raise ValueError('La geometría debe cubrir los 21 distritos')

    generation = uuid4().hex
    for kind, rows in records.items():
        write_generation(db[kind], generation, rows)
    counts = {kind: len(rows) for kind, rows in records.items()}
    db.catalogue_state.replace_one(
        {'_id': 'active'},
        {'_id': 'active', 'generation': generation, 'counts': counts,
         'published_at': datetime.now(timezone.utc)},
        upsert=True,
    )
    return counts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--if-empty', action='store_true')
    args = parser.parse_args()
    db = configured_database()
    if args.if_empty and db.catalogue_state.find_one({'_id': 'active'}):
        print('Catálogo MongoDB listo.')
    else:
        print(seed(db))
