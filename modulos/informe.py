"""Informe mensual de costos (gerencia): gasto en repuestos por equipo y por repuesto, mantenciones y compras del mes elegido."""
from datetime import timedelta
import pandas as pd
import streamlit as st
from core import db
from core.ui import html, esc, dinero, ahora, a_fecha, MESES
from modulos._comun import pie_exportar
from modulos._graficos import barras_horizontales, barras_por_mes

LIVE = True


def _mes(m: int) -> str:
    return f"{MESES[int(str(m)[4:]) - 1].capitalize()} {str(m)[:4]}"


def render() -> None:
    pie_exportar("informe")
    ge = pd.DataFrame(db.tabla("rep_gasto_mensual_equipo"))
    gr = pd.DataFrame(db.tabla("rep_gasto_mensual_repuesto"))
    mt = pd.DataFrame(db.tabla("rep_mantenciones_mes"))
    co = pd.DataFrame(db.tabla("rep_compras_mes_origen"))
    meses = sorted({int(m) for df in (ge, gr, mt, co) if len(df) for m in df["mes_clave"]}, reverse=True)
    if not meses:
        st.info("Aún no hay movimientos para armar el informe mensual.")
        return
    mes = st.selectbox("Mes del informe", meses, key="informe_mes", format_func=_mes)
    f = lambda df: df[df["mes_clave"] == mes] if len(df) else df
    g_eq, g_rep, mant, comp = f(ge), f(gr), f(mt), f(co)
    gasto = float(g_eq["gasto_clp"].sum()) if len(g_eq) else 0.0
    unidades = int(g_eq["repuestos_uds"].sum()) if len(g_eq) else 0
    n_mant = int(mant["mantenciones"].sum()) if len(mant) else 0
    monto_comp = float(comp["monto_clp"].sum()) if len(comp) else 0.0
    prev = [m for m in meses if m < mes]
    gasto_prev = float(ge[ge["mes_clave"] == prev[0]]["gasto_clp"].sum()) if prev and len(ge) else 0.0
    hoy = ahora()
    en_curso = mes == hoy.year * 100 + hoy.month
    tramo = ""
    if en_curso:  # mes incompleto: se compara contra los mismos días del mes anterior
        ini = hoy.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        ini_ant = (ini - timedelta(days=1)).replace(day=1)
        corte = min(ini_ant + (hoy - ini), ini)
        usos = db.tabla("vista_uso", "fecha_hora,subtotal_clp")
        gasto_prev = float(sum(u["subtotal_clp"] or 0 for u in usos if ini_ant <= a_fecha(u["fecha_hora"]) < corte))
        prev = [ini_ant.year * 100 + ini_ant.month]
        tramo = f" (días 1 a {(corte - timedelta(seconds=1)).day})"
    var = f"{(gasto - gasto_prev) / gasto_prev * 100:+.0f}% vs. {_mes(prev[0])}{tramo}" if gasto_prev else "sin gasto comparable anterior"
    html('<div class="kpis">'
         f'<div class="kpi"><span>Gasto en repuestos</span><b>{dinero(gasto)}</b><span>{esc(var)}</span></div>'
         f'<div class="kpi"><span>Unidades usadas</span><b>{unidades}</b><span>en el mes</span></div>'
         f'<div class="kpi"><span>Mantenciones completadas</span><b>{n_mant}</b><span>órdenes terminadas</span></div>'
         f'<div class="kpi"><span>Compras del mes</span><b>{dinero(monto_comp)}</b><span>{int(comp["ordenes"].sum()) if len(comp) else 0} órdenes</span></div></div>')
    a, b = st.columns(2)
    with a.container(key="card_inf_equipo"):
        html('<h3>Gasto por equipo</h3><p class="help">Qué equipos concentran el gasto en repuestos del mes.</p>')
        barras_horizontales(g_eq.sort_values("gasto_clp", ascending=False).head(10)[["equipo", "gasto_clp"]].rename(columns={"gasto_clp": "valor"}) if len(g_eq) else pd.DataFrame(columns=["equipo", "valor"]), "equipo", "valor", "CLP")
    with b.container(key="card_inf_repuesto"):
        html('<h3>Gasto por repuesto</h3><p class="help">Qué repuestos pesan más en el mes.</p>')
        barras_horizontales(g_rep.sort_values("gasto_clp", ascending=False).head(10)[["repuesto", "gasto_clp"]].rename(columns={"gasto_clp": "valor"}) if len(g_rep) else pd.DataFrame(columns=["repuesto", "valor"]), "repuesto", "valor", "CLP")
    a, b = st.columns(2)
    with a.container(key="card_inf_compras"):
        html('<h3>Compras por origen</h3><p class="help">Por qué se compra: alerta de mínimo, mantención, canibalización o sugerencia.</p>')
        barras_horizontales(comp[["origen", "monto_clp"]].rename(columns={"monto_clp": "valor"}) if len(comp) else pd.DataFrame(columns=["origen", "valor"]), "origen", "valor", "CLP")
    with b.container(key="card_inf_tendencia"):
        html('<h3>Gasto en repuestos, últimos meses</h3><p class="help">Tendencia mensual para ver si el gasto sube.</p>')
        tend = (ge.groupby("mes_clave")["gasto_clp"].sum().reindex(sorted(meses)[-6:], fill_value=0).reset_index() if len(ge) else pd.DataFrame({"mes_clave": meses[-6:], "gasto_clp": 0}))
        tend.columns = ["mes", "valor"]
        tend["mes"] = tend["mes"].map(lambda m: _mes(m)[:3].title() + " " + str(m)[2:4])
        barras_por_mes(tend, "valor", "CLP")
    with st.container(key="card_inf_detalle"):
        html('<h3>Detalle por equipo</h3>')
        if len(g_eq):
            m_por = dict(zip(mant["codigo_equipo"], mant["mantenciones"])) if len(mant) else {}
            det = pd.DataFrame({"Equipo": g_eq["equipo"], "Código": g_eq["codigo_equipo"], "Repuestos usados": g_eq["repuestos_uds"], "Gasto (CLP)": g_eq["gasto_clp"],
                                "Mantenciones": g_eq["codigo_equipo"].map(lambda k: int(m_por.get(k, 0)))}).sort_values("Gasto (CLP)", ascending=False)
            st.dataframe(det, width="stretch", hide_index=True)
        else:
            st.caption("Sin gasto en repuestos este mes.")
