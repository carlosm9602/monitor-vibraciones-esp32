# Changelog

Todos los cambios importantes de este proyecto se registran aquí.
El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/)
y el proyecto usa [Versionado Semántico](https://semver.org/lang/es/).

## [0.1.0] - 2026-12-14

### Añadido
- Firmware ESP32: lectura del ADXL345 por SPI a 3200 Hz con FIFO, MQTT con LWT, OTA, sueño profundo y modo de captura cruda.
- Librería C++ portable con FFT de 2048 puntos, severidad ISO 10816 y 8 características de vibración.
- Clasificador de red neuronal (8-12-4) exportado desde Python a un header de C.
- Simulador físico de vibraciones para sano, desbalanceo, desalineación y falla de rodamiento.
- Entrenamiento, evaluación contra la alarma ISO e informe de resultados.
- Prueba nativa que compara el código C++ con Python sobre las mismas ventanas.
- Servidor con Mosquitto, Telegraf, InfluxDB y Grafana en Docker Compose, con tablero configurado.
- Nodos virtuales y script de captura de datos reales.
