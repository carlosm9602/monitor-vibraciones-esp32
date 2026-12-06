import json
import re
from pathlib import Path

import numpy as np
import pytest

from vibraciones import CLASES, FS, N
from vibraciones.caracteristicas import NOMBRES, extraer, severidad_iso
from vibraciones.modelo import Red
from vibraciones.simulador import _tono, conjunto, ventana

RAIZ = Path(__file__).resolve().parents[2]


def test_tono_puro_da_la_velocidad_rms_especificada():
    # 4 mm/s RMS a 29,6875 Hz (bin exacto) más la gravedad
    f = 19 * FS / N
    x = _tono(4.0, f, 0.3) + 1.0
    c = dict(zip(NOMBRES, extraer(x, rpm_nominal=f * 60), strict=True))
    assert c["vel_rms"] == pytest.approx(4.0, rel=0.02)
    assert c["v1x"] == pytest.approx(4.0, rel=0.02)
    assert c["v2x"] < 0.05


def test_zonas_iso_10816():
    assert [severidad_iso(v) for v in (0.5, 1.0, 3.0, 7.0)] == ["A", "B", "C", "D"]


def caracteristicas_medias(clase, n=40, **kw):
    rng = np.random.default_rng(9)
    return dict(zip(NOMBRES, np.mean([extraer(ventana(clase, rng, **kw)) for _ in range(n)], axis=0), strict=True))


def test_firmas_fisicas_de_cada_falla():
    sano = caracteristicas_medias("sano", severidad=0.8)
    desb = caracteristicas_medias("desbalanceo", severidad=0.8)
    desal = caracteristicas_medias("desalineacion", severidad=0.8)
    rod = caracteristicas_medias("rodamiento", severidad=0.8)
    assert desb["v1x"] > 4 * sano["v1x"]  # desbalanceo: 1X domina
    assert desal["v2x"] > 5 * sano["v2x"]  # desalineación: 2X alto
    assert desal["r21"] > 2 * sano["r21"]
    assert rod["curtosis"] > 1.5 * sano["curtosis"]  # rodamiento: impactos
    assert rod["banda_alta"] > 5 * sano["banda_alta"]
    assert severidad_iso(rod["vel_rms"]) in ("A", "B")  # y la ISO no lo ve


def test_la_ventana_tiene_el_largo_del_firmware():
    assert ventana("sano", np.random.default_rng(0)).shape == (N,)
    with pytest.raises(ValueError):
        extraer(np.zeros(100))


def test_modelo_exportado_clasifica_datos_nuevos():
    red = Red.cargar_json(RAIZ / "modelo" / "modelo.json")
    X, y = conjunto(60, semilla=123)
    pred = red.predecir(np.array([extraer(x) for x in X]))
    assert (pred == y).mean() > 0.93


def test_header_del_firmware_coincide_con_el_json():
    red = Red.cargar_json(RAIZ / "modelo" / "modelo.json")
    header = (RAIZ / "firmware" / "lib" / "clasificador" / "modelo.h").read_text(encoding="utf-8")
    assert f"#define MODELO_ENTRADAS {len(NOMBRES)}" in header
    w1 = re.search(r"MODELO_W1\[(\d+)\]", header)
    assert int(w1.group(1)) == red.w1.size
    for c in CLASES:
        assert f'"{c}"' in header


def test_nombres_de_caracteristicas_iguales_en_cpp_y_python():
    dsp = (RAIZ / "firmware" / "lib" / "dsp" / "dsp.cpp").read_text(encoding="utf-8")
    bloque = re.search(r"NOMBRES\[N_CARACTERISTICAS\] = \{(.*?)\};", dsp, re.S).group(1)
    assert re.findall(r'"(\w+)"', bloque) == NOMBRES


def test_modelo_json_tiene_lo_que_usa_el_nodo_virtual():
    d = json.loads((RAIZ / "modelo" / "modelo.json").read_text(encoding="utf-8"))
    assert d["clases"] == CLASES and d["caracteristicas"] == NOMBRES
