"""Logo incrustado en la página (no depende del servidor de archivos estáticos ni de config.toml)."""
import base64
from functools import lru_cache
from pathlib import Path

RUTA = Path(__file__).resolve().parent.parent / "static" / "logo.webp"


@lru_cache(maxsize=1)
def logo_uri() -> str:
    try:
        return "data:image/webp;base64," + base64.b64encode(RUTA.read_bytes()).decode()
    except OSError:
        return ""
