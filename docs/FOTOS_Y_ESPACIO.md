# Fotos de recepción: dónde se guardan y cómo se cuida el espacio

**Dónde:** en un almacenamiento **privado** de Supabase Storage (bucket `recepciones`). Cada foto queda en `recepciones/<código del equipo>/<fecha_hora>.jpg`
y esa ruta se guarda en la columna `foto_url` de la recepción. Solo usuarios con sesión pueden verlas (enlace temporal de 10 minutos desde «Registros recientes y edición»).

**Límites del plan gratuito de Supabase:** 1 GB de almacenamiento, 500 MB de base de datos y 5 GB de transferencia al mes. Si el almacenamiento se llena, el proyecto queda restringido
y hasta borrar archivos se bloquea; por eso se limpia antes de llegar al límite.

**Cómo se cuida el espacio**
1. **Compresión:** antes de subirla, cada foto se reduce a un máximo de 1280 px y calidad JPEG 70 (de varios MB a unos 150–300 KB; un 5 a 10% de lo original).
2. **Borrado automático a los 14 días** (parámetro `dias_retencion_fotos`, editable en Recepción → «Fotos y espacio», solo gerencia): la app lo ejecuta sola, una vez al día, y borra los
   archivos **por la API de Storage** (borrar por SQL deja el archivo ocupando espacio). La recepción conserva todos sus datos; solo anota «foto eliminada el dd-mm-aaaa».
3. **Sin huérfanas:** si el registro falla después de subir la foto, la foto se borra al instante.
4. **Control:** gerencia ve cuántas fotos hay, cuánto espacio ocupan y recibe un aviso al pasar el 70%; también puede borrar las vencidas con un botón.

Con 20 recepciones al día y 14 días de retención, las fotos ocupan alrededor de 60 MB (el 6% del plazo gratuito).
Requiere `SUPABASE_SERVICE_KEY` en los Secrets de Streamlit (el borrado usa la clave de servicio, que nunca llega al navegador).
