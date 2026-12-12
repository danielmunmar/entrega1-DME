"""Identidad compartida por importadores y recomendaciones."""
import re
import unicodedata

def text_key(value):
    value = unicodedata.normalize("NFKD", str(value or "").casefold())
    value = "".join(c for c in value if not unicodedata.combining(c))
    return " ".join(re.findall(r"[^\W_]+", value))

def event_key(row):
    return (text_key(row.get("nombre")), row.get("fecha"), row.get("hora_inicio"),
            text_key(row.get("centro")))
