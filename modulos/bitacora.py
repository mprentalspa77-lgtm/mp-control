"""Bitácora de cambios — pantalla en construcción. Responsable: Persona C · Gerencia.
Reemplazar el cuerpo de render() por la pantalla final (ver el prototipo MP_Control_Prototipo_v7.html)."""
from modulos._base import en_construccion

LIVE = False  # True = se refresca sola cada 30 s


def render() -> None:
    en_construccion('Bitácora de cambios', ['Quién hizo qué y cuándo, con filtros por usuario y módulo.'], [('bitacora', 'Últimos movimientos')], orden=('fecha_hora', True))
