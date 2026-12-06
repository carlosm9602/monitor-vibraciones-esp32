# Banco de pruebas y datos reales

El modelo que trae el repositorio está entrenado con señales simuladas. Este documento explica cómo validarlo y reentrenarlo con un motor de verdad.

## Montaje sugerido

- Un motor trifásico pequeño (0,5 a 2 HP, 4 polos) con variador, para probar varias velocidades.
- Un disco o polea en el eje.
- El nodo con el sensor en la carcasa, del lado del acople (ver [hardware/README.md](../hardware/README.md)).

## Cómo provocar cada estado

| Estado | Cómo se provoca en el banco | Qué se espera ver |
|---|---|---|
| Sano | Motor bien anclado, disco balanceado | 1X pequeño, zona ISO A o B |
| Desbalanceo | Un perno o una arandela pegada en un punto del disco; más masa = más severidad | 1X alto |
| Desalineación | Calzas bajo una pata del motor acoplado a otro eje | 2X alto, a veces 3X |
| Rodamiento | Un rodamiento con la pista marcada (picado con un punzón o desgastado) | Curtosis alta, energía sobre 800 Hz |

Por seguridad: el disco con masa añadida debe ir con guarda y a velocidad baja primero.

## Capturar datos

1. En `config.h` pon `CAPTURA_CRUDA 1` y sube el firmware.
2. Con el banco en el estado que quieres registrar, corre:

   ```bash
   cd modelo
   python capturar.py --motor M-101 --clase desbalanceo --ventanas 200 --salida datos/capturas.csv
   ```

3. Repite con cada estado. Con 200 ventanas por estado (unos 35 minutos cada uno con `INTERVALO_S 10`) ya hay material.

## Reentrenar con los datos reales

```bash
python entrenar.py --datos datos/capturas.csv
python exportar_vectores.py
```

Esto mezcla las capturas con las señales simuladas, vuelve a generar `firmware/lib/clasificador/modelo.h` y los vectores de prueba. Después se compila y se sube el firmware de nuevo.

## Qué publicar después

Cuando haya datos reales, conviene agregar al README la exactitud medida en el banco y fotos del montaje en `docs/fotos/`. Un resultado medido en un motor real pesa más que cualquier número de simulación.
