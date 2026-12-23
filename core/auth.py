"""Inicio de sesión con Supabase Auth. El usuario escribe `juan`; el correo real es juan@mprental.cl."""
from __future__ import annotations
import re
import unicodedata
from datetime import datetime, timezone
import streamlit as st
from core import db

DOMINIO = "@mprental.cl"


def perfil(rol: str) -> str:
    """Nombre visible del perfil. En la base de datos se guarda «Jefe» u «Operario»."""
    return {"Jefe": "Gerencia", "Operario": "Operaciones"}.get(rol, rol)


def normalizar(usuario: str) -> str:
    u = unicodedata.normalize("NFD", usuario.strip().lower())
    u = "".join(c for c in u if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", ".", re.sub(r"[^a-z0-9 .]", "", u))


def iniciar_sesion(usuario: str, clave: str) -> tuple[bool, str]:
    usuario = normalizar(usuario)
    if not usuario or not clave:
        return False, "Escribe tu usuario y tu contraseña."
    sb = db.cliente()
    try:
        res = sb.auth.sign_in_with_password({"email": usuario + DOMINIO, "password": clave})
    except Exception:  # noqa: BLE001
        return False, "Usuario o contraseña incorrectos. Revisa los datos o solicita acceso."
    fila = sb.table("usuarios").select("usuario,nombre,rol,activo").eq("auth_uid", res.user.id).execute().data
    if not fila:
        sb.auth.sign_out()
        return False, "Tu cuenta aún no tiene un perfil. Pide a Juan que la habilite."
    p = fila[0]
    if p["activo"] != "Sí":
        sb.auth.sign_out()
        return False, "Tu cuenta está inactiva. Pide a Juan que la reactive."
    st.session_state["usuario"] = {"usuario": p["usuario"], "nombre": p["nombre"], "rol": p["rol"], "jefe": p["rol"] == "Jefe"}
    st.session_state["vista"] = "inicio"
    db.bitacora("Acceso", "Inició sesión", p["usuario"])
    return True, ""


def cerrar_sesion() -> None:
    try:
        db.bitacora("Acceso", "Cerró sesión", st.session_state.get("usuario", {}).get("usuario", ""))
        db.cliente().auth.sign_out()
    except Exception:  # noqa: BLE001
        pass
    st.session_state.clear()


def solicitar_acceso(nombre: str, correo: str) -> tuple[bool, str]:
    nombre, correo = nombre.strip(), correo.strip()
    if not nombre or "@" not in correo:
        return False, "Completa tu nombre y un correo válido."
    try:
        db.cliente().table("solicitudes_acceso").insert({
            "nombre": nombre, "correo": correo, "fecha_hora": datetime.now(timezone.utc).isoformat(), "estado": "Pendiente"},
            returning="minimal").execute()  # sin sesión se puede crear la solicitud, pero no leerla
    except Exception:  # noqa: BLE001
        return False, "No pudimos enviar la solicitud. Inténtalo de nuevo."
    return True, "Solicitud enviada. Juan la verá en Usuarios y accesos."
