from datetime import date, datetime, timedelta
from .catalog import normalize, as_bool
from .identity import event_key
from .accessibility import step_free_access


def moment(hour: str) -> str:
    try:
        return "manana" if int(hour.split(":", 1)[0]) < 14 else "tarde"
    except (ValueError, AttributeError):
        return "cualquiera"


def freshness_points(raw_date: str, today: date | None = None) -> int:
    today = today or date.today()
    try:
        age = (today - datetime.strptime(raw_date, "%Y-%m-%d").date()).days
    except (ValueError, TypeError):
        return 0
    return 10 if 0 <= age <= 60 else 5 if 60 < age <= 365 else 0


def score(row: dict, municipality: str, interests: set[str], preferred_moment: str) -> tuple[int, list[str]]:
    reasons, points = [], 0
    activity_interests = {normalize(x) for x in row["intereses_lista"]}
    matches = interests & activity_interests
    if matches:
        points += min(45, 25 + 10 * (len(matches) - 1))
        reasons.append("coincide con " + ", ".join(sorted(matches)))
    if normalize(row["municipio"]) == municipality:
        points += 25
        reasons.append("se realiza en tu municipio")
    if preferred_moment == "cualquiera" or moment(row["hora_inicio"]) == preferred_moment:
        points += 15
        reasons.append("encaja con tu horario")
    fresh = freshness_points(row["fecha_actualizacion"])
    if row["requiere_confirmacion_bool"]:
        fresh //= 2
    points += fresh
    if row["accesible"]:
        points += 5
        reasons.append("indica accesibilidad")
    return min(points, 100), reasons


def matching_activities(rows: list[dict], municipality: str, interests: list[str], preferred_moment: str = "cualquiera", limit: int = 3, accessible_only: bool = False, *, start_date: date | None = None, days: list[int] | None = None, today: date | None = None, include_demo: bool = False, free_only: bool = False, audience: str = 'todos', step_free_only: bool = False) -> list[dict]:
    today = today or date.today()
    start_date = start_date or today
    if limit < 1:
        return []
    municipality_key = normalize(municipality)
    interest_keys = {normalize(x) for x in interests}
    ranked = []
    if audience not in ('todos','mayores','general','no_especificado'): raise ValueError('Público no válido')
    seen = set()
    for row in rows:
        if audience != 'todos' and row.get('publico_objetivo') != audience:
            continue
        if row["demo"] and not include_demo:
            continue
        try:
            event_date = date.fromisoformat(row["fecha"])
            datetime.strptime(row["hora_inicio"], "%H:%M")
        except (ValueError, TypeError, KeyError):
            continue
        if not max(today, start_date) <= event_date < start_date + timedelta(days=7):
            continue
        if days is not None and event_date.weekday() not in days:
            continue
        if normalize(row["municipio"]) != municipality_key:
            continue
        if not interest_keys.intersection(normalize(x) for x in row["intereses_lista"]):
            continue
        if preferred_moment != "cualquiera" and moment(row["hora_inicio"]) != preferred_moment:
            continue
        if free_only and not as_bool(row.get("gratuito", "")):
            continue
        key = event_key(row)
        if key in seen:
            continue
        seen.add(key)
        if accessible_only and not row["accesible"]:
            continue
        if step_free_only and not step_free_access(row)['confirmed']:
            continue
        points, reasons = score(row, municipality_key, interest_keys, preferred_moment)
        if points:
            item = dict(row)
            item.update(score=points, reasons=reasons)
            ranked.append(item)
    ranked.sort(key=lambda x: (x.get('publico_objetivo') != 'mayores', -x["score"], x["fecha"], x["hora_inicio"]))

    return ranked


def recommend(rows, municipality, interests, preferred_moment="cualquiera", limit=3,
              accessible_only=False, **filters):
    ranked = matching_activities(rows, municipality, interests, preferred_moment,
                                 limit, accessible_only, **filters)
    limit = min(3, limit)
    # Evita que el plan sea monótono cuando existen alternativas razonables.
    selected, seen_categories = [], set()
    for item in ranked:
        if compatible(item, selected) and (item["categoria"] not in seen_categories or len(selected) >= max(1, limit - 1)):
            selected.append(item)
            seen_categories.add(item["categoria"])
        if len(selected) == limit:
            break
    if len(selected) < limit:
        for item in ranked:
            if item not in selected and compatible(item, selected):
                selected.append(item)
            if len(selected) == limit:
                break
    return sorted(selected, key=lambda x: (x["fecha"], x["hora_inicio"]))


def recommendation_results(rows, municipality, interests, preferred_moment="cualquiera",
                           limit=3, accessible_only=False, **filters):
    matches = matching_activities(rows, municipality, interests, preferred_moment,
                                  limit, accessible_only, **filters)
    selected = recommend(matches, municipality, interests, preferred_moment,
                         limit, accessible_only, **filters)
    keys = {event_key(row) for row in selected}
    return selected, [row for row in matches if event_key(row) not in keys]


def compatible(item: dict, selected: list[dict]) -> bool:
    """Sin fin publicado, reservamos el día completo sin inventar una duración."""
    for other in selected:
        if item["fecha"] != other["fecha"]:
            continue
        if not item.get("hora_fin") or not other.get("hora_fin"):
            return False
        try:
            start, end, other_start, other_end = [datetime.strptime(x, "%H:%M") for x in
                (item["hora_inicio"], item["hora_fin"], other["hora_inicio"], other["hora_fin"])]
        except ValueError:
            return False
        if end <= start or other_end <= other_start:
            return False
        # Margen prudente entre centros; no representa un tiempo de viaje calculado.
        margin = timedelta(minutes=60) if item["centro"] != other["centro"] else timedelta()
        if start < other_end + margin and other_start < end + margin:
            return False
    return True
