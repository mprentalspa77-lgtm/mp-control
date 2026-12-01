"""Uso de repuestos: indicador de consumo (arriba) y registro de usos (descuenta stock; exige justificación si supera lo planificado)."""
import streamlit as st
from core import calculos as c, db, validaciones as val
from core.ui import html, esc, a_fecha, estampa, tag, N
from modulos._comun import mostrar_flash, llamar
from modulos._indicadores_ui import bloque_consumo

LIVE = True


def render() -> None:
    mostrar_flash()
    bloque_consumo()
    d = c.cargar()
    st.write("")
    izq, der = st.columns([1, 1.2])
    with izq.container(key="card_uso_form"):
        html('<h3>Registrar uso de repuesto</h3><p class="help">Descuenta el stock solo. Si lo asocias a una orden y usas más de lo planificado, debes explicar el motivo.</p>')
        eq = st.selectbox("Equipo", [e["codigo_equipo"] for e in d.equipos], index=None, placeholder="— Elige un equipo —", key="uso_eq", format_func=lambda k: f"{k} · {d.equipo(k)['nombre']}")
        rep = st.selectbox("Repuesto", [r["id_repuesto"] for r in d.repuestos], index=None, placeholder="— Elige el repuesto —", key="uso_rep",
                           format_func=lambda k: f"{d.repuesto(k)['nombre']}" + (f" · hay {d.repuesto(k)['stock_actual']}" if d.repuesto(k).get("stock_actual") is not None else ""))
        ots = [o for o in d.ordenes if o["estado"] != "Completada" and o["codigo_equipo"] == eq and o["id_repuesto"] == rep] if eq and rep else []
        usado = lambda o: sum(u["cantidad"] for u in d.usos if u["ot"] == o["ot"] and u["id_repuesto"] == o["id_repuesto"])
        ot = st.selectbox("Orden de trabajo (opcional)", [o["ot"] for o in ots], index=None, placeholder="Sin orden asociada", key="uso_ot",
                          format_func=lambda k: next(f"{o['ot']} · plan {o['cantidad_plan']} · usado {usado(o)}" for o in ots if o["ot"] == k))
        cant = st.text_input("Cantidad usada", key="uso_cant", placeholder="Solo números enteros", max_chars=4)
        r = val.entero(cant, 1) if cant.strip() else None
        sel_ot = next((o for o in ots if o["ot"] == ot), None)
        exige = bool(sel_ot and r and r.ok and usado(sel_ot) + r.valor > sel_ot["cantidad_plan"])
        just = st.text_input("Justificación" + (" (obligatoria: superas lo planificado)" if exige else " (opcional)"), key="uso_just")
        if r is not None and not r.ok:
            st.markdown(f":red[{r.mensaje}]")
        if exige and not just.strip():
            st.markdown(f":red[Superas lo planificado de la orden ({sel_ot['cantidad_plan']}): explica el motivo.]")
        if st.button("Registrar uso", type="primary", key="uso_ok"):
            errores = [m for ok, m in [(eq, "Elige el equipo."), (rep, "Elige el repuesto."), (r is not None and r.ok, r.mensaje if r else "Escribe la cantidad."),
                                       (not exige or just.strip(), f"Superas lo planificado de la orden ({sel_ot['cantidad_plan'] if sel_ot else ''}): explica el motivo.")] if not ok]
            for e in errores:
                st.error(e)
            if not errores:
                llamar("registrar_uso_repuesto", {"p_id_repuesto": rep, "p_cantidad": r.valor, "p_codigo_equipo": eq, "p_ot": ot, "p_justificacion": just or None},
                       ok=f"Uso registrado: {r.valor} × {d.repuesto(rep)['nombre']} en {eq}.")
    with der.container(key="card_uso_lista"):
        html('<h3>Últimos usos</h3><p class="help">Cada consumo con su equipo, orden y responsable.</p>')
        usos = db.tabla("uso_repuestos", orden="fecha_hora", desc=True, limite=10)
        if not usos:
            st.caption("Aún no hay usos registrados.")
        for u in usos:
            rr = d.repuesto(u["id_repuesto"])
            html(f'<div class="row"><div><b>{u["cantidad"]} × {esc(rr["nombre"] if rr else u["id_repuesto"])}</b>'
                 f'<div class="m" style="font-size:12px">{esc(u["codigo_equipo"])}{" · " + esc(u["ot"]) if u.get("ot") else ""} · {estampa(a_fecha(u["fecha_hora"]))} · {esc(u["registrado_por"])}'
                 + (f' · «{esc(u["justificacion"])}»' if u.get("justificacion") else "") + '</div></div></div>')
