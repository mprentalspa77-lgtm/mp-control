"""Informe mensual de costos — pantalla en construcción. Responsable: Persona C · Gerencia.
Reemplazar el cuerpo de render() por la pantalla final (ver el prototipo MP_Control_Prototipo_v7.html)."""
from modulos._base import en_construccion

LIVE = False  # True = se refresca sola cada 30 s


def render() -> None:
    en_construccion('Informe mensual de costos', ['Gasto en repuestos por equipo y por repuesto, mantenciones y compras del mes.'], [('rep_gasto_mensual_equipo', 'Gasto mensual por equipo')])
