"""Alertas de mínimo — pantalla en construcción. Responsable: Persona B · Bodega.
Reemplazar el cuerpo de render() por la pantalla final (ver el prototipo MP_Control_Prototipo_v7.html)."""
from modulos._base import en_construccion

LIVE = True  # True = se refresca sola cada 30 s


def render() -> None:
    en_construccion('Alertas de mínimo', ['Repuestos que quedarán bajo su mínimo, con la cantidad sugerida a comprar.'], [('repuestos', 'Repuestos')])
