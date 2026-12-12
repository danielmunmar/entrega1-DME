"""Decode source HTML entities without altering legitimate Spanish spelling."""
import html
import re
import unicodedata

ENTITY = re.compile(r"&(?:#[0-9]+|#[xX][0-9a-fA-F]+|[a-zA-Z][a-zA-Z0-9]+);")
LABEL_FIELDS = {"nombre", "direccion", "centro", "municipio", "distrito", "barrio"}

def decode_text(value):
    if not isinstance(value, str):
        return value
    for _ in range(5):
        decoded = ENTITY.sub(lambda match: html.unescape(match.group()), value)
        if decoded == value:
            break
        value = decoded
    return unicodedata.normalize("NFC", value)

def clean_labels(row):
    return {key: decode_text(value) if key in LABEL_FIELDS else value for key, value in row.items()}
