// Copia este archivo como config.h y cambia los valores. config.h no se sube a GitHub.
#pragma once

// --- red
#define WIFI_SSID "nombre-de-tu-red"
#define WIFI_CLAVE "clave-de-tu-red"

// --- broker MQTT (la IP del PC donde corre servidor/docker-compose.yml)
#define MQTT_HOST "192.168.1.10"
#define MQTT_PUERTO 1883
#define MQTT_USUARIO ""   // vacío si el broker no pide usuario
#define MQTT_CLAVE ""
#define TOPICO_BASE "planta/motores"

// --- el motor que vigila este nodo
#define ID_MOTOR "M-101"
#define RPM_NOMINAL 1750.0f   // velocidad de placa del motor

// --- sensor ADXL345 por SPI (VSPI: SCK 18, MISO 19, MOSI 23)
#define PIN_CS 5
#define EJE 2   // 0 = X, 1 = Y, 2 = Z. Usa el eje perpendicular al eje del motor.

// --- operación
#define INTERVALO_S 10          // segundos entre mediciones
#define SUENO_PROFUNDO 0        // 1 = dormir entre mediciones (ahorra batería, desactiva OTA)
#define OTA_CLAVE "cambia_esta_clave_ota"
#define CAPTURA_CRUDA 0         // 1 = publicar también la señal cruda para armar un dataset real
