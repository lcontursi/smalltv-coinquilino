#include "rete.h"
#include "sola.h"
#include "../comune/suono.h"
#include <Preferences.h>
#include <WiFi.h>
#include <cJSON.h>
#include <esp_rom_crc.h>
#include <mbedtls/base64.h>

static constexpr int TESTO_MAX = 16 * 1024, MUTO = 12000, VIVO = 10000;
static QueueHandle_t giu, su, pronte; static volatile uint32_t ho[8]; static struct { Immagine i; size_t avanti, byte; } aperte[2]; static volatile bool collegata, daCapo; static WiFiClient filo; static uint32_t sentito;

static volatile int segnale = 0; static volatile bool nuova = false; static char nomeRete[33];
int reteSegnale() { return segnale; }
const char *reteNome() { return nomeRete; }
bool reteNuova() { return nuova; }
bool reteCollegata() { return collegata; }
char *reteLeggi() { char *m = nullptr; return giu && xQueueReceive(giu, &m, 0) ? m : nullptr; }
bool reteScrivi(const String &s) { if (!collegata) return false; char *m = strdup(s.c_str()); if (m && xQueueSend(su, &m, 0)) return true; free(m); return false; }

static const uint8_t *parlato; static volatile size_t parlatoN = 0; static size_t parlatoA; static volatile bool perso;
bool reteParlato(const uint8_t *p, size_t n) { if (!collegata || parlatoN || !n) return false; parlato = p; parlatoA = 0; perso = false; parlatoN = n; return true; }
Invio reteInvio() { return parlatoN ? INVIA : perso ? PERSO : MANDATO; }

static bool prendi(uint8_t *b, size_t n) {           // proprio n byte, o niente: tre secondi fermi = collegamento perso
  for (uint32_t t = millis(); n;) { int k = filo.available() ? filo.read(b, n) : 0; if (k > 0) { b += k; n -= k; t = millis(); } else { if (!filo.connected() || millis() - t > 3000) return false; delay(2); } }
  return true;
}
static bool manda(uint8_t tipo, const char *s, size_t n) {
  if (n > 65535) return false; const size_t t = n < 126 ? 6 : 8; uint8_t *b = (uint8_t *)malloc(n + t); if (!b) return false;
  b[0] = 0x80 | tipo; if (n < 126) b[1] = 0x80 | n; else { b[1] = 0xFE; b[2] = n >> 8; b[3] = n; }
  uint32_t m = esp_random(); memcpy(b + t - 4, &m, 4); for (size_t i = 0; i < n; i++) b[t + i] = s[i] ^ b[t - 4 + i % 4];
  bool ok = filo.write(b, n + t) == n + t; free(b); return ok;
}
static bool mandaParlato() {                         // un blocco per volta: intanto si continua a ricevere
  if (!parlatoA) { const String s = "{\"t\":\"parlato\",\"byte\":" + String(parlatoN) + "}"; if (!manda(1, s.c_str(), s.length())) return false; }
  const size_t n = min<size_t>(4096, parlatoN - parlatoA); uint8_t *b = (uint8_t *)malloc(n + 16); if (!b) return false;
  const uint32_t t[] = {0, uint32_t(parlatoA), uint32_t(parlatoN)}; memcpy(b, "AL\1\3", 4); memcpy(b + 4, t, 12); memcpy(b + 16, parlato + parlatoA, n);
  const bool ok = manda(2, (char *)b, n + 16); free(b); if (ok && (parlatoA += n) >= parlatoN) parlatoN = 0; return ok;
}
static constexpr const char *FUSO = "CET-1CEST,M3.5.0,M10.5.0/3";
static volatile size_t vuole = 0;
size_t reteVuole() { const size_t n = vuole; vuole = 0; return n; }
static uint16_t *prendi(size_t n) {                  // la memoria grande e' piena di disegni gia' fatti: chi disegna libera i piu' vecchi
  for (int i = 0; i < 30; i++) { if (uint16_t *p = (uint16_t *)ps_malloc(n)) return p; vuole = n + 64; vTaskDelay(pdMS_TO_TICKS(50)); }
  Serial.println("rete: niente posto per l'immagine"); return nullptr;
}
bool reteImmagine(Immagine &i) { return pronte && xQueueReceive(pronte, &i, 0); }
void reteHo(int q, uint32_t id) { ho[q] = id; }
static void butta(int k) { free(aperte[k].i.dati); aperte[k] = {}; }
static void annuncio(const cJSON *j) {
  auto n = [&](const char *c) { const cJSON *q = cJSON_GetObjectItem(j, c); return cJSON_IsNumber(q) && q->valuedouble > 0 ? q->valuedouble : 0.; };
  const char *uso = cJSON_GetStringValue(cJSON_GetObjectItem(j, "uso")), *f = cJSON_GetStringValue(cJSON_GetObjectItem(j, "formato")); const double w = n("largo"), h = n("alto"); if (!uso || !f || strcmp(f, "rgb565") || w > 480 || h > 320 || w * h < 1 || w * h * 2 != n("byte")) return;
  const int k = aperte[0].i.dati ? 1 : 0; butta(k); aperte[k].i.dati = prendi(w * h * 2); if (!aperte[k].i.dati) return;
  aperte[k].i.id = n("id"); aperte[k].i.foto = !strcmp(uso, "foto"); aperte[k].i.logo = !strncmp(uso, "logo", 4) && uso[4] >= '0' && uso[4] < '4' && !uso[5] ? uso[4] - '0' : -1; aperte[k].i.largo = w; aperte[k].i.alto = h; aperte[k].byte = w * h * 2;
}
static void finita(int k) {                          // si mostra solo se e' intera e con il CRC giusto
  Immagine i = aperte[k].i; aperte[k] = {}; uint16_t *g = esp_rom_crc32_le(0, (uint8_t *)i.dati, i.largo * i.alto * 2) == i.id ? prendi(i.largo * i.alto * 2) : nullptr;
  if (!g) { Serial.println("rete: immagine scartata"); free(i.dati); return; }
  for (int y = 0; y < i.alto; y++) for (int x = 0; x < i.largo; x++) g[x * i.alto + i.alto - 1 - y] = i.dati[y * i.largo + x];
  free(i.dati); i.dati = g; if (!xQueueSend(pronte, &i, pdMS_TO_TICKS(500))) free(g);
}
static void chiudi(const char *perche) { butta(0); butta(1); if (parlatoN) { perso = true; parlatoN = 0; } if (collegata) Serial.printf("rete: app persa (%s)\n", perche); collegata = false; filo.stop(); }

