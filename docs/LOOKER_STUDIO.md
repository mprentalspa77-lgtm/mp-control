# Dashboard en Looker Studio (antes Data Studio) — plano de construcción

Looker Studio es **solo el tablero de gráficos** para gerencia. La app que usa el socio es Streamlit. Los datos salen **directo de Supabase** (no pasan por Excel ni por la app).
Looker Studio se arma en el editor web de Google, con la cuenta de la empresa: este documento deja todo definido para construirlo sin dudas (aprox. 2 horas).

## 1. Preparar los datos (una sola vez)
1. En Supabase → SQL Editor ejecuta, en orden: `mp_control_cambios_hito3c.sql` y `mp_control_looker.sql` (este crea las vistas `lk_*` y el usuario de solo lectura `looker_ro`).
2. Ponle contraseña (no la subas a GitHub): `alter role looker_ro with login password 'UNA-CLAVE-LARGA';`
3. Supabase → **Connect → Session pooler**: anota host, puerto y usuario (formato `looker_ro.<id-del-proyecto>`).
4. lookerstudio.google.com → **Crear → Fuente de datos → PostgreSQL**: host, puerto, base `postgres`, usuario y contraseña; activa SSL.
5. Agrega estas 11 vistas como fuentes: `lk_kpis`, `lk_flota`, `lk_stock`, `lk_consumo_mensual`, `lk_reposicion`, `lk_ordenes_trabajo`, `lk_contratos`, `lk_recepciones`, `lk_clima`, `lk_actividad` (y opcional `lk_trazabilidad_horometro`).
6. En cada fuente: **Actualización de datos = la más baja disponible** (Looker usa su propio caché y no se actualiza cada 30 s: los 30 s son de la app). Revisa que los campos de fecha estén como *Fecha* y los de dinero como *Moneda (CLP)*.

Las vistas ya traen nombres claros y los cálculos hechos (estado de mantención, stock proyectado, días sin registro, tiempo de reposición…): no hace falta crear campos calculados para lo básico.

## 2. Reglas de diseño (para que se vea profesional y se entienda a la primera)
| Tema | Regla |
|---|---|
| Gráficos permitidos | Barras horizontales (rankings), columnas (meses), líneas (tendencias), bullet (valor contra meta), tablas con formato condicional, tarjetas. **Sin gráficos circulares ni de dona.** |
| Una idea por gráfico | Cada gráfico lleva un título que dice qué se ve y para qué sirve (ej. «Repuestos que más se consumen · últimos 90 días»). |
| Colores | Fondo `#F5F7FB`, texto y color principal `#12214A` (azul marino), acento `#D9B26A` (dorado). Series: `#12214A`, `#3B63C4`, `#D9B26A`, `#8794B8`. **Semáforo solo para estados:** verde `#2E9E6B`, ámbar `#E0A100`, rojo `#D64545`. Máximo 4 colores por gráfico. |
| Tipografía | Manrope (o Roboto). Títulos 16 pt en negrita, ejes y etiquetas 11–12 pt, números de tarjeta 28–32 pt. |
| Ordenar | Rankings de mayor a menor; meses en orden cronológico. Máximo 10 barras (el resto en tabla). |
| Números | Pesos con separador de miles (`$ 1.234.567`); horas con sufijo «h»; porcentajes sin decimales. Eje en cero. Sin 3D, sin sombras. |
| Alineación | Cuadrícula de 12 columnas, mismos márgenes, tarjetas de la misma altura, 1 fila de tarjetas + 2 filas de gráficos por página. |
| Interpretación | Debajo del título, una línea gris con el criterio (ej. «Rojo = el servicio ya venció»). |

## 3. Menú y páginas
En **Archivo → Configuración del informe → Diseño → Navegación: izquierda** (menú lateral). Siete páginas, en este orden:

### 1 · Resumen ejecutivo (fuente `lk_kpis`)
- Fila de 6 tarjetas: **En arriendo** · **Sin registro** (rojo si > 0) · **Servicio vencido** (`equipos_con_servicio_vencido`) · **Repuestos bajo mínimo** · **Pedidos atrasados** · **Consumo del mes** (con comparación contra `consumo_mes_anterior_clp`).
- Barras horizontales «Equipos por estado» (fuente `lk_flota`: dimensión `estado_actual`, métrica Record Count).
- Tarjeta de clima: `clima_temp_max_hoy` y `clima_condicion_hoy` + línea de temperatura de los próximos 7 días (`lk_clima`).
- Tabla «Qué requiere atención» (`lk_flota`, filtro `estado_mantencion` ∈ TOCA AHORA / SOBRE EL LÍMITE, ordenada por `horas_para_servicio`, 5 filas).
- Pie: «Actualizado: » + campo `actualizado`.

