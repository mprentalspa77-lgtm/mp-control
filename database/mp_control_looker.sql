-- =====================================================================
-- MP CONTROL · Vistas para el dashboard de Looker Studio (versión 2, reemplaza a la anterior).
-- Looker Studio se conecta DIRECTO a Supabase (conector PostgreSQL), no pasa por Excel ni por la app.
-- Ejecutar DESPUÉS de mp_control_cambios_hito3c.sql. Se puede repetir sin problema.
-- Seguridad: Looker usa un usuario propio de SOLO LECTURA que ve únicamente estas vistas (lk_*).
--            Las vistas no se exponen a la API pública de Supabase (anon/authenticated no pueden leerlas).
-- Las columnas ya vienen con nombres claros y listas para graficar (no hace falta crear campos calculados para lo básico).
-- =====================================================================
drop view if exists lk_kpis, lk_flota, lk_trazabilidad_horometro, lk_consumo_mensual, lk_reposicion, lk_stock, lk_ordenes_trabajo,
                    lk_contratos, lk_recepciones, lk_clima, lk_actividad, lk_parametros cascade;

create view lk_parametros as
select max(case when parametro = 'intervalo_mantencion_h' then valor::numeric end) as intervalo_h,
       max(case when parametro = 'limite_sin_servicio_h' then valor::numeric end) as limite_h,
       max(case when parametro = 'umbral_proxima_h' then valor::numeric end) as umbral_h,
       max(case when parametro = 'horas_uso_dia' then valor::numeric end) as uso_dia_h,
       max(case when parametro = 'plazo_reposicion_dias' then valor::numeric end) as plazo_dias
from config;

-- FLOTA: una fila por equipo, con su estado actual, cliente, horas y estado de mantención (mismas reglas de la app)
create view lk_flota as
with base as (
  select e.*, ct.num_contrato, ct.fecha_salida, cl.nombre as cliente, ct.destino, p.intervalo_h, p.limite_h, p.umbral_h,
         e.horometro_h + case
           when e.ubicacion = 'arriendo' and ct.fecha_salida is not null then greatest(0, extract(epoch from (least(now(), ct.fecha_termino_original + make_interval(days => coalesce((select sum(x.dias) from extensiones_contrato x where x.num_contrato = ct.num_contrato), 0)::int)) - ct.fecha_salida)) / 86400) * p.uso_dia_h
           when e.ubicacion = 'patio-sin' and ct.fecha_salida is not null and e.patio_sin_desde is not null then greatest(0, extract(epoch from (e.patio_sin_desde - ct.fecha_salida)) / 86400) * p.uso_dia_h
           else 0 end as ho_est
  from equipos e cross join lk_parametros p
  left join lateral (select * from contratos c where c.codigo_equipo = e.codigo_equipo and c.estado = 'Vigente' limit 1) ct on true
  left join clientes cl on cl.id_cliente = ct.id_cliente
  where e.activo = 'Sí')
select b.codigo_equipo, b.nombre as equipo, b.id_categoria as categoria, b.ubicacion, coalesce(u.etiqueta, b.ubicacion) as estado_actual,
       b.num_contrato, b.cliente, b.destino, b.horometro_h, b.ultimo_servicio_h, round(b.ho_est)::int as horometro_estimado_h,
       (round(b.ho_est) - coalesce(b.ultimo_servicio_h, b.horometro_h))::int as horas_desde_servicio,
       (coalesce(b.ultimo_servicio_h, b.horometro_h) + b.intervalo_h - round(b.ho_est))::int as horas_para_servicio,
       case when b.ubicacion = 'desm' then 'DESMANTELADO'
            when round(b.ho_est) - coalesce(b.ultimo_servicio_h, b.horometro_h) > b.limite_h then 'SOBRE EL LÍMITE SIN SERVICIO'
            when coalesce(b.ultimo_servicio_h, b.horometro_h) + b.intervalo_h - round(b.ho_est) <= 0 then 'TOCA AHORA'
            when coalesce(b.ultimo_servicio_h, b.horometro_h) + b.intervalo_h - round(b.ho_est) <= b.umbral_h then 'PRÓXIMA'
            else 'AL DÍA' end as estado_mantencion,
       b.tarifa_diaria_clp,
       case when b.ubicacion = 'patio-sin' and b.patio_sin_desde is not null then floor(extract(epoch from (now() - b.patio_sin_desde)) / 86400)::int else 0 end as dias_sin_registro,
       case when b.ubicacion = 'patio-sin' and b.patio_sin_desde is not null and b.tarifa_diaria_clp is not null
            then floor(extract(epoch from (now() - b.patio_sin_desde)) / 86400)::int * b.tarifa_diaria_clp else 0 end as monto_potencial_clp,
       (b.ubicacion = 'arriendo')::int as en_arriendo, (b.ubicacion = 'patio-reg')::int as disponible,
       (b.ubicacion = 'patio-sin')::int as sin_registro, (b.ubicacion = 'taller')::int as en_taller, (b.ubicacion = 'revision')::int as en_revision
