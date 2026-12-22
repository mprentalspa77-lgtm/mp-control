-- Data Studio: el horómetro estimado usa la misma regla que la app.
-- Ejecutar UNA vez en Supabase > SQL Editor. Reemplaza solo la vista lk_flota (conserva permisos y conexión).
create or replace view lk_flota as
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
