// Prima prova della scheda: schermo, touch, altoparlante e Alessio in terrazza. Niente Wi-Fi.
#include <Arduino.h>
#include <Wire.h>
#include "../comune/schermo.h"
#include "../comune/suono.h"

#define DATI(n) extern const uint8_t n##_da[] asm("_binary_dati_" #n "_bin_start"), n##_a[] asm("_binary_dati_" #n "_bin_end")
DATI(colori); DATI(tocco); DATI(suono); DATI(ragazzo); DATI(bimbo); DATI(cifre); DATI(voce);
static const uint8_t *PAGINE[] = {colori_da, tocco_da, suono_da, ragazzo_da, bimbo_da};
static const char *NOMI[] = {"colori", "tocco", "suono", "ragazzo", "bimbo"};
static int pagina = -1, volume = 40;
static int16_t *campanella; static size_t campioni;

// ---- touch ST77922, I2C 0x55
static uint8_t punti = 10;
static bool leggi(uint16_t r, uint8_t *b, size_t n) {
  Wire.beginTransmission(0x55); Wire.write(r >> 8); Wire.write(r & 255);
  if (Wire.endTransmission(false) || Wire.requestFrom(0x55, int(n)) != n) return false;
  for (size_t i = 0; i < n; i++) b[i] = Wire.read();
  return true;
}
static bool toccoAccendi() {
  pinMode(48, OUTPUT); pinMode(47, INPUT); digitalWrite(48, LOW); delay(100); digitalWrite(48, HIGH); delay(100);
  uint8_t s = 0xFF; for (int i = 0; i < 50 && (!leggi(1, &s, 1) || s & 15); i++) delay(20);
  if (s & 15 || !leggi(9, &punti, 1)) return false;
  punti = constrain(punti, 1, 10); return true;
}
static int dito(int &x, int &y) {                    // 1 giu', 0 su, -1 errore
  uint8_t i, d[70]; if (!leggi(0x10, &i, 1)) return -1;
  if (!(i & 8)) return 0;
  if (!leggi(0x14, d, punti * 7)) return -1;         // va letto tutto, o il chip resta su "toccato"
  if (!(d[0] & 0x80)) return 0;
  x = (d[2] & 0x3F) << 8 | d[3]; y = ALTO - 1 - ((d[0] & 0x3F) << 8 | d[1]);
  x = constrain(x, 0, LARGO - 1); y = constrain(y, 0, ALTO - 1); return 1;
}

// ---- disegno
static void riempi(int x, int y, int w, int h, uint32_t c) { uint16_t v = colore(c); for (int i = x; i < x + w; i++) for (int j = y; j < y + h; j++) punto(i, j) = v; }
static void pallino(int x, int y, int r, uint32_t c) {
  uint16_t v = colore(c);
  for (int i = max(0, x - r); i <= min(LARGO - 1, x + r); i++) for (int j = max(0, y - r); j <= min(ALTO - 1, y + r); j++) if ((i - x) * (i - x) + (j - y) * (j - y) <= r * r) punto(i, j) = v;
  schermoMostra(x - r, y - r, 2 * r + 1, 2 * r + 1);
}
static void mostraVolume() {
  riempi(330, 14, 126, 60, 0xE98F72); int v = volume, x = 416;
  do { const uint8_t *g = cifre_da + v % 10 * 40 * 56;
    for (int j = 0; j < 56; j++) for (int i = 0; i < 40; i++) if (g[j * 40 + i] > 110) punto(x + i, 16 + j) = colore(0xFFF6E0);
    x -= 36; v /= 10; } while (v);
  riempi(44, 130, 392, 30, 0x1F3A5F); riempi(44, 130, 392 * volume / 100, 30, 0xFFD977);
  schermoMostra(330, 14, 126, 60); schermoMostra(44, 130, 392, 30);
}
static void vai(int p) {
  pagina = p; memcpy(tela, PAGINE[p], LARGO * ALTO * 2); schermoMostra(0, 0, LARGO, ALTO);
  if (p == 2) mostraVolume();
  Serial.printf("pagina %s\n", NOMI[p]);
}

static void misura(const char *nome, int x, int y, int w, int h) {
  uint32_t t = micros(); for (int i = 0; i < 60; i++) schermoMostra(x, y, w, h);
  float ms = (micros() - t) / 60000.f; Serial.printf("schermo %s %dx%d: %.2f ms, %.0f al secondo\n", nome, w, h, ms, 1000 / ms);
}

