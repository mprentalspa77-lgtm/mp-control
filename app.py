"""MP Control · MP Rental SpA — aplicación Streamlit (Hito final).
Estructura: core/ (conexión, login, reglas y tema) · modulos/ (una pantalla por archivo) · database/ (SQL de Supabase)."""
import importlib
import streamlit as st
from core import assets, auth, calculos, clima, db, fotos, nav, theme
from core.ui import html, esc, ahora

st.set_page_config(page_title="MP Control · MP Rental SpA", page_icon="static/logo.webp", layout="wide", initial_sidebar_state="expanded")
LOGO = assets.logo_uri()
REFRESCO = "30s"  # la app vuelve a leer Supabase cada 30 segundos mientras está abierta


# ------------------------------------------------------------------ acceso
def pantalla_login() -> None:
    theme.aplicar(oculta_menu_lateral=True)
    theme.fondo_login()
    html('<div class="lg-h"><div class="lg-b"><span class="lg-m">M</span><span>MP CONTROL</span></div><span class="lg-r">MP RENTAL SPA</span></div>')
    izq, der = st.columns([1.25, 1], gap="large")
    with izq:
        html('<div class="lg-eye">CONTROL OPERATIVO EN TIEMPO REAL</div>'
             '<h1 class="lg-t">Lo que pasa en el patio, <span>ya está en el sistema.</span></h1>'
             '<p class="lg-p">Recepción de equipos y control de repuestos en el instante en que ocurren. Para decidir con datos, no con memoria.</p>'
             '<div class="lg-st"><span><i style="background:var(--v)"></i>Taller conectado</span><span><i style="background:var(--au)"></i>Datos al día</span></div>')
    with der.container(key="card_login"):
        html('<div class="lg-eye2">ACCESO A OPERACIONES</div><h2 style="font-size:28px;line-height:1.2;margin:0 0 12px">Bienvenido/a a MP Control</h2>'
             '<p class="m" style="margin:0 0 6px;line-height:1.5;font-size:13px">“Un equipo registrado a tiempo es un cobro justo y una decisión a tiempo.”</p>')
        if st.session_state.get("aviso_login"):
            st.warning(st.session_state.pop("aviso_login"))
        with st.form("form_login"):
            usuario = st.text_input("Usuario", placeholder="juan u operario", autocomplete="username")
            clave = st.text_input("Contraseña", type="password", placeholder="••••••••", autocomplete="current-password")
            entrar = st.form_submit_button("Ingresar", width="stretch")
        if entrar:
            ok, msg = auth.iniciar_sesion(usuario, clave)
            if ok:
                st.rerun()
            st.error(msg)
        with st.expander("¿Primera vez? Solicitar acceso"):
            st.caption("El jefe recibe tu solicitud y, si la aprueba, te entrega tu usuario y contraseña.")
            with st.form("form_solicitud", clear_on_submit=True):
                nombre = st.text_input("Nombre")
                correo = st.text_input("Correo", placeholder="juan@mprental.cl")
                enviar = st.form_submit_button("Enviar solicitud", width="stretch")
            if enviar:
                ok, msg = auth.solicitar_acceso(nombre, correo)
                (st.success if ok else st.error)(msg)
    html(f'<img class="lg-f" src="{LOGO}" alt="MP Rental SpA">')


# ------------------------------------------------------------------ menú lateral
def barra_lateral() -> None:
    u = st.session_state["usuario"]
    insignias = {}
    try:
        d = calculos.cargar()
        dec = calculos.decisiones(d)
        insignias = {"proximas": len(dec["mp"]), "compras": len(dec["comp"])}
        if u["jefe"]:
            insignias["decisiones"] = calculos.total_decisiones(dec)
            insignias["usuarios"] = dec["acc"]
    except Exception:  # noqa: BLE001  (el menú debe verse aunque falle una consulta)
        pass
    with st.sidebar:
        html(f'<img class="brand" src="{LOGO}" alt="MP Rental SpA">')
        for grupo, items in nav.NAV:
            html(f'<div class="lab">{grupo.upper()}</div>')
            for clave, texto in items:
                n = insignias.get(clave)
                etiqueta = f"{texto}  :red[**{n}**]" if n else texto
                if st.button(etiqueta, key=f"nav_{clave}", width="stretch"):
                    st.session_state["vista"] = clave
        st.write("")
        if st.button("Cerrar sesión", key="nav_salir", width="stretch"):
            auth.cerrar_sesion()
            st.rerun()
        st.caption("Conectado a la base de datos de MP Rental SpA.")


# ------------------------------------------------------------------ pantalla activa
def encabezado(titulo: str, en_vivo: bool) -> None:
    u = st.session_state["usuario"]
    estado = (f'<span style="color:var(--v)">●</span> En vivo · se actualiza cada 30 s · última {ahora().strftime("%H:%M:%S")}'
              if en_vivo else '<span style="color:var(--v)">●</span> Conectado · se guarda al instante')
    html(f'<div class="top"><div><div class="m">Hola, {esc(u["nombre"])} · {"Gerencia" if u["jefe"] else "Operaciones"}</div><h1>{esc(titulo)}</h1></div>'
         f'<div><span class="pill">{esc(clima.texto())}</span><span class="pill">{estado}</span></div></div>')


def _dibujar(en_vivo: bool) -> None:
    vista = st.session_state.get("vista", "inicio")
    encabezado(nav.TITULOS[vista], en_vivo)
    if vista in nav.SOLO_JEFE and not st.session_state["usuario"]["jefe"]:
        from modulos._base import solo_gerencia
        solo_gerencia()
        return
    try:
        importlib.import_module(f"modulos.{vista}").render()
    except Exception as e:  # noqa: BLE001
        st.error(f"No se pudo mostrar esta pantalla: {db.mensaje_error(e)}")
        with st.expander("Detalle técnico"):
            st.exception(e)


@st.fragment(run_every=REFRESCO)
def _vista_viva() -> None:
    _dibujar(True)


def _vista_estatica() -> None:
    _dibujar(False)


# ------------------------------------------------------------------ arranque
if "usuario" not in st.session_state:
    pantalla_login()
    st.stop()

st.session_state.setdefault("vista", "inicio")
fotos.limpieza_automatica()   # borra fotos vencidas (1 vez al día, sin interrumpir)
barra_lateral()
vista_actual = st.session_state["vista"]
theme.aplicar(activo=vista_actual)
html(f'<img class="logo" src="{LOGO}" alt="">')
en_vivo = bool(getattr(importlib.import_module(f"modulos.{vista_actual}"), "LIVE", False))
(_vista_viva if en_vivo else _vista_estatica)()
