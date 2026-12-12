"""Código oficial compartido para unir las fuentes de los 21 distritos."""
from .catalog import normalize

NAMES = ['Centro','Arganzuela','Retiro','Salamanca','Chamartín','Tetuán','Chamberí','Fuencarral-El Pardo','Moncloa-Aravaca','Latina','Carabanchel','Usera','Puente de Vallecas','Moratalaz','Ciudad Lineal','Hortaleza','Villaverde','Villa de Vallecas','Vicálvaro','San Blas-Canillejas','Barajas']

def district_code(value):
    value = normalize(value).replace('-', '').replace(' ', '')
    for i, name in enumerate(NAMES, 1):
        if value in (str(i), f'{i:02}', normalize(name).replace('-', '').replace(' ', '')): return f'{i:02}'
    return None

