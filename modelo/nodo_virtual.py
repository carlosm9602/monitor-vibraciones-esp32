"""Nodos virtuales: publican por MQTT exactamente lo que publicaría el ESP32.

Sirve para ver el tablero funcionando sin hardware. Simula tres motores:
    M-101  sano todo el tiempo
    M-102  arranca sano y desarrolla desbalanceo progresivo
    M-103  arranca sano y a los pocos minutos aparece una falla de rodamiento

Uso:
    python nodo_virtual.py --broker localhost --intervalo 5
    python nodo_virtual.py --minutos-falla 2     # las fallas aparecen más rápido
"""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

import numpy as np
import paho.mqtt.client as mqtt

from vibraciones import CLASES
from vibraciones.caracteristicas import NOMBRES, extraer, severidad_iso
from vibraciones.modelo import Red
from vibraciones.simulador import ventana

AQUI = Path(__file__).resolve().parent


class Motor:
    def __init__(self, id_motor: str, falla: str | None, inicio_falla_s: float, rpm: float, semilla: int):
        self.id = id_motor
        self.falla = falla
        self.inicio = inicio_falla_s
        self.rpm = rpm
        self.rng = np.random.default_rng(semilla)
        self.secuencia = 0

    def senal(self, t: float) -> np.ndarray:
        rpm = self.rpm + self.rng.normal(0, 4)
        if self.falla is None or t < self.inicio:
            return ventana("sano", self.rng, rpm=rpm)
        # la severidad crece de 0 a 1 en 10 minutos desde que aparece la falla
        severidad = min(1.0, (t - self.inicio) / 600.0)
        return ventana(self.falla, self.rng, rpm=rpm, severidad=severidad)


def medicion(motor: Motor, red: Red, t: float) -> dict:
    f = extraer(motor.senal(t), 1750.0)
    p = red.probabilidades(f)[0]
    c = int(p.argmax())
    datos = {
        "motor": motor.id,
        "secuencia": motor.secuencia,
        "rpm": round(motor.rpm),
        "zona_iso": severidad_iso(f[0]),
        "estado": CLASES[c],
        "confianza": round(float(p[c]), 3),
    }
    datos.update({n: round(float(v), 4) for n, v in zip(NOMBRES, f, strict=True)})
    datos.update({f"p_{n}": round(float(v), 4) for n, v in zip(CLASES, p, strict=True)})
    datos.update({"rssi": -55, "uptime_s": int(t)})
    motor.secuencia += 1
    return datos


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--broker", default=os.environ.get("MQTT_HOST", "localhost"))
    ap.add_argument("--puerto", type=int, default=int(os.environ.get("MQTT_PUERTO", "1883")))
    ap.add_argument("--intervalo", type=float, default=float(os.environ.get("INTERVALO_S", "5")))
    ap.add_argument("--minutos-falla", type=float, default=float(os.environ.get("MINUTOS_FALLA", "3")))
    ap.add_argument("--topico", default="planta/motores")
    ap.add_argument("--mediciones", type=int, default=0, help="parar después de N rondas (0 = sin fin)")
    args = ap.parse_args()

    red = Red.cargar_json(AQUI / "modelo.json")
    inicio = args.minutos_falla * 60
    motores = [
        Motor("M-101", None, 0, 1752, 1),
        Motor("M-102", "desbalanceo", inicio, 1745, 2),
        Motor("M-103", "rodamiento", inicio * 1.5, 1760, 3),
    ]
    cliente = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="nodos-virtuales")
    for m in motores:
        cliente.will_set(f"{args.topico}/{m.id}/estado_nodo", "desconectado", qos=1, retain=True)
    for intento in range(30):
        try:
            cliente.connect(args.broker, args.puerto)
            break
        except OSError:
            print(f"Esperando al broker {args.broker}:{args.puerto}... ({intento + 1})", flush=True)
            time.sleep(2)
    cliente.loop_start()
    for m in motores:
        cliente.publish(f"{args.topico}/{m.id}/estado_nodo", "en_linea", qos=1, retain=True)

    t0 = time.time()
    ronda = 0
    while args.mediciones == 0 or ronda < args.mediciones:
        t = time.time() - t0
        for m in motores:
            datos = medicion(m, red, t)
            cliente.publish(f"{args.topico}/{m.id}/medicion", json.dumps(datos))
            print(
                f"{m.id} {datos['estado']:<14} vel_rms={datos['vel_rms']:.2f} mm/s zona {datos['zona_iso']}", flush=True
            )
        ronda += 1
        time.sleep(args.intervalo)
    cliente.loop_stop()
    cliente.disconnect()


if __name__ == "__main__":
    main()
