"""Tests del reporte de frescura del workflow (sin red)."""

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from reporte_frescura import frames_atrasados, pares_nuevos, resumen_commit


def _cat(**vols):
    return {"volcanes": {n: {"comet": {"frame": fr}, "frescura": {"comet_ifg": f}}
                         for n, (fr, f) in vols.items()}}


def test_pares_nuevos_detecta_solo_los_que_avanzan():
    viejo = _cat(A=("F1", "2026-11-01"), B=("F2", "2026-11-01"), C=("F3", None))
    nuevo = _cat(A=("F1", "2026-11-13"), B=("F2", "2026-11-01"), C=("F3", "2026-10-01"),
                 D=("F4", "2026-12-01"))
    assert pares_nuevos(viejo, nuevo) == ["A", "C", "D"]


def test_pares_nuevos_sin_catalogo_previo():
    assert pares_nuevos({}, _cat(A=("F1", "2026-11-13"))) == ["A"]


def test_resumen_commit_dice_cuantos_avanzaron():
    viejo = _cat(A=("F1", "2026-11-01"), B=("F2", "2026-11-01"))
    nuevo = _cat(A=("F1", "2026-11-13"), B=("F2", "2026-11-01"))
    assert resumen_commit(viejo, nuevo) == "1 volcanes con pares nuevos (A), 1 sin cambios"
    assert resumen_commit(nuevo, nuevo) == "sin pares nuevos (2 volcanes revisados)"


def test_frames_atrasados_agrupa_por_frame_y_respeta_umbral():
    cat = _cat(A=("F1", "2026-02-27"), B=("F1", "2026-02-27"),
               C=("F2", "2026-12-01"), D=(None, None))
    out = frames_atrasados(cat, hoy=date(2026, 12, 13), umbral=90)
    assert out == [{"frame": "F1", "fecha": "2026-02-27", "dias": 289, "volcanes": ["A", "B"]}]


def test_frame_usa_la_fecha_mas_reciente_de_sus_volcanes():
    cat = _cat(A=("F1", "2026-02-27"), B=("F1", "2026-12-01"))
    assert frames_atrasados(cat, hoy=date(2026, 12, 13), umbral=90) == []
