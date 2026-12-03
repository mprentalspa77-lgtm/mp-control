"""Bitácora de cambios (gerencia): quién hizo qué y cuándo, con filtros; y el detalle de qué datos se modificaron (valor anterior → nuevo)."""
from datetime import timedelta
import pandas as pd
import streamlit as st
from core import db
from core.ui import html, ahora, a_fecha
from modulos._comun import pie_exportar

LIVE = False
MODULOS = ["Acceso", "Recepción", "Bodega", "Compras", "Mantención", "Contratos", "Flota", "Eliminación", "Exportación"]


def render() -> None:
    pie_exportar("bitacora")
    t1, t2, t3 = st.tabs(["Quién hizo qué", "Cambios en los datos", "Cargas de planilla"])
    with t1:
        filas = db.tabla("bitacora", orden="fecha_hora", desc=True, limite=2000, ttl=5)
        usuarios = sorted({f["usuario"] for f in filas if f.get("usuario")})
        with st.container(key="card_bit_filtros"):
            a, b, c1, d1 = st.columns([1.3, 1.3, 1, 1.2])
            us = a.multiselect("Usuario", usuarios, placeholder="Todos los usuarios", key="bit_us")
            md = b.multiselect("Módulo", MODULOS, placeholder="Todos los módulos", key="bit_md")
            desde = c1.date_input("Desde", value=(ahora() - timedelta(days=30)).date(), key="bit_desde", format="DD/MM/YYYY")
            hasta = d1.date_input("Hasta", value=ahora().date(), key="bit_hasta", format="DD/MM/YYYY")
            q = st.text_input("Buscar en la acción o el detalle", key="bit_q", placeholder="Ej. contrato, GEN-014, contraseña")
        vis = [f for f in filas if (not us or f["usuario"] in us) and (not md or f["modulo"] in md) and desde <= a_fecha(f["fecha_hora"]).date() <= hasta
               and (not q or q.lower() in f"{f['accion']} {f.get('detalle') or ''}".lower())]
        st.caption(f"{len(vis)} movimiento(s)")
        st.dataframe(pd.DataFrame([{"Fecha": a_fecha(f["fecha_hora"]).strftime("%d-%m-%Y %H:%M"), "Usuario": f["usuario"], "Módulo": f["modulo"],
                                    "Acción": f["accion"], "Detalle": f.get("detalle") or ""} for f in vis]), width="stretch", hide_index=True)
    with t2:
        html('<p class="help">Cada vez que alguien corrige un dato queda guardado el valor anterior y el nuevo, con el usuario y la hora.</p>')
        hist = db.tabla("historial_cambios", orden="fecha_hora", desc=True, limite=1000, ttl=5)
        tablas = sorted({h["tabla"] for h in hist})
        sel = st.multiselect("Tabla", tablas, placeholder="Todas las tablas", key="hist_t")
        vis = [h for h in hist if not sel or h["tabla"] in sel]
        def legible(h):
            if h["operacion"] == "DELETE":
                return "Registro eliminado"
            return "; ".join(f"{k}: {v.get('antes')} → {v.get('despues')}" for k, v in h["cambios"].items() if isinstance(v, dict))
        st.dataframe(pd.DataFrame([{"Fecha": a_fecha(h["fecha_hora"]).strftime("%d-%m-%Y %H:%M"), "Usuario": h["usuario"], "Tabla": h["tabla"],
                                    "Registro": h["id_registro"], "Operación": h["operacion"], "Qué cambió": legible(h)} for h in vis]), width="stretch", hide_index=True)
        if not vis:
            st.caption("Aún no hay cambios de datos registrados.")
    with t3:
        html('<p class="help">Cada carga de planilla deja su registro: quién la hizo, qué archivo era y cuántas filas se guardaron o se rechazaron.</p>')
        try:
            cargas = db.tabla("cargas_planilla", orden="fecha_hora", desc=True, limite=200, ttl=5)
        except Exception:  # noqa: BLE001
            cargas = []
        st.dataframe(pd.DataFrame([{"Fecha": a_fecha(k["fecha_hora"]).strftime("%d-%m-%Y %H:%M"), "Usuario": k["usuario"], "Archivo": k["archivo"], "Filas leídas": k["filas_leidas"],
                                    "Guardadas": k["filas_guardadas"], "Con error": k["filas_con_error"], "Detalle": k.get("detalle") or ""} for k in cargas]), width="stretch", hide_index=True)
        if not cargas:
            st.caption("Aún no se han cargado planillas.")
