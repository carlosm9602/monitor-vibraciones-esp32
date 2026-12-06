// Monitor de vibraciones para motores: ESP32 + ADXL345.
//
// Cada INTERVALO_S segundos:
//   1. toma 2048 muestras de aceleración a 3200 Hz (0,64 s) del FIFO del ADXL345,
//   2. calcula FFT y características (dsp),
//   3. clasifica el estado del motor con la red neuronal pequeña (clasificador),
//   4. publica el resultado por MQTT en TOPICO_BASE/ID_MOTOR/medicion.

#include <Arduino.h>
#include <ArduinoOTA.h>
#include <PubSubClient.h>
#include <SPI.h>
#include <WiFi.h>
#include <esp_sleep.h>

#include "clasificador.h"
#include "config.h"
#include "dsp.h"

// ---------------------------------------------------------------- ADXL345
namespace adxl {

const uint8_t REG_DEVID = 0x00, REG_BW_RATE = 0x2C, REG_POWER_CTL = 0x2D, REG_DATA_FORMAT = 0x31;
const uint8_t REG_DATAX0 = 0x32, REG_FIFO_CTL = 0x38, REG_FIFO_STATUS = 0x39;
const float G_POR_LSB = 0.0039f;  // resolución completa: 3,9 mg por bit
SPISettings spi(5000000, MSBFIRST, SPI_MODE3);

void escribir(uint8_t reg, uint8_t valor) {
  SPI.beginTransaction(spi);
  digitalWrite(PIN_CS, LOW);
  SPI.transfer(reg & 0x3F);
  SPI.transfer(valor);
  digitalWrite(PIN_CS, HIGH);
  SPI.endTransaction();
}

uint8_t leer(uint8_t reg) {
  SPI.beginTransaction(spi);
  digitalWrite(PIN_CS, LOW);
  SPI.transfer(0x80 | (reg & 0x3F));
  uint8_t v = SPI.transfer(0x00);
  digitalWrite(PIN_CS, HIGH);
  SPI.endTransaction();
  return v;
}

// Lee una entrada del FIFO (X, Y, Z) y devuelve el eje configurado en g.
float leer_muestra() {
  uint8_t b[6];
  SPI.beginTransaction(spi);
  digitalWrite(PIN_CS, LOW);
  SPI.transfer(0xC0 | REG_DATAX0);  // lectura de varios bytes
  for (int i = 0; i < 6; i++) b[i] = SPI.transfer(0x00);
  digitalWrite(PIN_CS, HIGH);
  SPI.endTransaction();
  int16_t crudo = (int16_t)((b[2 * EJE + 1] << 8) | b[2 * EJE]);
  return crudo * G_POR_LSB;
}

bool iniciar() {
  pinMode(PIN_CS, OUTPUT);
  digitalWrite(PIN_CS, HIGH);
  SPI.begin();
  if (leer(REG_DEVID) != 0xE5) return false;
  escribir(REG_POWER_CTL, 0x00);    // en espera mientras se configura
  escribir(REG_DATA_FORMAT, 0x0A);  // resolución completa, ±8 g
  escribir(REG_BW_RATE, 0x0F);      // 3200 Hz
  escribir(REG_FIFO_CTL, 0x80);     // FIFO en modo stream
  escribir(REG_POWER_CTL, 0x08);    // a medir
  return true;
}

// Llena la ventana leyendo el FIFO a medida que se llena (32 entradas = 10 ms a 3200 Hz).
void capturar(float* ventana, int n) {
  while (leer(REG_FIFO_STATUS) & 0x3F) leer_muestra();  // descarta lo viejo
  int i = 0;
  while (i < n) {
    int disponibles = leer(REG_FIFO_STATUS) & 0x3F;
    for (int k = 0; k < disponibles && i < n; k++) ventana[i++] = leer_muestra();
  }
}

}  // namespace adxl

// ---------------------------------------------------------------- red y MQTT
WiFiClient wifi;
PubSubClient mqtt(wifi);
char topico_medicion[96], topico_estado[96], topico_crudo[96];

static float ventana[dsp::N];
static float trabajo[2 * dsp::N];
static uint32_t secuencia = 0;

void conectar_wifi() {
  if (WiFi.status() == WL_CONNECTED) return;
  WiFi.mode(WIFI_STA);
  WiFi.setHostname(ID_MOTOR);
  WiFi.begin(WIFI_SSID, WIFI_CLAVE);
  Serial.print("WiFi");
  for (int i = 0; i < 40 && WiFi.status() != WL_CONNECTED; i++) {
    delay(250);
    Serial.print('.');
  }
  if (WiFi.status() == WL_CONNECTED) {
    Serial.print(" conectado: ");
    Serial.println(WiFi.localIP());
  } else {
    Serial.println(" sin conexión");
  }
}

bool conectar_mqtt() {
  if (mqtt.connected()) return true;
  if (WiFi.status() != WL_CONNECTED) return false;
  const char* usuario = strlen(MQTT_USUARIO) ? MQTT_USUARIO : nullptr;
  const char* clave = strlen(MQTT_CLAVE) ? MQTT_CLAVE : nullptr;
  // última voluntad: si el nodo se cae, el broker publica "desconectado"
  bool ok = mqtt.connect(ID_MOTOR, usuario, clave, topico_estado, 1, true, "desconectado");
  if (ok) mqtt.publish(topico_estado, "en_linea", true);
  Serial.printf("MQTT %s\n", ok ? "conectado" : "sin conexión");
  return ok;
}

