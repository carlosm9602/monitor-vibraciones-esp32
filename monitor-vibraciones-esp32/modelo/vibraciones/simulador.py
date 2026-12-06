"""Simulador físico de vibraciones de un motor de inducción de 4 polos.

Genera ventanas de aceleración (g) como las que mediría un ADXL345 en la carcasa,
para cuatro estados con su firma clásica en el espectro:

    sano           1X pequeño, algo de 2X y de vibración eléctrica a 120 Hz
    desbalanceo    1X dominante y alto
    desalineacion  2X alto (comparable o mayor que 1X) y algo de 3X
    rodamiento     impactos periódicos a la frecuencia de falla de pista externa
                   (BPFO ≈ 3,58 · 1X para un 6205) que excitan una resonancia
                   estructural entre 1,0 y 1,4 kHz: suben la curtosis y la banda alta

Las amplitudes se fijan en velocidad (mm/s RMS), que es como se especifica la
severidad en ISO 10816, y se convierten a aceleración.
"""

from __future__ import annotations

import numpy as np

from vibraciones import CLASES, FS, G_A_MM_S2, N

T = np.arange(N) / FS


def _tono(v_rms_mm_s: float, f: float, fase: float) -> np.ndarray:
    """Sinusoide de aceleración (g) cuya velocidad RMS es v_rms_mm_s."""
    a_pico_mm_s2 = v_rms_mm_s * np.sqrt(2) * 2 * np.pi * f
    return (a_pico_mm_s2 / G_A_MM_S2) * np.sin(2 * np.pi * f * T + fase)


def _impactos(rng: np.random.Generator, f_falla: float, amplitud_g: float) -> np.ndarray:
    f_res = rng.uniform(1000, 1400)
    amort = rng.uniform(250, 450)  # 1/s
    duracion = int(0.012 * FS)
    tt = np.arange(duracion) / FS
    pulso = np.exp(-amort * tt) * np.sin(2 * np.pi * f_res * tt)
    senal = np.zeros(N + duracion)
    t0 = rng.uniform(0, 1 / f_falla)
    for ti in np.arange(t0, N / FS, 1 / f_falla):
        i = int(ti * FS)
        senal[i : i + duracion] += amplitud_g * rng.uniform(0.7, 1.3) * pulso  # deslizamiento de rodillos
    return senal[:N]


def ventana(
    clase: str, rng: np.random.Generator, rpm: float | None = None, severidad: float | None = None
) -> np.ndarray:
    """Una ventana de N muestras en g. `severidad` en [0, 1] escala la falla."""
    if clase not in CLASES:
        raise ValueError(f"clase desconocida: {clase}")
    rpm = rpm if rpm is not None else rng.uniform(1450, 1780)
    fr = rpm / 60.0
    # severidad baja = falla incipiente, difícil de separar de un motor sano
    s = severidad if severidad is not None else rng.uniform(0.0, 1.0)
    fase = lambda: rng.uniform(0, 2 * np.pi)  # noqa: E731

    # base de cualquier motor: 1X y 2X pequeños, 120 Hz eléctrico, ruido de banda ancha
    # base de cualquier motor: 1X y 2X pequeños, 120 Hz eléctrico, ruido de banda ancha.
    # Los sanos no son todos iguales: algunos vibran más por la base o por holguras leves.
    v1 = rng.uniform(0.2, 1.1)
    v2 = rng.uniform(0.05, 0.45)
    v3 = rng.uniform(0.0, 0.15)
    x = _tono(rng.uniform(0.05, 0.4), 120.0, fase())
    ruido = rng.uniform(0.004, 0.02)
    if rng.random() < 0.3:  # golpes aleatorios de la máquina vecina o de la transmisión
        x = x + _impactos(rng, rng.uniform(5, 40), amplitud_g=rng.uniform(0.02, 0.08))

    if clase == "desbalanceo":
        v1 += 0.4 + 5.5 * s
    elif clase == "desalineacion":
        v1 += 0.3 + 1.5 * s
        v2 += v1 * rng.uniform(0.5, 1.8) * (0.3 + 0.7 * s)
        v3 += 0.1 + 0.8 * s
    elif clase == "rodamiento":
        bpfo = 3.585 * fr
        x = x + _impactos(rng, bpfo, amplitud_g=0.04 + 0.6 * s)

    x = x + _tono(v1, fr, fase()) + _tono(v2, 2 * fr, fase()) + _tono(v3, 3 * fr, fase())
    x = x + rng.normal(0, ruido, N)
    x = x + 1.0  # gravedad en el eje del sensor: el firmware la quita al restar la media
    return x


def conjunto(
    por_clase: int, semilla: int, rpm_rango: tuple[float, float] = (1450, 1780)
) -> tuple[np.ndarray, np.ndarray]:
    """Genera `por_clase` ventanas de cada estado. Devuelve (ventanas, etiquetas)."""
    rng = np.random.default_rng(semilla)
    X, y = [], []
    for i, clase in enumerate(CLASES):
        for _ in range(por_clase):
            X.append(ventana(clase, rng, rpm=rng.uniform(*rpm_rango)))
            y.append(i)
    return np.array(X), np.array(y)
