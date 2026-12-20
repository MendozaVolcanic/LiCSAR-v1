#!/usr/bin/env python3
"""
reporte_frescura.py: resumen de frescura para el workflow diario.

Por qué existe: el workflow pasa en verde aunque COMET-LiCS no haya publicado
ningún par nuevo, y el mensaje de commit ("42/43 volcanes COMET") no distinguía un
día con datos de uno sin ellos. Este script:
  - resumen-commit VIEJO NUEVO : una línea para el commit con cuántos volcanes
    recibieron pares nuevos (compara frescura.comet_ifg entre dos catálogos).
  - atrasados CATALOGO [UMBRAL] : JSON con los frames cuyo último interferograma
    supera el umbral (90 días por defecto), para abrir un issue por frame.

Agrupa por frame porque el atraso es del frame (todos los volcanes que lo
comparten se atrasan juntos), y un issue por volcán sería ruido.
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import date

UMBRAL_DIAS = 90


def _fecha_ifg(vol: dict) -> str | None:
    return (vol.get("frescura") or {}).get("comet_ifg")


def pares_nuevos(viejo: dict, nuevo: dict) -> list[str]:
    """Volcanes cuyo último interferograma COMET avanzó respecto del catálogo viejo."""
    vv = viejo.get("volcanes", {})
    out = []
    for nombre, vol in nuevo.get("volcanes", {}).items():
        f_new = _fecha_ifg(vol)
        f_old = _fecha_ifg(vv.get(nombre, {}))
        if f_new and (f_old is None or f_new > f_old):
            out.append(nombre)
    return sorted(out)


def resumen_commit(viejo: dict, nuevo: dict) -> str:
    total = len(nuevo.get("volcanes", {}))
    nuevos = pares_nuevos(viejo, nuevo)
    if not nuevos:
        return f"sin pares nuevos ({total} volcanes revisados)"
    lista = ", ".join(nuevos[:6]) + (" ..." if len(nuevos) > 6 else "")
    return f"{len(nuevos)} volcanes con pares nuevos ({lista}), {total - len(nuevos)} sin cambios"


def frames_atrasados(catalog: dict, hoy: date | None = None,
                     umbral: int = UMBRAL_DIAS) -> list[dict]:
    """Frames COMET cuyo par más reciente (entre sus volcanes) supera el umbral."""
    hoy = hoy or date.today()
    por_frame: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for nombre, vol in catalog.get("volcanes", {}).items():
        frame = (vol.get("comet") or {}).get("frame")
        fecha = _fecha_ifg(vol)
        if frame and fecha:
            por_frame[frame].append((nombre, fecha))
    out = []
    for frame, items in sorted(por_frame.items()):
        fecha = max(f for _, f in items)
        dias = (hoy - date.fromisoformat(fecha)).days
        if dias > umbral:
            out.append({"frame": frame, "fecha": fecha, "dias": dias,
                        "volcanes": sorted(n for n, _ in items)})
    return out


def _cargar(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "resumen-commit":
        print(resumen_commit(_cargar(sys.argv[2]), _cargar(sys.argv[3])))
    elif len(sys.argv) >= 3 and sys.argv[1] == "atrasados":
        umbral = int(sys.argv[3]) if len(sys.argv) > 3 else UMBRAL_DIAS
        print(json.dumps(frames_atrasados(_cargar(sys.argv[2]), umbral=umbral),
                         ensure_ascii=False))
    else:
        sys.exit("uso: reporte_frescura.py resumen-commit VIEJO NUEVO | atrasados CATALOGO [UMBRAL]")
