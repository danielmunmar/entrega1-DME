import json
from pathlib import Path

"""Estados calculados a partir de los registros que usa la aplicación."""
GENERAL = "https://datos.madrid.es/dataset/300107-0-agenda-actividades-eventos"
CULTURE = "https://datos.madrid.es/dataset/206974-0-agenda-eventos-culturales-100"
CENTRES = "https://datos.madrid.es/dataset/200337-0-centros-mayores"
REGIONAL = "https://datos.comunidad.madrid/dataset/talleres_envejecimiento_activo"

def source_inventory(activities, workshops, places, refreshed_agendas=None):
    used = {p.get("dataset") for r in activities if not r["demo"] for p in r["provenance"]}
    used.update(r.get("url_fuente") for r in workshops)
    used.update(r.get("dataset_fuente") for r in places)
    city = "Ayuntamiento de Madrid"
    cleaning = city + " · Dirección General de Servicios de Limpieza y Residuos"
    agenda = city + " · Dirección General de Atención a la Ciudadanía"
    definitions = [
        ("https://datos.madrid.es/dataset/200637-0-areas-mayores", "Áreas de actividades para mayores", cleaning, "Madrid capital", "Lugares de ejercicio al aire libre; sin sesiones organizadas"),
        ("https://datos.madrid.es/dataset/300395-0-mobiliario-urbano-mayores", "Juegos y equipamiento en áreas de mayores", cleaning, "Madrid capital", "Equipamiento permanente; no son eventos"),
        (REGIONAL, "Talleres de envejecimiento activo", "Comunidad de Madrid · Dirección General de Atención al Mayor y a la Dependencia", "Municipios de la Comunidad de Madrid incluidos en la fuente", "Oferta anual de talleres, sin fechas, horarios ni lugares de sesiones"),
        ("https://datos.madrid.es/dataset/300390-0-areas-deportivas", "Áreas de actividades deportivas", cleaning, "Madrid capital", "Instalaciones permanentes; no son actividades organizadas"),
        (CULTURE, "Actividades culturales y de ocio en los próximos 100 días", agenda, "Madrid capital", "Actividades para el plan semanal con fecha, hora y posible interés para mayores"),
        (GENERAL, "Agenda de actividades y eventos", agenda, "Madrid capital", "Actividades para el plan semanal con fecha, hora y posible interés para mayores"),
        (CENTRES, "Centros municipales de mayores", city + " · Dirección General de Mayores y Prevención de la Soledad No Deseada", "Madrid capital", "Lugares, servicios y contacto; separados del plan semanal"),
    ]
    try:
        manifest = json.loads((Path(__file__).resolve().parents[1] / "data" / "downloads.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        manifest = {}
    metadata = {v.get("dataset"): v for v in manifest.values() if isinstance(v, dict)} if isinstance(manifest, dict) else {}
    for entry in (refreshed_agendas or {}).values():
        if entry.get("dataset") in (GENERAL, CULTURE):
            metadata[entry["dataset"]] = entry
    years = [int(w["anio"]) for w in workshops if str(w.get("anio", "")).isdigit()]
    return [dict(descargado_el=metadata.get(url, {}).get("downloaded_at"),
                 actualizado_en_origen=metadata.get(url, {}).get("source_modified"),
                 anio_oferta=max(years, default=None) if url == REGIONAL else None, url=url, nombre=name, organismo=body, cobertura=coverage, papel=role,
                 estado="integrated" if url in used else "planned")
            for url, name, body, coverage, role in definitions]


def additional_source_inventory():
    """Fuentes de la vista semanal y territorial, con su relación con la propuesta."""
    base = Path(__file__).resolve().parents[1] / 'data'
    rows = [
        ('Padrón municipal: población de 65 años o más', 'Ayuntamiento de Madrid', 'Madrid, 21 distritos',
         'Denominador de las tasas de oferta por población mayor.', 'https://datos.madrid.es/dataset/200076-0-padron', 'demographics.csv', 'Incluida en la propuesta'),
        ('Personas mayores que viven solas', 'Ayuntamiento de Madrid', 'Madrid, 21 distritos',
         'Recuentos para el indicador de mayores solos y el índice de necesidad.', 'https://datos.madrid.es/dataset/300431-0-personas-viven-solas', 'demographics.csv', 'Incluida en la propuesta'),
        ('Límites de los distritos', 'Geoportal del Ayuntamiento de Madrid', 'Madrid, 21 distritos',
         'Contornos del mapa territorial, transformados de KML a GeoJSON.', 'https://datos.madrid.es/dataset/300497-0-distritos', 'districts.geojson', 'Incluida en la propuesta'),
        ('AEMET: previsión meteorológica', 'Agencia Estatal de Meteorología', 'Previsión municipal de Madrid, 28079',
         'Lluvia y temperatura para comprobar actividades al aire libre. Requiere clave; se consulta al generar el plan.', 'https://opendata.aemet.es/centrodedescargas/inicio', None, 'Incluida en la propuesta'),
        ('AEMET: avisos Meteoalerta', 'Agencia Estatal de Meteorología', 'Avisos oficiales aplicables a la zona y hora de la actividad',
         'Avisos meteorológicos CAP. Se distinguen de los umbrales propios de la aplicación.', 'https://opendata.aemet.es/centrodedescargas/inicio', None, 'Incluida en la propuesta'),
        ('Calidad del aire en tiempo real', 'Ayuntamiento de Madrid', 'Red municipal de estaciones',
         'Mediciones recientes para hoy; no son una previsión para toda la semana.', 'https://datos.madrid.es/dataset/212531-0-calidad-aire-tiempo-real', None, 'Incluida en la propuesta'),
        ('Photon: búsqueda de direcciones', 'Photon / komoot, con datos de OpenStreetMap', 'Búsquedas limitadas a Madrid',
         'Convierte una dirección en coincidencias seleccionables. La consulta se envía al servicio; confirma siempre la dirección.', 'https://photon.komoot.io/', None, 'Proveedor añadido para el geocodificador previsto en la propuesta'),
        ('OpenStreetMap: mapa de calles', 'OpenStreetMap contributors / OpenStreetMap Foundation', 'Callejero del mapa del plan',
         'Mapa base con calles y nombres. Requiere Internet. © OpenStreetMap contributors.', 'https://www.openstreetmap.org/copyright', None, 'Fuente adicional para el mapa'),
        ('Google Maps: transporte público', 'Google Maps', 'Itinerarios consultados en el servicio externo',
         'Abre origen y destino en transporte público. La fecha y hora de la actividad se muestran junto al enlace; se eligen en Google Maps con «Llegar a». La aplicación no calcula horarios de autobús o metro.', 'https://developers.google.com/maps/documentation/urls/get-started', None, 'Servicio externo adicional para consultar transporte público'),
        ('OSRM / FOSSGIS: recorridos a pie', 'FOSSGIS / OSRM, con datos de OpenStreetMap', 'Red peatonal de Madrid',
         'Calcula distancia, duración orientativa y trazado a pie. Se envían coordenadas; no garantiza acceso sin escalones. No calcula transporte público.', 'https://routing.openstreetmap.de/', None, 'Servicio adicional para los recorridos a pie'),
    ]
    return [dict(nombre=name,organismo=owner,cobertura=scope,papel=role,url=url,
                 estado=('integrated' if (base/file).exists() else 'planned') if file else 'service',
                 relacion_propuesta=relation)
            for name,owner,scope,role,url,file,relation in rows]
