"""Clasificador pequeño (perceptrón multicapa) que cabe en un ESP32.

8 características -> 12 neuronas ReLU -> 4 clases (softmax). Son 160 pesos:
menos de 1 KB en flash y unos microsegundos de cálculo.

La normalización (media y desviación) viaja con los pesos, así el firmware
recibe la característica en bruto y hace lo mismo que Python.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from vibraciones import CLASES
from vibraciones.caracteristicas import NOMBRES


def _lit(v: float) -> str:
    """Literal float de C: 1 -> 1.0f, 2e-06 -> 2e-06f."""
    t = f"{float(v):.9g}"
    if not any(ch in t for ch in ".eEn"):
        t += ".0"
    return t + "f"


@dataclass
class Red:
    media: np.ndarray
    escala: np.ndarray
    w1: np.ndarray  # (entradas, ocultas)
    b1: np.ndarray
    w2: np.ndarray  # (ocultas, clases)
    b2: np.ndarray

    def probabilidades(self, x: np.ndarray) -> np.ndarray:
        z = (np.atleast_2d(x) - self.media) / self.escala
        h = np.maximum(0.0, z @ self.w1 + self.b1)
        o = h @ self.w2 + self.b2
        o = o - o.max(axis=1, keepdims=True)
        e = np.exp(o)
        return e / e.sum(axis=1, keepdims=True)

    def predecir(self, x: np.ndarray) -> np.ndarray:
        return self.probabilidades(x).argmax(axis=1)

    # --------------------------------------------------------------- export
    def a_dict(self) -> dict:
        return {
            "clases": CLASES,
            "caracteristicas": NOMBRES,
            "media": self.media.tolist(),
            "escala": self.escala.tolist(),
            "w1": self.w1.tolist(),
            "b1": self.b1.tolist(),
            "w2": self.w2.tolist(),
            "b2": self.b2.tolist(),
        }

    def guardar_json(self, ruta: Path) -> None:
        ruta.write_text(json.dumps(self.a_dict(), indent=1) + "\n", encoding="utf-8")

    @classmethod
    def cargar_json(cls, ruta: Path) -> Red:
        d = json.loads(Path(ruta).read_text(encoding="utf-8"))
        return cls(*(np.array(d[k]) for k in ("media", "escala", "w1", "b1", "w2", "b2")))

    def guardar_header(self, ruta: Path) -> None:
        def arr(nombre: str, a: np.ndarray) -> str:
            valores = ", ".join(_lit(v) for v in np.ravel(a))
            return f"static const float {nombre}[{a.size}] = {{{valores}}};"

        ne, no = self.w1.shape
        nc = self.w2.shape[1]
        texto = "\n".join(
            [
                "// Generado por modelo/entrenar.py. No editar a mano.",
                "#pragma once",
                "",
                f"#define MODELO_ENTRADAS {ne}",
                f"#define MODELO_OCULTAS {no}",
                f"#define MODELO_CLASES {nc}",
                "",
                "static const char* const MODELO_NOMBRES_CLASE[MODELO_CLASES] = {"
                + ", ".join(f'"{c}"' for c in CLASES)
                + "};",
                arr("MODELO_MEDIA", self.media),
                arr("MODELO_ESCALA", self.escala),
                "// w1 en orden [entrada][oculta]",
                arr("MODELO_W1", self.w1),
                arr("MODELO_B1", self.b1),
                "// w2 en orden [oculta][clase]",
                arr("MODELO_W2", self.w2),
                arr("MODELO_B2", self.b2),
                "",
            ]
        )
        ruta.write_text(texto, encoding="utf-8", newline="\n")
