"""Extracción de características de una ventana de aceleración.

Este archivo es el espejo exacto de firmware/lib/dsp/caracteristicas.cpp. Si se
cambia uno hay que cambiar el otro: la prueba nativa compara ambos con los
mismos vectores (modelo/exportar_vectores.py).

Entrada: ventana de N muestras de aceleración en g.
Salida (8 valores):
    vel_rms    velocidad RMS 10-1000 Hz en mm/s (severidad según ISO 10816)
    v1x        velocidad RMS en 1X (frecuencia de giro), mm/s
    v2x        velocidad RMS en 2X, mm/s
    v3x        velocidad RMS en 3X, mm/s
    r21        v2x / v1x
    curtosis   curtosis de la señal en el tiempo (3 = gaussiana; los impactos la suben)
    cresta     factor de cresta: pico / RMS
    banda_alta aceleración RMS por encima de 800 Hz, en g (rodamientos)
"""

from __future__ import annotations

import numpy as np

from vibraciones import FS, G_A_MM_S2, N

NOMBRES = ["vel_rms", "v1x", "v2x", "v3x", "r21", "curtosis", "cresta", "banda_alta"]
F_MIN_ISO, F_MAX_ISO = 10.0, 1000.0
F_BANDA_ALTA = 800.0
BINS_LOBULO = 2  # la ventana Hann reparte un tono en ±2 bins


def hann(n: int = N) -> np.ndarray:
    k = np.arange(n)
    return (0.5 - 0.5 * np.cos(2 * np.pi * k / n)).astype(np.float64)


def frecuencia_giro(vel_pot: np.ndarray, rpm_nominal: float) -> float:
    """Busca el pico de velocidad entre 80 % y 105 % de la velocidad nominal."""
    df = FS / N
    k_min = int(np.floor(0.80 * rpm_nominal / 60.0 / df))
    k_max = int(np.ceil(1.05 * rpm_nominal / 60.0 / df))
    k = k_min + int(np.argmax(vel_pot[k_min : k_max + 1]))
    return k * df


def extraer(ventana_g: np.ndarray, rpm_nominal: float = 1750.0) -> np.ndarray:
    x = np.asarray(ventana_g, dtype=np.float64)
    if x.shape != (N,):
        raise ValueError(f"la ventana debe tener {N} muestras")
    x = x - x.mean()
    w = hann()
    norma = N * np.sum(w * w)  # Parseval con ventana

    X = np.fft.rfft(x * w)
    pot = 2.0 * np.abs(X) ** 2 / norma  # potencia por bin (g²), una cara
    pot[0] = 0.0
    f = np.arange(len(X)) * FS / N

    # velocidad: V = A / (2·π·f), en mm/s
    vel_pot = np.zeros_like(pot)
    nz = f > 0
    vel_pot[nz] = pot[nz] * (G_A_MM_S2 / (2 * np.pi * f[nz])) ** 2

    iso = (f >= F_MIN_ISO) & (f <= F_MAX_ISO)
    vel_rms = float(np.sqrt(vel_pot[iso].sum()))

    fr = frecuencia_giro(vel_pot, rpm_nominal)
    df = FS / N

    def armonico(h: int) -> float:
        k = int(round(h * fr / df))
        a, b = max(k - BINS_LOBULO, 1), min(k + BINS_LOBULO, len(vel_pot) - 1)
        return float(np.sqrt(vel_pot[a : b + 1].sum()))

    v1, v2, v3 = armonico(1), armonico(2), armonico(3)
    rms_t = float(np.sqrt(np.mean(x * x)))
    curtosis = float(np.mean(x**4) / (rms_t**4)) if rms_t > 0 else 0.0
    cresta = float(np.max(np.abs(x)) / rms_t) if rms_t > 0 else 0.0
    banda_alta = float(np.sqrt(pot[f > F_BANDA_ALTA].sum()))
    r21 = v2 / v1 if v1 > 1e-9 else 0.0
    return np.array([vel_rms, v1, v2, v3, r21, curtosis, cresta, banda_alta])


def severidad_iso(vel_rms: float) -> str:
    """Zonas de ISO 10816-1 para máquinas pequeñas (clase I, hasta 15 kW)."""
    if vel_rms < 0.71:
        return "A"
    if vel_rms < 1.8:
        return "B"
    if vel_rms < 4.5:
        return "C"
    return "D"
