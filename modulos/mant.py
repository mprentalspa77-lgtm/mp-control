"""Mantenciones — pantalla en construcción. Responsable: Persona A · Taller.
Reemplazar el cuerpo de render() por la pantalla final (ver el prototipo MP_Control_Prototipo_v7.html)."""
from modulos._base import en_construccion

LIVE = False  # True = se refresca sola cada 30 s


def render() -> None:
    en_construccion('Mantenciones', ['Crear, iniciar y terminar órdenes de trabajo (OT).', 'Al terminar, se actualiza el último servicio del equipo.', 'Avisa si falta un repuesto para la OT.'], [('ordenes_trabajo', 'Órdenes de trabajo')])
