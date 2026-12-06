"""Exporta ventanas de prueba con sus características y probabilidades calculadas en Python.

La prueba nativa del firmware (firmware/test/prueba_nativa.cpp) corre el código C++
sobre las mismas ventanas y exige el mismo resultado. Así se garantiza que el
modelo entrenado en Python ve en el ESP32 exactamente lo que vio al entrenar.

Uso (desde la carpeta modelo):
    python exportar_vectores.py
"""

from pathlib import Path

import numpy as np

from vibraciones import CLASES
from vibraciones.caracteristicas import extraer
from vibraciones.modelo import Red
from vibraciones.simulador import ventana


def _lit(v: float) -> str:
    """Literal float de C: 1 -> 1.0f, 2e-06 -> 2e-06f."""
    t = f"{float(v):.9g}"
    if not any(ch in t for ch in ".eEn"):
        t += ".0"
    return t + "f"


AQUI = Path(__file__).resolve().parent
DESTINO = AQUI.parent / "firmware" / "test" / "vectores.h"


def main() -> None:
    red = Red.cargar_json(AQUI / "modelo.json")
    rng = np.random.default_rng(77)
    ventanas, feats, probs, rpms = [], [], [], []
    for c in CLASES:
        for rpm in (1500.0, 1750.0):
            x = ventana(c, rng, rpm=rpm, severidad=0.6).astype(np.float32)
            f = extraer(x.astype(np.float64), 1750.0)
            ventanas.append(x)
            feats.append(f)
            probs.append(red.probabilidades(f)[0])
            rpms.append(1750.0)

    def arr(nombre, a):
        a = np.asarray(a, dtype=np.float64).ravel()
        return f"static const float {nombre}[{a.size}] = {{" + ", ".join(_lit(v) for v in a) + "};"

    texto = "\n".join(
        [
            "// Generado por modelo/exportar_vectores.py. No editar a mano.",
            "#pragma once",
            f"#define N_VECTORES {len(ventanas)}",
            arr("VEC_VENTANAS", np.array(ventanas)),
            arr("VEC_CARACTERISTICAS", np.array(feats)),
            arr("VEC_PROBABILIDADES", np.array(probs)),
            arr("VEC_RPM", np.array(rpms)),
            "",
        ]
    )
    DESTINO.write_text(texto, encoding="utf-8", newline="\n")
    print(f"{len(ventanas)} vectores escritos en {DESTINO}")


if __name__ == "__main__":
    main()
