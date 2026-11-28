"""Utilidades de formato y HTML compartidas por todos los módulos."""
from __future__ import annotations
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import streamlit as st

TZ = ZoneInfo("America/Santiago")
R, A, V, N, AU = "#FF7A6B", "#F2B544", "#5FD0A5", "#8794B8", "#D9B26A"
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
MESES_C = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
DIAS_C = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]


def ahora() -> datetime:
    return datetime.now(TZ)


def a_fecha(valor) -> datetime | None:
    """Convierte el texto ISO de Supabase a datetime en hora de Chile."""
    if valor in (None, ""):
        return None
    d = valor if isinstance(valor, datetime) else datetime.fromisoformat(str(valor).replace("Z", "+00:00"))
    if d.tzinfo is None:
        d = d.replace(tzinfo=ZoneInfo("UTC"))
    return d.astimezone(TZ)


def html(contenido: str) -> None:
    """HTML sin saltos de línea ni sangrías, para que Markdown no lo trate como código."""
    st.markdown(" ".join(l.strip() for l in contenido.strip().splitlines()), unsafe_allow_html=True)


def esc(t) -> str:
    # &#36; evita que Streamlit lea "$...$" como fórmula matemática
    return str(t if t is not None else "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("$", "&#36;")


def dinero(n: float) -> str:
    return "&#36;" + f"{round(n):,}".replace(",", ".")


def tag(texto: str, color: str) -> str:
    return f'<span class="tag" style="background:{color}">{esc(texto)}</span>'


def barra(valor: float, minimo: float, maximo: float) -> str:
    color = R if valor < minimo * .6 else A if valor < minimo else V
    ancho = min(100, valor / maximo * 100) if maximo else 0
    pos = minimo / maximo * 100 if maximo else 0
    return f'<div class="bar"><i style="width:{ancho}%;background:{color}"></i><b style="left:{pos}%"></b></div>'


def duracion(td: timedelta) -> str:
    seg = td.total_seconds()
    if seg < 3600:
        return f"{max(1, round(seg / 60))} min"
    if seg < 86400:
        return f"{round(seg / 3600)} h"
    d = int(seg // 86400)
    return f"{d} {'día' if d == 1 else 'días'}"


def estampa(d: datetime) -> str:
    hm = d.strftime("%H:%M")
    return f"hoy {hm}" if d.date() == ahora().date() else f"{d.day} {MESES_C[d.month - 1]} {hm}"


def dia_corto(d: datetime) -> str:
    return f"{DIAS_C[d.weekday()]}, {d.day} {MESES_C[d.month - 1]}"


def fecha_larga(d: datetime) -> str:
    return f"{d.day} de {MESES[d.month - 1]} de {d.year}"


def ir_a(vista: str) -> None:
    st.session_state["vista"] = vista
    st.rerun()
