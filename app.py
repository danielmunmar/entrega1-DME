#!/usr/bin/env python3
import json
import os
import argparse
from datetime import date
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse, unquote

from src.catalog import normalize, options, municipality_groups
from src.storage import agenda_downloads, backend, catalogue_snapshot, records, storage_status
from src.recommender import recommendation_results
from src.sources import source_inventory, additional_source_inventory
from src import services
from src import walking
from src.planner import build_plan
from src.territory import territory

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"


def application_activities():
    return records('activities')


def application_places():
    return records('places')


def application_workshops():
    return records('workshops')


class Handler(SimpleHTTPRequestHandler):
    def translate_path(self, path):
        clean = unquote(urlparse(path).path).lstrip("/") or "index.html"
        target = (WEB / clean).resolve()
        if not target.is_relative_to(WEB.resolve()):
            return str(WEB / "__not_found__")
        return str(target)

    def json_response(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        try:
            path = urlparse(self.path).path
            if path.startswith('/api/') and path not in ('/api/geocode', '/api/walking-route', '/api/storage'):
                with catalogue_snapshot():
                    return self.route_get()
            return self.route_get()
        except Exception:
            if urlparse(self.path).path.startswith('/api/'):
                return self.json_response({'error':'Datos no disponibles. Comprueba el almacén y vuelve a intentarlo.'},503)
            raise

    def route_get(self):
        parsed = urlparse(self.path)
        if not parsed.path.startswith('/api/'):
            return super().do_GET()
        if parsed.path == '/api/storage':
            return self.json_response(storage_status())
        if parsed.path == '/api/walking-route':
            try:
                q = parse_qs(parsed.query)
                origin = tuple(float(q[k][0]) for k in ('lat','lon'))
                destination = tuple(float(q[k][0]) for k in ('dest_lat','dest_lon'))
                return self.json_response(walking.route(origin, destination))
            except (ValueError, KeyError, TypeError):
                return self.json_response({'error':'Coordenadas no válidas'}, 400)
        if parsed.path == "/api/geocode":
            try:
                return self.json_response(services.geocode(parse_qs(parsed.query).get('q', [''])[0]))
            except ValueError as exc:
                return self.json_response({'error': str(exc)}, 400)
        if parsed.path == "/api/territory":
            try:
                return self.json_response(territory(parse_qs(parsed.query)))
            except ValueError as exc:
                return self.json_response({'error': str(exc)}, 400)
            except Exception:
                return self.json_response({'error': 'Repositorio no disponible. Comprueba la configuración.'}, 503)
        try:
            rows = [r for r in application_activities() if not r["demo"]]
            workshops = application_workshops()
        except Exception:
            return self.json_response({'error':'Catálogo no disponible. Comprueba el almacén de datos.'},503)
        if parsed.path == "/api/sources":
            return self.json_response({"sources": source_inventory(rows, workshops, application_places(), agenda_downloads()),
                                       "additional_sources": additional_source_inventory()})
        if parsed.path == "/api/places":
            municipality = normalize(parse_qs(parsed.query).get("municipio", [""])[0])
            places = [r for r in application_places() if not municipality or normalize(r["municipio"]) == municipality]
            return self.json_response({"places": places, "count": len(places)})
        if parsed.path == "/api/health":
            return self.json_response({"status": "ok", "records": len(rows), "demo": False, "storage": backend()})
        if parsed.path == "/api/options":
            return self.json_response({**options(rows), **municipality_groups(rows, workshops),
                                       "today": date.today().isoformat(), "records": len(rows),
                                       "workshops": len(workshops)})
        if parsed.path == "/api/workshops":
            municipality = normalize(parse_qs(parsed.query).get("municipio", [""])[0])
            result = [r for r in workshops if not municipality or normalize(r["municipio"]) == municipality]
            return self.json_response({"workshops": result, "count": len(result),
                                       "latest_year": max((int(r["anio"]) for r in result), default=None),
                                       "note": "La fuente oficial publica la oferta anual, pero no las fechas, horarios ni lugares de las sesiones. Confirma la disponibilidad actual con tu ayuntamiento."})
        if parsed.path == "/api/activities":
            query = parse_qs(parsed.query)
            municipality = query.get("municipio", [""])[0].lower()
            result = [r for r in rows if not municipality or r["municipio"].lower() == municipality]
            return self.json_response({"activities": result, "count": len(result)})
        return super().do_GET()

    def do_POST(self):
        path = urlparse(self.path).path
        if path not in ('/api/weekly-plan', '/api/recommendations'):
            return self.route_post()
        try:
            with catalogue_snapshot():
                return self.route_post()
        except Exception:
            return self.json_response({'error': 'Repositorio no disponible. Comprueba la configuración.'}, 503)

    def route_post(self):
        if urlparse(self.path).path == '/api/weekly-plan':
            try:
                length = int(self.headers.get('Content-Length', 0))
                if not 0 < length <= 16384: return self.json_response({'error': 'Tamaño no válido'}, 413)
                body = json.loads(self.rfile.read(length))
                if not isinstance(body, dict): raise ValueError('Se requiere un objeto JSON')
                # Validar antes de consultar servicios externos.
                build_plan([], [], body, {}, {})
                rows, places = application_activities(), application_places()
                routing = walking.walking_distances(rows, places, body) if body.get('modo_distancia') == 'walking' else None
                return self.json_response(build_plan(rows, places, body, services.weather(), services.air_quality(), services.alerts(), routing))
            except (ValueError, TypeError) as exc:
                return self.json_response({'error': str(exc)}, 400)
            except Exception:
                return self.json_response({'error': 'No se pudo elaborar el plan. Comprueba dependencias y almacenamiento.'}, 503)
        if urlparse(self.path).path != "/api/recommendations":
            return self.json_response({"error": "Ruta no encontrada"}, 404)
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 <= length <= 16384:
                return self.json_response({"error": "Petición demasiado grande"}, 413)
            body = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(body, dict):
                raise ValueError("Se requiere un objeto JSON")
            if not isinstance(body.get("municipio"), str) or not body["municipio"].strip() or not isinstance(body.get("intereses"), list) or not body["intereses"] or not all(isinstance(x, str) for x in body["intereses"]):
                return self.json_response({"error": "Municipio e intereses son obligatorios"}, 400)
            if body.get("momento", "cualquiera") not in {"manana", "tarde", "cualquiera"}:
                raise ValueError("Horario no válido")
            if not isinstance(body.get("solo_accesibles", False), bool):
                raise ValueError("Accesibilidad debe ser un booleano")
            if not isinstance(body.get("solo_gratuitas", False), bool):
                raise ValueError("Solo gratuitas debe ser un booleano")
            if type(body.get('solo_sin_escalones',False)) is not bool:
                raise ValueError('El filtro de entrada sin escalones debe ser un booleano')
            days = body.get("dias")
            if days is not None and (not isinstance(days, list) or not all(type(d) is int and 0 <= d <= 6 for d in days)):
                raise ValueError("Días no válidos")
            start = date.fromisoformat(body["semana_inicio"]) if body.get("semana_inicio") else date.today()
            if start < date.today():
                raise ValueError("El inicio del plan no puede estar en el pasado")
            limit = body.get("limite", 3)
            if type(limit) is not int or not 1 <= limit <= 3:
                raise ValueError("El límite debe ser un entero entre 1 y 3")
            activities = application_activities()
            workshops = application_workshops()
            groups = municipality_groups(activities, workshops)
            municipality = normalize(body["municipio"])
            if municipality in {normalize(m) for m in groups["municipios_solo_anuales"]}:
                annual = [w for w in workshops if normalize(w["municipio"]) == municipality]
                return self.json_response({"mode": "annual", "recommendations": [], "count": 0,
                    "additional_matches": [], "additional_count": 0, "demo": False,
                    "semana_inicio": start.isoformat(), "workshops": annual,
                    "note": "Solo hay información anual. La fuente no publica fechas, horarios ni lugares de las sesiones. Confirma la disponibilidad actual con tu ayuntamiento."})
            if municipality not in {normalize(m) for m in groups["municipios_con_eventos"]}:
                raise ValueError("No hay información oficial para ese municipio")
            result, additional = recommendation_results(
                activities, body["municipio"], body["intereses"],
                body.get("momento", "cualquiera"), limit,
                bool(body.get("solo_accesibles", False)),
                start_date=start, days=days, free_only=body.get("solo_gratuitas", False),
                audience=body.get('publico','todos'),
                step_free_only=body.get('solo_sin_escalones',False),
            )
            return self.json_response({"additional_matches": additional, "additional_count": len(additional), "recommendations": result, "count": len(result), "demo": False, "semana_inicio": start.isoformat()})
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            return self.json_response({"error": f"Petición no válida: {exc}"}, 400)
        except Exception:
            return self.json_response({"error":"Catálogo no disponible. Comprueba el almacén de datos."},503)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ViveTuMunicipio local")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    address = (args.host, args.port)
    with ThreadingHTTPServer(address, Handler) as server:
        if os.getenv('VTM_REFRESH_DEMO'):
            from threading import Thread
            from scripts.refresh_demo import refresh_loop

            Thread(target=refresh_loop, daemon=True, name='agenda-refresh').start()
        print(f"ViveTuMunicipio disponible en http://{address[0]}:{server.server_port}", flush=True)
        server.serve_forever()
