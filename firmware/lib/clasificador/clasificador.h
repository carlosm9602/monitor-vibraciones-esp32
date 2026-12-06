// Inferencia del perceptrón multicapa exportado por modelo/entrenar.py.
#pragma once

#include "modelo.h"

namespace clasificador {

struct Resultado {
  int clase;                         // índice en MODELO_NOMBRES_CLASE
  float probabilidades[MODELO_CLASES];
  const char* nombre() const { return MODELO_NOMBRES_CLASE[clase]; }
};

Resultado clasificar(const float* caracteristicas);

}  // namespace clasificador