static bool apri(const String &casa, int porta, const String &via, const String &token) {
  if (!filo.connect(casa.c_str(), porta, 3000)) return false;
  filo.setNoDelay(true); uint8_t caso[16], chiave[32] = {}; size_t n; esp_fill_random(caso, 16); mbedtls_base64_encode(chiave, sizeof chiave, &n, caso, 16);
  filo.printf("GET %s HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Key: %s\r\n\r\n", via.c_str(), casa.c_str(), porta, chiave);
  String testa; uint8_t c; while (!testa.endsWith("\r\n\r\n")) { if (testa.length() > 1000 || !prendi(&c, 1)) { filo.stop(); return false; } testa += char(c); }
  if (testa.indexOf(" 101 ") < 0) { Serial.println("rete: la app rifiuta il collegamento"); filo.stop(); return false; }
  String ciao = "{\"t\":\"ciao\",\"v\":1,\"token\":\"" + token + "\",\"suono\":true,\"pezzi\":["; for (int i = 0, n = 0; i < 8; i++) if (ho[i]) { if (n++) ciao += ','; ciao += String(ho[i]); } ciao += "]}"; sentito = millis(); return manda(1, ciao.c_str(), ciao.length());
}

static bool ricevi() {                               // un messaggio; false = chiudere
  uint8_t h[4]; if (!prendi(h, 2)) return false;
  const int tipo = h[0] & 15; size_t n = h[1] & 127; if (!(h[0] & 0x80) || h[1] & 0x80 || n == 127) return false;
  if (n == 126) { if (!prendi(h, 2)) return false; n = h[0] << 8 | h[1]; }
  sentito = millis();
  if (tipo == 1) {
    if (n > TESTO_MAX) return false; char *m = (char *)ps_malloc(n + 1); if (!m) return false;
    if (!prendi((uint8_t *)m, n)) { free(m); return false; }
    m[n] = 0; cJSON *j = cJSON_Parse(m); const char *t = cJSON_GetStringValue(cJSON_GetObjectItem(j, "t")); bool bene = true, tieni = false;
    if (t && !strcmp(t, "benvenuto")) { const cJSON *v = cJSON_GetObjectItem(j, "v"); bene = v && v->valueint == 1; if (bene) { collegata = true; Serial.println("rete: collegata alla app"); } }
    else if (t && !strcmp(t, "errore")) { const char *p = cJSON_GetStringValue(cJSON_GetObjectItem(j, "perche")); Serial.printf("rete: la app dice errore, %s\n", p ? p : "?"); bene = collegata; }
    else if (t && !strcmp(t, "suono")) { const cJSON *f = cJSON_GetObjectItem(j, "frase"), *q = cJSON_GetObjectItem(j, "byte"); if (cJSON_IsNumber(f) && cJSON_IsNumber(q) && f->valuedouble > 0 && q->valuedouble > 0) voceInizia(f->valuedouble, q->valuedouble); }
    else if (t && !strcmp(t, "pezzo")) annuncio(j);
    else tieni = t && (!strcmp(t, "stato") || (!strcmp(t, "aereo") && uxQueueSpacesAvailable(giu) > 1));      // un aereo non prende mai il posto di uno stato
    cJSON_Delete(j);
    if (tieni) { char *v; if (!uxQueueSpacesAvailable(giu) && xQueueReceive(giu, &v, 0)) free(v); if (!xQueueSend(giu, &m, 0)) free(m); } else free(m);     // lo stato e' sempre completo: basta l'ultimo
    return bene;
  }
  if (tipo == 2 && n > 16) {                         // la voce va dritta dove si suona, le immagini nel loro posto
    struct { char al[2]; uint8_t v, tipo; uint32_t id, pos, tot; } q; if (!prendi((uint8_t *)&q, 16)) return false;
    n -= 16; uint8_t *d = q.al[0] == 'A' && q.al[1] == 'L' && q.v == 1 && q.tipo == 2 ? voceDove(q.id, q.pos, n) : nullptr;
    if (d) { if (!prendi(d, n)) return false; voceArrivata(n); return true; }
    if (q.al[0] == 'A' && q.al[1] == 'L' && q.v == 1 && q.tipo == 1) for (int k = 0; k < 2; k++) if (aperte[k].i.dati && aperte[k].i.id == q.id) {
      if (q.tot != aperte[k].byte || q.pos != aperte[k].avanti || q.pos + n > q.tot) { butta(k); break; }
      if (!prendi((uint8_t *)aperte[k].i.dati + q.pos, n)) return false; if ((aperte[k].avanti += n) == q.tot) finita(k); return true;
    }
  }
  uint8_t b[256]; bool ping = tipo == 9 && n <= sizeof b;
  for (size_t k; n; n -= k) { k = min(n, sizeof b); if (!prendi(b, k)) return false; if (ping) return manda(10, (char *)b, k); }
  return tipo != 8;
}

