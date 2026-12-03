"""Fotos de recepción. Se comprimen antes de subirlas (≈150 KB en vez de varios MB), se guardan en un bucket PRIVADO de Supabase Storage
y se borran solas a los 14 días (parámetro `dias_retencion_fotos`). El borrado usa SIEMPRE la API de Storage: por SQL no sirve
(deja el archivo huérfano ocupando espacio). Plan gratuito de Supabase: 1 GB de almacenamiento; si se llena, hasta borrar queda bloqueado,
por eso se limpia antes de llegar al límite."""
from __future__ import annotations
import io
from datetime import datetime, timedelta, timezone
import streamlit as st
from core import admin, db
from core.ui import ahora

BUCKET = "recepciones"
LADO_MAX_PX = 1280
CALIDAD_JPEG = 70
LIMITE_BYTES = 1024 ** 3   # 1 GB del plan gratuito


def comprimir(datos: bytes, lado: int = LADO_MAX_PX, calidad: int = CALIDAD_JPEG) -> bytes:
    """Reduce la foto a un máximo de 1280 px y la guarda como JPEG calidad 70 (suficiente para ver el estado del equipo)."""
    from PIL import Image, ImageOps
    try:
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(datos)))
        im = im.convert("RGB")
    except Exception as e:  # noqa: BLE001
        raise ValueError("No se pudo leer la foto: sube una imagen JPG, PNG o WEBP.") from e
    im.thumbnail((lado, lado))
    salida = io.BytesIO()
    im.save(salida, "JPEG", quality=calidad, optimize=True)
    return salida.getvalue()


def subir(codigo_equipo: str, archivo) -> str:
    """Comprime y sube la foto. Devuelve la ruta que se guarda en recepciones.foto_url."""
    ruta = f"{codigo_equipo}/{ahora().strftime('%Y%m%d_%H%M%S')}.jpg"
    db.cliente().storage.from_(BUCKET).upload(ruta, comprimir(archivo.getvalue()), {"content-type": "image/jpeg"})
    return ruta


def quitar(ruta: str) -> None:
    """Borra una foto recién subida cuando el registro falló (para no dejar archivos huérfanos). Nunca lanza error."""
    try:
        admin.cliente_sistema().storage.from_(BUCKET).remove([ruta])
    except Exception:  # noqa: BLE001
        pass


def url_firmada(ruta: str, segundos: int = 600) -> str | None:
    """Enlace temporal (10 min) para ver una foto del bucket privado."""
    try:
        r = db.cliente().storage.from_(BUCKET).create_signed_url(ruta, segundos)
    except Exception:  # noqa: BLE001
        return None
    u = (r or {}).get("signedURL") or (r or {}).get("signedUrl")
    if not u:
        return None
    return u if u.startswith("http") else st.secrets["SUPABASE_URL"].rstrip("/") + "/storage/v1" + (u if u.startswith("/") else "/" + u)


def espacio() -> dict:
    """{'archivos': n, 'bytes': b} del bucket de fotos (solo lectura)."""
    try:
        r = db.cliente().rpc("espacio_fotos", {}).execute().data
        return {"archivos": int(r["archivos"]), "bytes": int(r["bytes"])}
    except Exception:  # noqa: BLE001
        return {"archivos": 0, "bytes": 0}


def limpiar(dias: int | None = None) -> dict:
    """Borra las fotos con más de `dias` días (por la API de Storage) y deja anotado en cada recepción que la foto se eliminó."""
    sb = admin.cliente_sistema()
    cfg = {f["parametro"]: f["valor"] for f in sb.table("config").select("parametro,valor").execute().data}
    dias = int(dias if dias is not None else cfg.get("dias_retencion_fotos", 14))
    corte = (datetime.now(timezone.utc) - timedelta(days=dias)).isoformat()
    viejas = [r for r in sb.table("recepciones").select("id_recepcion,foto_url").lt("fecha_registro", corte).execute().data if r.get("foto_url")]
    ahora_iso = datetime.now(timezone.utc).isoformat()
    for i in range(0, len(viejas), 100):
        lote = viejas[i:i + 100]
        sb.storage.from_(BUCKET).remove([r["foto_url"] for r in lote])
        for r in lote:
            sb.table("recepciones").update({"foto_url": None, "foto_eliminada_el": ahora_iso}).eq("id_recepcion", r["id_recepcion"]).execute()
    sb.table("config").update({"valor": datetime.now(timezone.utc).date().isoformat()}).eq("parametro", "ultima_limpieza_fotos").execute()
    return {"borradas": len(viejas), "dias": dias}


def limpieza_automatica() -> None:
    """Se ejecuta una vez por sesión: si pasó más de un día desde la última limpieza, borra las fotos vencidas. Nunca interrumpe la app."""
    if st.session_state.get("_limpieza_fotos"):
        return
    st.session_state["_limpieza_fotos"] = True
    if not admin.disponible():
        return
    try:
        sb = admin.cliente_sistema()
        fila = sb.table("config").select("valor").eq("parametro", "ultima_limpieza_fotos").execute().data
        ultima = datetime.fromisoformat((fila[0]["valor"] if fila else "2000-01-01")[:10]).date()
        if (datetime.now(timezone.utc).date() - ultima).days < 1:
            return
        r = limpiar()
        if r["borradas"]:
            db.bitacora("Recepción", "Borró fotos antiguas", f"{r['borradas']} foto(s) con más de {r['dias']} días")
    except Exception:  # noqa: BLE001
        pass
