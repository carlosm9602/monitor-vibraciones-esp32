"""Arma un dataset real con el modo CAPTURA_CRUDA del firmware.

Escucha TOPICO_BASE/<motor>/crudo, une las partes de cada ventana y las guarda
en un CSV etiquetado con el estado real del motor durante la prueba.

Uso:
    python capturar.py --motor M-101 --clase desbalanceo --ventanas 200 --salida datos/capturas.csv

Después:
    python entrenar.py --datos datos/capturas.csv
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import paho.mqtt.client as mqtt

from vibraciones import CLASES, N


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--broker", default="localhost")
    ap.add_argument("--puerto", type=int, default=1883)
    ap.add_argument("--topico", default="planta/motores")
    ap.add_argument("--motor", required=True)
    ap.add_argument("--clase", required=True, choices=CLASES, help="estado real del motor durante la captura")
    ap.add_argument("--ventanas", type=int, default=100)
    ap.add_argument("--salida", type=Path, default=Path("datos/capturas.csv"))
    args = ap.parse_args()

    args.salida.parent.mkdir(parents=True, exist_ok=True)
    nuevo = not args.salida.exists()
    archivo = args.salida.open("a", newline="", encoding="utf-8")
    escritor = csv.writer(archivo)
    if nuevo:
        escritor.writerow(["clase", "rpm_nominal", *(f"m{i}" for i in range(N))])

    partes: dict[int, dict[int, list[str]]] = {}
    guardadas = 0

    def al_mensaje(cliente, _datos, msg):
        nonlocal guardadas
        campos = msg.payload.decode().split(",")
        secuencia, parte, total, rpm = int(campos[0]), int(campos[1]), int(campos[2]), campos[3]
        partes.setdefault(secuencia, {})[parte] = campos[4:]
        if len(partes[secuencia]) == total:
            grupo = partes.pop(secuencia)
            muestras = [v for p in range(total) for v in grupo[p]]
            if len(muestras) == N:
                escritor.writerow([args.clase, rpm, *muestras])
                archivo.flush()
                guardadas += 1
                print(f"ventana {guardadas}/{args.ventanas}", flush=True)
            if guardadas >= args.ventanas:
                cliente.disconnect()

    cliente = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="capturador")
    cliente.on_message = al_mensaje
    cliente.connect(args.broker, args.puerto)
    cliente.subscribe(f"{args.topico}/{args.motor}/crudo")
    print(f"Capturando {args.ventanas} ventanas de {args.motor} como '{args.clase}'...")
    cliente.loop_forever()
    archivo.close()
    print(f"Guardado en {args.salida}")


if __name__ == "__main__":
    main()