from base b left join cat_ubicaciones u on u.codigo = b.ubicacion;

-- STOCK: stock contra mínimo y proyectado (descuenta lo que consumirán las órdenes y suma lo que viene en camino)
create view lk_stock as
select r.id_repuesto, r.nombre as repuesto, r.unidad, r.stock_actual, r.stock_minimo,
       coalesce(cp.consumo, 0)::int as consumo_programado, coalesce(ec.camino, 0)::int as en_camino,
       (r.stock_actual - coalesce(cp.consumo, 0) + coalesce(ec.camino, 0))::int as stock_proyectado,
       greatest(0, r.stock_minimo - (r.stock_actual - coalesce(cp.consumo, 0) + coalesce(ec.camino, 0)))::int as sugerido_pedir,
       case when r.stock_actual < r.stock_minimo * 0.6 then 'URGENTE' when r.stock_actual < r.stock_minimo then 'BAJO MÍNIMO' else 'AL DÍA' end as estado_stock,
       (r.stock_actual < r.stock_minimo) as bajo_minimo,
       (r.stock_actual - coalesce(cp.consumo, 0) + coalesce(ec.camino, 0) < r.stock_minimo) as faltara,
       r.precio_unitario_clp, (r.stock_actual * r.precio_unitario_clp) as valor_en_stock_clp
from repuestos r
left join lateral (select sum(greatest(0, o.cantidad_plan - coalesce((select sum(u.cantidad) from uso_repuestos u where u.ot = o.ot and u.id_repuesto = o.id_repuesto), 0))) as consumo
                   from ordenes_trabajo o where o.id_repuesto = r.id_repuesto and o.estado <> 'Completada') cp on true
left join lateral (select sum(c.cantidad) as camino from compras c where c.id_repuesto = r.id_repuesto and c.estado = 'Aprobada') ec on true
where r.activo = 'Sí' and r.controla_stock = 'Sí';

-- INDICADOR DE CONSUMO: unidades y pesos consumidos por mes, repuesto y equipo
create view lk_consumo_mensual as
select date_trunc('month', u.fecha_hora at time zone 'America/Santiago')::date as mes, to_char(u.fecha_hora at time zone 'America/Santiago', 'YYYY-MM') as mes_texto,
       u.id_repuesto, r.nombre as repuesto, r.unidad, u.codigo_equipo, e.nombre as equipo,
       sum(u.cantidad)::int as unidades, sum(u.cantidad * coalesce(u.precio_unitario_clp, r.precio_unitario_clp, 0)) as costo_clp, count(*)::int as usos
from uso_repuestos u join repuestos r on r.id_repuesto = u.id_repuesto left join equipos e on e.codigo_equipo = u.codigo_equipo
group by 1, 2, 3, 4, 5, 6, 7;

-- INDICADOR DE REPOSICIÓN: tiempo entre el pedido y la recepción, y cumplimiento del plazo objetivo
create view lk_reposicion as
select c.id_compra, date_trunc('month', c.fecha_hora at time zone 'America/Santiago')::date as mes_pedido, c.id_repuesto, r.nombre as repuesto,
       c.origen, c.estado, c.cantidad, c.precio_unitario_clp, (c.cantidad * c.precio_unitario_clp) as monto_clp, pv.nombre as proveedor,
       c.fecha_hora as fecha_pedido, c.fecha_aprobacion, c.fecha_recepcion,
       round((extract(epoch from (c.fecha_recepcion - c.fecha_hora)) / 86400)::numeric, 1) as dias_reposicion,
       case when c.fecha_recepcion is null then null else (extract(epoch from (c.fecha_recepcion - c.fecha_hora)) / 86400 <= p.plazo_dias) end as dentro_de_plazo,
       (c.estado = 'Aprobada' and extract(epoch from (now() - coalesce(c.fecha_aprobacion, c.fecha_hora))) / 86400 > p.plazo_dias) as atrasada,
       p.plazo_dias as plazo_objetivo_dias
