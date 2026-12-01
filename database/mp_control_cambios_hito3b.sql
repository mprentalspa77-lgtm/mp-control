-- =====================================================================
-- MP CONTROL · Funciones de las pantallas del Hito final (segunda parte). Ejecutar DESPUÉS de mp_control_cambios_hito3.sql.
-- Se puede repetir sin problema. Todas respetan los permisos de quien las llama (security invoker) y validan el perfil adentro.
--   Contratos: extender_contrato, anular_contrato      Mantenciones: crear_ot, iniciar_ot, terminar_ot
--   Bodega: ingresar_repuesto, registrar_conteo, resolver_ajuste, registrar_canibalizacion, reponer_pieza
--   Compras: crear_compra, aprobar_compra, recibir_compra   Gerencia: resolver_revision, resolver_baja_desmantelado
--   Reglas de perfil: el mínimo de stock y la tarifa solo los cambia el Jefe; siempre debe quedar un Jefe activo.
-- =====================================================================

-- ---------- Reglas por perfil (también valen si alguien edita desde el panel de Supabase con una sesión de la app) ----------
create or replace function fn_minimo_solo_jefe() returns trigger language plpgsql as $$
begin
  if new.stock_minimo is distinct from old.stock_minimo and public.mp_rol() is not null and public.mp_rol() <> 'Jefe' then
    raise exception 'Solo la gerencia puede cambiar el stock mínimo';
  end if;
  return new;
end $$;
create or replace function fn_tarifa_solo_jefe() returns trigger language plpgsql as $$
begin
  if new.tarifa_diaria_clp is distinct from old.tarifa_diaria_clp and public.mp_rol() is not null and public.mp_rol() <> 'Jefe' then
    raise exception 'Solo la gerencia puede cambiar la tarifa diaria';
  end if;
  return new;
end $$;
drop trigger if exists trg_minimo_jefe on repuestos;
create trigger trg_minimo_jefe before update on repuestos for each row execute function fn_minimo_solo_jefe();
drop trigger if exists trg_tarifa_jefe on equipos;
create trigger trg_tarifa_jefe before update on equipos for each row execute function fn_tarifa_solo_jefe();
drop function if exists fn_solo_jefe_minimo_tarifa();

create or replace function fn_perfil_usuarios() returns trigger language plpgsql as $$
begin
  if (new.rol is distinct from old.rol or new.activo is distinct from old.activo) and public.mp_rol() is not null and public.mp_rol() <> 'Jefe' then
    raise exception 'Solo la gerencia puede cambiar perfiles o activar cuentas';
  end if;
  if not exists (select 1 from usuarios where rol = 'Jefe' and activo = 'Sí' and usuario <> new.usuario)
     and (new.rol <> 'Jefe' or new.activo <> 'Sí') and old.rol = 'Jefe' and old.activo = 'Sí' then
    raise exception 'Debe quedar al menos un jefe activo';
  end if;
  return new;
end $$;
drop trigger if exists trg_perfil_usuarios on usuarios;
create trigger trg_perfil_usuarios before update on usuarios for each row execute function fn_perfil_usuarios();

-- ---------- Contratos ----------
create or replace function public.extender_contrato(p_num text, p_dias integer, p_motivo text default null)
returns jsonb language plpgsql security invoker set search_path = public as $$
declare v_u text := public.mp_usuario(); v_c contratos%rowtype; v_nuevo timestamptz;
begin
  if v_u is null then raise exception 'Usuario sin perfil activo'; end if;
  if p_dias is null or p_dias < 1 or p_dias > 365 then raise exception 'Los días a extender deben ser un número entero entre 1 y 365'; end if;
  select * into v_c from contratos where num_contrato = p_num for update;
  if not found then raise exception 'El contrato % no existe', p_num; end if;
  if v_c.estado <> 'Vigente' then raise exception 'Solo se pueden extender contratos vigentes (el % está %)', p_num, v_c.estado; end if;
  insert into extensiones_contrato (num_contrato, dias, fecha_registro, registrado_por) values (p_num, p_dias, now(), v_u);
  select termino_actual into v_nuevo from vista_contratos where num_contrato = p_num;
  insert into bitacora (fecha_hora, usuario, modulo, accion, detalle)
  values (now(), v_u, 'Contratos', 'Extender contrato', p_num || ' · +' || p_dias || ' días' || coalesce(' · ' || nullif(trim(p_motivo), ''), ''));
  return jsonb_build_object('num_contrato', p_num, 'nuevo_termino', v_nuevo);