void publicar_medicion(const float* f, float fr, const clasificador::Resultado& r) {
  char json[640];
  int n = snprintf(json, sizeof(json),
                   "{\"motor\":\"%s\",\"secuencia\":%lu,\"rpm\":%.0f,\"zona_iso\":\"%c\",\"estado\":\"%s\",\"confianza\":%.3f",
                   ID_MOTOR, (unsigned long)secuencia, fr * 60.0f, dsp::zona_iso(f[dsp::VEL_RMS]), r.nombre(),
                   r.probabilidades[r.clase]);
  for (int i = 0; i < dsp::N_CARACTERISTICAS; i++) n += snprintf(json + n, sizeof(json) - n, ",\"%s\":%.4f", dsp::NOMBRES[i], f[i]);
  for (int c = 0; c < MODELO_CLASES; c++)
    n += snprintf(json + n, sizeof(json) - n, ",\"p_%s\":%.4f", MODELO_NOMBRES_CLASE[c], r.probabilidades[c]);
  snprintf(json + n, sizeof(json) - n, ",\"rssi\":%d,\"uptime_s\":%lu}", WiFi.RSSI(), (unsigned long)(millis() / 1000));
  bool ok = mqtt.publish(topico_medicion, json);
  Serial.printf("%s %s (%.0f %%) vel_rms=%.2f mm/s zona %c %s\n", ID_MOTOR, r.nombre(), 100 * r.probabilidades[r.clase],
                f[dsp::VEL_RMS], dsp::zona_iso(f[dsp::VEL_RMS]), ok ? "" : "[no publicado]");
}

#if CAPTURA_CRUDA
// Publica la ventana cruda en partes de 256 muestras: "secuencia,parte,total,rpm,m0,m1,..."
void publicar_crudo() {
  const int por_parte = 256, partes = dsp::N / por_parte;
  static char buf[4096];
  for (int p = 0; p < partes; p++) {
    int n = snprintf(buf, sizeof(buf), "%lu,%d,%d,%.0f", (unsigned long)secuencia, p, partes, RPM_NOMINAL);
    for (int i = 0; i < por_parte; i++) n += snprintf(buf + n, sizeof(buf) - n, ",%.4f", ventana[p * por_parte + i]);
    mqtt.publish(topico_crudo, buf);
    mqtt.loop();
  }
}
#endif

// ---------------------------------------------------------------- ciclo principal
void medir_y_publicar() {
  const uint32_t t0 = micros();
  adxl::capturar(ventana, dsp::N);
  const uint32_t t1 = micros();
  float f[dsp::N_CARACTERISTICAS];
  const float fr = dsp::extraer(ventana, RPM_NOMINAL, trabajo, f);
  clasificador::Resultado r = clasificador::clasificar(f);
  const uint32_t t2 = micros();
  Serial.printf("captura %lu ms, procesamiento %lu ms\n", (unsigned long)((t1 - t0) / 1000), (unsigned long)((t2 - t1) / 1000));

  if (conectar_mqtt()) {
    publicar_medicion(f, fr, r);
#if CAPTURA_CRUDA
    publicar_crudo();
#endif
  }
  secuencia++;
}

void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.printf("\nMonitor de vibraciones %s\n", ID_MOTOR);
  snprintf(topico_medicion, sizeof(topico_medicion), "%s/%s/medicion", TOPICO_BASE, ID_MOTOR);
  snprintf(topico_estado, sizeof(topico_estado), "%s/%s/estado_nodo", TOPICO_BASE, ID_MOTOR);
  snprintf(topico_crudo, sizeof(topico_crudo), "%s/%s/crudo", TOPICO_BASE, ID_MOTOR);

  if (!adxl::iniciar()) {
    Serial.println("No se encontró el ADXL345: revisa el cableado SPI y el pin CS");
  }
  conectar_wifi();
  mqtt.setServer(MQTT_HOST, MQTT_PUERTO);
  mqtt.setBufferSize(CAPTURA_CRUDA ? 4096 : 1024);

#if SUENO_PROFUNDO
  medir_y_publicar();
  mqtt.loop();
  delay(100);
  mqtt.disconnect();
  esp_sleep_enable_timer_wakeup((uint64_t)INTERVALO_S * 1000000ULL);
  esp_deep_sleep_start();
#else
  ArduinoOTA.setHostname(ID_MOTOR);
  ArduinoOTA.setPassword(OTA_CLAVE);
  ArduinoOTA.begin();
#endif
}

void loop() {
  static uint32_t ultima = 0;
  ArduinoOTA.handle();
  conectar_wifi();
  conectar_mqtt();
  mqtt.loop();
  if (millis() - ultima >= INTERVALO_S * 1000UL || ultima == 0) {
    ultima = millis();
    medir_y_publicar();
  }
  delay(10);
}
