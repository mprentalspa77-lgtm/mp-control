"""Tema visual de MP Control: reproduce el CSS del prototipo HTML (v7) sobre Streamlit."""
import streamlit as st

_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;600;700&family=Sora:wght@500;700&display=swap');
:root{--bg:#0B1736;--pn:#12214A;--pn2:#1B2F63;--tx:#F3EEE3;--mu:#A9B4CF;--au:#D9B26A;--r:#FF7A6B;--a:#F2B544;--v:#5FD0A5;--n:#8794B8}
html,body,.stApp,[class*="css"]{font-family:Manrope,system-ui,sans-serif}
.stApp{background:var(--bg);color:var(--tx)}
h1,h2,h3,.d{font-family:Sora,sans-serif!important;margin:0;letter-spacing:0}
.m{color:var(--mu)}.g{color:var(--au)}
#MainMenu,[data-testid="stMainMenu"],footer,[data-testid="stToolbarActions"],[data-testid="stAppDeployButton"],[data-testid="stDecoration"]{display:none!important}
[data-testid="stExpandSidebarButton"]{color:#D9B26A!important}
header[data-testid="stHeader"]{background:transparent}
.block-container{padding:26px 34px 80px!important;max-width:100%!important}

/* ---- barra lateral ---- */
section[data-testid="stSidebar"]{background:#070F26;border-right:1px solid rgba(243,238,227,.1);width:300px!important;min-width:300px!important}
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"]{padding:10px 14px 22px!important}
section[data-testid="stSidebar"] [data-testid="stVerticalBlock"]{gap:2px}
.brand{display:block;width:100%;max-width:200px;height:auto;margin:0 auto 26px;pointer-events:none}
section[data-testid="stSidebar"] [data-testid="stSidebarHeader"]{height:2.2rem;min-height:0;padding:0 8px}
.lab{display:flex;align-items:flex-end;height:44px;box-sizing:border-box;font:700 11px Manrope,sans-serif;letter-spacing:.14em;color:#8794B8;padding:0 12px 11px;margin:0;line-height:1;position:relative;z-index:1}
/* Cada botón de Streamlit trae 2 capas internas con justify-content:center: hay que alinear las tres a la izquierda */
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] button{width:100%;display:flex!important;justify-content:flex-start!important;text-align:left!important;padding:9px 12px;border:0;border-radius:10px;background:transparent;color:#C9D1E6;min-height:0;box-shadow:none}
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] button>div,section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] button>div>span{width:100%;justify-content:flex-start!important;margin:0!important}
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] button [data-testid="stMarkdownContainer"]{width:100%;text-align:left!important}
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] button p{font:500 14px Manrope,sans-serif;display:flex;align-items:center;gap:10px;width:100%;margin:0;text-align:left;white-space:normal;line-height:1.25}
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] button p:before{content:"";flex:none;width:8px;height:8px;border-radius:2px;background:var(--au)}
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] button p>span{margin-left:auto;flex:none;background:var(--r);border-radius:999px;padding:1px 9px;font-size:12px;line-height:1.5}
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] button p>span,section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] button p>span *{color:#0B1736!important;font-weight:700}
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] button:hover{background:var(--pn2);color:var(--tx);border:0}
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] button:focus-visible{outline:2px solid var(--au);outline-offset:2px}

