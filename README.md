# Monitor de Vibraciones para Motores (ESP32 + TinyML)

[![CI](https://github.com/carlosm9602/monitor-vibraciones-esp32/actions/workflows/ci.yml/badge.svg)](https://github.com/carlosm9602/monitor-vibraciones-esp32/actions/workflows/ci.yml) [![Licencia: MIT](https://img.shields.io/badge/licencia-MIT-blue.svg)](LICENSE) ![PlatformIO](https://img.shields.io/badge/PlatformIO-ESP32-orange?logo=platformio) ![MQTT](https://img.shields.io/badge/MQTT-Mosquitto-660066?logo=mqtt) ![Grafana](https://img.shields.io/badge/Grafana-InfluxDB-F46800?logo=grafana&logoColor=white)

### Un nodo de bajo costo que se pega a un motor, calcula el espectro de vibración en el propio chip y dice si el motor está sano, desbalanceado, desalineado o con el rodamiento dañado.

![Simulación de 20 minutos con los nodos virtuales: M-102 desarrolla desbalanceo y M-103 una falla de rodamiento que la alarma ISO no ve](docs/demo.gif)

*Simulación con los nodos virtuales del proyecto. M-103 desarrolla una falla de rodamiento: su velocidad RMS sigue en la zona A de ISO 10816, así que una alarma clásica nunca suena, pero el modelo la marca con 100 % de probabilidad.*

> Nodo de mantenimiento predictivo: ESP32 con acelerómetro ADXL345, FFT y clasificador de red neuronal en el borde, envío por MQTT, actualización OTA y tablero en Grafana con InfluxDB.

## Índice

1. [¿Qué problema resuelve?](#qué-problema-resuelve)
2. [Resultados](#resultados)
3. [Funcionalidades](#funcionalidades)
4. [Tecnologías](#tecnologías)
5. [Arquitectura](#arquitectura)
6. [Estructura del proyecto](#estructura-del-proyecto)
7. [Inicio rápido](#inicio-rápido)
8. [Pruebas](#pruebas)
9. [Hoja de ruta](#hoja-de-ruta)
10. [In English](#in-english)
11. [Licencia](#licencia)
12. [Autor](#autor)

## ¿Qué problema resuelve?

El análisis de vibraciones es la técnica más usada en mantenimiento predictivo de máquinas rotativas, pero en muchas plantas pequeñas se hace con un analizador portátil una vez al mes, si se hace. Entre una ronda y otra, un rodamiento puede pasar de una falla incipiente a una parada no programada.

Este nodo se queda pegado en el motor y mide cada pocos segundos. Toma 2048 muestras a 3200 Hz, calcula la FFT, la severidad según ISO 10816 y las amplitudes en 1X, 2X y 3X de la velocidad de giro, la curtosis y la energía de alta frecuencia. Con eso, una red neuronal de 160 pesos clasifica el estado del motor. Al servidor solo viaja el resultado (unos 500 bytes por medición), no la señal cruda.

## Resultados

Evaluado con señales de un simulador físico de vibraciones (`modelo/vibraciones/simulador.py`), sobre ventanas que el modelo no vio al entrenar. El detalle está en [docs/resultados.md](docs/resultados.md).

| Estado | Prueba general | Velocidades fuera del rango de entrenamiento | Fallas incipientes |
|---|---|---|---|
| Sano | 99,6 % | 98,7 % | 99,7 % |
| Desbalanceo | 97,8 % | 97,0 % | 84,3 % |
| Desalineación | 99,0 % | 100,0 % | 96,3 % |
| Rodamiento | 96,8 % | 97,3 % | 86,3 % |

Exactitud global: **98,3 %** (91,7 % con fallas en su etapa más temprana).

Comparado con una alarma clásica por severidad ISO 10816 (zona C o D):

| Falla | Detectada por el modelo | Detectada por la alarma ISO |
|---|---|---|
| Desbalanceo | 97,8 % | 87,8 % |
| Desalineación | 99,0 % | 68,2 % |
| Rodamiento | 96,8 % | **0 %** |

Los impactos de un rodamiento dañado son de alta frecuencia y poca energía, así que casi no suben la velocidad RMS. La alarma ISO no los ve; el modelo sí, por la curtosis y la banda sobre 800 Hz.

| | |
|---|---|
| ![Matriz de confusión](docs/matriz_confusion.png) | ![Espectros por estado](docs/espectros.png) |

**Qué está verificado y qué falta.** La librería de procesamiento y el clasificador en C++ se compilan en cada push y dan el mismo resultado que Python (tolerancia de 0,2 %) sobre las mismas ventanas. Así, lo que el modelo aprendió en Python es exactamente lo que calcula el ESP32. Los porcentajes son de simulación. El siguiente paso es medir en un banco con un motor real; el firmware ya trae el modo de captura y el procedimiento está en [docs/banco_de_pruebas.md](docs/banco_de_pruebas.md).

## Funcionalidades

- Lectura del ADXL345 por SPI a 3200 Hz usando su FIFO, sin perder muestras
- FFT de 2048 puntos con ventana de Hann y características de vibración calculadas en el ESP32
- Severidad según ISO 10816-1 (zonas A, B, C y D)
- Búsqueda automática de la velocidad real de giro (el motor de inducción gira más lento con carga)
- Clasificador de red neuronal exportado desde Python a un header de C, sin librerías de ML en el chip
- Publicación MQTT con reconexión automática y última voluntad (LWT) para saber si un nodo se cayó
- Actualización de firmware por WiFi (OTA) y modo de sueño profundo para trabajar con batería
- Modo de captura cruda para armar un dataset con un motor real y reentrenar
- Servidor en Docker: Mosquitto, Telegraf, InfluxDB y Grafana con el tablero ya configurado
- Nodos virtuales que publican como el ESP32, para ver el tablero sin hardware

## Tecnologías

| Herramienta | Para qué |
|---|---|
| ESP32 + Arduino framework + PlatformIO | Firmware |
| ADXL345 por SPI | Acelerómetro de 3 ejes hasta 3200 Hz |
| C++11 portable | FFT, características e inferencia (compila igual en el ESP32 y en el PC) |
| Python, NumPy, scikit-learn | Simulador de vibraciones, entrenamiento y exportación del modelo |
| MQTT (PubSubClient, paho-mqtt) | Comunicación nodo-servidor |
| Mosquitto, Telegraf, InfluxDB 2, Grafana | Broker, ingesta, series de tiempo y tablero |
| Docker Compose | Levantar el servidor en un comando |
| pytest, ruff, g++, GitHub Actions | Pruebas del modelo, prueba nativa del firmware y compilación del ESP32 en cada push |

## Arquitectura

```mermaid
flowchart LR
    subgraph Nodo["Nodo ESP32 en el motor"]
        S[ADXL345 3200 Hz] --> D[FFT y características]
        D --> C[Red neuronal 8-12-4]
    end
    C -- JSON por MQTT --> B[Mosquitto]
    B --> T[Telegraf] --> I[(InfluxDB)] --> G[Grafana]
    NV[Nodos virtuales] -. sin hardware .-> B
    subgraph PC["Entrenamiento"]
        SIM[Simulador físico] --> E[entrenar.py]
        CAP[Capturas reales] --> E
    end
    E -- modelo.h --> C
```

Qué calcula el chip, por qué se busca la frecuencia de giro, el formato del mensaje MQTT y la configuración de seguridad para planta: [docs/arquitectura.md](docs/arquitectura.md). Conexiones y lista de materiales: [hardware/README.md](hardware/README.md).

## Estructura del proyecto

```text
monitor-vibraciones-esp32/
├── firmware/
│   ├── include/config.example.h     # WiFi, MQTT, motor, pines
│   ├── lib/
│   │   ├── dsp/                     # FFT y características (C++ portable)
│   │   └── clasificador/            # inferencia + modelo.h generado
│   ├── src/main.cpp                 # ADXL345, MQTT, OTA, sueño profundo
│   ├── test/prueba_nativa.cpp       # compara C++ contra Python
│   └── platformio.ini
├── modelo/
│   ├── vibraciones/                 # simulador, características, red
│   ├── entrenar.py                  # entrena, evalúa, exporta modelo.h
│   ├── exportar_vectores.py         # vectores para la prueba nativa
│   ├── capturar.py                  # dataset real por MQTT
│   ├── nodo_virtual.py              # 3 motores simulados
│   └── tests/
├── servidor/
│   ├── docker-compose.yml           # Mosquitto, Telegraf, InfluxDB, Grafana, nodos virtuales
│   ├── telegraf/  mosquitto/  grafana/
├── hardware/                        # conexiones, BOM
└── docs/                            # arquitectura, resultados, banco de pruebas
```

## Inicio rápido

### Ver el tablero sin hardware

Necesitas Docker Desktop.

```bash
git clone https://github.com/carlosm9602/monitor-vibraciones-esp32.git
cd monitor-vibraciones-esp32/servidor
docker compose up -d
```

Abre http://localhost:3000. Los nodos virtuales empiezan a publicar de una vez y a los 3 minutos aparecen las fallas.

### Con un ESP32

```bash
cd firmware
cp include/config.example.h include/config.h   # WiFi, IP del broker, RPM del motor
pio run -t upload
pio device monitor
```

### Reentrenar el modelo

```bash
cd modelo
pip install -e ".[dev]"
python entrenar.py              # o: python entrenar.py --datos datos/capturas.csv
python exportar_vectores.py
```

## Pruebas

```bash
cd modelo && pytest -v
cd firmware && g++ -std=c++11 -O2 -Ilib/dsp -Ilib/clasificador lib/dsp/dsp.cpp lib/clasificador/clasificador.cpp test/prueba_nativa.cpp -o prueba && ./prueba
cd firmware && pio run
```

El CI tiene tres trabajos:

1. Pruebas del modelo: la física de cada falla, la severidad ISO, la exactitud sobre datos nuevos y que el header exportado coincida con el JSON.
2. La prueba nativa: la librería C++ da lo mismo que Python.
3. La compilación del firmware para el ESP32 con PlatformIO.

## Hoja de ruta

- [x] Firmware, procesamiento en el chip, clasificador, MQTT, OTA, servidor y nodos virtuales
- [ ] Validación en banco con un motor real y reentrenamiento con esas capturas
- [ ] PCB propia en KiCad con el ESP32-WROOM y el ADXL345 en la misma placa
- [ ] Análisis de envolvente para identificar la pista dañada del rodamiento (BPFO, BPFI)
- [ ] Alertas por Telegram desde Grafana

## In English

This is a low-cost predictive maintenance node built on an ESP32 and an ADXL345 accelerometer. It samples at 3200 Hz, then runs a 2048-point FFT and computes ISO 10816 velocity severity, 1X/2X/3X harmonics, kurtosis and high-band energy on the chip itself. A 160-weight neural network then classifies the motor as healthy, unbalanced, misaligned or as having a bearing fault. Only the result travels over MQTT, into a Mosquitto, Telegraf, InfluxDB and Grafana stack running in Docker. Virtual nodes let you see the dashboard without any hardware. On held-out simulated data the classifier reaches 98.3 % accuracy. It detects 96.8 % of bearing faults, while a classic ISO 10816 severity alarm catches none of them. A native C++ test in CI checks that the firmware computes exactly the same features and probabilities as the Python training code. Validation on a real test bench is the next step, and the firmware already includes a raw-capture mode for it.

## Licencia

Distribuido bajo licencia MIT. Ver [LICENSE](LICENSE).

## Autor

**Carlos Mario Hidalgo Becerra**, ingeniero electrónico y mecánico, instructor SENA y fundador de Quantix Engineering.

[GitHub](https://github.com/carlosm9602) · [LinkedIn](https://www.linkedin.com/in/carlos-mario-hidalgo-becerra-866b62173) · [Quantix Engineering](https://quantix-engineering.web.app)
