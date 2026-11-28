"""Decisiones pendientes — pantalla en construcción. Responsable: Persona C · Gerencia.
Reemplazar el cuerpo de render() por la pantalla final (ver el prototipo MP_Control_Prototipo_v7.html)."""
from modulos._base import en_construccion

LIVE = True  # True = se refresca sola cada 30 s


def render() -> None:
    en_construccion('Decisiones pendientes', ['Todo lo que espera una decisión del jefe: devoluciones sin registrar, compras por aprobar, equipos en revisión, ajustes de inventario.'], [])
