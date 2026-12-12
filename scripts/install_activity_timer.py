"""Instala la actualización diaria de actividades en el systemd del usuario."""
from pathlib import Path
import os
import subprocess
import sys

from scripts.download_official import atomic_bytes
from src.catalog import ROOT

NAME = 'vivetumunicipio-activities'
MONGO_URI = 'mongodb://localhost:27017,localhost:27018,localhost:27019/?replicaSet=vivetumunicipio'


def systemd_quote(value):
    escaped = str(value).replace('\\', '\\\\').replace('"', '\\"').replace('%', '%%')
    return f'"{escaped}"'


def install():
    config = Path(os.getenv('XDG_CONFIG_HOME') or Path.home() / '.config')
    units = config / 'systemd' / 'user'
    units.mkdir(parents=True, exist_ok=True)
    working_directory = str(ROOT).replace('%', '%%')
    service = f"""[Unit]
Description=Actualizar las agendas de ViveTuMunicipio

[Service]
Type=oneshot
WorkingDirectory={working_directory}
Environment="MONGODB_URI={MONGO_URI}"
ExecStartPre=/usr/bin/bash scripts/start_mongodb.sh
ExecStart=:{systemd_quote(sys.executable)} -B -u -m scripts.refresh_activities
TimeoutStartSec=5min
"""
    timer = f"""[Unit]
Description=Actualización diaria de las agendas de ViveTuMunicipio

[Timer]
OnCalendar=*-*-* 06:00:00 Europe/Madrid
Persistent=true

[Install]
WantedBy=timers.target
"""
    for extension, content in [('service', service), ('timer', timer)]:
        atomic_bytes(units / f'{NAME}.{extension}', content.encode())
    subprocess.run(['systemctl', '--user', 'daemon-reload'], check=True)
    subprocess.run(['systemctl', '--user', 'enable', '--now', f'{NAME}.timer'], check=True)


if __name__ == '__main__':
    install()
