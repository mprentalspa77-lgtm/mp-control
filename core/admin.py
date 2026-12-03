"""Administración de cuentas (solo Jefe). Crear usuarios y cambiar contraseñas exige la clave de servicio de Supabase,
que vive ÚNICAMENTE en los Secrets de Streamlit (SUPABASE_SERVICE_KEY) y nunca llega al navegador ni al repositorio.
Supabase guarda la contraseña cifrada (hash): ni la app ni nadie puede volver a verla, por eso se muestra UNA sola vez."""
from __future__ import annotations
import secrets
import string
import streamlit as st
from supabase import create_client
from core import auth, db

_ALFABETO = string.ascii_letters.replace("l", "").replace("I", "").replace("O", "") + string.digits.replace("0", "").replace("1", "")


def disponible() -> bool:
    return bool(st.secrets.get("SUPABASE_SERVICE_KEY", ""))


def _admin():
    if not st.session_state.get("usuario", {}).get("jefe"):
        raise PermissionError("Solo el jefe puede administrar cuentas.")
    return create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_SERVICE_KEY"])


def cliente_sistema():
    """Cliente con la clave de servicio para TAREAS AUTOMÁTICAS del sistema (hoy: borrar fotos antiguas). No se expone a ningún usuario."""
    return create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_SERVICE_KEY"])


def clave_temporal(largo: int = 10) -> str:
    """Contraseña aleatoria fácil de dictar (sin letras ni números que se confunden)."""
    while True:
        c = "".join(secrets.choice(_ALFABETO) for _ in range(largo))
        if any(x.islower() for x in c) and any(x.isupper() for x in c) and any(x.isdigit() for x in c):
            return c


def usuario_desde_nombre(nombre: str, existentes: set[str]) -> str:
    base = auth.normalizar(nombre) or "usuario"
    u, i = base, 2
    while u in existentes:
        u, i = f"{base}{i}", i + 1
    return u


def crear_usuario(usuario: str, nombre: str, correo_contacto: str, rol: str = "Operario") -> str:
    """Crea la cuenta en Supabase Auth, la enlaza en `usuarios` y devuelve la contraseña temporal."""
    clave = clave_temporal()
    adm = _admin()
    res = adm.auth.admin.create_user({"email": usuario + auth.DOMINIO, "password": clave, "email_confirm": True})
    uid = res.user.id
    try:
        db.insertar("usuarios", {"usuario": usuario, "nombre": nombre, "correo": correo_contacto, "rol": rol, "activo": "Sí", "auth_uid": uid})
    except Exception:
        adm.auth.admin.delete_user(uid)   # no dejar una cuenta huérfana si falla el perfil
        raise
    db.bitacora("Acceso", "Creó usuario", f"{usuario} ({rol})")
    return clave


def _buscar_uid(adm, email: str):
    """Busca en Supabase Auth una cuenta ya existente con ese correo (por si se creó a mano en el panel)."""
    try:
        for u in adm.auth.admin.list_users():
            if (getattr(u, "email", "") or "").lower() == email.lower():
                return u.id
    except Exception:  # noqa: BLE001
        return None
    return None


def cambiar_clave(usuario: str) -> tuple[str, bool]:
    """Genera una contraseña nueva y la guarda en Supabase Auth. Si la cuenta aún no tiene acceso (no está enlazada),
    la crea o la enlaza. Devuelve (contraseña, True si hubo que crear/enlazar el acceso)."""
    fila = db.tabla("usuarios", "usuario,nombre,correo,auth_uid", filtros={"usuario": usuario}, ttl=0)
    if not fila:
        raise ValueError("La cuenta no existe.")
    clave, adm, email = clave_temporal(), _admin(), usuario + auth.DOMINIO
    uid = fila[0].get("auth_uid")
    if uid:
        adm.auth.admin.update_user_by_id(str(uid), {"password": clave})
        db.bitacora("Acceso", "Cambió contraseña", usuario)
        return clave, False
    try:
        uid = adm.auth.admin.create_user({"email": email, "password": clave, "email_confirm": True}).user.id
    except Exception:  # noqa: BLE001  (ya existía en Auth sin estar enlazada)
        uid = _buscar_uid(adm, email)
        if not uid:
            raise
        adm.auth.admin.update_user_by_id(str(uid), {"password": clave, "email_confirm": True})
    db.actualizar("usuarios", {"auth_uid": str(uid)}, "usuario", usuario)
    db.bitacora("Acceso", "Creó acceso", usuario)
    return clave, True
