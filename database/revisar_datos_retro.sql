-- MP Control · Revisión de datos tras la retroalimentación.
-- SOLO CONSULTA: no modifica ni borra nada. Ejecutar en Supabase > SQL Editor.
select 'Dato de demostración' as problema, origen, fila from (
  select 'equipos' origen, to_jsonb(t)::text fila from equipos t
  union all select 'contratos', to_jsonb(t)::text from contratos t
  union all select 'clientes', to_jsonb(t)::text from clientes t
  union all select 'ordenes_trabajo', to_jsonb(t)::text from ordenes_trabajo t
  union all select 'recepciones', to_jsonb(t)::text from recepciones t
  union all select 'repuestos', to_jsonb(t)::text from repuestos t
  union all select 'compras', to_jsonb(t)::text from compras t
  union all select 'proveedores', to_jsonb(t)::text from proveedores t
  union all select 'uso_repuestos', to_jsonb(t)::text from uso_repuestos t
  union all select 'canibalizaciones', to_jsonb(t)::text from canibalizaciones t
  union all select 'ajustes_inventario', to_jsonb(t)::text from ajustes_inventario t
) x where fila ilike '%demostraci%'
union all select 'Conteo pendiente', 'ajustes_inventario', to_jsonb(t)::text from ajustes_inventario t where estado = 'Pendiente'
union all select 'Solicitud de acceso pendiente', 'solicitudes_acceso', to_jsonb(t)::text from solicitudes_acceso t where estado = 'Pendiente'
union all select 'Pieza canibalizada sin reponer', 'canibalizaciones', to_jsonb(t)::text from canibalizaciones t where estado <> 'Pieza repuesta'
union all select 'Cuenta activa sin contraseña', 'usuarios', to_jsonb(t)::text from usuarios t where activo = 'Sí' and auth_uid is null;
