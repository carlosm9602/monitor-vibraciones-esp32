#include "clasificador.h"

#include <math.h>

namespace clasificador {

Resultado clasificar(const float* x) {
  float z[MODELO_ENTRADAS];
  for (int i = 0; i < MODELO_ENTRADAS; i++) z[i] = (x[i] - MODELO_MEDIA[i]) / MODELO_ESCALA[i];

  float h[MODELO_OCULTAS];
  for (int j = 0; j < MODELO_OCULTAS; j++) {
    float s = MODELO_B1[j];
    for (int i = 0; i < MODELO_ENTRADAS; i++) s += z[i] * MODELO_W1[i * MODELO_OCULTAS + j];
    h[j] = s > 0.0f ? s : 0.0f;  // ReLU
  }

  Resultado r;
  float maximo = -1e30f;
  for (int c = 0; c < MODELO_CLASES; c++) {
    float s = MODELO_B2[c];
    for (int j = 0; j < MODELO_OCULTAS; j++) s += h[j] * MODELO_W2[j * MODELO_CLASES + c];
    r.probabilidades[c] = s;
    if (s > maximo) maximo = s;
  }
  float suma = 0.0f;
  for (int c = 0; c < MODELO_CLASES; c++) {
    r.probabilidades[c] = expf(r.probabilidades[c] - maximo);  // softmax estable
    suma += r.probabilidades[c];
  }
  r.clase = 0;
  for (int c = 0; c < MODELO_CLASES; c++) {
    r.probabilidades[c] /= suma;
    if (r.probabilidades[c] > r.probabilidades[r.clase]) r.clase = c;
  }
  return r;
}

}  // namespace clasificador
