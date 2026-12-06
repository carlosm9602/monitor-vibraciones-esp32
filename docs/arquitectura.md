# Arquitectura

```mermaid
flowchart LR
    subgraph Nodo["Nodo ESP32 (en el motor)"]
        S[ADXL345<br/>3200 Hz por SPI] --> F[FIFO]
        F --> V[Ventana de 2048 muestras]
        V --> D[FFT y características<br/>lib/dsp]
        D --> C[Red neuronal 8-12-4<br/>lib/clasificador]
    end
    C -- "JSON por MQTT" --> B[Mosquitto]
    B --> T[Telegraf]
    T --> I[(InfluxDB)]
    I --> G[Grafana]
    NV[Nodos virtuales<br/>Python] -. sin hardware .-> B
    subgraph Entrenamiento["Entrenamiento (PC)"]
        SIM[Simulador físico] --> E[entrenar.py]
        CAP[capturar.py<br/>datos reales] --> E
        E --> H[modelo.h]
        E --> J[modelo.json]
    end
    H --> C
    J --> NV
```

## Qué se calcula en el chip

Cada `INTERVALO_S` segundos el nodo toma 2048 muestras a 3200 Hz (0,64 s, resolución de 1,56 Hz) y calcula:

| Característica | Cómo | Para qué falla |
|---|---|---|
| `vel_rms` | Velocidad RMS de 10 a 1000 Hz integrando el espectro (V = A / 2πf) | Severidad general, ISO 10816 |
| `v1x`, `v2x`, `v3x` | Energía de velocidad en ±2 bins alrededor de 1X, 2X y 3X | 1X: desbalanceo. 2X y 3X: desalineación |
| `r21` | v2x / v1x | Desalineación |
| `curtosis` | Cuarto momento de la señal en el tiempo | Impactos de rodamiento |
| `cresta` | Pico / RMS | Impactos |
| `banda_alta` | Aceleración RMS sobre 800 Hz | Rodamientos, que excitan resonancias altas |

La frecuencia de giro no se fija: se busca el pico de velocidad entre el 80 % y el 105 % de la velocidad de placa, porque un motor de inducción gira más lento con carga (deslizamiento).

La red neuronal tiene 160 pesos. Ocupa menos de 1 KB de flash y la inferencia toma microsegundos; lo que más tarda es la FFT.

## Una sola implementación de las características, probada dos veces

Las características existen dos veces: en Python (`modelo/vibraciones/caracteristicas.py`), donde se entrena, y en C++ (`firmware/lib/dsp/dsp.cpp`), donde se usa. Si las dos difieren, el modelo ve en el chip algo distinto de lo que vio al entrenar y falla en silencio.

Para evitarlo, `modelo/exportar_vectores.py` guarda 8 ventanas con sus características y probabilidades calculadas en Python, y `firmware/test/prueba_nativa.cpp` compila la librería C++ en el PC y exige el mismo resultado (tolerancia de 0,2 %). El CI corre esa prueba en cada push.

## Formato del mensaje MQTT

Tópico `planta/motores/<ID_MOTOR>/medicion`:

```json
{"motor":"M-101","secuencia":42,"rpm":1748,"zona_iso":"B","estado":"desbalanceo","confianza":0.962,
 "vel_rms":3.21,"v1x":3.15,"v2x":0.21,"v3x":0.05,"r21":0.07,"curtosis":1.72,"cresta":2.01,"banda_alta":0.008,
 "p_sano":0.03,"p_desbalanceo":0.962,"p_desalineacion":0.006,"p_rodamiento":0.002,"rssi":-61,"uptime_s":3600}
```

Tópico `planta/motores/<ID_MOTOR>/estado_nodo`: `en_linea` al conectar y `desconectado` por última voluntad (LWT) si el nodo se cae. Ambos con retención.

## Seguridad en planta

La configuración de `servidor/` es para laboratorio: Mosquitto acepta conexiones sin usuario. Para una red de planta:

- `password_file` en Mosquitto y `MQTT_USUARIO` / `MQTT_CLAVE` en cada nodo.
- TLS en el puerto 8883 (PubSubClient funciona sobre `WiFiClientSecure`).
- Una VLAN o SSID separado para los nodos.
- Cambiar `INFLUX_TOKEN`, `INFLUX_PASSWORD` y la clave de administrador de Grafana con un archivo `.env`.
