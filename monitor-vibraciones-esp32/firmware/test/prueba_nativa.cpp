// Prueba nativa: compila la librería DSP y el clasificador en el PC y compara
// con lo que calcula Python sobre las mismas ventanas.
//
// Desde la carpeta firmware:
//   g++ -std=c++11 -O2 -Ilib/dsp -Ilib/clasificador lib/dsp/dsp.cpp lib/clasificador/clasificador.cpp test/prueba_nativa.cpp -o prueba
//   ./prueba

#include <math.h>
#include <stdio.h>

#include "clasificador.h"
#include "dsp.h"
#include "vectores.h"

static int fallas = 0;

static void comparar(const char* que, int vector, float obtenido, float esperado, float tol_rel, float tol_abs) {
  const float error = fabsf(obtenido - esperado);
  if (error > tol_abs && error > tol_rel * fabsf(esperado)) {
    printf("  FALLA vector %d %s: C++ %.6f, Python %.6f\n", vector, que, obtenido, esperado);
    fallas++;
  }
}

static void prueba_fft_tono() {
  // un tono exacto en el bin 64 debe dar toda su energía en ese bin
  static float re[dsp::N], im[dsp::N];
  for (int i = 0; i < dsp::N; i++) {
    re[i] = cosf(2.0f * 3.14159265f * 64.0f * i / dsp::N);
    im[i] = 0.0f;
  }
  dsp::fft(re, im, dsp::N);
  comparar("fft |X[64]|", -1, sqrtf(re[64] * re[64] + im[64] * im[64]), dsp::N / 2.0f, 1e-4f, 1e-3f);
  comparar("fft |X[10]|", -1, sqrtf(re[10] * re[10] + im[10] * im[10]), 0.0f, 0.0f, 1e-2f);
}

static void prueba_zonas_iso() {
  if (dsp::zona_iso(0.5f) != 'A' || dsp::zona_iso(1.0f) != 'B' || dsp::zona_iso(3.0f) != 'C' || dsp::zona_iso(7.1f) != 'D') {
    printf("  FALLA zonas ISO\n");
    fallas++;
  }
}

int main() {
  static float trabajo[2 * dsp::N];
  float f[dsp::N_CARACTERISTICAS];

  prueba_fft_tono();
  prueba_zonas_iso();

  int clases_iguales = 0;
  for (int v = 0; v < N_VECTORES; v++) {
    dsp::extraer(&VEC_VENTANAS[v * dsp::N], VEC_RPM[v], trabajo, f);
    for (int i = 0; i < dsp::N_CARACTERISTICAS; i++)
      comparar(dsp::NOMBRES[i], v, f[i], VEC_CARACTERISTICAS[v * dsp::N_CARACTERISTICAS + i], 2e-3f, 2e-4f);

    clasificador::Resultado r = clasificador::clasificar(f);
    int esperada = 0;
    for (int c = 0; c < MODELO_CLASES; c++) {
      comparar("probabilidad", v, r.probabilidades[c], VEC_PROBABILIDADES[v * MODELO_CLASES + c], 1e-2f, 1e-3f);
      if (VEC_PROBABILIDADES[v * MODELO_CLASES + c] > VEC_PROBABILIDADES[v * MODELO_CLASES + esperada]) esperada = c;
    }
    if (r.clase == esperada) clases_iguales++;
    printf("vector %d: %-14s vel_rms=%.3f mm/s zona %c\n", v, r.nombre(), f[dsp::VEL_RMS], dsp::zona_iso(f[dsp::VEL_RMS]));
  }
  printf("Clase igual a Python en %d de %d vectores\n", clases_iguales, N_VECTORES);
  if (clases_iguales != N_VECTORES) fallas++;

  if (fallas) {
    printf("%d comparaciones fallaron\n", fallas);
    return 1;
  }
  printf("OK: el firmware calcula lo mismo que Python\n");
  return 0;
}
