"""Indicadores de gestión (sección 7 del informe). Dos indicadores independientes, cada uno con su propia pantalla:
  · CONSUMO    (Uso de repuestos)       → cuánto y qué se consume, y dónde.
  · REPOSICIÓN (Compras y sugerencias)  → qué tan rápido y cumplidamente se repone.
No se comparan entre sí. Las mismas fórmulas están en database/mp_control_looker.sql para el dashboard."""
from __future__ import annotations
from datetime import timedelta
import pandas as pd
from core.ui import ahora, a_fecha


# ----------------------------------------------------------------- CONSUMO
def _usos_df(usos: list, repuestos: list, ver_precios: bool) -> pd.DataFrame:
    rep = {r["id_repuesto"]: r for r in repuestos}
    filas = []
    for u in usos:
        r = rep.get(u["id_repuesto"], {})
        f = a_fecha(u["fecha_hora"])
        precio = u.get("precio_unitario_clp")
        precio = precio if precio is not None else (r.get("precio_unitario_clp") or 0)
        filas.append({"fecha": f, "mes": f.strftime("%Y-%m"), "id_repuesto": u["id_repuesto"], "repuesto": r.get("nombre", u["id_repuesto"]),
                      "unidad": r.get("unidad", "un"), "cantidad": u["cantidad"], "equipo": u["codigo_equipo"],
                      "costo_clp": u["cantidad"] * precio if ver_precios else None})
    return pd.DataFrame(filas, columns=["fecha", "mes", "id_repuesto", "repuesto", "unidad", "cantidad", "equipo", "costo_clp"])


def consumo(usos: list, repuestos: list, ver_precios: bool, meses: int = 6, dias_top: int = 90) -> dict:
    df = _usos_df(usos, repuestos, ver_precios)
    hoy = ahora()
    clave = "costo_clp" if ver_precios else "cantidad"   # sin precios (Operario) se mide en cantidad de unidades registradas
    inicio_mes = hoy.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    lista_meses = []
    m = inicio_mes
    for _ in range(meses):
        lista_meses.append(m.strftime("%Y-%m"))
        m = (m - timedelta(days=1)).replace(day=1)
    lista_meses.reverse()
    por_mes = (df.groupby("mes")[clave].sum().reindex(lista_meses, fill_value=0).reset_index() if len(df)
               else pd.DataFrame({"mes": lista_meses, clave: 0}))
    por_mes.columns = ["mes", "valor"]
    corte = hoy - timedelta(days=dias_top)
    rec = df[df["fecha"] >= corte] if len(df) else df
    top_rep = (rec.groupby(["repuesto", "unidad"]).agg(cantidad=("cantidad", "sum"), valor=(clave, "sum")).reset_index()
               .sort_values("valor", ascending=False).head(8)) if len(rec) else pd.DataFrame(columns=["repuesto", "unidad", "cantidad", "valor"])
    top_eq = (rec.groupby("equipo")[clave].sum().reset_index().rename(columns={clave: "valor"})
              .sort_values("valor", ascending=False).head(8)) if len(rec) else pd.DataFrame(columns=["equipo", "valor"])
    actual = float(por_mes.iloc[-1]["valor"]) if len(por_mes) else 0.0
    anterior = float(por_mes.iloc[-2]["valor"]) if len(por_mes) > 1 else 0.0
    previos = por_mes.iloc[-4:-1]["valor"]
    promedio = float(previos.mean()) if len(previos) else 0.0
    # El mes en curso está incompleto: se compara contra los MISMOS días del mes anterior, no contra el mes completo.
    ini_ant = (inicio_mes - timedelta(days=1)).replace(day=1)
    corte_ant = min(ini_ant + (hoy - inicio_mes), inicio_mes)
    mismo_tramo = float(df[(df["fecha"] >= ini_ant) & (df["fecha"] < corte_ant)][clave].sum()) if len(df) else 0.0
    variacion = ((actual - mismo_tramo) / mismo_tramo * 100) if mismo_tramo else None
    return {"medida": "CLP" if ver_precios else "unidades", "por_mes": por_mes, "top_repuestos": top_rep, "top_equipos": top_eq,
            "mes_actual": actual, "promedio_3m": promedio, "variacion_pct": variacion, "mes_nombre": lista_meses[-1], "hay_datos": bool(len(df))}


# ----------------------------------------------------------------- REPOSICIÓN
def reposicion(compras: list, repuestos: list, plazo_dias: float, meses: int = 6) -> dict:
    rep = {r["id_repuesto"]: r["nombre"] for r in repuestos}
    hoy = ahora()
    recibidas = []
    for c in compras:
        if c["estado"] == "Recibida" and c.get("fecha_recepcion"):
            dias = (a_fecha(c["fecha_recepcion"]) - a_fecha(c["fecha_hora"])).total_seconds() / 86400
            recibidas.append({"mes": a_fecha(c["fecha_recepcion"]).strftime("%Y-%m"), "repuesto": rep.get(c["id_repuesto"], c["id_repuesto"]),
                              "dias": max(0.0, dias), "a_tiempo": dias <= plazo_dias})
    df = pd.DataFrame(recibidas, columns=["mes", "repuesto", "dias", "a_tiempo"])
    en_camino = []
    for c in compras:
        if c["estado"] == "Aprobada":
            base = a_fecha(c.get("fecha_aprobacion")) or a_fecha(c["fecha_hora"])
            dias = (hoy - base).total_seconds() / 86400
            en_camino.append({"Repuesto": rep.get(c["id_repuesto"], c["id_repuesto"]), "Cantidad": c["cantidad"],
                              "Días esperando": int(dias), "Estado": "ATRASADA" if dias > plazo_dias else "En plazo"})
    camino = pd.DataFrame(en_camino, columns=["Repuesto", "Cantidad", "Días esperando", "Estado"]).sort_values("Días esperando", ascending=False)
    por_repuesto = (df.groupby("repuesto")["dias"].mean().reset_index().rename(columns={"dias": "valor"}).sort_values("valor", ascending=False).head(8)
                    if len(df) else pd.DataFrame(columns=["repuesto", "valor"]))
    meses_lista, m = [], hoy.replace(day=1)
    for _ in range(meses):
        meses_lista.append(m.strftime("%Y-%m"))
        m = (m - timedelta(days=1)).replace(day=1)
    meses_lista.reverse()
    por_mes = (df.groupby("mes").size().reindex(meses_lista, fill_value=0).reset_index() if len(df) else pd.DataFrame({"mes": meses_lista, 0: 0}))
    por_mes.columns = ["mes", "valor"]
    return {"plazo": plazo_dias, "n_recibidas": len(df), "dias_medio": float(df["dias"].mean()) if len(df) else None,
            "pct_a_tiempo": float(df["a_tiempo"].mean() * 100) if len(df) else None, "por_repuesto": por_repuesto, "por_mes": por_mes,
            "en_camino": camino, "n_atrasadas": int((camino["Estado"] == "ATRASADA").sum()) if len(camino) else 0,
            "n_pendientes": len([c for c in compras if c["estado"] == "Pendiente"])}