end $$;

create or replace function public.anular_contrato(p_num text, p_motivo text)
returns jsonb language plpgsql security invoker set search_path = public as $$
declare v_u text := public.mp_usuario(); v_c contratos%rowtype;
begin
  if v_u is null then raise exception 'Usuario sin perfil activo'; end if;
  if length(trim(coalesce(p_motivo, ''))) < 5 then raise exception 'Escribe el motivo de la anulación (mínimo 5 letras)'; end if;
  select * into v_c from contratos where num_contrato = p_num for update;
  if not found then raise exception 'El contrato % no existe', p_num; end if;
  if v_c.estado <> 'Vigente' then raise exception 'Solo se pueden anular contratos vigentes (el % está %)', p_num, v_c.estado; end if;
  update contratos set estado = 'Anulado', motivo_anulacion = trim(p_motivo), anulado_por = v_u, fecha_anulacion = now() where num_contrato = p_num;
  -- el equipo vuelve al patio con la lectura con la que salió (la salida registrada por error no pasó)
  update equipos set ubicacion = 'patio-reg', patio_sin_desde = null,
         horometro_h = coalesce(v_c.horometro_salida_h, horometro_h)
   where codigo_equipo = v_c.codigo_equipo and ubicacion in ('arriendo', 'patio-sin');
  insert into bitacora (fecha_hora, usuario, modulo, accion, detalle)
  values (now(), v_u, 'Contratos', 'Anular contrato', p_num || ' · ' || trim(p_motivo));
  return jsonb_build_object('num_contrato', p_num);
end $$;

-- ---------- Mantenciones ----------
create or replace function public.crear_ot(p_codigo_equipo text, p_tipo text, p_id_repuesto text, p_cantidad integer, p_fecha_programada timestamptz)
returns jsonb language plpgsql security invoker set search_path = public as $$
declare v_u text := public.mp_usuario(); v_num text;
begin
  if v_u is null then raise exception 'Usuario sin perfil activo'; end if;
  if p_cantidad is null or p_cantidad < 1 then raise exception 'La cantidad de repuesto debe ser un número entero mayor a 0'; end if;
  if p_fecha_programada is null or p_fecha_programada < now() - interval '1 day' then raise exception 'La fecha programada no puede estar en el pasado'; end if;
  if not exists (select 1 from equipos where codigo_equipo = p_codigo_equipo and activo = 'Sí') then raise exception 'El equipo % no existe o está inactivo', p_codigo_equipo; end if;
  if not exists (select 1 from cat_tipos_trabajo where tipo_trabajo = p_tipo) then raise exception 'Tipo de trabajo no válido'; end if;
  if not exists (select 1 from repuestos where id_repuesto = p_id_repuesto and activo = 'Sí') then raise exception 'El repuesto % no existe', p_id_repuesto; end if;
  perform pg_advisory_xact_lock(7002);
  select 'OT-' || (coalesce(max(substring(ot from 4)::int), 0) + 1)::text into v_num from ordenes_trabajo where ot ~ '^OT-[0-9]+$';
  insert into ordenes_trabajo (ot, codigo_equipo, tipo_trabajo, id_repuesto, cantidad_plan, fecha_programada, estado, fecha_creacion, creada_por)
  values (v_num, p_codigo_equipo, p_tipo, p_id_repuesto, p_cantidad, p_fecha_programada, 'Programada', now(), v_u);
  insert into bitacora (fecha_hora, usuario, modulo, accion, detalle) values (now(), v_u, 'Mantención', 'Crear OT', v_num || ' · ' || p_codigo_equipo || ' · ' || p_tipo);
  return jsonb_build_object('ot', v_num);
end $$;