from compras c join repuestos r on r.id_repuesto = c.id_repuesto left join proveedores pv on pv.id_proveedor = c.id_proveedor cross join lk_parametros p;

-- MANTENCIONES: órdenes de trabajo
create view lk_ordenes_trabajo as
select o.ot, o.codigo_equipo, e.nombre as equipo, o.tipo_trabajo, (o.tipo_trabajo like 'Mantención preventiva%') as es_preventiva, r.nombre as repuesto,
       o.cantidad_plan, o.estado, o.fecha_programada, o.fecha_creacion, o.fecha_inicio, o.fecha_termino,
       date_trunc('month', coalesce(o.fecha_termino, o.fecha_programada) at time zone 'America/Santiago')::date as mes,
       round((extract(epoch from (coalesce(o.fecha_termino, now()) - o.fecha_inicio)) / 86400)::numeric, 1) as dias_en_taller,
       (o.estado <> 'Completada' and o.fecha_programada < now()) as atrasada,
       o.creada_por, o.completada_por
from ordenes_trabajo o left join equipos e on e.codigo_equipo = o.codigo_equipo left join repuestos r on r.id_repuesto = o.id_repuesto;

-- CONTRATOS y trazabilidad del horómetro (con cuántas horas salió y volvió cada equipo).
-- Se arma desde las tablas base (no desde las vistas de la app, que dependen de los permisos de quien consulta).
create view lk_contratos as
with c as (
  select ct.*, coalesce((select sum(x.dias) from extensiones_contrato x where x.num_contrato = ct.num_contrato), 0)::int as dias_ext
  from contratos ct where ct.estado <> 'Anulado'),
c2 as (select c.*, c.fecha_termino_original + make_interval(days => c.dias_ext) as termino_actual from c)
select c2.num_contrato, c2.codigo_equipo, e.nombre as equipo, cl.nombre as cliente, c2.destino, c2.fecha_salida, c2.fecha_termino_original as termino_original,
       c2.dias_ext as dias_extendidos, c2.termino_actual, c2.estado,
       case when c2.estado = 'Vigente' and c2.termino_actual < now() then 'Vencido'
            when c2.estado = 'Vigente' and c2.termino_actual < now() + interval '3 days' then 'Por vencer'
            else c2.estado end as estado_operativo,
       case when c2.estado = 'Vigente' and c2.termino_actual < now() then ceil(extract(epoch from (now() - c2.termino_actual)) / 86400)::int
            when c2.estado = 'Cerrado' and c2.fecha_llegada_real is not null then greatest(0, ceil(extract(epoch from (c2.fecha_llegada_real - c2.termino_actual)) / 86400)::int)
            else 0 end as dias_atraso,
       c2.horometro_salida_h, r.fecha_llegada_fisica as fecha_llegada, r.horometro_h as horometro_llegada_h, (r.horometro_h - c2.horometro_salida_h) as horas_uso,
       date_trunc('month', c2.fecha_salida at time zone 'America/Santiago')::date as mes_salida
from c2 left join equipos e on e.codigo_equipo = c2.codigo_equipo left join clientes cl on cl.id_cliente = c2.id_cliente
left join lateral (select * from recepciones x where x.num_contrato = c2.num_contrato order by x.id_recepcion desc limit 1) r on true;
create view lk_trazabilidad_horometro as select * from lk_contratos;

-- RECEPCIONES: demora entre la llegada física y el registro (sin enlaces a las fotos)
create view lk_recepciones as
select r.id_recepcion, r.codigo_equipo, e.nombre as equipo, r.fecha_llegada_fisica as fecha_llegada, r.fecha_registro,
       round((extract(epoch from (r.fecha_registro - r.fecha_llegada_fisica)) / 3600)::numeric, 1) as demora_horas,
       r.estado_fisico, ef.requiere_revision, r.horometro_h, r.registrado_por, date_trunc('month', r.fecha_registro at time zone 'America/Santiago')::date as mes
from recepciones r left join equipos e on e.codigo_equipo = r.codigo_equipo left join cat_estados_fisicos ef on ef.estado_fisico = r.estado_fisico;

