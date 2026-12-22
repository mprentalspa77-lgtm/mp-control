"""Usuarios y accesos (solo Jefe): aprobar solicitudes, crear cuentas con contraseña automática, cambiar contraseña, activar y desactivar.
La cuenta queda guardada en Supabase Auth (contraseña cifrada). La contraseña temporal se muestra una sola vez."""
from datetime import datetime, timezone
import pandas as pd
import streamlit as st
from core import admin, auth, db
from core.ui import html, a_fecha, esc

LIVE = False


def _credencial() -> None:
    cred = st.session_state.get("cred_nueva")
    if not cred:
        return
    with st.container(key="card_credencial"):
        st.success(cred["titulo"])
        st.code(f"Usuario: {cred['usuario']}\nContraseña temporal: {cred['clave']}", language=None)
        st.caption("Anótala y entrégala ahora: Supabase la guarda cifrada y no se vuelve a mostrar. Si se pierde, usa «Cambiar contraseña» para generar otra.")
        if st.button("Listo, ya la anoté", key="cred_ok"):
            st.session_state.pop("cred_nueva")
            st.rerun()


def _solicitudes() -> None:
    pend = [s for s in db.tabla("solicitudes_acceso", orden="fecha_hora", desc=True, ttl=0) if s["estado"] == "Pendiente"]
    existentes = {u["usuario"] for u in db.tabla("usuarios", ttl=0)}
    with st.container(key="card_solicitudes"):
        html('<h3>Solicitudes de acceso</h3><p class="help">Al aprobar, se crea la cuenta en Supabase con una contraseña automática que verás una sola vez.</p>')
        if not pend:
            st.caption("No hay solicitudes pendientes.")
        for s in pend:
            sid = s["id_solicitud"]
            st.markdown(f"**{esc(s['nombre'])}** · {esc(s['correo'])} · {a_fecha(s['fecha_hora']).strftime('%d-%m-%Y %H:%M')}")
            a, b, c1, c2 = st.columns([2, 1.2, 1, 1], vertical_alignment="bottom")
            usuario = a.text_input("Nombre de usuario", value=admin.usuario_desde_nombre(s["nombre"], existentes), key=f"sol_u_{sid}")
            rol = b.selectbox("Perfil", ["Operario", "Jefe"], format_func=auth.perfil, key=f"sol_r_{sid}")
            if c1.button("Aprobar y crear cuenta", type="primary", key=f"sol_ok_{sid}", disabled=not admin.disponible()):
                try:
                    u = admin.usuario_desde_nombre(usuario, existentes) if usuario in existentes else usuario
                    clave = admin.crear_usuario(u, s["nombre"], s["correo"], rol)
                    db.actualizar("solicitudes_acceso", {"estado": "Aprobada"}, "id_solicitud", sid)
                    st.session_state["cred_nueva"] = {"titulo": f"Cuenta creada para {s['nombre']}.", "usuario": u, "clave": clave}
                    st.rerun()
                except Exception as e:  # noqa: BLE001
                    st.error(f"No se pudo crear la cuenta: {db.mensaje_error(e)}")
            if c2.button("Rechazar", key=f"sol_no_{sid}"):
                db.actualizar("solicitudes_acceso", {"estado": "Rechazada"}, "id_solicitud", sid)
                db.bitacora("Acceso", "Rechazó solicitud", s["nombre"])
                st.rerun()


def _cuentas() -> None:
    yo = st.session_state["usuario"]["usuario"]
    usuarios = db.tabla("usuarios", orden="usuario", ttl=0)
    with st.container(key="card_cuentas"):
        html('<h3>Cuentas</h3><p class="help">Cambiar la contraseña genera una nueva automáticamente y la guarda en Supabase (si la cuenta aún no tenía acceso, lo crea). '
             'Desactivar una cuenta impide ingresar, sin borrar su historial.</p>')
        st.dataframe(pd.DataFrame([{"Usuario": u["usuario"], "Nombre": u["nombre"], "Perfil": auth.perfil(u["rol"]), "Activa": u["activo"],
                                    "Acceso": "Con acceso" if u.get("auth_uid") else "Sin acceso (generar contraseña)",
                                    "Baja": a_fecha(u["fecha_baja"]).strftime("%d-%m-%Y") if u.get("fecha_baja") else "—"} for u in usuarios]),
                     width="stretch", hide_index=True)
        elegido = st.selectbox("Cuenta", [u["usuario"] for u in usuarios], index=None, placeholder="— Elige una cuenta —", key="cta_sel")
        if not elegido:
            return
        u = next(x for x in usuarios if x["usuario"] == elegido)
        a, b, c1 = st.columns(3)
        etiqueta = "Cambiar contraseña" if u.get("auth_uid") else "Crear acceso y contraseña"
        if a.button(etiqueta, key="cta_clave", disabled=not admin.disponible() or u["activo"] != "Sí", width="stretch"):
            try:
                clave, nuevo = admin.cambiar_clave(elegido)
                st.session_state["cred_nueva"] = {"titulo": (f"Acceso creado para {u['nombre']}." if nuevo else f"Nueva contraseña para {u['nombre']}."), "usuario": elegido, "clave": clave}
                st.rerun()
            except Exception as e:  # noqa: BLE001
                st.error(f"No se pudo cambiar la contraseña: {db.mensaje_error(e)}")
        if u["activo"] == "Sí":
            if b.button("Desactivar cuenta", key="cta_baja", disabled=elegido == yo, width="stretch"):
                try:
                    db.actualizar("usuarios", {"activo": "No", "fecha_baja": datetime.now(timezone.utc).isoformat()}, "usuario", elegido)
                    db.bitacora("Acceso", "Desactivó cuenta", elegido)
                    st.rerun()
                except Exception as e:  # noqa: BLE001
                    st.error(db.mensaje_error(e))
        elif b.button("Reactivar cuenta", key="cta_alta", width="stretch"):
            db.actualizar("usuarios", {"activo": "Sí", "fecha_baja": None}, "usuario", elegido)
            db.bitacora("Acceso", "Reactivó cuenta", elegido)
            st.rerun()
        if elegido == yo:
            st.caption("No puedes desactivar ni cambiar el perfil de tu propia cuenta.")
        st.markdown("**Cambiar perfil**")
        nuevo_rol = st.selectbox("Perfil", ["Operario", "Jefe"], index=0 if u["rol"] == "Operario" else 1, format_func=auth.perfil, key=f"cta_rol_{elegido}", disabled=elegido == yo)
        if c1.button("Guardar perfil", key="cta_rol_ok", disabled=elegido == yo or nuevo_rol == u["rol"], width="stretch"):
            try:
                db.actualizar("usuarios", {"rol": nuevo_rol}, "usuario", elegido)
                db.bitacora("Acceso", "Cambió perfil", f"{elegido}: {u['rol']} → {nuevo_rol}")
                st.rerun()
            except Exception as e:  # noqa: BLE001
                st.error(db.mensaje_error(e))


def render() -> None:
    if not admin.disponible():
        st.warning("Para crear cuentas y cambiar contraseñas falta la clave de servicio: agrega SUPABASE_SERVICE_KEY en los Secrets de Streamlit (ver docs/FLUJO_DE_TRABAJO.md).")
    _credencial()
    _solicitudes()
    st.write("")
    _cuentas()
