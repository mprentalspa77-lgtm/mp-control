"""Salidas y contratos: registrar la salida de un equipo (con su horómetro de salida) y ver los contratos.
Pendiente (Persona A): extender y anular contratos."""
from datetime import datetime, time, timedelta
import pandas as pd
import streamlit as st
from core import calculos as c, db, validaciones as val
from core.ui import html, ahora, TZ
from modulos._base import en_construccion

LIVE = True


def _salida(d) -> None:
    disponibles = [e for e in d.equipos if e["ubicacion"] == "patio-reg"]
    clientes = [x for x in db.tabla("clientes", ttl=60) if x.get("activo") == "Sí"]
    if st.session_state.get("sal_ok"):
        st.success(st.session_state.pop("sal_ok"))
    with st.container(key="card_salida"):
        html('<h3>Registrar salida de un equipo</h3><p class="help">Solo aparecen equipos disponibles en el patio. El horómetro de salida queda guardado para compararlo cuando el equipo vuelva.</p>')
        if not disponibles:
            st.info("No hay equipos disponibles en el patio.")
            return
        codigo = st.selectbox("Equipo", [e["codigo_equipo"] for e in disponibles], index=None, placeholder="— Elige un equipo —", key="sal_equipo",
                              format_func=lambda k: f"{k} · {d.equipo(k)['nombre']} · {d.equipo(k)['horometro_h']} h")
        sel = d.equipo(codigo) if codigo else None
        cli = st.selectbox("Cliente", [x["id_cliente"] for x in clientes], index=None, placeholder="— Elige un cliente —", key="sal_cli",
                           format_func=lambda k: next(x["nombre"] for x in clientes if x["id_cliente"] == k))
        destino = st.text_input("Destino / obra", key="sal_destino")
        a, b = st.columns(2)
        f = a.date_input("Fecha de término del contrato", value=(ahora() + timedelta(days=30)).date(), min_value=ahora().date() + timedelta(days=1), key="sal_f", format="DD/MM/YYYY")
        h = b.time_input("Hora de término", value=time(10, 0), key="sal_h", step=300)
        minimo = int(sel["horometro_h"]) if sel else 0
        ho_txt = st.text_input("Horómetro de salida (horas)", value=str(minimo) if sel else "", key=f"sal_ho_{codigo}", max_chars=7,
                               placeholder="Solo números enteros")
        ho = val.horometro(ho_txt, minimo) if ho_txt.strip() else None
        if ho is not None and not ho.ok:
            st.markdown(f":red[{ho.mensaje.replace('con la que salió el equipo', 'registrada del equipo')}]")
        if st.button("Registrar salida", type="primary", key="sal_guardar"):
            errores = [m for ok, m in [(sel, "Elige el equipo."), (cli, "Elige el cliente."), (destino.strip(), "Escribe el destino."),
                                       (ho is not None and ho.ok, ho.mensaje if ho else "Escribe el horómetro de salida.")] if not ok]
            for e in errores:
                st.error(e)
            if not errores:
                try:
                    res = db.rpc("registrar_salida", {"p_codigo_equipo": codigo, "p_id_cliente": cli, "p_destino": destino,
                                                      "p_fecha_termino": datetime.combine(f, h).replace(tzinfo=TZ).isoformat(), "p_horometro": ho.valor})
                    for k in ("sal_equipo", "sal_cli", "sal_destino"):
                        st.session_state.pop(k, None)
                    st.session_state["sal_ok"] = f"Salida registrada: contrato {res['num_contrato']}, {codigo} salió con {ho.valor} h."
                    st.rerun()
                except Exception as e:  # noqa: BLE001
                    st.error(f"No se pudo registrar: {db.mensaje_error(e)}")


def render() -> None:
    d = c.cargar()
    _salida(d)
    st.write("")
    st.caption("Contratos")
    st.dataframe(pd.DataFrame(d.contratos), width="stretch", hide_index=True)
    en_construccion("Extender y anular contratos", ["Extender un contrato (registra los días y quién lo hizo).", "Anular un contrato con motivo."], [])
