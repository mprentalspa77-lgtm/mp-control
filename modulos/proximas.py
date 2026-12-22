"""Próximas mantenciones — calculadas desde el horómetro (cada 240 h, según la tabla config)."""
import pandas as pd
import streamlit as st
from core import calculos as c

LIVE = True


def render() -> None:
    d = c.cargar()
    filas = []
    for f in d.equipos:
        if f["ubicacion"] == "desm":
            continue
        p = c.proxima_mantencion(d, f)
        filas.append({"Equipo": f["codigo_equipo"], "Nombre": f["nombre"], "Último servicio (h)": int(p["hs"]),
                      "Horómetro estimado (h)": p["est"], "Próximo servicio (h)": int(p["n1"]),
                      "Faltan (h)": int(p["resto"]), "Estado": p["estado"],
                      "OT abierta": ", ".join(o["ot"] for o in c.ots_abiertas(d, f["codigo_equipo"])) or "—"})
    filas.sort(key=lambda r: r["Faltan (h)"])
    st.caption("Horómetro estimado = última lectura + horas de uso por día × días en arriendo. En contratos vencidos se cuenta solo hasta la fecha de término. Los umbrales salen de la tabla config.")
    st.dataframe(pd.DataFrame(filas), width="stretch", hide_index=True)
