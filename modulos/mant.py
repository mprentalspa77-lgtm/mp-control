"""Mantenciones: crear, iniciar y terminar órdenes de trabajo (OT). Al terminar una preventiva se actualiza el último servicio del equipo."""
from datetime import datetime, time, timedelta
import streamlit as st
from core import calculos as c, db, validaciones as val
from core.ui import html, esc, ahora, a_fecha, dia_corto, tag, TZ, R, A, V, N
from modulos._comun import mostrar_flash, llamar

LIVE = True


def _fila(d, o, ub) -> None:
    e = d.equipo(o["codigo_equipo"])
    rep = d.repuesto(o["id_repuesto"])
    falta = c.falta_ot(d, o)
    marcas = ""
    if o["estado"] != "Completada":
        atraso = c.dias_atraso_ot(o)
        if atraso:
            marcas += " " + tag(f"ATRASADA {atraso} DÍA{'S' if atraso > 1 else ''}", R)
        if rep and rep.get("stock_actual") is not None and rep["stock_actual"] < falta:
            marcas += " " + tag(f"FALTA REPUESTO · hay {rep['stock_actual']} y se necesitan {falta}", R)
        if e and e["ubicacion"] in ("arriendo", "patio-sin"):
            marcas += " " + tag("EQUIPO FUERA DEL TALLER", A)
    cuando = {"Programada": f"programada {dia_corto(a_fecha(o['fecha_programada']))}", "En curso": f"iniciada {dia_corto(a_fecha(o['fecha_inicio']))}" if o.get("fecha_inicio") else "",
              "Completada": f"terminada {dia_corto(a_fecha(o['fecha_termino']))}" if o.get("fecha_termino") else ""}[o["estado"]]
    izq, der = st.columns([4, 1.2], vertical_alignment="center")
    izq.markdown(f"**{o['ot']}** · {o['tipo_trabajo']}{'' if not marcas else ''}")
    izq.caption(f"{o['codigo_equipo']} ({ub.get(e['ubicacion'], e['ubicacion']) if e else '—'}) · {o['cantidad_plan']} × {rep['nombre'] if rep else o['id_repuesto']} · {cuando}")
    if marcas:
        html(marcas)
    if o["estado"] == "Programada" and der.button("Iniciar", key=f"ot_ini_{o['ot']}", type="primary"):
        llamar("iniciar_ot", {"p_ot": o["ot"]}, ok=f"{o['ot']} iniciada: el equipo {o['codigo_equipo']} pasó al taller.")
    elif o["estado"] == "En curso" and der.button("Terminar", key=f"ot_fin_{o['ot']}", type="primary"):
        res = llamar("terminar_ot", {"p_ot": o["ot"]}, recargar=False)
        if res:
            from modulos._comun import flash
            flash(f"{o['ot']} terminada." + (" Se actualizó el último servicio del equipo." if res.get("servicio_actualizado") else ""))
            st.rerun()


def render() -> None:
    mostrar_flash()
    d = c.cargar()
    ub = {u["codigo"]: u["etiqueta"] for u in db.tabla("cat_ubicaciones", ttl=300)}
    tipos = [t["tipo_trabajo"] for t in db.tabla("cat_tipos_trabajo", ttl=300)]
    izq, der = st.columns([1.55, 1])
    with izq.container(key="card_ots"):
        html('<h3>Órdenes de trabajo</h3><p class="help">Una orden se crea, se inicia cuando el equipo entra al taller y se termina al cerrar el trabajo. Avisa si falta un repuesto.</p>')
        grupos = {"Programadas": [o for o in d.ordenes if o["estado"] == "Programada"], "En curso": [o for o in d.ordenes if o["estado"] == "En curso"],
                  "Completadas": sorted([o for o in d.ordenes if o["estado"] == "Completada"], key=lambda o: o["fecha_termino"] or "", reverse=True)[:15]}
        n_atr = sum(1 for o in grupos["Programadas"] if c.dias_atraso_ot(o))
        if n_atr:
            st.warning(f"{n_atr} orden{'es' if n_atr > 1 else ''} programada{'s' if n_atr > 1 else ''} con la fecha vencida.")
        total_comp = sum(1 for o in d.ordenes if o["estado"] == "Completada")
        tabs = st.tabs([f"{k} ({total_comp if k == 'Completadas' else len(v)})" for k, v in grupos.items()])
        for tab, lista in zip(tabs, grupos.values()):
            with tab:
                if not lista:
                    st.caption("No hay órdenes en este estado.")
                elif lista[0]["estado"] == "Completada" and total_comp > len(lista):
                    st.caption(f"Se muestran las {len(lista)} más recientes de {total_comp}.")
                for o in sorted(lista, key=lambda x: x["fecha_programada"]) if lista and lista[0]["estado"] != "Completada" else lista:
                    _fila(d, o, ub)
    with der.container(key="card_nueva_ot"):
        html('<h3>Nueva orden de trabajo</h3><p class="help">Elige el equipo, el trabajo y el repuesto que se usará.</p>')
        equipos = [e["codigo_equipo"] for e in d.equipos]
        pref = st.session_state.pop("ot_pref", None)
        if pref in equipos:
            st.session_state["ot_equipo"] = pref
        cod = st.selectbox("Equipo", equipos, index=None, placeholder="— Elige un equipo —", key="ot_equipo", format_func=lambda k: f"{k} · {d.equipo(k)['nombre']}")
        tipo = st.selectbox("Tipo de trabajo", tipos, index=None, placeholder="— Elige el trabajo —", key="ot_tipo")
        rep = st.selectbox("Repuesto a usar", [r["id_repuesto"] for r in d.repuestos], index=None, placeholder="— Elige el repuesto —", key="ot_rep",
                           format_func=lambda k: d.repuesto(k)["nombre"])
        cant = st.text_input("Cantidad planificada", key="ot_cant", placeholder="Solo números enteros", max_chars=4)
        fecha = st.date_input("Fecha programada", value=(ahora() + timedelta(days=1)).date(), min_value=ahora().date(), key="ot_fecha", format="DD/MM/YYYY")
        if st.button("Crear orden", type="primary", key="ot_crear"):
            r = val.entero(cant, 1)
            errores = [m for ok, m in [(cod, "Elige el equipo."), (tipo, "Elige el tipo de trabajo."), (rep, "Elige el repuesto."), (r.ok, r.mensaje)] if not ok]
            for e in errores:
                st.error(e)
            if not errores:
                res = llamar("crear_ot", {"p_codigo_equipo": cod, "p_tipo": tipo, "p_id_repuesto": rep, "p_cantidad": r.valor,
                                          "p_fecha_programada": datetime.combine(fecha, time(10, 0)).replace(tzinfo=TZ).isoformat()}, recargar=False)
                if res:
                    from modulos._comun import flash
                    for k in ("ot_equipo", "ot_tipo", "ot_rep", "ot_cant"):
                        st.session_state.pop(k, None)
                    flash(f"Orden {res['ot']} creada.")
                    st.rerun()
