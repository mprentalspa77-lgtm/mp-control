"""Salidas y contratos: registrar la salida (con su horómetro), extender y anular contratos, y ver todos los contratos."""
from datetime import datetime, time, timedelta
import pandas as pd
import streamlit as st
from core import calculos as c, db, validaciones as val
from core.ui import html, esc, ahora, a_fecha, dia_corto, TZ, tag, R, A, V, N
from modulos._comun import flash, mostrar_flash, llamar

LIVE = True


def _salida(d) -> None:
    disponibles = [e for e in d.equipos if e["ubicacion"] == "patio-reg"]
    clientes = [x for x in db.tabla("clientes", ttl=60) if x.get("activo") == "Sí"]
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
        ho_txt = st.text_input("Horómetro de salida (horas)", value=str(minimo) if sel else "", key=f"sal_ho_{codigo}", max_chars=7, placeholder="Solo números enteros")
        ho = val.horometro(ho_txt, minimo) if ho_txt.strip() else None
        if ho is not None and not ho.ok:
            st.markdown(f":red[{ho.mensaje.replace('con la que salió el equipo', 'registrada del equipo')}]")
        if st.button("Registrar salida", type="primary", key="sal_guardar"):
            errores = [m for ok, m in [(sel, "Elige el equipo."), (cli, "Elige el cliente."), (destino.strip(), "Escribe el destino."),
                                       (ho is not None and ho.ok, ho.mensaje if ho else "Escribe el horómetro de salida.")] if not ok]
            for e in errores:
                st.error(e)
            if not errores:
                res = llamar("registrar_salida", {"p_codigo_equipo": codigo, "p_id_cliente": cli, "p_destino": destino,
                                                  "p_fecha_termino": datetime.combine(f, h).replace(tzinfo=TZ).isoformat(), "p_horometro": ho.valor}, recargar=False)
                if res:
                    for k in ("sal_equipo", "sal_cli", "sal_destino"):
                        st.session_state.pop(k, None)
                    flash(f"Salida registrada: contrato {res['num_contrato']}, {codigo} salió con {ho.valor} h.")
                    st.rerun()


def _gestion(d) -> None:
    vigentes = {x["num_contrato"]: x for x in d.contratos if x["estado"] == "Vigente"}
    with st.container(key="card_gestion"):
        html('<h3>Extender o anular un contrato</h3><p class="help">Extender suma días al término (queda guardado quién lo hizo). Anular sirve cuando una salida se registró por error: el equipo vuelve al patio.</p>')
        if not vigentes:
            st.info("No hay contratos vigentes.")
            return
        num = st.selectbox("Contrato vigente", list(vigentes), index=None, placeholder="— Elige un contrato —", key="ct_sel",
                           format_func=lambda k: f"{k} · {vigentes[k]['codigo_equipo']} · {vigentes[k]['cliente']} · vence {dia_corto(a_fecha(vigentes[k]['termino_actual']))}")
        if not num:
            return
        ct = vigentes[num]
        fin = a_fecha(ct["termino_actual"])
        atraso = (ahora() - fin).days if fin < ahora() else 0
        st.caption(f"{ct['codigo_equipo']} · {ct['destino']} · salió {dia_corto(a_fecha(ct['fecha_salida']))} · término actual {dia_corto(fin)}"
                   + (f" · VENCIDO hace {atraso} día(s)" if atraso else ""))
        izq, der = st.columns(2)
        with izq:
            st.markdown("**Extender contrato**")
            dias = st.text_input("Días a extender", key=f"ct_dias_{num}", placeholder="Ej. 7", max_chars=3)
            motivo = st.text_input("Motivo (opcional)", key=f"ct_mot_{num}")
            if st.button("Extender contrato", type="primary", key=f"ct_ext_{num}"):
                r = val.entero(dias, 1, "Los días deben ser un número entero entre 1 y 365.")
                if not r.ok or r.valor > 365:
                    st.error("Los días deben ser un número entero entre 1 y 365.")
                else:
                    llamar("extender_contrato", {"p_num": num, "p_dias": r.valor, "p_motivo": motivo or None}, ok=f"Contrato {num} extendido {r.valor} día(s).")
        with der:
            st.markdown("**Anular contrato**")
            motivo_a = st.text_area("Motivo de la anulación (obligatorio)", key=f"ct_anu_mot_{num}", height=90)
            seguro = st.checkbox("Confirmo que quiero anular este contrato", key=f"ct_anu_ok_{num}")
            if st.button("Anular contrato", key=f"ct_anu_{num}"):
                if len(motivo_a.strip()) < 5:
                    st.error("Escribe el motivo de la anulación (mínimo 5 letras).")
                elif not seguro:
                    st.error("Marca la casilla para confirmar la anulación.")
                else:
                    llamar("anular_contrato", {"p_num": num, "p_motivo": motivo_a}, ok=f"Contrato {num} anulado. El equipo volvió al patio.")


def render() -> None:
    mostrar_flash()
    d = c.cargar()
    t1, t2, t3 = st.tabs(["Registrar salida", "Extender o anular", "Todos los contratos"])
    with t1:
        _salida(d)
    with t2:
        _gestion(d)
    with t3:
        filas = [{"Contrato": x["num_contrato"], "Equipo": x["codigo_equipo"], "Cliente": x.get("cliente"), "Destino": x.get("destino"),
                  "Salió": a_fecha(x["fecha_salida"]).strftime("%d-%m-%Y %H:%M"), "Término actual": a_fecha(x["termino_actual"]).strftime("%d-%m-%Y %H:%M"),
                  "Estado": x.get("estado_operativo") or x["estado"]} for x in sorted(d.contratos, key=lambda z: z["fecha_salida"], reverse=True)]
        st.dataframe(pd.DataFrame(filas), width="stretch", hide_index=True)
