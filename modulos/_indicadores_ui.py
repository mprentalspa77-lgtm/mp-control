"""Bloques de pantalla de los dos indicadores de gestión."""
import streamlit as st
from core import calculos as c, db, indicadores as ind
from core.ui import html, esc, dinero


def _kpi(titulo: str, valor: str, nota: str = "") -> str:
    return f'<div class="kpi"><span>{esc(titulo)}</span><b>{valor}</b><span>{esc(nota)}</span></div>'


def bloque_consumo() -> None:
    from modulos._graficos import barras_horizontales, barras_por_mes
    jefe = st.session_state["usuario"]["jefe"]
    usos, repuestos = db.tabla("uso_repuestos"), db.tabla("repuestos")
    r = ind.consumo(usos, repuestos, ver_precios=jefe)
    fmt = (lambda v: dinero(v)) if jefe else (lambda v: f"{round(v):,}".replace(",", ".") + " uds")
    with st.container(key="card_ind_consumo"):
        html('<h3>Indicador de consumo</h3><p class="help">Cuánto se consume de repuestos, qué repuestos y qué equipos concentran el consumo. '
             + ("Medido en pesos (precio de cada uso)." if jefe else "Medido en unidades registradas.") + '</p>')
        if not r["hay_datos"]:
            st.info("Aún no hay usos de repuestos registrados.")
            return
        var = r["variacion_pct"]
        html('<div class="kpis">'
             + _kpi(f"Consumo de {r['mes_nombre']}", fmt(r["mes_actual"]), "mes en curso")
             + _kpi("Promedio mensual", fmt(r["promedio_3m"]), "últimos 3 meses cerrados")
             + _kpi("Variación vs. mismos días del mes anterior", "sin dato" if var is None else f"{var:+.0f}%", "sube = más desgaste o más trabajo")
             + "</div>")
        a, b = st.columns(2)
        with a:
            st.markdown("**Consumo por mes**")
            barras_por_mes(r["por_mes"], "valor", "CLP" if jefe else "unidades")
        with b:
            st.markdown("**Repuestos que más se consumen (90 días)**")
            barras_horizontales(r["top_repuestos"], "repuesto", "valor", "CLP" if jefe else "unidades")
        st.markdown("**Equipos que más repuestos consumen (90 días)**")
        barras_horizontales(r["top_equipos"], "equipo", "valor", "CLP" if jefe else "unidades")
        if len(r["top_repuestos"]):
            t = r["top_repuestos"].iloc[0]
            html(f'<p class="m" style="margin:10px 0 0;font-size:13px;line-height:1.6"><b>Para decidir:</b> «{esc(t["repuesto"])}» es el repuesto de mayor consumo '
                 f'({int(t["cantidad"])} {esc(t["unidad"])} en 90 días). Revisa que su stock mínimo cubra ese ritmo y negocia precio por volumen si es caro.</p>')


def bloque_reposicion() -> None:
    from modulos._graficos import barras_horizontales, barras_por_mes
    d = c.cargar()
    try:
        plazo = float(d.cfg.get("plazo_reposicion_dias", 7))
    except ValueError:
        plazo = 7.0
    r = ind.reposicion(d.compras, d.repuestos, plazo)
    with st.container(key="card_ind_reposicion"):
        html(f'<h3>Indicador de reposición</h3><p class="help">Qué tan rápido y cumplidamente llegan los repuestos pedidos. Plazo objetivo: {plazo:g} días entre el pedido y la recepción.</p>')
        html('<div class="kpis">'
             + _kpi("Tiempo medio de reposición", "sin dato" if r["dias_medio"] is None else f"{r['dias_medio']:.1f} días", f"{r['n_recibidas']} compras recibidas")
             + _kpi("Recibidas dentro del plazo", "sin dato" if r["pct_a_tiempo"] is None else f"{r['pct_a_tiempo']:.0f}%", f"meta: ≤ {plazo:g} días")
             + _kpi("Pedidos atrasados", str(r["n_atrasadas"]), "aprobados y sin llegar fuera de plazo")
             + _kpi("Por aprobar", str(r["n_pendientes"]), "compras pendientes de decisión")
             + "</div>")
        if r["n_recibidas"] == 0:
            st.info("Todavía no hay compras recibidas con fecha de recepción: el indicador se llena solo a medida que se registran las recepciones.")
        else:
            a, b = st.columns(2)
            with a:
                st.markdown("**Compras recibidas por mes**")
                barras_por_mes(r["por_mes"], "valor", "compras")
            with b:
                st.markdown("**Repuestos que más demoran en llegar (días)**")
                barras_horizontales(r["por_repuesto"], "repuesto", "valor", "días", formato=",.1f")
        if len(r["en_camino"]):
            st.markdown("**Pedidos en camino**")
            st.dataframe(r["en_camino"], width="stretch", hide_index=True)
        html('<p class="m" style="margin:10px 0 0;font-size:13px;line-height:1.6"><b>Para decidir:</b> un tiempo medio sobre el plazo o pedidos atrasados indican que hay que cambiar de proveedor '
             'o adelantar el pedido (subir el stock mínimo del repuesto afectado).</p>')
