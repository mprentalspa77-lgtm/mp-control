"""Canibalización — pantalla en construcción. Responsable: Persona B · Bodega.
Reemplazar el cuerpo de render() por la pantalla final (ver el prototipo MP_Control_Prototipo_v7.html)."""
from modulos._base import en_construccion

LIVE = False  # True = se refresca sola cada 30 s


def render() -> None:
    en_construccion('Canibalización', ['Registrar la pieza que se retira de un equipo para otro.', 'El donante queda «Desmantelado» y se genera la compra de reposición.'], [('canibalizaciones', 'Canibalizaciones')])
