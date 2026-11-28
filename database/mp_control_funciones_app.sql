-- =====================================================================
-- MP CONTROL · Almacenamiento de fotos de recepción (ejecutar DESPUÉS del schema).
-- Las funciones de la app (registrar_recepcion, editar_recepcion, registrar_salida) están en
-- mp_control_cambios_hito3.sql.
-- =====================================================================
-- Bucket privado para las fotos (la app guarda la ruta en recepciones.foto_url)
insert into storage.buckets (id, name, public) values ('recepciones', 'recepciones', false)
on conflict (id) do nothing;

drop policy if exists recepciones_fotos_ins on storage.objects;
drop policy if exists recepciones_fotos_sel on storage.objects;
create policy recepciones_fotos_ins on storage.objects for insert to authenticated
  with check (bucket_id = 'recepciones' and public.mp_rol() is not null);
create policy recepciones_fotos_sel on storage.objects for select to authenticated
  using (bucket_id = 'recepciones' and public.mp_rol() is not null);
