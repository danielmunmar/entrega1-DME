"""Acceso a los catálogos de la aplicación."""
import csv
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import timezone
from functools import lru_cache
import json
import os

from .catalog import ROOT, load_activities, load_places, load_workshops

DATA = ROOT / 'data'
DEMO_ACTIVITIES = DATA / 'cache' / 'demo-activities.csv'
LOADERS = {
    'activities': load_activities,
    'places': load_places,
    'workshops': load_workshops,
}
_snapshot = ContextVar('catalogue_snapshot', default=None)


def backend():
    return 'mongodb' if os.getenv('MONGODB_URI') else 'csv'


@lru_cache(maxsize=1)
def database(uri, name):
    from pymongo import MongoClient

    return MongoClient(uri, serverSelectionTimeoutMS=4000, w='majority')[name]


def configured_database():
    return database(os.environ['MONGODB_URI'], os.getenv('MONGODB_DATABASE', 'vivetumunicipio'))


def active_catalogue(db):
    active = db.catalogue_state.find_one({'_id': 'active'})
    if active is None:
        raise RuntimeError('El catálogo MongoDB todavía no está cargado')
    return active


@contextmanager
def catalogue_snapshot():
    if backend() == 'csv':
        yield
        return
    db = configured_database()
    token = _snapshot.set((db, active_catalogue(db)))
    try:
        yield
    finally:
        _snapshot.reset(token)


def file_records(kind):
    if kind == 'demographics':
        path = DATA / 'demographics.csv'
        if not path.exists():
            return []
        with path.open(encoding='utf-8-sig', newline='') as handle:
            return list(csv.DictReader(handle))
    if kind == 'boundaries':
        path = DATA / 'districts.geojson'
        return [json.loads(path.read_text(encoding='utf-8'))] if path.exists() else []
    return LOADERS[kind]()


def records(kind):
    if kind not in (*LOADERS, 'demographics', 'boundaries'):
        raise ValueError('Catálogo desconocido')
    if backend() == 'csv':
        if kind == 'activities' and os.getenv('VTM_REFRESH_DEMO') and DEMO_ACTIVITIES.exists():
            return load_activities(DEMO_ACTIVITIES)
        return file_records(kind)
    snapshot = _snapshot.get()
    if snapshot is None:
        db = configured_database()
        snapshot = db, active_catalogue(db)
    db, active = snapshot
    generation = active.get('catalogue_generations', {}).get(kind, active['generation'])
    return [document['record'] for document in db[kind].find(
        {'generation': generation}, {'_id': 0, 'record': 1}
    ).sort('position', 1)]


def district_boundaries():
    return next(iter(records('boundaries')), None)


def storage_status():
    if backend() == 'csv':
        return {'backend': 'csv'}

    db = configured_database()
    active = active_catalogue(db)
    topology = db.client.admin.command('hello')
    checked_at = active.get('activities_checked_at')
    return {
        'backend': 'mongodb',
        'replica_set': topology.get('setName'),
        'members': len(topology.get('hosts', [])) + len(topology.get('passives', [])),
        'primary_available': bool(topology.get('isWritablePrimary')),
        'counts': active['counts'],
        'activities_checked_at': checked_at.replace(tzinfo=timezone.utc).isoformat() if checked_at else None,
    }


def demo_agenda_manifest(catalogue=DEMO_ACTIVITIES):
    return catalogue.with_suffix('.downloads.json')


def agenda_downloads():
    if backend() == 'mongodb':
        snapshot = _snapshot.get()
        active = snapshot[1] if snapshot is not None else active_catalogue(configured_database())
        return active.get('agenda_downloads', {})
    if os.getenv('VTM_REFRESH_DEMO') and DEMO_ACTIVITIES.exists():
        try:
            return json.loads(demo_agenda_manifest().read_text(encoding='utf-8'))
        except (OSError, ValueError):
            pass
    return {}
