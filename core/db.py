"""Acceso a Supabase. Un cliente POR SESIÓN de navegador (nunca compartido entre usuarios)."""
from __future__ import annotations
import time
from datetime import datetime, timezone
import streamlit as st
from supabase import create_client, Client

MEMO_SEGUNDOS = 10  # evita repetir la misma consulta dentro de una misma recarga


def cliente() -> Client:
    if "sb_client" not in st.session_state:
        st.session_state["sb_client"] = create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])
    return st.session_state["sb_client"]


def _sesion_expirada(e: Exception) -> bool:
    t = str(e).lower()
    return "jwt" in t and ("expired" in t or "invalid" in t)


def tabla(nombre: str, columnas: str = "*", filtros: dict | None = None, orden: str | None = None,
          desc: bool = False, limite: int | None = None, ttl: int = MEMO_SEGUNDOS) -> list[dict]:
    """Lee una tabla o vista respetando los permisos (RLS) del usuario con sesión iniciada."""
    memo = st.session_state.setdefault("_memo", {})
    clave = (nombre, columnas, tuple(sorted((filtros or {}).items())), orden, desc, limite)
    hit = memo.get(clave)
    if hit and time.time() - hit[0] < ttl:
        return hit[1]
    try:
        q = cliente().table(nombre).select(columnas)
        for c, v in (filtros or {}).items():
            q = q.eq(c, v)
        if orden:
            q = q.order(orden, desc=desc)
        if limite:
            q = q.limit(limite)
        datos = q.execute().data or []
    except Exception as e:  # noqa: BLE001
        if _sesion_expirada(e):
            st.session_state.clear()
            st.session_state["aviso_login"] = "Tu sesión expiró. Ingresa nuevamente."
            st.rerun()
        raise
    memo[clave] = (time.time(), datos)
    return datos


def refrescar() -> None:
    """Descarta la memoria de consultas (llamar después de guardar algo)."""
    st.session_state.pop("_memo", None)


def insertar(nombre: str, datos):
    r = cliente().table(nombre).insert(datos).execute()
    refrescar()
    return r


def actualizar(nombre: str, datos: dict, columna: str, valor):
    r = cliente().table(nombre).update(datos).eq(columna, valor).execute()
    refrescar()
    return r


def rpc(funcion: str, parametros: dict):
    r = cliente().rpc(funcion, parametros).execute()
    refrescar()
    return r.data


def config() -> dict:
    """Parámetros de la tabla `config` (intervalo de mantención, ciudad del clima, etc.)."""
    return {f["parametro"]: f["valor"] for f in tabla("config", ttl=300)}


def bitacora(modulo: str, accion: str, detalle: str = "") -> None:
    u = st.session_state.get("usuario")
    if not u:
        return
    try:
        cliente().table("bitacora").insert({
            "fecha_hora": datetime.now(timezone.utc).isoformat(), "usuario": u["usuario"],
            "modulo": modulo, "accion": accion, "detalle": detalle}).execute()
    except Exception:  # noqa: BLE001  (la bitácora nunca debe romper la pantalla)
        pass


def mensaje_error(e: Exception) -> str:
    """Texto legible de un error de Supabase (incluye los `raise exception` de las funciones SQL)."""
    if e.args and isinstance(e.args[0], dict) and e.args[0].get("message"):
        return str(e.args[0]["message"])
    return str(e)
