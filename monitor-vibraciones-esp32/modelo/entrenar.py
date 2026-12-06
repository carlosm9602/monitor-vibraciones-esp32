"""Entrena el clasificador con señales simuladas, lo evalúa y lo exporta al firmware.

Uso (desde la carpeta modelo):
    python entrenar.py            # entrena, evalúa, exporta y genera las figuras
    python entrenar.py --datos datos/capturas.csv   # además usa capturas reales

Salidas:
    ../firmware/lib/clasificador/modelo.h   pesos para el ESP32
    modelo.json                             pesos para el nodo virtual
    ../docs/resultados.md, ../docs/*.png    evaluación
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from sklearn.metrics import confusion_matrix
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler

from vibraciones import CLASES
from vibraciones.caracteristicas import extraer, severidad_iso
from vibraciones.modelo import Red
from vibraciones.simulador import conjunto, ventana

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent


def conjunto_incipiente(por_clase: int, semilla: int) -> tuple[np.ndarray, np.ndarray]:
    """Fallas en su etapa más temprana (severidad 0 a 0,2): el caso difícil."""
    rng = np.random.default_rng(semilla)
    X, y = [], []
    for i, clase in enumerate(CLASES):
        for _ in range(por_clase):
            X.append(ventana(clase, rng, severidad=rng.uniform(0.0, 0.2)))
            y.append(i)
    return np.array(X), np.array(y)


def caracteristicas(ventanas: np.ndarray, rpm_nominal: float = 1750.0) -> np.ndarray:
    return np.array([extraer(v, rpm_nominal) for v in ventanas])


def entrenar(F: np.ndarray, y: np.ndarray, semilla: int = 0) -> Red:
    escalador = StandardScaler().fit(F)
    mlp = MLPClassifier(hidden_layer_sizes=(12,), activation="relu", alpha=1e-3, max_iter=3000, random_state=semilla)
    mlp.fit(escalador.transform(F), y)
    return Red(escalador.mean_, escalador.scale_, mlp.coefs_[0], mlp.intercepts_[0], mlp.coefs_[1], mlp.intercepts_[1])


def cargar_capturas(ruta: Path) -> tuple[np.ndarray, np.ndarray]:
    """CSV con columnas: clase, rpm_nominal, m0..m2047 (generado por capturar.py)."""
    datos = np.atleast_2d(np.genfromtxt(ruta, delimiter=",", dtype=str, skip_header=1))
    y = np.array([CLASES.index(c) for c in datos[:, 0]])
    F = np.array([extraer(fila[2:].astype(float), float(fila[1])) for fila in datos])
    return F, y


def evaluar(red: Red, F: np.ndarray, y: np.ndarray) -> dict:
    pred = red.predecir(F)
    falla_real = y != 0
    iso_alarma = np.array([severidad_iso(v) in ("C", "D") for v in F[:, 0]])
    return {
        "exactitud": float((pred == y).mean()),
        "recall": {c: float((pred[y == i] == i).mean()) for i, c in enumerate(CLASES)},
        "matriz": confusion_matrix(y, pred, labels=range(len(CLASES))),
        "deteccion_modelo": {c: float((pred[y == i] != 0).mean()) for i, c in enumerate(CLASES) if i},
        "deteccion_iso": {c: float(iso_alarma[y == i].mean()) for i, c in enumerate(CLASES) if i},
        "falsas_modelo": float((pred[~falla_real] != 0).mean()),
        "falsas_iso": float(iso_alarma[~falla_real].mean()),
    }


def figuras(res: dict, ventanas: np.ndarray, y: np.ndarray) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from vibraciones import FS, G_A_MM_S2, N

    # matriz de confusión
    m = res["matriz"]
    fig, ax = plt.subplots(figsize=(5.2, 4.4))
    ax.imshow(m, cmap="Greens")
    ax.set_xticks(range(4), CLASES, rotation=30, ha="right")
    ax.set_yticks(range(4), CLASES)
    ax.set_xlabel("Predicción")
    ax.set_ylabel("Estado real")
    for i in range(4):
        for j in range(4):
            ax.text(j, i, m[i, j], ha="center", va="center", color="white" if m[i, j] > m.max() / 2 else "#1d2420")
    ax.set_title(f"Exactitud {res['exactitud']:.1%} en {m.sum()} ventanas de prueba", fontsize=10)
    fig.tight_layout()
    fig.savefig(RAIZ / "docs" / "matriz_confusion.png", dpi=130)
    plt.close(fig)

    # espectro de velocidad típico de cada estado
    rng = np.random.default_rng(5)
    from vibraciones.simulador import ventana

    f = np.fft.rfftfreq(N, 1 / FS)
    w = 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(N) / N)
    fig, axes = plt.subplots(4, 1, figsize=(8, 7.5), sharex=True)
    for ax, c in zip(axes, CLASES, strict=True):
        x = ventana(c, rng, rpm=1750, severidad=0.7)
        x = x - x.mean()
        X = 2 * np.abs(np.fft.rfft(x * w)) / w.sum()
        v = np.zeros_like(X)
        v[1:] = X[1:] * G_A_MM_S2 / (2 * np.pi * f[1:]) / np.sqrt(2)
        a = X
        ax.plot(f, v, color="#1f6f50", lw=1, label="velocidad [mm/s]")
        ax2 = ax.twinx()
        ax2.plot(f, a, color="#b9822a", lw=0.6, alpha=0.8, label="aceleración [g]")
        ax.set_xlim(0, 1600)
        ax.set_ylabel(c, rotation=0, ha="right", va="center", fontsize=10)
        ax.spines[["top"]].set_visible(False)
        for h in (1, 2, 3):
            ax.axvline(h * 1750 / 60, color="#5f665f", lw=0.5, ls=":")
    axes[0].set_title(
        "Espectros simulados a 1750 rpm: velocidad (verde) y aceleración (ocre). Líneas punteadas: 1X, 2X, 3X",
        fontsize=9,
    )
    axes[-1].set_xlabel("Frecuencia [Hz]")
    fig.tight_layout()
    fig.savefig(RAIZ / "docs" / "espectros.png", dpi=120)
    plt.close(fig)


def informe(res: dict, res_fuera: dict, res_inc: dict, n_train: int) -> str:
    pct = lambda v: f"{100 * v:.1f} %".replace(".", ",")  # noqa: E731
    lineas = [
        "# Resultados del clasificador",
        "",
        "Generado por `modelo/entrenar.py`. Datos simulados (ver `modelo/vibraciones/simulador.py`).",
        f"Entrenamiento: {n_train} ventanas. Prueba: ventanas nuevas con otra semilla.",
        "",
        "## Exactitud por estado",
        "",
        "| Estado | Prueba general (1450-1780 rpm) | Fuera del rango de velocidad (1150-1450 rpm) | Fallas incipientes (severidad 0-0,2) |",
        "|---|---|---|---|",
    ]
    for c in CLASES:
        lineas.append(
            f"| {c} | {pct(res['recall'][c])} | {pct(res_fuera['recall'][c])} | {pct(res_inc['recall'][c])} |"
        )
    lineas += [
        "",
        f"Exactitud global: {pct(res['exactitud'])} en la prueba general, {pct(res_fuera['exactitud'])} con velocidades que el modelo no vio "
        f"y {pct(res_inc['exactitud'])} con fallas incipientes.",
        "",
        "## Contra una alarma clásica por severidad ISO 10816",
        "",
        "La alarma ISO salta cuando la velocidad RMS entra en la zona C o D (4,5 mm/s o más en la zona D; 1,8 mm/s el inicio de la C).",
        "",
        "| Falla | Detectada por el modelo | Detectada por la alarma ISO |",
        "|---|---|---|",
    ]
    for c in CLASES[1:]:
        lineas.append(f"| {c} | {pct(res['deteccion_modelo'][c])} | {pct(res['deteccion_iso'][c])} |")
    lineas += [
        "",
        f"Falsas alarmas en motores sanos: modelo {pct(res['falsas_modelo'])}, ISO {pct(res['falsas_iso'])}.",
        "",
        "La falla de rodamiento en etapa temprana casi no sube la velocidad RMS: los impactos son de alta frecuencia y poca energía. Por eso la alarma ISO no la ve y el modelo sí, gracias a la curtosis y a la banda alta.",
        "",
        "![Matriz de confusión](matriz_confusion.png)",
        "",
        "![Espectros por estado](espectros.png)",
        "",
    ]
    return "\n".join(lineas)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--por-clase", type=int, default=1500)
    ap.add_argument("--datos", type=Path, help="CSV de capturas reales para sumar al entrenamiento")
    args = ap.parse_args()

    ventanas, y = conjunto(args.por_clase, semilla=1)
    F = caracteristicas(ventanas)
    if args.datos:
        Fr, yr = cargar_capturas(args.datos)
        F, y = np.vstack([F, Fr]), np.concatenate([y, yr])
        print(f"Sumadas {len(yr)} ventanas reales de {args.datos}")
    red = entrenar(F, y)

    vp, yp = conjunto(500, semilla=2)
    res = evaluar(red, caracteristicas(vp), yp)
    vf, yf = conjunto(300, semilla=3, rpm_rango=(1150, 1450))
    vi, yi = conjunto_incipiente(300, semilla=4)
    res_incipiente = evaluar(red, caracteristicas(vi), yi)
    res_fuera = evaluar(red, caracteristicas(vf, rpm_nominal=1450), yf)

    (RAIZ / "firmware" / "lib" / "clasificador").mkdir(parents=True, exist_ok=True)
    red.guardar_header(RAIZ / "firmware" / "lib" / "clasificador" / "modelo.h")
    red.guardar_json(AQUI / "modelo.json")
    figuras(res, vp, yp)
    (RAIZ / "docs" / "resultados.md").write_text(informe(res, res_fuera, res_incipiente, len(y)), encoding="utf-8")
    print(
        f"Exactitud {res['exactitud']:.3f} | fuera de rango {res_fuera['exactitud']:.3f} | incipientes {res_incipiente['exactitud']:.3f}"
    )
    print("Recall:", {k: round(v, 3) for k, v in res["recall"].items()})
    print("Recall incipientes:", {k: round(v, 3) for k, v in res_incipiente["recall"].items()})
    print("Detección modelo:", {k: round(v, 3) for k, v in res["deteccion_modelo"].items()})
    print("Detección ISO:   ", {k: round(v, 3) for k, v in res["deteccion_iso"].items()})
    print(f"Falsas: modelo {res['falsas_modelo']:.3f}, ISO {res['falsas_iso']:.3f}")


if __name__ == "__main__":
    main()
