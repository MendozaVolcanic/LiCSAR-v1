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
