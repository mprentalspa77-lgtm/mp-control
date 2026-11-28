"""Flota de equipos: lista con filtros y ficha por equipo con la trazabilidad del horómetro (salida ↔ llegada)."""
import pandas as pd
import streamlit as st
from core import calculos as c, db
from core.ui import html, esc, a_fecha, dia_corto

LIVE = True


def _fmt(d):
    return a_fecha(d).strftime("%d-%m-%Y %H:%M") if d else "—"


def render() -> None:
    d = c.cargar()
    ubic = {u["codigo"]: u["etiqueta"] for u in db.tabla("cat_ubicaciones", ttl=300)}
    filas = []
    for e in d.equipos:
        ct = d.contrato_vigente(e["codigo_equipo"])
        p = c.proxima_mantencion(d, e) if e["ubicacion"] != "desm" else None
        filas.append({"Equipo": e["codigo_equipo"], "Nombre": e["nombre"], "Ubicación": ubic.get(e["ubicacion"], e["ubicacion"]),
                      "Cliente": ct["cliente"] if ct else "—", "Contrato": ct["num_contrato"] if ct else "—",
                      "Horómetro (h)": e["horometro_h"], "Próxima mantención": p["estado"] if p else "—"})
    sel_ubic = st.multiselect("Filtrar por ubicación", sorted({f["Ubicación"] for f in filas}), placeholder="Todas las ubicaciones")
    vista = [f for f in filas if not sel_ubic or f["Ubicación"] in sel_ubic]
    st.dataframe(pd.DataFrame(vista), width="stretch", hide_index=True)

    with st.container(key="card_ficha"):
        html('<h3>Ficha del equipo</h3><p class="help">Datos del equipo y el historial de su horómetro: con cuántas horas salió y con cuántas volvió en cada arriendo.</p>')
        codigo = st.selectbox("Equipo", [e["codigo_equipo"] for e in d.equipos], index=None, placeholder="— Elige un equipo —", key="ficha_equipo",
                              format_func=lambda k: f"{k} · {d.equipo(k)['nombre']}")
        if not codigo:
            return
        e = d.equipo(codigo)
        ct = d.contrato_vigente(codigo)
        try:
            tr = db.tabla("vista_trazabilidad_horometro", filtros={"codigo_equipo": codigo}, orden="fecha_salida", desc=True)
        except Exception:  # noqa: BLE001
            tr = None
        # el próximo ingreso no puede marcar menos que la última salida
        minimo = e["horometro_h"]
        if ct and tr:
            vig = next((t for t in tr if t["estado"] == "Vigente"), None)
            minimo = vig["horometro_salida_h"] if vig and vig.get("horometro_salida_h") is not None else minimo
        html('<div class="kpis">'
             f'<div class="kpi"><span>Ubicación</span><b style="font-size:18px">{esc(ubic.get(e["ubicacion"], e["ubicacion"]))}</b></div>'
             f'<div class="kpi"><span>Horómetro registrado</span><b>{e["horometro_h"]} h</b></div>'
             f'<div class="kpi"><span>Último servicio</span><b>{e["ultimo_servicio_h"] if e.get("ultimo_servicio_h") is not None else "—"} h</b></div>'
             f'<div class="kpi"><span>Mínimo permitido al llegar</span><b>{minimo} h</b></div></div>')
        st.markdown("**Trazabilidad del horómetro**")
        if tr is None:
            st.warning("Falta ejecutar la migración del Hito final en Supabase (mp_control_cambios_hito3.sql).")
        elif not tr:
            st.caption("Este equipo aún no tiene arriendos registrados.")
        else:
            tabla = pd.DataFrame([{
                "Contrato": t["num_contrato"], "Cliente": t["cliente"], "Salió": _fmt(t["fecha_salida"]),
                "Horómetro de salida (h)": t["horometro_salida_h"] if t["horometro_salida_h"] is not None else "sin dato",
                "Llegó": _fmt(t["fecha_llegada"]) if t["fecha_llegada"] else "sigue en arriendo",
                "Horómetro de llegada (h)": t["horometro_llegada_h"] if t["horometro_llegada_h"] is not None else "—",
                "Horas de uso": t["horas_uso"] if t["horas_uso"] is not None else "—",
                "Días de atraso": t["dias_atraso"] if t["dias_atraso"] is not None else "—",
                "Corregido por": (f"{t['modificado_por']} · {_fmt(t['fecha_modificacion'])}" if t.get("modificado_por") else "—")} for t in tr])
            st.dataframe(tabla, width="stretch", hide_index=True)
