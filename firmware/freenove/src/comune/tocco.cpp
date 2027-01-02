// Touch del pannello ST77922, I2C 0x55. Coordinate gia' girate in orizzontale: 480x320.
#include "tocco.h"
#include <Arduino.h>
#include <Wire.h>
static uint8_t punti = 5;
static bool leggi(uint16_t r, uint8_t *b, size_t n) {
  Wire.beginTransmission(0x55); Wire.write(r >> 8); Wire.write(r & 255);
  if (Wire.endTransmission(false) || Wire.requestFrom(0x55, int(n)) != n) return false;
  for (size_t i = 0; i < n; i++) b[i] = Wire.read();
  return true;
}
bool toccoAccendi() {
  pinMode(48, OUTPUT); pinMode(47, INPUT); digitalWrite(48, LOW); delay(100); digitalWrite(48, HIGH); delay(100);
  uint8_t s = 0xFF; for (int i = 0; i < 50 && (!leggi(1, &s, 1) || s & 15); i++) delay(20);
  if (s & 15 || !leggi(9, &punti, 1)) return false;
  punti = constrain(punti, 1, 10); return true;
}
bool toccoLeggi(int &x, int &y) {
  static uint32_t visto; static bool giu; static int ux, uy; uint8_t i, d[70];
  // va letto tutto il blocco, o il chip resta su "toccato"; e 30 ms dopo che il dito si alza ripete l'ultimo punto
  if (leggi(0x10, &i, 1) && i & 8 && leggi(0x14, d, punti * 7) && d[0] & 0x80) {
    ux = constrain((d[2] & 0x3F) << 8 | d[3], 0, 479); uy = constrain(319 - ((d[0] & 0x3F) << 8 | d[1]), 0, 319); visto = millis(); giu = true;
  } else if (millis() - visto >= 60) giu = false;
  x = ux; y = uy; return giu;
}
