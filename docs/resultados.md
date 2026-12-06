# Resultados del clasificador

Generado por `modelo/entrenar.py`. Datos simulados (ver `modelo/vibraciones/simulador.py`).
Entrenamiento: 6000 ventanas. Prueba: ventanas nuevas con otra semilla.

## Exactitud por estado

| Estado | Prueba general (1450-1780 rpm) | Fuera del rango de velocidad (1150-1450 rpm) | Fallas incipientes (severidad 0-0,2) |
|---|---|---|---|
| sano | 99,6 % | 98,7 % | 99,7 % |
| desbalanceo | 97,8 % | 97,0 % | 84,3 % |
| desalineacion | 99,0 % | 100,0 % | 96,3 % |
| rodamiento | 96,8 % | 97,3 % | 86,3 % |

Exactitud global: 98,3 % en la prueba general, 98,2 % con velocidades que el modelo no vio y 91,7 % con fallas incipientes.

## Contra una alarma clásica por severidad ISO 10816

La alarma ISO salta cuando la velocidad RMS entra en la zona C o D (4,5 mm/s o más en la zona D; 1,8 mm/s el inicio de la C).

| Falla | Detectada por el modelo | Detectada por la alarma ISO |
|---|---|---|
| desbalanceo | 97,8 % | 87,8 % |
| desalineacion | 99,0 % | 68,2 % |
| rodamiento | 96,8 % | 0,0 % |

Falsas alarmas en motores sanos: modelo 0,4 %, ISO 0,0 %.

La falla de rodamiento en etapa temprana casi no sube la velocidad RMS: los impactos son de alta frecuencia y poca energía. Por eso la alarma ISO no la ve y el modelo sí, gracias a la curtosis y a la banda alta.

![Matriz de confusión](matriz_confusion.png)

![Espectros por estado](espectros.png)