create or replace function public.iniciar_ot(p_ot text) returns jsonb language plpgsql security invoker set search_path = public as $$
declare v_u text := public.mp_usuario(); v_o ordenes_trabajo%rowtype; v_e equipos%rowtype;
begin
  if v_u is null then raise exception 'Usuario sin perfil activo'; end if;
  select * into v_o from ordenes_trabajo where ot = p_ot for update;
  if not found then raise exception 'La orden % no existe', p_ot; end if;
  if v_o.estado <> 'Programada' then raise exception 'La orden % ya está %', p_ot, v_o.estado; end if;
  select * into v_e from equipos where codigo_equipo = v_o.codigo_equipo;
  if v_e.ubicacion in ('arriendo', 'patio-sin') then raise exception 'No se puede iniciar: el equipo % está fuera del taller (primero registra su recepción)', v_o.codigo_equipo; end if;
  update ordenes_trabajo set estado = 'En curso', fecha_inicio = now(), iniciada_por = v_u where ot = p_ot;
  update equipos set ubicacion = 'taller' where codigo_equipo = v_o.codigo_equipo and ubicacion in ('patio-reg', 'revision');
  insert into bitacora (fecha_hora, usuario, modulo, accion, detalle) values (now(), v_u, 'Mantención', 'Iniciar OT', p_ot || ' · ' || v_o.codigo_equipo);
  return jsonb_build_object('ot', p_ot);
end $$;

create or replace function public.terminar_ot(p_ot text) returns jsonb language plpgsql security invoker set search_path = public as $$
declare v_u text := public.mp_usuario(); v_o ordenes_trabajo%rowtype; v_prev text; v_e equipos%rowtype;
begin
  if v_u is null then raise exception 'Usuario sin perfil activo'; end if;
  select * into v_o from ordenes_trabajo where ot = p_ot for update;
  if not found then raise exception 'La orden % no existe', p_ot; end if;
  if v_o.estado <> 'En curso' then raise exception 'La orden % está % (solo se termina una orden en curso)', p_ot, v_o.estado; end if;
  update ordenes_trabajo set estado = 'Completada', fecha_termino = now(), completada_por = v_u where ot = p_ot;
  select es_preventiva into v_prev from cat_tipos_trabajo where tipo_trabajo = v_o.tipo_trabajo;
  select * into v_e from equipos where codigo_equipo = v_o.codigo_equipo for update;
  if v_prev = 'Sí' then update equipos set ultimo_servicio_h = horometro_h where codigo_equipo = v_o.codigo_equipo; end if;
  if not exists (select 1 from ordenes_trabajo x where x.codigo_equipo = v_o.codigo_equipo and x.estado = 'En curso') then
    update equipos set ubicacion = 'patio-reg' where codigo_equipo = v_o.codigo_equipo and ubicacion = 'taller';
  end if;
  insert into bitacora (fecha_hora, usuario, modulo, accion, detalle) values (now(), v_u, 'Mantención', 'Terminar OT', p_ot || ' · ' || v_o.codigo_equipo);
  return jsonb_build_object('ot', p_ot, 'servicio_actualizado', v_prev = 'Sí');
end $$;

-- ---------- Bodega ----------
create or replace function public.ingresar_repuesto(p_id_repuesto text, p_cantidad integer) returns jsonb
language plpgsql security invoker set search_path = public as $$
declare v_u text := public.mp_usuario(); v_r repuestos%rowtype;
begin
  if v_u is null then raise exception 'Usuario sin perfil activo'; end if;
  if p_cantidad is null or p_cantidad < 1 then raise exception 'Debe ser un número entero válido.'; end if;
  select * into v_r from repuestos where id_repuesto = p_id_repuesto and activo = 'Sí' for update;
  if not found then raise exception 'El repuesto % no existe', p_id_repuesto; end if;
  if v_r.controla_stock <> 'Sí' then raise exception '% no lleva control de stock', v_r.nombre; end if;
  update repuestos set stock_actual = stock_actual + p_cantidad where id_repuesto = p_id_repuesto;
  insert into bitacora (fecha_hora, usuario, modulo, accion, detalle) values (now(), v_u, 'Bodega', 'Ingreso de repuesto', p_cantidad || ' × ' || v_r.nombre);
  return jsonb_build_object('stock_nuevo', v_r.stock_actual + p_cantidad);
end $$;

