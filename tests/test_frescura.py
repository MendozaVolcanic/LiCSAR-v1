"""Tests de calcular_frescura: la fecha de la ultima adquisicion por fuente."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from licsar_common import calcular_frescura


def test_toma_la_fecha_mas_reciente_de_cada_fuente():
    vol = {
        "comet": {"interferogramas": [
            {"par": "20260804_20260816"}, {"par": "20260716_20260810"}]},
        "ascendente": {"par_fechas": "20260510_20260522"},
        "descendente": {"par_fechas": "20261126_20261202"},
    }
    f = calcular_frescura(vol, ["2026-01-01", "2026-10-04"])
    assert f == {
        "comet_ifg": "2026-08-16",
        "frame_asc": "2026-05-22",
        "frame_desc": "2026-12-02",
        "serie": "2026-10-04",
        "ultimo_dato": "2026-12-02",
    }


def test_fuentes_ausentes_quedan_en_none():
    f = calcular_frescura({"nombre": "X"}, None)
    assert f == {"comet_ifg": None, "frame_asc": None, "frame_desc": None,
                 "serie": None, "ultimo_dato": None}


def test_ignora_pares_malformados():
    vol = {"comet": {"interferogramas": [{"par": "basura"}, {"par": "20260101_20260113"}]},
           "ascendente": {"par_fechas": ""}}
    f = calcular_frescura(vol, [])
    assert f["comet_ifg"] == "2026-01-13"
    assert f["frame_asc"] is None
    assert f["ultimo_dato"] == "2026-01-13"


# --- Elección de frame COMET ------------------------------------------------
from licsar_common import candidatos_frame, elegir_frame


def test_candidatos_excluye_dev_y_frames_minusculos():
    frames = [{"id": "083D_A", "size": 900_000}, {"id": "083D_A_dev", "size": 0},
              {"id": "018A_B", "size": 13_000}, {"id": "018A_C", "size": 800_000}]
    assert [f["id"] for f in candidatos_frame(frames)] == ["083D_A", "018A_C"]


def test_candidatos_sin_ninguno_grande_devuelve_el_mayor():
    frames = [{"id": "X", "size": 13_000}, {"id": "Y", "size": 14_000}]
    assert [f["id"] for f in candidatos_frame(frames)] == ["Y"]


def test_elegir_frame_prefiere_la_ultima_adquisicion_mas_reciente():
    # Caso real San José: 083D pesa más pero está detenido en mayo; 018A llega a septiembre.
    cands = [({"id": "083D", "size": 928_750}, "2026-05-17"),
             ({"id": "018A", "size": 920_925}, "2026-09-04")]
    assert elegir_frame(cands)["id"] == "018A"


def test_elegir_frame_empate_desempata_por_tamano_y_tolera_sin_fecha():
    cands = [({"id": "A", "size": 1}, "2026-09-04"), ({"id": "B", "size": 2}, "2026-09-04"),
             ({"id": "C", "size": 9}, None)]
    assert elegir_frame(cands)["id"] == "B"
    assert elegir_frame([({"id": "C", "size": 9}, None)])["id"] == "C"
