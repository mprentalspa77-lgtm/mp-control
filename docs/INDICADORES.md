# Indicadores de gestión (para la sección 7 del informe final)

Son **dos indicadores independientes**; no se comparan entre sí. Ambos se ven en la app (se actualizan cada 30 s) y alimentan el
dashboard de Looker Studio (vistas `lk_consumo_mensual` y `lk_reposicion`). Gráficos de barras; no se usan gráficos circulares.

| | Indicador de CONSUMO | Indicador de REPOSICIÓN |
|---|---|---|
| **Dónde está** | Pantalla «Uso de repuestos» (parte superior) | Pantalla «Compras y sugerencias» (parte superior) |
| **Qué mide** | Cuánto se consume de repuestos, en qué repuestos y en qué equipos | Qué tan rápido y cumplidamente llegan los repuestos pedidos |
| **Fórmulas** | Consumo del mes = Σ (cantidad usada × precio unitario) de los usos del mes · Promedio = media de los 3 meses cerrados anteriores · Variación % = (mes − mes anterior) ÷ mes anterior × 100 | Tiempo de reposición (días) = fecha de recepción − fecha del pedido · % dentro del plazo = compras recibidas con tiempo ≤ plazo objetivo ÷ compras recibidas × 100 · Pedidos atrasados = compras aprobadas sin recibir con más días que el plazo objetivo |
| **Fuente** | Tablas `uso_repuestos` y `repuestos` | Tabla `compras` (`fecha_hora`, `fecha_aprobacion`, `fecha_recepcion`) y parámetro `plazo_reposicion_dias` de `config` (7 días) |
| **Periodicidad** | Mensual (consulta en línea) | Mensual (consulta en línea) |
| **Cómo se interpreta** | Una alza sostenida indica más desgaste o más trabajo; si pocos repuestos o equipos concentran el consumo, ahí está el foco | Tiempo medio sobre el plazo o pedidos atrasados indican un proveedor lento o pedidos hechos tarde |
| **Decisión que apoya** | Ajustar el stock mínimo, negociar precio por volumen, revisar los equipos de mayor consumo | Cambiar de proveedor, adelantar pedidos, subir el mínimo del repuesto afectado |
| **Vínculo con la problemática** | Falta de visibilidad del gasto y del consumo de repuestos | Quiebres de stock que detienen mantenciones por no reponer a tiempo |

Para el Operario el consumo se muestra en unidades (no ve precios); para el Jefe, en pesos.