create or replace function public.registrar_conteo(p_id_repuesto text, p_contado integer) returns jsonb
language plpgsql security invoker set search_path = public as $$
declare v_u text := public.mp_usuario(); v_r repuestos%rowtype; v_id integer;
begin
  if v_u is null then raise exception 'Usuario sin perfil activo'; end if;
  if p_contado is null or p_contado < 0 then raise exception 'Debe ser un número entero mayor o igual a 0.'; end if;
  select * into v_r from repuestos where id_repuesto = p_id_repuesto and activo = 'Sí';
  if not found or v_r.controla_stock <> 'Sí' then raise exception 'El repuesto no existe o no lleva control de stock'; end if;
  insert into ajustes_inventario (fecha_hora, id_repuesto, stock_sistema, stock_contado, estado, registrado_por)
  values (now(), p_id_repuesto, v_r.stock_actual, p_contado, 'Pendiente', v_u) returning id_ajuste into v_id;
  insert into bitacora (fecha_hora, usuario, modulo, accion, detalle)
  values (now(), v_u, 'Bodega', 'Registrar conteo físico', v_r.nombre || ' · sistema ' || v_r.stock_actual || ' · contado ' || p_contado);
  return jsonb_build_object('id_ajuste', v_id, 'diferencia', p_contado - v_r.stock_actual);
end $$;

create or replace function public.resolver_ajuste(p_id integer, p_aplicar boolean) returns jsonb
language plpgsql security invoker set search_path = public as $$
declare v_u text := public.mp_usuario(); v_a ajustes_inventario%rowtype; v_r repuestos%rowtype;
begin
  if public.mp_rol() is distinct from 'Jefe' then raise exception 'Solo la gerencia resuelve diferencias de inventario'; end if;
  select * into v_a from ajustes_inventario where id_ajuste = p_id for update;
  if not found or v_a.estado <> 'Pendiente' then raise exception 'El ajuste % no está pendiente', p_id; end if;
  select * into v_r from repuestos where id_repuesto = v_a.id_repuesto for update;
  if p_aplicar and v_r.stock_actual <> v_a.stock_sistema then
    update ajustes_inventario set estado = 'Desactualizado' where id_ajuste = p_id;
    raise exception 'El stock cambió después del conteo (conteo hecho con % y ahora hay %): vuelve a contar', v_a.stock_sistema, v_r.stock_actual;
  end if;
  if p_aplicar then update repuestos set stock_actual = v_a.stock_contado where id_repuesto = v_a.id_repuesto; end if;
  update ajustes_inventario set estado = case when p_aplicar then 'Aplicado' else 'Rechazado' end where id_ajuste = p_id;
  insert into bitacora (fecha_hora, usuario, modulo, accion, detalle)
  values (now(), v_u, 'Bodega', case when p_aplicar then 'Aplicó ajuste de inventario' else 'Rechazó ajuste de inventario' end, v_r.nombre || ' · ' || v_a.stock_sistema || ' → ' || v_a.stock_contado);
  return jsonb_build_object('aplicado', p_aplicar);
end $$;

create or replace function public.registrar_canibalizacion(p_donante text, p_receptor text, p_id_repuesto text, p_pieza_otra text, p_cantidad integer, p_id_proveedor text, p_precio integer default null)
returns jsonb language plpgsql security invoker set search_path = public as $$
declare v_u text := public.mp_usuario(); v_d equipos%rowtype; v_id integer; v_rep repuestos%rowtype; v_compra integer;
begin
  if v_u is null then raise exception 'Usuario sin perfil activo'; end if;
  if p_donante = p_receptor then raise exception 'El equipo donante y el receptor deben ser distintos'; end if;
  if p_id_repuesto is null and length(trim(coalesce(p_pieza_otra, ''))) = 0 then raise exception 'Elige el repuesto o describe la pieza'; end if;
  select * into v_d from equipos where codigo_equipo = p_donante for update;
  if not found then raise exception 'El equipo donante no existe'; end if;
  if v_d.ubicacion in ('arriendo', 'patio-sin') then raise exception 'El equipo donante % está fuera del taller', p_donante; end if;
  if not exists (select 1 from equipos where codigo_equipo = p_receptor and activo = 'Sí') then raise exception 'El equipo receptor no existe'; end if;
  if not exists (select 1 from proveedores where id_proveedor = p_id_proveedor) then raise exception 'Elige el proveedor de la reposición'; end if;
  insert into canibalizaciones (fecha_hora, equipo_donante, id_repuesto, pieza_otra, equipo_receptor, estado, registrado_por)
  values (now(), p_donante, p_id_repuesto, nullif(trim(p_pieza_otra), ''), p_receptor, 'Desmantelado', v_u) returning id_canibalizacion into v_id;
  update equipos set ubicacion = 'desm' where codigo_equipo = p_donante;
  if p_id_repuesto is not null then
    select * into v_rep from repuestos where id_repuesto = p_id_repuesto;
    insert into compras (fecha_hora, id_repuesto, cantidad, precio_unitario_clp, origen, detalle, estado, id_canibalizacion, id_proveedor)
    values (now(), p_id_repuesto, greatest(coalesce(p_cantidad, 1), 1), coalesce(p_precio, v_rep.precio_unitario_clp), 'Canibalización',
            p_donante || ' → ' || p_receptor, 'Pendiente', v_id, p_id_proveedor) returning id_compra into v_compra;
  end if;
  insert into bitacora (fecha_hora, usuario, modulo, accion, detalle) values (now(), v_u, 'Bodega', 'Registrar canibalización', p_donante || ' → ' || p_receptor);
  return jsonb_build_object('id_canibalizacion', v_id, 'id_compra', v_compra);