static void vita(void *) {
  Preferences p; String casa, via, token; int porta = 0; bool pronta = false, wifi = false; uint32_t riprova = 0, attesa = 500, detto = 0; daCapo = true;
  for (;;) {
    if (portaleVoluto()) {                           // una rete nuova si salva solo se funziona; se no resta quella di prima
      chiudi("si sceglie il Wi-Fi"); segnale = 0; String r, k, q; const bool buona = portaleGira(!nuova, r, k, solaCe() && !casa.length() ? &q : nullptr, solaPosto()); if (buona && q.length()) solaCitta(q); if (buona && r.length()) { p.begin("rete", false); p.putString("rete", r); p.putString("chiave", k); if (p.isKey("prova")) p.remove("prova"); p.end(); } daCapo = true;
    }
    if (daCapo) {
      daCapo = false; chiudi("nuove impostazioni"); WiFi.disconnect(); p.begin("rete", false); String r, k; if (p.isKey("rete") && !(p.isKey("prova") && p.getBool("prova"))) { r = p.getString("rete"); k = p.getString("chiave"); casa = p.isKey("casa") ? p.getString("casa") : String(); token = casa.length() ? p.getString("token") : String(); porta = casa.length() ? p.getInt("porta") : 0; via = p.isKey("via") ? p.getString("via") : String("/scheda"); } nuova = !p.isKey("rete"); p.end(); segnale = 0; strlcpy(nomeRete, r.c_str(), sizeof nomeRete);
      pronta = r.length(); wifi = false; if (!pronta) Serial.println("rete: non impostata (collega.py) o spenta per prova"); else { WiFi.mode(WIFI_STA); WiFi.setSleep(false); WiFi.setHostname("alessio"); WiFi.begin(r.c_str(), k.length() ? k.c_str() : nullptr); }
    }
    if (!pronta) { delay(300); continue; }
    if (WiFi.status() != WL_CONNECTED) { if (wifi) { wifi = false; segnale = 0; chiudi("Wi-Fi"); } delay(200); continue; }
    if (!wifi) { wifi = true; attesa = 500; riprova = 0; Serial.printf("rete: Wi-Fi preso, %d dBm\n", WiFi.RSSI()); configTzTime(FUSO, "pool.ntp.org", "time.google.com"); }
    static uint32_t misurato; if (!segnale || millis() - misurato > 3000) { misurato = millis(); segnale = WiFi.RSSI(); }
    if (!casa.length()) {                            // solo internet, nessuna app: se c'e' il pacco delle frasi, la fa la scheda
      if (solaCe()) {
        static bool loghi = false; LogoSola l; if (!loghi) { loghi = true; for (int i = 0; i < 4; i++) if (solaLogo(i, l)) if (uint16_t *b = prendi(l.largo * l.alto * 2)) { memcpy(b, l.dati, l.largo * l.alto * 2); butta(0); Immagine &g = aperte[0].i; g.id = l.id; g.logo = i; g.largo = l.largo; g.alto = l.alto; g.dati = b; finita(0); } }
        for (char *m; xQueueReceive(su, &m, 0); free(m)) solaRiceve(m);
        if (char *m = solaPasso(!collegata)) { collegata = true; char *v; if (!uxQueueSpacesAvailable(giu) && xQueueReceive(giu, &v, 0)) free(v); if (!xQueueSend(giu, &m, 0)) free(m); }
      }
      delay(50); continue;
    }
    if (!filo.connected()) {
      chiudi("chiusa"); if (int32_t(millis() - riprova) < 0) { delay(50); continue; }
      if (!apri(casa, porta, via, token)) { filo.stop(); static uint32_t avviso; if (!avviso || millis() - avviso > 30000) { avviso = millis(); Serial.println("rete: la app non risponde, riprovo"); } }
      riprova = millis() + attesa; attesa = min<uint32_t>(5000, attesa * 2); continue;
    }
    if (collegata) attesa = 500;
    while (filo.available()) if (!ricevi()) { chiudi("messaggio a meta'"); break; }
    for (char *m; xQueueReceive(su, &m, 0); free(m)) if (collegata && !manda(1, m, strlen(m))) chiudi("invio");
    for (int i = 0; i < 4 && collegata && parlatoN; i++) if (!mandaParlato()) chiudi("invio della voce");
    if (collegata && millis() - detto > VIVO) { detto = millis(); manda(1, "{\"t\":\"vivo\"}", 12); }
    if (filo.connected() && millis() - sentito > ((aperte[0].i.dati || aperte[1].i.dati) ? 3000 : MUTO)) chiudi("silenzio");
    delay(10);
  }
}