static bool schermoOk, toccoOk, suonoOk;
static void rapporto() {
  Serial.printf("\nALESSIO PROVA 2\nschermo %s, touch %s (%d dita), suono %s\n", schermoOk ? "ok" : "NO", toccoOk ? "ok" : "NO", punti, suonoOk ? "ok" : "NO");
  Serial.printf("psram %u KB (libera %u), ram interna libera %u KB, flash %u MB\n", ESP.getPsramSize() / 1024, ESP.getFreePsram() / 1024, heap_caps_get_free_size(MALLOC_CAP_INTERNAL) / 1024, ESP.getFlashChipSize() >> 20);
  if (!schermoOk) return;
  misura("intero", 0, 0, 480, 320); misura("un terzo", 0, 0, 160, 320); misura("viso", 30, 50, 120, 120);
  uint32_t t = micros(); for (int i = 0; i < 20; i++) memcpy(tela, PAGINE[pagina], LARGO * ALTO * 2);
  Serial.printf("copia di una tela intera: %.2f ms\n", (micros() - t) / 20000.f);
  vai(pagina);
}

void setup() {
  Serial.begin(115200); Serial.setTxTimeoutMs(5);
  schermoOk = schermoAccendi();
  Wire.begin(38, 39, 400000);
  toccoOk = toccoAccendi(); suonoOk = suonoAccendi(); if (suonoOk) suonoVolume(volume);
  campioni = 16000 * 3 / 2; campanella = (int16_t *)ps_malloc(campioni * 2);
  for (size_t i = 0; i < campioni; i++) {
    float s = 0; const float F[] = {523.25f, 659.25f, 783.99f};
    for (int n = 0; n < 3; n++) { float t = i / 16000.f - n * .22f; if (t > 0) s += sinf(6.28318f * F[n] * t) * expf(-4 * t) * min(1.f, t * 200); }
    campanella[i] = s * 9000;
  }
  if (schermoOk) vai(0);
  rapporto();
}

void loop() {
  static bool giu; static uint32_t prima, letture, errori, da, ultimo, visto; static int px, py;
  if (Serial.available()) { int c = Serial.read(); if (c == 'r') rapporto(); else if (c >= '0' && c <= '4') vai(c - '0'); }
  if (millis() - prima < 8 || !schermoOk) { delay(1); return; }
  prima = millis();
  int x, y, s = toccoOk ? dito(x, y) : 0; letture++;
  if (s < 0) { errori++; return; }
  // il chip, 30 ms dopo che il dito si alza, ripete per una lettura l'ultimo punto: e' su solo dopo 60 ms di silenzio
  if (s == 0) { if (!giu || millis() - visto < 60) return; Serial.printf("lasciato dopo %u ms, letture %u, errori %u\n", visto - da, letture, errori); giu = false; return; }
  visto = millis();
  bool nuovo = !giu; giu = true; if (nuovo) { da = millis(); Serial.printf("%s: tocco %d,%d\n", NOMI[pagina], x, y); px = x; py = y; }
  if (pagina == 2 && y > 95 && y < 200) { int v = constrain((x - 44) * 100 / 391, 0, 100); if (v != volume) { volume = v; suonoVolume(v); mostraVolume(); Serial.printf("volume %d\n", v); } return; }
  if (pagina == 1 && y < 234) { int n = max(1, max(abs(x - px), abs(y - py)) / 4); for (int i = 1; i <= n; i++) pallino(px + (x - px) * i / n, py + (y - py) * i / n, 7, 0xFFD977); px = x; py = y; }
  if (!nuovo || millis() - ultimo < 250) return;
  ultimo = millis();
  if (pagina >= 3) { vai(pagina == 3 ? 4 : 0); return; }
  if (y < 234) return;
  if (pagina == 0 && x > 300 || pagina == 1 && x > 163 && x < 317 || pagina == 2 && x > 316) { vai(pagina + 1); return; }
  if (pagina == 1) pallino(x, y, 7, 0xFFD977);
  if (pagina == 2 && suonoOk) { if (x < 164) suonoSuona(campanella, campioni); else suonoSuona((const int16_t *)voce_da, (voce_a - voce_da) / 2); Serial.printf("suona, volume %d\n", volume); }
}