### 2 · Flota
- Tabla: `equipo`, `estado_actual`, `cliente`, `horometro_estimado_h`, `horas_para_servicio`, `estado_mantencion` (formato condicional: AL DÍA verde, PRÓXIMA ámbar, TOCA AHORA / SOBRE EL LÍMITE rojo).
- Barras horizontales «Horas para el próximo servicio» por equipo (valores negativos = servicio vencido, en rojo).
- Barras «Días sin registro» (`dias_sin_registro` > 0) y tarjeta `monto_potencial_clp`.
- Controles: lista desplegable de `estado_actual` y de `categoria`.

### 3 · Mantenciones (fuente `lk_ordenes_trabajo`)
- Columnas apiladas «Órdenes por mes» (dimensión `mes`, desglose `estado`, métrica Record Count).
- Barras «Órdenes por tipo de trabajo».
- Tabla «Órdenes abiertas» (`estado` ≠ Completada) con la columna `atrasada` resaltada en rojo.
- Tarjetas: órdenes abiertas, órdenes atrasadas, días promedio en taller (`dias_en_taller`).

### 4 · Repuestos y consumo (fuentes `lk_stock` y `lk_consumo_mensual`)
- **Bullet** «Stock contra mínimo» (métrica `stock_actual`, objetivo `stock_minimo`, dimensión `repuesto`).
- Tabla «Stock proyectado»: `stock_actual`, `consumo_programado`, `en_camino`, `stock_proyectado`, `sugerido_pedir`, `estado_stock` (URGENTE rojo, BAJO MÍNIMO ámbar, AL DÍA verde).
- **Indicador de consumo:** columnas «Consumo por mes» (`mes`, métrica `costo_clp`), barras «Repuestos que más se consumen» y «Equipos que más consumen» (últimos 90 días: filtro de fecha).

### 5 · Compras y reposición (fuente `lk_reposicion`)
- **Indicador de reposición:** tarjetas «Días medio de reposición» y «% recibidas dentro del plazo» (`lk_kpis`).
- Barras horizontales «Tiempo de reposición por repuesto» (promedio de `dias_reposicion`) con línea de referencia en `plazo_objetivo_dias`.
- Columnas «Compras por mes» (`mes_pedido`, `monto_clp`) y barras «Compras por origen».
- Tabla «Pedidos atrasados» (`atrasada` = verdadero): repuesto, proveedor, días esperando.

### 6 · Contratos y horómetro (fuente `lk_contratos`)
- Tabla de contratos con `estado_operativo` (Vencido rojo, Por vencer ámbar) y `dias_atraso`.
- Barras «Horas de uso por equipo» (`horas_uso`): con cuántas horas salió y volvió cada equipo.
- Columnas «Salidas por mes» (`mes_salida`).

### 7 · Clima y actividad (fuentes `lk_clima`, `lk_actividad`, `lk_recepciones`)
- Líneas «Temperatura máxima y mínima» (`temp_max`, `temp_min`, por `fecha`; los 7 días futuros son pronóstico: `es_pronostico`).
- Columnas «Precipitación (mm)».
- Columnas apiladas «Movimientos de la app por día y módulo» (`lk_actividad`): muestra si el equipo está usando el sistema.
- Barras «Demora entre la llegada y el registro de un equipo (horas)» (`lk_recepciones.demora_horas`): mide el problema de las devoluciones sin registrar.

## 4. Valor agregado
- **Envío programado:** Compartir → *Programar envío* → PDF del resumen cada lunes por correo a Juan.
- **Filtro de período** (control de fecha) y **filtro de cliente / equipo** arriba de cada página, aplicados a todo el informe.
- **Botón «Abrir MP Control»** (enlace a la app de Streamlit) en el encabezado.
- **Vista móvil:** en Diseño activa la versión «ajustar al ancho»; las tarjetas se apilan en el teléfono.

## 5. Clima en el dashboard
Looker Studio no puede consultar APIs de clima. Por eso la app guarda el clima (7 días atrás y 7 adelante, de Open-Meteo, gratis) en la tabla `clima_diario` de Supabase **una vez por hora mientras alguien usa la app**, y la vista `lk_clima` lo expone. Si nadie abre la app por un tiempo, el clima del dashboard queda con el último dato guardado.

## 6. Lista de control antes de entregar
- [ ] Ningún gráfico circular o de dona. Todos los gráficos tienen título claro y una línea explicativa.
- [ ] Máximo 4 colores por gráfico y el semáforo usado solo para estados.
- [ ] Rankings ordenados de mayor a menor; meses en orden cronológico; ejes con unidades (CLP, h, días).
- [ ] Mismo alto en las tarjetas y mismos márgenes en las 7 páginas; el menú lateral funciona.
- [ ] Números con separador de miles; sin decimales innecesarios.
- [ ] Se probó en el teléfono y en el computador.
- [ ] El enlace se comparte «solo ver»; la contraseña de `looker_ro` no está en GitHub ni en el informe.
- [ ] Capturas de cada página para el informe final (sección 8, «Dashboard de gestión»).
