# Hardware

## Conexiones

![Conexión ESP32 y ADXL345](conexiones.svg)

| ADXL345 | ESP32 | Función |
|---|---|---|
| VCC | 3V3 | Alimentación 3,3 V |
| GND | GND | Tierra |
| CS | GPIO 5 | Selección del chip (configurable con `PIN_CS`) |
| SDO | GPIO 19 | MISO |
| SDA | GPIO 23 | MOSI |
| SCL | GPIO 18 | Reloj SPI |

El ADXL345 se usa por SPI y no por I2C: la hoja de datos del sensor recomienda SPI para las tasas de 1600 y 3200 Hz. Con SPI a 5 MHz, vaciar el FIFO de 32 muestras toma alrededor de 0,4 ms.

## Montaje del sensor

- Pégalo lo más cerca posible del rodamiento, en la carcasa, no en la tapa del ventilador.
- El eje de medición (configurable con `EJE`) debe quedar perpendicular al eje del motor, en dirección radial.
- Para mediciones comparables en el tiempo, usa siempre el mismo punto. Una base roscada pegada con epoxi es más repetible que un imán.

## Lista de materiales

Ver [bom.csv](bom.csv). Todo son módulos comerciales de bajo costo que se consiguen en tiendas de electrónica.

## Placa propia

La versión actual usa módulos comerciales sobre una placa perforada. La PCB propia en KiCad (ESP32-WROOM soldado, ADXL345 en la misma placa y conector para batería) está en la hoja de ruta del proyecto.
