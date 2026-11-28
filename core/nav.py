"""Menú lateral: las 16 pantallas del prototipo, en sus 4 grupos."""
NAV = [
    ("Taller", [("inicio", "Inicio"), ("contratos", "Salidas y contratos"), ("recepcion", "Recepción de equipos"),
                ("mant", "Mantenciones"), ("proximas", "Próximas mantenciones"), ("flota", "Flota de equipos")]),
    ("Bodega", [("stock", "Stock en vivo"), ("uso", "Uso de repuestos"), ("cani", "Canibalización"), ("alertas", "Alertas de mínimo")]),
    ("Compras", [("compras", "Compras y sugerencias")]),
    ("Gerencia", [("decisiones", "Decisiones pendientes"), ("informe", "Informe mensual de costos"),
                  ("usuarios", "Usuarios y accesos"), ("bitacora", "Bitácora de cambios"), ("exportar", "Exportar a Excel")]),
]
TITULOS = {
    "inicio": "Pulso de la operación", "contratos": "Salidas y contratos", "recepcion": "Recepción de equipos",
    "mant": "Mantenciones", "proximas": "Próximas mantenciones", "flota": "Flota de equipos", "stock": "Stock en vivo",
    "uso": "Uso de repuestos", "cani": "Canibalización", "alertas": "Alertas de mínimo", "compras": "Compras y sugerencias",
    "decisiones": "Decisiones pendientes", "informe": "Informe mensual de costos", "usuarios": "Usuarios y accesos",
    "bitacora": "Bitácora de cambios", "exportar": "Exportar a Excel",
}
SOLO_JEFE = {"decisiones", "informe", "usuarios", "bitacora"}