-- CLIMA (lo guarda la app cada hora): histórico de 7 días y pronóstico de 7 días
create view lk_clima as
select fecha, ciudad, temp_max, temp_min, round((temp_max + temp_min) / 2, 1) as temp_media, precipitacion_mm, condicion, (fecha > (now() at time zone 'America/Santiago')::date) as es_pronostico
from clima_diario;

-- ACTIVIDAD de la app (cuántos movimientos por día y módulo; sin datos personales ni detalles)
create view lk_actividad as
select (fecha_hora at time zone 'America/Santiago')::date as fecha, modulo, count(*)::int as movimientos, count(distinct usuario)::int as usuarios
from bitacora group by 1, 2;

-- INDICADORES RESUMEN: una sola fila para las tarjetas del resumen ejecutivo
create view lk_kpis as
select (select count(*) from lk_flota) as equipos_total,
       (select count(*) from lk_flota where ubicacion = 'arriendo') as en_arriendo,
       (select count(*) from lk_flota where ubicacion = 'patio-reg') as disponibles,
       (select count(*) from lk_flota where ubicacion = 'patio-sin') as sin_registro,
       (select count(*) from lk_flota where ubicacion = 'taller') as en_taller,
       (select count(*) from lk_flota where ubicacion = 'revision') as en_revision,
       (select coalesce(sum(dias_sin_registro), 0) from lk_flota) as dias_arriendo_sin_respaldo,
       (select coalesce(sum(monto_potencial_clp), 0) from lk_flota) as monto_potencial_clp,
       (select count(*) from lk_flota where estado_mantencion in ('TOCA AHORA', 'SOBRE EL LÍMITE SIN SERVICIO')) as equipos_con_servicio_vencido,
       (select count(*) from lk_stock where bajo_minimo) as repuestos_bajo_minimo,
       (select count(*) from lk_stock where faltara) as repuestos_que_faltaran,
       (select count(*) from compras where estado = 'Pendiente') as compras_por_aprobar,
       (select count(*) from lk_reposicion where atrasada) as pedidos_atrasados,
       (select round(avg(dias_reposicion), 1) from lk_reposicion where dias_reposicion is not null) as dias_medio_reposicion,
       (select round(100.0 * avg(case when dentro_de_plazo then 1 else 0 end), 0) from lk_reposicion where dentro_de_plazo is not null) as pct_reposicion_en_plazo,
       (select count(*) from lk_ordenes_trabajo where estado <> 'Completada') as ot_abiertas,
       (select coalesce(sum(costo_clp), 0) from lk_consumo_mensual where mes = date_trunc('month', now() at time zone 'America/Santiago')::date) as consumo_mes_clp,
       (select coalesce(sum(costo_clp), 0) from lk_consumo_mensual where mes = (date_trunc('month', now() at time zone 'America/Santiago') - interval '1 month')::date) as consumo_mes_anterior_clp,
       (select temp_max from lk_clima where fecha = (now() at time zone 'America/Santiago')::date) as clima_temp_max_hoy,
       (select condicion from lk_clima where fecha = (now() at time zone 'America/Santiago')::date) as clima_condicion_hoy,
       now() as actualizado;

-- Las vistas solo las lee el usuario de Looker; la API pública de Supabase no las ve.
revoke all on lk_parametros, lk_kpis, lk_flota, lk_trazabilidad_horometro, lk_consumo_mensual, lk_reposicion, lk_stock, lk_ordenes_trabajo,
              lk_contratos, lk_recepciones, lk_clima, lk_actividad from public, anon, authenticated;

do $$ begin
  if not exists (select 1 from pg_roles where rolname = 'looker_ro') then create role looker_ro nologin; end if;
end $$;
grant usage on schema public to looker_ro;
grant select on lk_kpis, lk_flota, lk_trazabilidad_horometro, lk_consumo_mensual, lk_reposicion, lk_stock, lk_ordenes_trabajo,
                lk_contratos, lk_recepciones, lk_clima, lk_actividad to looker_ro;

-- PASO MANUAL (una sola vez): ponerle contraseña y permitir el ingreso. Cambia el texto por una contraseña larga propia
-- y NO la subas a GitHub:
--   alter role looker_ro with login password 'ESCRIBE-AQUI-UNA-CLAVE-LARGA';