end $$;

create or replace function public.reponer_pieza(p_id integer) returns jsonb language plpgsql security invoker set search_path = public as $$
declare v_u text := public.mp_usuario(); v_c canibalizaciones%rowtype;
begin
  if v_u is null then raise exception 'Usuario sin perfil activo'; end if;
  select * into v_c from canibalizaciones where id_canibalizacion = p_id for update;
  if not found then raise exception 'La canibalización % no existe', p_id; end if;
  if v_c.estado = 'Pieza repuesta' then raise exception 'La pieza ya fue repuesta'; end if;
  update canibalizaciones set estado = 'Pieza repuesta' where id_canibalizacion = p_id;
  update equipos set ubicacion = 'patio-reg' where codigo_equipo = v_c.equipo_donante and ubicacion = 'desm';
  insert into bitacora (fecha_hora, usuario, modulo, accion, detalle) values (now(), v_u, 'Bodega', 'Pieza repuesta', v_c.equipo_donante || ' vuelve al patio');
  return jsonb_build_object('equipo', v_c.equipo_donante);
end $$;

-- ---------- Compras ----------
create or replace function public.crear_compra(p_id_repuesto text, p_cantidad integer, p_precio integer, p_origen text, p_detalle text, p_id_proveedor text, p_ot_origen text default null)
returns jsonb language plpgsql security invoker set search_path = public as $$
declare v_u text := public.mp_usuario(); v_id integer;
begin
  if v_u is null then raise exception 'Usuario sin perfil activo'; end if;
  if p_cantidad is null or p_cantidad < 1 then raise exception 'Debe ser un número entero válido.'; end if;
  if p_precio is not null and p_precio < 0 then raise exception 'Debe ser un número entero mayor o igual a 0.'; end if;
  if p_origen not in ('Alerta de mínimo', 'Mantención', 'Sugerencia manual') then raise exception 'Origen no válido'; end if;
  if not exists (select 1 from proveedores where id_proveedor = p_id_proveedor) then raise exception 'Elige un proveedor'; end if;
  if not exists (select 1 from repuestos where id_repuesto = p_id_repuesto and activo = 'Sí') then raise exception 'El repuesto no existe'; end if;
  insert into compras (fecha_hora, id_repuesto, cantidad, precio_unitario_clp, origen, detalle, estado, ot_origen, id_proveedor)
  values (now(), p_id_repuesto, p_cantidad, coalesce(p_precio, (select precio_unitario_clp from repuestos where id_repuesto = p_id_repuesto)),
          p_origen, nullif(trim(p_detalle), ''), 'Pendiente', p_ot_origen, p_id_proveedor) returning id_compra into v_id;
  insert into bitacora (fecha_hora, usuario, modulo, accion, detalle) values (now(), v_u, 'Compras', 'Crear compra', '#' || v_id || ' · ' || p_cantidad || ' × ' || p_id_repuesto);
  return jsonb_build_object('id_compra', v_id);
end $$;

