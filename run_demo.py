"""Prepara y ejecuta el demostrador local de ViveTuMunicipio."""
import argparse
from getpass import getpass
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parent
LOCAL_MONGODB = 'mongodb://localhost:27017,localhost:27018,localhost:27019/?replicaSet=vivetumunicipio'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8004)
    parser.add_argument('--install', action='store_true', help='Instala e inicia MongoDB para el proyecto')
    parser.add_argument('--aemet', action='store_true', help='Introducir la clave AEMET sin mostrarla')
    args = parser.parse_args()
    if sys.version_info < (3, 10):
        parser.error('Se necesita Python 3.10 o posterior.')
    if not 1 <= args.port <= 65535:
        parser.error('El puerto debe estar entre 1 y 65535.')

    environment = ROOT / '.venv-demo'
    python = environment / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    requirements = ROOT / 'requirements.txt'
    fingerprint = hashlib.sha256(requirements.read_bytes()).hexdigest()
    stamp = environment / '.requirements'
    try:
        if not python.exists():
            print('Preparando el entorno del demostrador…', flush=True)
            venv.create(environment, with_pip=True)
        if not stamp.exists() or stamp.read_text(encoding='utf-8') != fingerprint:
            print('Instalando dependencias del demostrador…', flush=True)
            subprocess.run(
                [str(python), '-m', 'pip', 'install', '-r', str(requirements)], check=True
            )
            stamp.write_text(fingerprint, encoding='utf-8')
        env = dict(os.environ)
        if args.install:
            if not env.get('MONGODB_URI'):
                subprocess.run(['bash', 'scripts/start_mongodb.sh'], cwd=ROOT, check=True)
                env['MONGODB_URI'] = LOCAL_MONGODB
            subprocess.run(
                [str(python), '-B', '-m', 'scripts.seed_mongodb', '--if-empty'],
                cwd=ROOT, env=env, check=True,
            )
        else:
            env.pop('MONGODB_URI', None)
        if args.aemet:
            env['AEMET_API_KEY'] = getpass('Clave AEMET: ').strip()
        env['VTM_REFRESH_DEMO'] = '1'
        return subprocess.call(
            [str(python), '-B', '-u', str(ROOT / 'app.py'), '--port', str(args.port)],
            cwd=ROOT, env=env,
        )
    except KeyboardInterrupt:
        return 130
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f'No se pudo preparar el demostrador: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
