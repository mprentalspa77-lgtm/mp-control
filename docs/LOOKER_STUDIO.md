# Dashboard en Looker Studio (antes Data Studio)

Looker Studio es **solo el dashboard** (gráficos para gerencia). La app que usa el socio sigue siendo Streamlit.
Los datos salen **directo de Supabase** (no pasan por Excel): la app guarda en Supabase y Looker lee de ahí.

1. En Supabase → SQL Editor, ejecuta `database/mp_control_looker.sql` (crea 5 vistas `lk_*` y el usuario de solo lectura `looker_ro`).
2. Ponle contraseña (una sola vez, no la subas a GitHub): `alter role looker_ro with login password 'UNA-CLAVE-LARGA';`
3. En Supabase pulsa **Connect → Session pooler** y anota host, puerto y usuario (con el formato `looker_ro.<id-del-proyecto>`).
4. En lookerstudio.google.com → **Crear → Fuente de datos → PostgreSQL**: ingresa host, puerto, base `postgres`, usuario y contraseña, y activa SSL.
5. Agrega las vistas `lk_consumo_mensual`, `lk_reposicion`, `lk_flota`, `lk_stock`, `lk_trazabilidad_horometro` como fuentes.
6. Arma el reporte con barras y líneas (sin gráficos circulares). Sugerido: consumo por mes y por repuesto, tiempo medio de reposición,
   % dentro del plazo, equipos sin registro, stock bajo mínimo.
7. En la fuente de datos, deja la **actualización de datos** en el valor más bajo que permita. Looker usa su propio caché y no se actualiza
   cada 30 segundos: los 30 s valen para la app.
8. Comparte con el socio un enlace de solo lectura; en el teléfono se abre desde el navegador.

Las vistas `lk_*` no se pueden leer desde la API pública de Supabase; solo las lee `looker_ro`.