create or replace function public.aprobar_compra(p_id integer, p_aprobar boolean) returns jsonb
language plpgsql security invoker set search_path = public as $$
declare v_u text := public.mp_usuario(); v_c compras%rowtype;
begin
  if public.mp_rol() is distinct from 'Jefe' then raise exception 'Solo la gerencia aprueba o rechaza compras'; end if;
  select * into v_c from compras where id_compra = p_id for update;
  if not found or v_c.estado <> 'Pendiente' then raise exception 'La compra % no está pendiente', p_id; end if;
  if p_aprobar then update compras set estado = 'Aprobada' where id_compra = p_id;
  else delete from compras where id_compra = p_id; end if;
  insert into bitacora (fecha_hora, usuario, modulo, accion, detalle)
  values (now(), v_u, 'Compras', case when p_aprobar then 'Aprobó compra' else 'Rechazó compra' end, '#' || p_id || ' · ' || v_c.cantidad || ' × ' || v_c.id_repuesto);
  return jsonb_build_object('aprobada', p_aprobar);
end $$;

create or replace function public.recibir_compra(p_id integer, p_factura text) returns jsonb
language plpgsql security invoker set search_path = public as $$
declare v_u text := public.mp_usuario(); v_c compras%rowtype; v_r repuestos%rowtype;
begin
  if v_u is null then raise exception 'Usuario sin perfil activo'; end if;
  if length(trim(coalesce(p_factura, ''))) = 0 then raise exception 'El número de factura es obligatorio'; end if;
  select * into v_c from compras where id_compra = p_id for update;
  if not found or v_c.estado <> 'Aprobada' then raise exception 'Solo se reciben compras aprobadas (la % está %)', p_id, coalesce(v_c.estado, 'inexistente'); end if;
  select * into v_r from repuestos where id_repuesto = v_c.id_repuesto for update;
  update compras set estado = 'Recibida', nro_factura = trim(p_factura) where id_compra = p_id;
  if v_r.controla_stock = 'Sí' then update repuestos set stock_actual = stock_actual + v_c.cantidad where id_repuesto = v_c.id_repuesto; end if;
  if v_c.id_canibalizacion is not null then update canibalizaciones set estado = 'Repuesto recibido' where id_canibalizacion = v_c.id_canibalizacion and estado = 'Desmantelado'; end if;
  insert into bitacora (fecha_hora, usuario, modulo, accion, detalle) values (now(), v_u, 'Compras', 'Recibió compra', '#' || p_id || ' · ' || v_c.cantidad || ' × ' || v_r.nombre || ' · factura ' || trim(p_factura));
  return jsonb_build_object('id_compra', p_id);
end $$;

-- ---------- Gerencia ----------
create or replace function public.resolver_revision(p_codigo text, p_destino text) returns jsonb
language plpgsql security invoker set search_path = public as $$
declare v_u text := public.mp_usuario(); v_e equipos%rowtype;
begin
  if public.mp_rol() is distinct from 'Jefe' then raise exception 'Solo la gerencia decide sobre equipos en revisión'; end if;
  if p_destino not in ('patio-reg', 'taller') then raise exception 'Destino no válido'; end if;
  select * into v_e from equipos where codigo_equipo = p_codigo for update;
  if not found or v_e.ubicacion <> 'revision' then raise exception 'El equipo % no está en revisión', p_codigo; end if;
  update equipos set ubicacion = p_destino, motivo_revision = null where codigo_equipo = p_codigo;
  insert into bitacora (fecha_hora, usuario, modulo, accion, detalle)
  values (now(), v_u, 'Flota', 'Resolvió revisión', p_codigo || ' → ' || case when p_destino = 'taller' then 'Taller' else 'Disponible en patio' end);
  return jsonb_build_object('equipo', p_codigo, 'destino', p_destino);
end $$;

-- Permisos de las funciones nuevas
do $$
declare f text;
begin
  foreach f in array array[
    'extender_contrato(text, integer, text)', 'anular_contrato(text, text)',
    'crear_ot(text, text, text, integer, timestamptz)', 'iniciar_ot(text)', 'terminar_ot(text)',
    'ingresar_repuesto(text, integer)', 'registrar_conteo(text, integer)', 'resolver_ajuste(integer, boolean)',
    'registrar_canibalizacion(text, text, text, text, integer, text, integer)', 'reponer_pieza(integer)',
    'crear_compra(text, integer, integer, text, text, text, text)', 'aprobar_compra(integer, boolean)', 'recibir_compra(integer, text)',
    'resolver_revision(text, text)'] loop
    execute format('revoke execute on function public.%s from public, anon', f);
    execute format('grant execute on function public.%s to authenticated', f);
  end loop;
end $$;
