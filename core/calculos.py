"""Reglas de negocio de MP Control (equivalen a las funciones del prototipo HTML v7).
Los umbrales vienen de la tabla `config` de Supabase, no están fijos en el código."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import timedelta
import math
from core import db
from core.ui import ahora, a_fecha, R, A, V


@dataclass
class Datos:
    cfg: dict
    equipos: list
    contratos: list      # vista_contratos (incluye termino_actual, cliente y estado_operativo)
    ordenes: list
    repuestos: list
    compras: list
    usos: list
    canib: list
    ajustes: list
    recepciones: list
    sol_acceso: list
    sol_elim: list

    def equipo(self, codigo):
        return next((e for e in self.equipos if e["codigo_equipo"] == codigo), None)

    def contrato_vigente(self, codigo):
        return next((c for c in self.contratos if c["codigo_equipo"] == codigo and c["estado"] == "Vigente"), None)

    def repuesto(self, id_rep):
        return next((r for r in self.repuestos if r["id_repuesto"] == id_rep), None)


def cargar() -> Datos:
    t = db.tabla
    return Datos(
        cfg=db.config(),
        equipos=[e for e in t("equipos") if e.get("activo", "Sí") == "Sí"],
        contratos=t("vista_contratos"),
        ordenes=t("ordenes_trabajo"),
        repuestos=[r for r in t("repuestos") if r.get("activo", "Sí") == "Sí"],
        compras=t("compras"),
        usos=t("uso_repuestos", "ot,id_repuesto,cantidad"),
        canib=t("canibalizaciones"),
        ajustes=t("ajustes_inventario"),
        recepciones=t("recepciones", orden="fecha_registro", desc=True, limite=20),
        sol_acceso=t("solicitudes_acceso"),
        sol_elim=t("solicitudes_eliminacion"),
    )


def _num(d: Datos, clave: str, defecto: float) -> float:
    try:
        return float(d.cfg.get(clave, defecto))
    except (TypeError, ValueError):
        return defecto


# ---------------- mantención por horómetro ----------------
def horometro_estimado(d: Datos, f: dict) -> float:
    ct = d.contrato_vigente(f["codigo_equipo"])
    ho = float(f.get("horometro_h") or 0)
    if not ct:
        return ho
    uso = _num(d, "horas_uso_dia", 8)
    salida = a_fecha(ct["fecha_salida"])
    if f["ubicacion"] == "arriendo":
        return ho + max(0.0, (ahora() - salida).total_seconds() / 86400) * uso
    if f["ubicacion"] == "patio-sin":
        hasta = a_fecha(f.get("patio_sin_desde")) or ahora()
        return ho + max(0.0, (hasta - salida).total_seconds() / 86400) * uso
    return ho


def proxima_mantencion(d: Datos, f: dict) -> dict:
    intervalo, limite, umbral = _num(d, "intervalo_mantencion_h", 240), _num(d, "limite_sin_servicio_h", 500), _num(d, "umbral_proxima_h", 48)
    hs = f.get("ultimo_servicio_h")
    hs = float(hs if hs is not None else f.get("horometro_h") or 0)
    est = math.floor(horometro_estimado(d, f) + 0.5)
    n1 = hs + intervalo
    resto, desde = n1 - est, est - hs
    if desde > limite:
        estado, color = f"SOBRE {int(limite)} H SIN SERVICIO", R
    elif resto <= 0:
        estado, color = "TOCA AHORA", R
    elif resto <= umbral:
        estado, color = "PRÓXIMA", A
    else:
        estado, color = "AL DÍA", V
    return {"hs": hs, "est": est, "n1": n1, "n2": hs + 2 * intervalo, "resto": resto, "desde": desde, "estado": estado, "color": color}


def ot_preventiva_abierta(d: Datos, codigo: str):
    return next((o for o in d.ordenes if o["codigo_equipo"] == codigo and o["estado"] != "Completada"
                 and str(o["tipo_trabajo"]).startswith("Mantención preventiva")), None)


def alertas_mantencion(d: Datos) -> list[dict]:
    out = []
    for f in d.equipos:
        if f["ubicacion"] == "desm" or ot_preventiva_abierta(d, f["codigo_equipo"]):
            continue
        p = proxima_mantencion(d, f)
        if p["estado"] != "AL DÍA":
            out.append({"f": f, "p": p})
    return sorted(out, key=lambda x: x["p"]["resto"])


# ---------------- stock proyectado ----------------
def falta_ot(d: Datos, o: dict) -> int:
    usado = sum(u["cantidad"] for u in d.usos if u["ot"] == o["ot"] and u["id_repuesto"] == o["id_repuesto"])
    return max(0, o["cantidad_plan"] - usado)


def consumo_programado(d: Datos, id_rep: str) -> int:
    return sum(falta_ot(d, o) for o in d.ordenes if o["estado"] != "Completada" and o["id_repuesto"] == id_rep)


def en_camino(d: Datos, id_rep: str) -> int:
    return sum(c["cantidad"] for c in d.compras if c["id_repuesto"] == id_rep and c["estado"] == "Aprobada")


def stock_controlado(d: Datos) -> list[dict]:
    return [r for r in d.repuestos if r.get("controla_stock") == "Sí" and r.get("stock_actual") is not None]


def proyectado(d: Datos, r: dict) -> int:
    return r["stock_actual"] - consumo_programado(d, r["id_repuesto"]) + en_camino(d, r["id_repuesto"])


def sugerido(d: Datos, r: dict) -> int:
    return max(0, r["stock_minimo"] - proyectado(d, r))


def bajo_minimo(d: Datos) -> list[dict]:
    bajos = [r for r in stock_controlado(d) if proyectado(d, r) < r["stock_minimo"]]
    return sorted(bajos, key=lambda r: proyectado(d, r) / (r["stock_minimo"] or 1))


def compra_pendiente(d: Datos, id_rep: str):
    return next((c for c in d.compras if c["id_repuesto"] == id_rep and c["estado"] == "Pendiente"), None)


# ---------------- decisiones pendientes (las ve el Jefe) ----------------
def decisiones(d: Datos) -> dict:
    now = ahora()
    aviso = timedelta(days=_num(d, "dias_aviso_vencimiento", 3))
    alerta_desm = timedelta(days=_num(d, "dias_alerta_desmantelado", 7))
    vigentes = [c for c in d.contratos if c["estado"] == "Vigente"]

    def en_ubic(c, ubic):
        e = d.equipo(c["codigo_equipo"])
        return e is not None and e["ubicacion"] in ubic

    bloqueadas = []
    for o in d.ordenes:
        if o["estado"] == "Completada":
            continue
        e, rep = d.equipo(o["codigo_equipo"]), d.repuesto(o["id_repuesto"])
        if e and e["ubicacion"] in ("arriendo", "patio-sin"):
            bloqueadas.append({"o": o, "motivo": "recep"})
        elif rep and rep.get("stock_actual") is not None and rep["stock_actual"] < falta_ot(d, o):
            bloqueadas.append({"o": o, "motivo": "rep"})

    return {
        "sin": sorted([e for e in d.equipos if e["ubicacion"] == "patio-sin"], key=lambda e: a_fecha(e.get("patio_sin_desde")) or now),
        "venc": [c for c in vigentes if a_fecha(c["termino_actual"]) < now and en_ubic(c, ("arriendo",))],
        "rev": [e for e in d.equipos if e["ubicacion"] == "revision"],
        "mp": alertas_mantencion(d),
        "por": [c for c in vigentes if 0 < (a_fecha(c["termino_actual"]) - now).total_seconds() <= aviso.total_seconds() and en_ubic(c, ("arriendo",))],
        "comp": [c for c in d.compras if c["estado"] == "Pendiente"],
        "bloq": bloqueadas,
        "fal": [r for r in bajo_minimo(d) if not compra_pendiente(d, r["id_repuesto"])],
        "aju": [a for a in d.ajustes if a["estado"] == "Pendiente"],
        "des": [c for c in d.canib if c["estado"] != "Pieza repuesta" and now - a_fecha(c["fecha_hora"]) >= alerta_desm],
        "acc": len([s for s in d.sol_acceso if s["estado"] == "Pendiente"]) + len([s for s in d.sol_elim if s["estado"] == "Pendiente"]),
    }


def total_decisiones(dec: dict) -> int:
    return sum(len(v) for k, v in dec.items() if k != "acc") + (1 if dec["acc"] else 0)
