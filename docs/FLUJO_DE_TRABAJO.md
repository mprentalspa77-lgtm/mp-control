# Flujo de trabajo del equipo (Hito final)

## Ramas
`main` = versión estable (es la que está desplegada en Streamlit). **Nadie sube directo a `main`.**

| Rama | Responsable | Pantallas (archivos en `modulos/`) |
|---|---|---|
| `feature-taller` | Persona A | `contratos`, `recepcion` (QR), `mant`, `proximas`, `flota` |
| `feature-bodega` | Persona B | `stock`, `uso`, `cani`, `alertas`, `compras` |
| `feature-gerencia` | Persona C | `decisiones`, `informe`, `usuarios`, `bitacora`, `exportar` (+ carga de planilla y Looker Studio) |

Cada persona edita **solo sus archivos**, así no hay conflictos.

### Crear tu rama (desde la web de GitHub)
1. En el repo, botón **main** → escribe el nombre de tu rama → **Create branch**.
2. Con tu rama seleccionada: **Add file → Upload files** o el lápiz ✏️ para editar.
3. Al guardar: «Commit directly to the **feature-…** branch» + un mensaje claro.
4. **Compare & pull request → Create pull request** y pide revisión a una compañera.
5. Tras la revisión: **Merge pull request**. Si `main` avanzó, pulsa **Update branch**.

Para probar sin instalar nada: en share.streamlit.io → **Create app** → tu rama y los mismos Secrets.

## Estado de las pantallas
Las 16 pantallas del menú están construidas y probadas. Pendiente para el cierre: manual de usuario, dashboard en Looker Studio (`docs/LOOKER_STUDIO.md`),
eliminación de registros con aprobación del jefe (hoy se corrige con «Editar», que deja quién y cuándo) y revisión final con el socio.

## Orden de los archivos SQL en Supabase
1. `mp_control_supabase_schema.sql` 2. `mp_control_funciones_app.sql` 3. `mp_control_cambios_hito3.sql` 4. `mp_control_cambios_hito3b.sql` 5. `mp_control_cambios_hito3c.sql` 6. `mp_control_looker.sql` y 7. `mp_control_looker_global.sql` (dashboard con una sola vista, ver `docs/LOOKER_STUDIO.md`)
8. `mp_control_supabase_seed_demo.sql` solo para datos de ejemplo (borra y recarga los datos de demo: si se vuelve a ejecutar hay que enlazar de nuevo `auth_uid`).

## Reglas de las planillas
- Lo que se ingresa en los formularios ya está guardado en Supabase: **no se vuelve a cargar por planilla**.
- Exportar a Excel genera copias de **solo lectura** (respaldo e informes). Un archivo exportado no se puede volver a cargar (se rechaza como «ya existe»).
- Cargar planilla es solo para gerencia, con revisión fila por fila, detección de duplicados, tope de 300 filas, confirmación escribiendo CARGAR e informe de la carga.
- La app **no escribe en Google Sheets**; la planilla de Google solo se lee cuando se pulsa el botón de lectura.

## Fotos
Se comprimen y se borran solas a los 14 días: ver `docs/FOTOS_Y_ESPACIO.md`.

## Secrets de Streamlit
`SUPABASE_URL`, `SUPABASE_KEY`, `SUPABASE_SERVICE_KEY` (crear cuentas / cambiar contraseñas) y opcionalmente `SHEETS_URL`. Ver `.streamlit/secrets.toml.example`.

## Cómo se construye una pantalla
Cada archivo de `modulos/` define `LIVE` y `render()`:
- `LIVE = True`: la pantalla se vuelve a leer de Supabase **cada 30 s** (para pantallas de consulta).
- `LIVE = False`: para formularios (no se refresca sola, para no borrar lo que se escribe).
- Leer datos: `core.db.tabla("equipos")`; reglas de negocio ya hechas: `core/calculos.py`.
- Guardar varias cosas a la vez: crear una función SQL en `database/` (ver `registrar_recepcion`) y llamarla con `core.db.rpc(...)`.
- Para mostrar HTML: `core.ui.html(...)`. Los montos con `core.ui.dinero(...)` (evita que `$` se lea como fórmula).
- Prototipo de referencia: `MP_Control_Prototipo_v7.html`.

## Reglas
- Nunca subir claves (`secrets.toml`) ni contraseñas. Los Secrets viven en Streamlit y Supabase.
- Los cambios en `database/` se ejecutan en el SQL Editor de Supabase y se suben al repo en el mismo commit.
