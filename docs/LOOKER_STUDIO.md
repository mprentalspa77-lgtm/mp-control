# Tablero en Looker Studio (Data Studio) — 3 páginas con UNA sola fuente de datos

Por qué una sola fuente: antes había que conectar 6 tablas por separado, y cada una abre su propia conexión con la base de datos (y su propia contraseña guardada).
Ahora **todo sale de una vista única, `lk_tablero`**: se conecta una vez, se mantiene una sola contraseña y hay menos conexiones simultáneas.

## 1. Conectar (una sola vez)
1. Supabase → SQL Editor, en este orden: `mp_control_cambios_hito3c.sql` (si aún no), `mp_control_looker.sql` y **`mp_control_looker_global.sql`**.
   El último crea `lk_tablero`, deja al usuario `looker_ro` con permiso **solo sobre esa vista** y le quita cualquier permiso extra que se le haya dado al probar.
2. Ponle contraseña (solo letras y números, 20 o más caracteres; no la subas a GitHub): `alter role looker_ro with login password 'UnaClaveLargaSoloLetrasYNumeros2026';`
3. Supabase → **Connect → Session pooler**: copia host, puerto (5432) y usuario (`looker_ro.<id-del-proyecto>`).
4. Looker Studio → **Crear → Informe → Añadir datos → PostgreSQL**: host, puerto, base `postgres`, usuario, contraseña, SSL activado (con el certificado de Supabase). Elige la tabla **`lk_tablero`**.
5. Pulsa **Añadir**. Es la única fuente del informe.
6. En el panel de datos revisa los tipos: `fecha` y `mes` como **Fecha** (para `mes`, formato Año-Mes); los campos terminados en `_clp` como **Moneda (CLP)**; `kpi_pct_reposicion_en_plazo` como **Porcentaje**.

### Si aparece «Sin acceso al conjunto de datos» (en este orden)
1. **Quita las fuentes antiguas.** Recurso → *Administrar fuentes de datos* → elimina las de `lk_*` anteriores: guardan la contraseña vieja y fallan aunque la nueva sea correcta. Deja solo `lk_tablero`.
2. **IP bloqueada por intentos fallidos.** Supabase bloquea una IP después de varios intentos con contraseña incorrecta (y las IP de Google las comparten muchos usuarios). Revisa
   *Project Settings → Database → Network Bans* y, si aparece alguna IP, pulsa **Unban**. (Es distinto de «Network Restrictions», que debe quedar sin restricciones.)
3. **Contraseña.** Que tenga solo letras y números, copiada y pegada tal cual. El usuario debe llevar el id del proyecto: `looker_ro.<id-del-proyecto>`.
4. **Mira qué dice Supabase.** *Logs → Postgres* (o *Pooler*) y busca «looker»: «password authentication failed» = contraseña; «Tenant or user not found» = usuario mal escrito; «max clients reached» = demasiadas conexiones a la vez (usa el plan B).
5. **Plan B (recomendado si falla de forma intermitente): extraer los datos.** En la fuente `lk_tablero` agrega el conector **Extraer datos** (Extract Data), selecciona todos los campos y activa la actualización automática diaria.
   El tablero lee desde la copia de Looker y ya no abre conexiones contra Supabase cada vez que alguien lo mira. Los datos se actualizan una vez al día o al pulsar «Actualizar» (los 30 s son de la app, no del tablero).

## 2. Cómo funciona `lk_tablero`
Es una tabla con **una fila por cada dato** y la columna **`fuente`** que dice de qué área viene: `KPI`, `FLOTA`, `RECEPCION`, `STOCK`, `REPOSICION`, `CONSUMO`.
Cada campo empieza con el nombre de su área (`kpi_`, `flota_`, `recep_`, `stock_`, `repo_`, `cons_`) y solo tiene valor en las filas de esa área.
- **Tarjetas (resumen):** usan los campos `kpi_...` con la métrica **Suma**. No necesitan filtro (solo hay una fila KPI).
- **Gráficos por categoría:** agregan un **filtro de gráfico**: *Propiedades → Configuración → Filtro del gráfico → Añadir filtro → Crear → Incluir → `fuente` (=) igual a `FLOTA`* (o el área que corresponda).
  Truco: crea el filtro una vez, y copia y pega el gráfico (`Ctrl+C`, `Ctrl+V`) cambiando solo los campos.
- Campos comunes: `fecha`, `mes` y `etiqueta` (equipo o repuesto, según el área).

## 3. Reglas de diseño
| Tema | Regla |
|---|---|
| Gráficos | Barras horizontales (rankings), columnas (meses), bullet (valor contra meta), tablas con formato condicional y tarjetas. **Sin gráficos circulares ni de dona.** |
| Colores | Fondo `#F5F7FB`, texto y color principal `#12214A`, acento `#D9B26A`, apoyo `#3B63C4` y `#8794B8`. Semáforo solo para estados: verde `#2E9E6B`, ámbar `#E0A100`, rojo `#D64545`. Máximo 4 colores por gráfico. |
| Títulos | Cada gráfico dice qué muestra y para qué sirve (ej. «Repuestos que más se consumen · para ajustar el stock mínimo»). |
| Orden | Rankings de mayor a menor, máximo 10 barras; meses en orden cronológico. |
| Números | Pesos con separador de miles, horas con «h», porcentajes sin decimales, sin 3D ni sombras. |
| Diseño | Menú lateral (*Tema y diseño → Diseño → Navegación: izquierda*), mismos márgenes, tarjetas del mismo tamaño. |

