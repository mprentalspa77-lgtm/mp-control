"""Clima de la ciudad configurada (Open-Meteo, gratis y sin clave). Se consulta cada 15 min."""
from __future__ import annotations
import json
import urllib.request
import streamlit as st
from core import db


def _wmo(c: int) -> str:
    return ("Despejado" if c == 0 else "Parcialmente nublado" if c <= 2 else "Nublado" if c == 3 else "Niebla" if c <= 48
            else "Llovizna" if c <= 57 else "Lluvia" if c <= 67 else "Nieve" if c <= 77 else "Chubascos" if c <= 82 else "Tormenta")


@st.cache_data(ttl=900, show_spinner=False)
def _consultar(lat: str, lon: str):
    """Si falla lanza la excepción: así Streamlit NO guarda el fallo en memoria y reintenta en la próxima carga."""
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
           "&current=temperature_2m,weather_code&timezone=America%2FSantiago")
    req = urllib.request.Request(url, headers={"User-Agent": "MPControl/1.0"})
    with urllib.request.urlopen(req, timeout=10) as r:
        j = json.load(r)
    return round(j["current"]["temperature_2m"]), _wmo(int(j["current"]["weather_code"]))


def texto() -> str:
    cfg = db.config()
    ciudad = cfg.get("ciudad_clima", "Coquimbo")
    try:
        t, estado = _consultar(str(cfg.get("latitud", "-29.95")).strip(), str(cfg.get("longitud", "-71.34")).strip())
        return f"{ciudad} · {t}° · {estado}"
    except Exception:  # noqa: BLE001
        return f"{ciudad} · sin conexión"
