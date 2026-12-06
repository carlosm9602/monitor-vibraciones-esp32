// Procesamiento de señal de vibraciones: FFT y características.
// C++11 portable, sin dependencias de Arduino: se compila igual para el ESP32
// y para el PC (prueba nativa en test/prueba_nativa.cpp).
//
// Espejo exacto de modelo/vibraciones/caracteristicas.py.
#pragma once

#include <stddef.h>

namespace dsp {

const float FS = 3200.0f;            // Hz
const int N = 2048;                  // muestras por ventana
const int N_BINS = N / 2 + 1;
const float G_A_MM_S2 = 9806.65f;
const int N_CARACTERISTICAS = 8;

enum Caracteristica {
  VEL_RMS = 0,  // mm/s RMS 10-1000 Hz (ISO 10816)
  V1X,          // mm/s RMS en 1X
  V2X,
  V3X,
  R21,          // v2x / v1x
  CURTOSIS,
  CRESTA,
  BANDA_ALTA    // g RMS sobre 800 Hz
};

extern const char* const NOMBRES[N_CARACTERISTICAS];

// FFT compleja in situ, radix 2. re e im de largo n (potencia de 2).
void fft(float* re, float* im, int n);

// Calcula las 8 características de una ventana de N muestras en g.
// `trabajo` es memoria de apoyo de 2*N floats (se pasa desde afuera para no
// usar la pila del ESP32, que es pequeña). Devuelve la frecuencia de giro en Hz.
float extraer(const float* ventana_g, float rpm_nominal, float* trabajo, float* salida);

// Zona de severidad ISO 10816-1 (clase I): 'A', 'B', 'C' o 'D'.
char zona_iso(float vel_rms_mm_s);

}  // namespace dsp