## 4. Las 3 páginas

### Página 1 · Resumen y flota
- **Tarjetas** (Suma, sin filtro): `kpi_en_arriendo` «En arriendo» · `kpi_sin_registro` «Sin registro» (rojo si > 0) · `kpi_servicio_vencido` «Servicio vencido» · `kpi_repuestos_bajo_minimo` «Repuestos bajo mínimo» · `kpi_pedidos_atrasados` «Pedidos atrasados» · `kpi_consumo_mes_clp` «Consumo del mes».
- **Clima de hoy:** tabla de una fila, filtro `fuente = KPI`, dimensión `kpi_clima_condicion_hoy`, métrica Suma de `kpi_clima_temp_max_hoy` («Máxima de hoy, °C»).
- **Equipos por estado** (barras horizontales, filtro `FLOTA`): dimensión `flota_estado_actual`, métrica Suma de `flota_equipos`, orden descendente.
- **Mantención por equipo** (tabla, filtro `FLOTA`): `etiqueta`, `flota_estado_mantencion`, `flota_horas_para_servicio`, `flota_cliente`; orden por horas para servicio (de menor a mayor) y formato condicional en el estado (AL DÍA verde, PRÓXIMA ámbar, TOCA AHORA / SOBRE EL LÍMITE SIN SERVICIO rojo). Valores negativos = el servicio ya venció.
- **Demora entre la llegada y el registro** (barras horizontales, filtro `RECEPCION`): dimensión `etiqueta`, métrica Promedio de `recep_demora_horas`. Mide el problema de las devoluciones sin registrar.
- Pie con «Actualizado:» y el campo `kpi_actualizado`.

### Página 2 · Stock y consumo
- **Stock contra mínimo** (gráfico *bullet*, filtro `STOCK`): dimensión `etiqueta`, métrica Suma de `stock_actual`, objetivo Suma de `stock_minimo`. Si el bullet no te resulta, usa barras agrupadas con dos series (stock en azul marino, mínimo en dorado).
- **Stock proyectado** (tabla, filtro `STOCK`): `etiqueta`, `stock_actual`, `stock_proyectado`, `stock_minimo`, `stock_sugerido_pedir`, `stock_estado` (URGENTE rojo, BAJO MÍNIMO ámbar, AL DÍA verde).
- **Indicador de consumo:**
  - Columnas «Consumo por mes» (filtro `CONSUMO`): dimensión `mes`, métrica Suma de `cons_costo_clp`.
  - Barras «Repuestos que más se consumen» (filtro `CONSUMO`): dimensión `etiqueta`, Suma de `cons_costo_clp`, máximo 10.
  - Barras «Equipos que más repuestos consumen» (filtro `CONSUMO`): dimensión `cons_equipo`, Suma de `cons_costo_clp`, máximo 10.
- Control de fecha arriba (aplica a los gráficos de consumo).

### Página 3 · Compras y reposición
- **Indicador de reposición — tarjetas** (Suma, sin filtro): `kpi_dias_medio_reposicion` «Días medio de reposición» · `kpi_pct_reposicion_en_plazo` «% dentro del plazo» · `kpi_pedidos_atrasados` · `kpi_compras_por_aprobar`.
- **Tiempo de reposición por repuesto** (barras horizontales, filtro `REPOSICION`): dimensión `etiqueta`, métrica Promedio de `repo_dias_reposicion`; en *Estilo → Líneas de referencia* agrega una constante en **7** (el plazo objetivo).
- **Cumplimiento del plazo por proveedor** (barras, filtro `REPOSICION`): dimensión `repo_proveedor`, métrica Promedio de `repo_dentro_plazo` (formato porcentaje).
- **Compras por mes** (columnas, filtro `REPOSICION`): dimensión `mes`, métrica Suma de `repo_monto_clp`. **Compras por origen** (barras): dimensión `repo_origen`.
- **Pedidos atrasados** (tabla, filtro `REPOSICION` y `repo_atrasada` mayor que 0): `etiqueta`, `repo_proveedor`, `repo_cantidad`, `repo_estado_compra`.

## 5. Valor agregado
- **Envío programado:** Compartir → *Programar envío* → PDF del tablero cada lunes a Juan.
- **Botón «Abrir MP Control»** con el enlace a la app, en el encabezado.
- **Vista móvil:** en *Tema y diseño* activa el diseño adaptable.

## 6. Lista de control antes de entregar
- [ ] Una sola fuente de datos (`lk_tablero`) y sin fuentes antiguas.
- [ ] Ningún gráfico circular; todos con título claro y una línea explicativa.
- [ ] Máximo 4 colores por gráfico; semáforo solo en estados; rankings de mayor a menor.
- [ ] Pesos, horas y porcentajes con su formato; fechas como Fecha.
- [ ] Probado en el teléfono y en el computador; menú lateral funcionando.
- [ ] Enlace compartido como «solo ver»; la contraseña de `looker_ro` no está en GitHub ni en el informe.
- [ ] Capturas de las 3 páginas para el informe (sección 8, «Dashboard de gestión»).
