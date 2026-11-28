"""Compras y sugerencias. Arriba: INDICADOR DE REPOSICIÓN (listo). Abajo: órdenes de compra (en construcción, Persona B)."""
from modulos._base import en_construccion
from modulos._indicadores_ui import bloque_reposicion

LIVE = True


def render() -> None:
    bloque_reposicion()
    en_construccion('Órdenes de compra', ['Órdenes Pendiente → Aprobada → Recibida, con proveedor y factura.',
                    'Origen: alerta de mínimo, mantención, canibalización o sugerencia manual.'], [('compras', 'Compras')])
