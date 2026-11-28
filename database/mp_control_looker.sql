-- =====================================================================
-- MP CONTROL · Vistas para el dashboard de Looker Studio (Data Studio).
-- Looker Studio se conecta DIRECTO a Supabase (conector PostgreSQL), no pasa por Excel ni por la app.
-- Ejecutar DESPUÉS de mp_control_cambios_hito3.sql. Se puede repetir sin problema.
-- Seguridad: Looker usa un usuario propio de SOLO LECTURA que ve únicamente estas vistas.
--            Las vistas no se exponen a la API pública de Supabase (anon/authenticated no pueden leerlas).
-- =====================================================================

create or replace view lk_flota as
select e.codigo_equipo, e.nombre, e.id_categoria, e.ubicacion, e.horometro_h, e.ultimo_servicio_h,
       (e.horometro_h - coalesce(e.ultimo_servicio_h, e.horometro_h)) as horas_desde_servicio, e.tarifa_diaria_clp,
       (e.ubicacion = 'patio-sin') as sin_registro,
       case when e.patio_sin_desde is not null then floor(extract(epoch from (now() - e.patio_sin_desde)) / 86400)::int end as dias_sin_registro
from equipos e where e.activo = 'Sí';

create or replace view lk_trazabilidad_horometro as
select c.codigo_equipo, c.num_contrato, cl.nombre as cliente, c.fecha_salida, c.horometro_salida_h,
       r.fecha_llegada_fisica as fecha_llegada, r.horometro_h as horometro_llegada_h,
       r.horometro_h - c.horometro_salida_h as horas_uso, c.estado
from contratos c
left join clientes cl on cl.id_cliente = c.id_cliente
left join lateral (select * from recepciones x where x.num_contrato = c.num_contrato order by x.id_recepcion desc limit 1) r on true
where c.estado <> 'Anulado';

-- INDICADOR DE CONSUMO: unidades y pesos consumidos por mes, repuesto y equipo.
create or replace view lk_consumo_mensual as
select to_char(u.fecha_hora at time zone 'America/Santiago', 'YYYY-MM') as mes, u.id_repuesto, r.nombre as repuesto, r.unidad, u.codigo_equipo,
       sum(u.cantidad) as unidades, sum(u.cantidad * coalesce(u.precio_unitario_clp, r.precio_unitario_clp, 0)) as costo_clp, count(*) as usos
from uso_repuestos u join repuestos r on r.id_repuesto = u.id_repuesto
group by 1, 2, 3, 4, 5;

-- INDICADOR DE REPOSICIÓN: tiempo entre el pedido y la recepción, y cumplimiento del plazo objetivo (tabla config).
create or replace view lk_reposicion as
select c.id_compra, to_char(c.fecha_hora at time zone 'America/Santiago', 'YYYY-MM') as mes_pedido, c.id_repuesto, r.nombre as repuesto,
       c.origen, c.estado, c.cantidad, c.fecha_hora as fecha_pedido, c.fecha_aprobacion, c.fecha_recepcion,
       round(extract(epoch from (c.fecha_recepcion - c.fecha_hora)) / 86400, 1) as dias_reposicion,
       (extract(epoch from (c.fecha_recepcion - c.fecha_hora)) / 86400 <= (select valor::numeric from config where parametro = 'plazo_reposicion_dias')) as dentro_de_plazo
from compras c join repuestos r on r.id_repuesto = c.id_repuesto;

create or replace view lk_stock as
select r.id_repuesto, r.nombre, r.unidad, r.stock_actual, r.stock_minimo, (r.stock_actual < r.stock_minimo) as bajo_minimo
from repuestos r where r.activo = 'Sí' and r.controla_stock = 'Sí';

-- Las vistas solo las lee el usuario de Looker; la API pública de Supabase no las ve.
revoke all on lk_flota, lk_trazabilidad_horometro, lk_consumo_mensual, lk_reposicion, lk_stock from public, anon, authenticated;

do $$ begin
  if not exists (select 1 from pg_roles where rolname = 'looker_ro') then create role looker_ro nologin; end if;
end $$;
grant usage on schema public to looker_ro;
grant select on lk_flota, lk_trazabilidad_horometro, lk_consumo_mensual, lk_reposicion, lk_stock to looker_ro;

-- PASO MANUAL (una sola vez): ponerle contraseña y permitir el ingreso. Cambia el texto por una contraseña larga propia
-- y NO la subas a GitHub:
--   alter role looker_ro with login password 'ESCRIBE-AQUI-UNA-CLAVE-LARGA';