void reteAccendi() {
  setenv("TZ", FUSO, 1); tzset();                    // l'orologio resta acceso dopo un riavvio: il fuso serve anche senza Wi-Fi
  giu = xQueueCreate(4, sizeof(char *)); su = xQueueCreate(8, sizeof(char *)); pronte = xQueueCreate(4, sizeof(Immagine));
  WiFi.persistent(false); WiFi.setAutoReconnect(true);
  WiFi.onEvent([](WiFiEvent_t, WiFiEventInfo_t i) {  // solo il perche': mai il nome della rete o la password
    static uint32_t prima; static int ultimo; int r = i.wifi_sta_disconnected.reason; if (r == ultimo && millis() - prima < 15000) return; ultimo = r; prima = millis();
    Serial.printf("rete: Wi-Fi non preso, motivo %d%s\n", r, r == 201 ? " (rete non trovata: serve 2,4 GHz)" : r == 15 || r == 202 || r == 204 ? " (password sbagliata?)" : "");
  }, ARDUINO_EVENT_WIFI_STA_DISCONNECTED);
  xTaskCreatePinnedToCore(vita, "rete", 8192, nullptr, 1, nullptr, 0);
}
bool reteImposta(const char *json) {
  cJSON *j = cJSON_Parse(json); const char *v[4]; int i = 0; bool ok = j;
  for (const char *k : {"rete", "chiave", "casa", "token"}) { v[i] = cJSON_GetStringValue(cJSON_GetObjectItem(j, k)); ok = ok && v[i]; i++; }
  const bool sposta = j && !v[0] && !v[1] && v[2] && v[3];                // senza rete e chiave: cambia solo la app, il Wi-Fi resta
  if (sposta) { Preferences p; p.begin("rete", false); ok = p.isKey("rete"); p.end(); }
  const cJSON *porta = cJSON_GetObjectItem(j, "porta"); ok = ok && cJSON_IsNumber(porta) && (sposta || *v[0]);
  if (ok) { Preferences p; p.begin("rete", false); if (!sposta) { p.putString("rete", v[0]); p.putString("chiave", v[1]); } p.putString("casa", v[2]); p.putString("token", v[3]); p.putInt("porta", porta->valueint); const char *q = cJSON_GetStringValue(cJSON_GetObjectItem(j, "via")); p.putString("via", q && *q == '/' ? q : "/scheda"); p.end(); portaleChiudi(); daCapo = true; }
  cJSON_Delete(j); return ok;
}
void reteDimentica() { Preferences p; p.begin("rete", false); p.clear(); p.end(); daCapo = true; }
void reteProva(bool spenta) { Preferences p; p.begin("rete", false); p.putBool("prova", spenta); p.end(); if (spenta) { const timeval z = {}; settimeofday(&z, nullptr); } daCapo = true; }
