"""Uso de repuestos. Arriba: INDICADOR DE CONSUMO (listo). Abajo: registro de usos (en construcción, Persona B)."""
from modulos._base import en_construccion
from modulos._indicadores_ui import bloque_consumo

LIVE = True


def render() -> None:
    bloque_consumo()
    en_construccion('Registro de uso de repuestos', ['Registrar el repuesto usado, su cantidad y la OT asociada (usa la función SQL registrar_uso_repuesto).',
                    'Descuenta el stock solo; exige justificación si se usa más de lo planificado en la orden.'], [('uso_repuestos', 'Usos de repuestos')])
