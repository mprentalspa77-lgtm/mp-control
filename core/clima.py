"""Clima de la ciudad configurada (Open-Meteo, gratis y sin clave). Se consulta cada 15 min."""
from __future__ import annotations
import json
import urllib.request
import streamlit as st
from core import db
from core.ui import ahora


def _wmo(c: int) -> str:
    return ("Despejado" if c == 0 else "Parcialmente nublado" if c <= 2 else "Nublado" if c == 3 else "Niebla" if c <= 48
            else "Llovizna" if c <= 57 else "Lluvia" if c <= 67 else "Nieve" if c <= 77 else "Chubascos" if c <= 82 else "Tormenta")


@st.cache_data(ttl=900, show_spinner=False)
def _consultar(lat: str, lon: str):
    """Clima actual y de los últimos/próximos 7 días. Si falla lanza la excepción: así Streamlit NO guarda el fallo en memoria y reintenta."""
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m,weather_code"
           "&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,weather_code&past_days=7&forecast_days=7&timezone=America%2FSantiago")
    req = urllib.request.Request(url, headers={"User-Agent": "MPControl/1.0"})
    with urllib.request.urlopen(req, timeout=10) as r:
        j = json.load(r)
    d = j["daily"]
    dias = tuple((d["time"][i], d["temperature_2m_max"][i], d["temperature_2m_min"][i], d["precipitation_sum"][i], d["weather_code"][i]) for i in range(len(d["time"])))
    return {"temp": round(j["current"]["temperature_2m"]), "estado": _wmo(int(j["current"]["weather_code"])), "dias": dias, "hora": ahora().strftime("%H:%M")}


@st.cache_data(ttl=3600, show_spinner=False)
def _guardar_historial(ciudad: str, dias: tuple) -> bool:
    """Deja el clima en la base de datos (1 vez por hora) para poder mostrarlo también en el dashboard de Looker Studio."""
    filas = [{"fecha": f, "ciudad": ciudad, "temp_max": mx, "temp_min": mn, "precipitacion_mm": pr, "codigo": int(cod) if cod is not None else None,
              "condicion": _wmo(int(cod)) if cod is not None else None} for f, mx, mn, pr, cod in dias]
    db.cliente().table("clima_diario").upsert(filas, on_conflict="fecha").execute()
    return True


def texto() -> str:
    cfg = db.config()
    ciudad = cfg.get("ciudad_clima", "Coquimbo")
    try:
        r = _consultar(str(cfg.get("latitud", "-29.95")).strip(), str(cfg.get("longitud", "-71.34")).strip())
    except Exception:  # noqa: BLE001
        return f"{ciudad} · sin conexión"
    try:
        _guardar_historial(ciudad, r["dias"])
    except Exception:  # noqa: BLE001  (si la tabla aún no existe, el clima igual se muestra)
        pass
    return f"{ciudad} · {r['temp']}° · {r['estado']} · {r['hora']}"
