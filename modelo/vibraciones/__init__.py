"""Simulación, características y clasificación de vibraciones de motores eléctricos."""

FS = 3200.0  # Hz, tasa de muestreo del ADXL345 en el firmware
N = 2048  # muestras por ventana (0,64 s, resolución de 1,5625 Hz)
G_A_MM_S2 = 9806.65  # 1 g en mm/s²
CLASES = ["sano", "desbalanceo", "desalineacion", "rodamiento"]
