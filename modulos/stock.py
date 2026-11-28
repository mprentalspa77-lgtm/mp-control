"""Stock en vivo — pantalla en construcción. Responsable: Persona B · Bodega.
Reemplazar el cuerpo de render() por la pantalla final (ver el prototipo MP_Control_Prototipo_v7.html)."""
from modulos._base import en_construccion

LIVE = True  # True = se refresca sola cada 30 s


def render() -> None:
    en_construccion('Stock en vivo', ['Stock actual contra mínimo de cada repuesto, con barra de color.', 'Se actualiza solo cada 30 s (cuando bodega registra un uso).', 'Stock proyectado con mantenciones y compras en camino.'], [('repuestos', 'Repuestos')])
