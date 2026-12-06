#include "dsp.h"

#include <math.h>

namespace dsp {

const char* const NOMBRES[N_CARACTERISTICAS] = {"vel_rms", "v1x", "v2x", "v3x",
                                                "r21", "curtosis", "cresta", "banda_alta"};

static const float PI_F = 3.14159265358979f;
static const float F_MIN_ISO = 10.0f;
static const float F_MAX_ISO = 1000.0f;
static const float F_BANDA_ALTA = 800.0f;
static const int BINS_LOBULO = 2;

void fft(float* re, float* im, int n) {
  // permutación por inversión de bits
  for (int i = 1, j = 0; i < n; i++) {
    int bit = n >> 1;
    for (; j & bit; bit >>= 1) j ^= bit;
    j ^= bit;
    if (i < j) {
      float t = re[i]; re[i] = re[j]; re[j] = t;
      t = im[i]; im[i] = im[j]; im[j] = t;
    }
  }
  // mariposas (signo negativo, igual que numpy.fft)
  for (int largo = 2; largo <= n; largo <<= 1) {
    const double ang = -2.0 * 3.14159265358979323846 / largo;
    const float wr = (float)cos(ang), wi = (float)sin(ang);
    for (int i = 0; i < n; i += largo) {
      float cr = 1.0f, ci = 0.0f;
      for (int k = 0; k < largo / 2; k++) {
        const int a = i + k, b = i + k + largo / 2;
        const float tr = re[b] * cr - im[b] * ci;
        const float ti = re[b] * ci + im[b] * cr;
        re[b] = re[a] - tr; im[b] = im[a] - ti;
        re[a] += tr; im[a] += ti;
        const float nr = cr * wr - ci * wi;
        ci = cr * wi + ci * wr;
        cr = nr;
      }
    }
  }
}

char zona_iso(float v) {
  if (v < 0.71f) return 'A';
  if (v < 1.8f) return 'B';
  if (v < 4.5f) return 'C';
  return 'D';
}

float extraer(const float* x_g, float rpm_nominal, float* trabajo, float* sal) {
  float* re = trabajo;
  float* im = trabajo + N;
  const float df = FS / N;

  // media, para quitar la gravedad y el offset del sensor
  double media = 0.0;
  for (int i = 0; i < N; i++) media += x_g[i];
  media /= N;

  // estadísticos en el tiempo y ventana de Hann
  double s2 = 0.0, s4 = 0.0, pico = 0.0, suma_w2 = 0.0;
  for (int i = 0; i < N; i++) {
    const double v = x_g[i] - media;
    s2 += v * v;
    s4 += v * v * v * v;
    if (fabs(v) > pico) pico = fabs(v);
    const double w = 0.5 - 0.5 * cos(2.0 * 3.14159265358979323846 * i / N);
    suma_w2 += w * w;
    re[i] = (float)(v * w);
    im[i] = 0.0f;
  }
  fft(re, im, N);

  // potencia por bin (una cara) guardada en re[k]; velocidad² en im[k]
  const double norma = N * suma_w2;
  for (int k = 0; k < N_BINS; k++) {
    const double p = (k == 0) ? 0.0 : 2.0 * ((double)re[k] * re[k] + (double)im[k] * im[k]) / norma;
    const double f = k * df;
    const double conv = (k == 0) ? 0.0 : G_A_MM_S2 / (2.0 * PI_F * f);
    re[k] = (float)p;
    im[k] = (float)(p * conv * conv);
  }
  const float* pot = re;
  const float* vel = im;

  double iso = 0.0, alta = 0.0;
  for (int k = 1; k < N_BINS; k++) {
    const float f = k * df;
    if (f >= F_MIN_ISO && f <= F_MAX_ISO) iso += vel[k];
    if (f > F_BANDA_ALTA) alta += pot[k];
  }

  // frecuencia de giro: pico de velocidad entre 80 % y 105 % de la nominal
  const int k_min = (int)floor(0.80 * rpm_nominal / 60.0 / df);
  const int k_max = (int)ceil(1.05 * rpm_nominal / 60.0 / df);
  int k_giro = k_min;
  for (int k = k_min; k <= k_max && k < N_BINS; k++)
    if (vel[k] > vel[k_giro]) k_giro = k;
  const float fr = k_giro * df;

  float arm[3];
  for (int h = 1; h <= 3; h++) {
    const int k = (int)lround(h * fr / df);
    int a = k - BINS_LOBULO, b = k + BINS_LOBULO;
    if (a < 1) a = 1;
    if (b > N_BINS - 1) b = N_BINS - 1;
    double e = 0.0;
    for (int j = a; j <= b; j++) e += vel[j];
    arm[h - 1] = (float)sqrt(e);
  }

  const double rms_t = sqrt(s2 / N);
  sal[VEL_RMS] = (float)sqrt(iso);
  sal[V1X] = arm[0];
  sal[V2X] = arm[1];
  sal[V3X] = arm[2];
  sal[R21] = arm[0] > 1e-9f ? arm[1] / arm[0] : 0.0f;
  sal[CURTOSIS] = rms_t > 0 ? (float)((s4 / N) / (rms_t * rms_t * rms_t * rms_t)) : 0.0f;
  sal[CRESTA] = rms_t > 0 ? (float)(pico / rms_t) : 0.0f;
  sal[BANDA_ALTA] = (float)sqrt(alta);
  return fr;
}

}  // namespace dsp
