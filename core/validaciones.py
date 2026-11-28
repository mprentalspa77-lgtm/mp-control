"""Reglas de validación COMPARTIDAS por los formularios y por la carga de planillas.
Un solo lugar, un solo mensaje: si una regla cambia, cambia en los dos caminos (capa 2 del informe).
Los textos de error son los de las tablas 31 a 34 del informe."""
from __future__ import annotations
import re
from dataclasses import dataclass
from datetime import datetime
from core.ui import TZ

MSG_ENTERO = "Debe ser un número entero válido."
MSG_ENTERO_0 = "Debe ser un número entero mayor o igual a 0."
MSG_FECHA = "Ingresa una fecha válida (dd-mm-aaaa hh:mm)."


@dataclass
class Resultado:
    ok: bool
    valor: object = None
    mensaje: str = ""


def _ok(v): return Resultado(True, v)
def _mal(m): return Resultado(False, None, m)


def entero(texto, minimo: int = 0, mensaje: str | None = None) -> Resultado:
    """Solo dígitos: sin letras, puntos, comas, espacios ni signo menos."""
    t = str(texto if texto is not None else "").strip()
    if isinstance(texto, float) and texto == int(texto):
        t = str(int(texto))
    if not re.fullmatch(r"[0-9]+", t):
        return _mal(mensaje or ("Escribe solo números enteros: sin letras, puntos, comas ni signos." if minimo == 0 else MSG_ENTERO))
    n = int(t)
    if n < minimo:
        return _mal(mensaje or (MSG_ENTERO_0 if minimo == 0 else MSG_ENTERO))
    return _ok(n)


def horometro(texto, minimo: int = 0) -> Resultado:
    """Horómetro de llegada: entero sin signo y nunca menor al de salida."""
    r = entero(texto, 0, "Horómetro: escribe solo números enteros, sin letras, puntos, comas ni signos.")
    if not r.ok:
        return r
    if r.valor < minimo:
        return _mal(f"El horómetro no puede ser menor a {minimo} h (lectura con la que salió el equipo).")
    return r


def fecha_hora(valor) -> Resultado:
    """Acepta dd-mm-aaaa hh:mm (formato de la planilla) o un datetime / Timestamp."""
    if valor is None or (isinstance(valor, float) and valor != valor):
        return _mal(MSG_FECHA)
    if isinstance(valor, datetime) or hasattr(valor, "to_pydatetime"):
        d = valor.to_pydatetime() if hasattr(valor, "to_pydatetime") else valor
        return _ok(d if d.tzinfo else d.replace(tzinfo=TZ))
    t = str(valor).strip()
    for fmt in ("%d-%m-%Y %H:%M", "%d-%m-%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S"):
        try:
            return _ok(datetime.strptime(t, fmt).replace(tzinfo=TZ))
        except ValueError:
            continue
    return _mal(MSG_FECHA)


def lista(valor, validos, nombre: str) -> Resultado:
    t = str(valor if valor is not None else "").strip()
    if t in set(validos):
        return _ok(t)
    return _mal(f"Elige un valor existente ({nombre}).")


def texto_obligatorio(valor, nombre: str) -> Resultado:
    t = str(valor if valor is not None else "").strip()
    return _ok(t) if t and t.lower() != "nan" else _mal(f"{nombre}: es obligatorio.")


def vacio(valor) -> bool:
    return valor is None or (isinstance(valor, float) and valor != valor) or str(valor).strip() in ("", "nan", "NaT", "None")
