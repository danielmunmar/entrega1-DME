#!/usr/bin/env python3
"""Descarga la distribución CSV más reciente declarada en los metadatos oficiales."""
import argparse
import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlparse
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DATASETS = {
    "general": ("300107-0-agenda-actividades-eventos", "madrid_agenda_raw.csv"),
    "cultural": ("206974-0-agenda-eventos-culturales-100", "madrid_cultural_raw.csv"),
    "centres": ("200337-0-centros-mayores", "senior_centres_raw.csv"),
    "areas": ("200637-0-areas-mayores", "senior_areas_raw.csv"),
    "equipment": ("300395-0-mobiliario-urbano-mayores", "senior_equipment_raw.csv"),
    "sports": ("300390-0-areas-deportivas", "sports_areas_raw.csv"),
}
NS = {"d": "http://www.w3.org/ns/dcat#", "t": "http://purl.org/dc/terms/"}
RESOURCE = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}resource"

def atomic_bytes(path, content):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(content)
        os.replace(temporary, path)
    finally:
        if temporary and temporary.exists(): temporary.unlink()

def download(key, data=ROOT / "data"):
    dataset, filename = DATASETS[key]
    source = "https://datos.madrid.es/dataset/" + dataset
    with urlopen(source + ".rdf", timeout=45) as response:
        metadata = ET.fromstring(response.read())
    distributions = [d for d in metadata.findall(".//d:Distribution", NS)
                     if d.find("t:format", NS) is not None and
                     d.find("t:format", NS).get(RESOURCE, "").endswith("/CSV")]
    if not distributions: raise ValueError(f"No hay CSV oficial: {source}")
    latest = max(distributions, key=lambda d: d.findtext("t:modified", "", NS) or d.findtext("t:issued", "", NS))
    url = latest.find("d:accessURL", NS).get(RESOURCE)
    if urlparse(url).hostname != "datos.madrid.es": raise ValueError("Distribución fuera del portal oficial")
    with urlopen(url, timeout=45) as response:
        content = response.read()
        final_url = response.url
    if not content or b";" not in content.splitlines()[0] or len(content.splitlines()) < 2:
        raise ValueError("Descarga vacía o no válida; se conserva el archivo anterior")
    data.mkdir(exist_ok=True)
    atomic_bytes(data / filename, content)
    manifest_path = data / "downloads.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    manifest[filename] = dict(dataset=source, download_url=final_url,
        description=latest.findtext("t:description", "", NS),
        source_modified=latest.findtext("t:modified", "", NS),
        downloaded_at=datetime.now(timezone.utc).isoformat(), sha256=hashlib.sha256(content).hexdigest())
    atomic_bytes(manifest_path, (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode())
    print(filename, len(content), "bytes", manifest[filename]["description"])

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("datasets", nargs="+", choices=DATASETS)
    args = parser.parse_args()
    for key in args.datasets: download(key)
