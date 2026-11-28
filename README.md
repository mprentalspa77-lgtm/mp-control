# MP Control · MP Rental SpA

Aplicación web para controlar la recepción de equipos que vuelven de arriendo y el stock de repuestos,
registrando el dato en el momento en que ocurre. Proyecto Integrador Transversal 2026 (UCN) · Hito intermedio.

**Stack:** Python + Streamlit (app) · Supabase (PostgreSQL, Auth y Storage) · GitHub · Google Sheets / Looker Studio (indicadores).

## Estructura
| Carpeta / archivo | Contenido |
|---|---|
| `app.py` | Arranque: acceso, menú de 16 pantallas, refresco automático cada 30 s |
| `core/` | Conexión a Supabase, login, reglas de negocio, clima y tema visual |
| `modulos/` | Una pantalla por archivo (ver `docs/FLUJO_DE_TRABAJO.md`) |
| `database/` | SQL de Supabase: esquema, funciones, cambios del Hito final, vistas de Looker y datos de demostración (orden en `docs/FLUJO_DE_TRABAJO.md`) |
| `static/` | Logo |
| `docs/` | Informe, diccionario maestro, BPMN, bitácora y flujo de trabajo del equipo |
| `design/figma.md` | Enlace al prototipo |

## Puesta en marcha
1. Crear un proyecto en Supabase y ejecutar los `.sql` de `database/` en el SQL Editor, en el orden indicado en `docs/FLUJO_DE_TRABAJO.md`.
2. En *Authentication → Users* crear cada usuario como `usuario@mprental.cl` y enlazar su `auth_uid` en la tabla `usuarios`.
3. Copiar `.streamlit/secrets.toml.example` a `.streamlit/secrets.toml` y completar URL y key publishable.
4. `pip install -r requirements.txt` y `streamlit run app.py`.

## Datos en tiempo real
Las pantallas de consulta vuelven a leer Supabase cada 30 segundos mientras están abiertas. Google Sheets se usa para
importar y exportar planillas (mismas columnas y mismas reglas que los formularios); el dashboard de gestión se construye en Looker Studio sobre vistas de solo lectura de Supabase (`docs/LOOKER_STUDIO.md`). Los indicadores están definidos en `docs/INDICADORES.md`.

> Nunca subir claves ni `secrets.toml` al repositorio.
