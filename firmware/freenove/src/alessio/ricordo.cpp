#include "ricordo.h"
#include <LittleFS.h>

static constexpr const char *FILE_ = "/stato.json", *NUOVO = "/stato.tmp"; static constexpr size_t MASSIMO = 65536;
static bool pronto = false;

bool ricordoAccendi() { pronto = LittleFS.begin(true, "/littlefs", 3, "spiffs"); if (!pronto) Serial.println("ricordo: memoria fissa non leggibile"); return pronto; }
char *ricordoLeggi() {
  if (!pronto || !LittleFS.exists(FILE_)) return nullptr;
  File f = LittleFS.open(FILE_, "r"); const size_t n = f ? f.size() : 0; if (!n || n > MASSIMO) return nullptr;
  char *t = (char *)ps_malloc(n + 1); if (!t) return nullptr; if (f.read((uint8_t *)t, n) != n) { free(t); return nullptr; } t[n] = 0; return t;
}
bool ricordoScrivi(const char *t) {                  // prima il file nuovo, poi lo scambio: se va via la corrente resta quello di prima
  if (!pronto) return false; const uint32_t da = millis(); const size_t n = strlen(t); if (n > MASSIMO) return false;
  { File f = LittleFS.open(NUOVO, "w"); if (!f || f.write((const uint8_t *)t, n) != n) { Serial.println("ricordo: non salvato"); return false; } }
  const bool ok = LittleFS.rename(NUOVO, FILE_); Serial.printf("ricordo: %s, %u byte in %u ms\n", ok ? "salvato" : "non salvato", unsigned(n), unsigned(millis() - da)); return ok;
}