/* ---- tarjetas y piezas ---- */
.card,[class*="st-key-card"]{background:var(--pn);border:1px solid rgba(243,238,227,.12);border-radius:16px;padding:20px}
.st-key-card_dinero{background:linear-gradient(120deg,#1B2F63,#12214A)}
.card h3,[class*="st-key-card"] h3{font-size:18px;margin:0 0 6px}
.tag{font:700 11px Manrope,sans-serif;padding:3px 8px;border-radius:6px;color:var(--bg);white-space:nowrap;display:inline-block}
.bar{height:10px;border-radius:5px;background:var(--pn2);position:relative}.bar i{display:block;height:100%;border-radius:5px}.bar b{position:absolute;top:-3px;width:2px;height:16px;background:var(--tx)}
.row{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:12px 0;border-top:1px solid rgba(243,238,227,.1)}
.pill{background:var(--pn);border:1px solid rgba(243,238,227,.12);border-radius:12px;padding:9px 14px;font-size:13px;display:inline-block;margin-left:8px}
.top{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;margin-bottom:22px}
.top h1{font-size:28px}
.help{font-size:12px;color:var(--mu);margin:4px 0 14px;line-height:1.5}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:14px;margin:6px 0 16px}
.kpi{background:var(--pn2);border-radius:12px;padding:14px 16px}.kpi span{font-size:12px;color:var(--mu)}.kpi b{display:block;font:700 26px Sora,sans-serif;margin-top:4px}
.logo{position:fixed;right:18px;bottom:10px;width:110px;pointer-events:none;opacity:.35;z-index:0}

/* ---- botones y campos ---- */
.stApp button[data-testid="stBaseButton-primary"],.stApp button[data-testid="stBaseButton-primaryFormSubmit"],.stApp button[data-testid="stBaseButton-secondaryFormSubmit"]{border:0;border-radius:10px;padding:10px 16px;font:700 14px Manrope,sans-serif;background:var(--au);color:var(--bg);transition:background .2s,transform .2s}
.stApp button[data-testid="stBaseButton-primary"]:hover,.stApp button[data-testid="stBaseButton-primaryFormSubmit"]:hover,.stApp button[data-testid="stBaseButton-secondaryFormSubmit"]:hover{background:var(--tx);color:var(--bg);transform:translateY(-1px)}
[data-testid="stMain"] button[data-testid="stBaseButton-secondary"]{background:var(--pn2);color:var(--tx);border:0;font-weight:700;border-radius:10px}
[data-testid="stMain"] button[data-testid="stBaseButton-secondary"]:hover{background:#2A4287;color:var(--tx)}
.stTextInput input,.stNumberInput input,.stTextArea textarea,div[data-baseweb="select"]>div{background:#0B1736!important;border:1px solid rgba(243,238,227,.2)!important;border-radius:10px!important;color:var(--tx)!important}
[data-testid="stWidgetLabel"] p{font-size:12px!important;color:var(--mu)!important;font-weight:600}
[data-testid="stForm"]{border:0;padding:0;background:transparent}
[data-testid="stAlert"]{border-radius:12px}

/* ---- pantalla de acceso ---- */
.orb{position:fixed;border-radius:50%;filter:blur(70px);animation:dr 16s ease-in-out infinite;will-change:transform;z-index:0;pointer-events:none}
@keyframes dr{50%{transform:translate(60px,-40px)}}
@media(prefers-reduced-motion:reduce){.orb{animation:none}}
.lg-h{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:24px}
.lg-b{display:flex;align-items:center;gap:10px;font:700 14px Sora,sans-serif;letter-spacing:.2em;color:var(--au)}
.lg-m{width:26px;height:26px;border:1.5px solid var(--au);border-radius:7px;display:grid;place-items:center;font-size:12px;letter-spacing:0}
.lg-r{font-size:12px;letter-spacing:.12em;color:var(--mu)}
.lg-eye{font:700 12px Manrope,sans-serif;letter-spacing:.14em;color:var(--au);margin:60px 0 18px}
.lg-t{font:700 clamp(38px,4.6vw,64px)/1.04 Sora,sans-serif!important;margin:0 0 26px}
.lg-t span{display:block;color:var(--au)}
.lg-p{font-size:19px;line-height:1.6;color:var(--mu);max-width:600px;margin:0 0 26px}
.lg-st{display:flex;gap:22px;flex-wrap:wrap;font-size:13px;color:var(--mu)}.lg-st i{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:8px}
.lg-eye2{font:700 11px Manrope,sans-serif;letter-spacing:.14em;color:var(--au);margin-bottom:12px}
.st-key-card_login{background:rgba(18,33,74,.92);padding:36px}
.lg-f{position:fixed;right:6vw;bottom:18px;width:190px;pointer-events:none;z-index:1}
@media(max-width:860px){.lg-p{font-size:16px}.lg-eye{margin-top:10px}.logo{display:none}.block-container{padding:18px 14px 70px!important}}
"""


def aplicar(oculta_menu_lateral: bool = False, activo: str | None = None, borde_alerta: str | None = None) -> None:
    css = _CSS + '.st-key-card_alerta_venc{border-color:#FF7A6B!important}'
    if oculta_menu_lateral:
        css += 'section[data-testid="stSidebar"],[data-testid="stSidebarCollapsed"],[data-testid="stSidebarCollapseButton"],[data-testid="stSidebarCollapsedControl"]{display:none!important}'
    if activo:
        css += f'.st-key-nav_{activo} button{{background:var(--pn2)!important;color:var(--tx)!important}}'
    if borde_alerta:
        css += f'.st-key-card_alerta_mant{{border-color:{borde_alerta}}}'
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def fondo_login() -> None:
    st.markdown(
        '<div class="orb" style="width:420px;height:420px;background:#1B3E9C;left:5%;top:5%"></div>'
        '<div class="orb" style="width:360px;height:360px;background:#7a5c1c;right:8%;bottom:8%;animation-delay:-6s;opacity:.5"></div>',
        unsafe_allow_html=True)
