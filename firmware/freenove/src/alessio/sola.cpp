#include "sola.h"
#ifndef SOLA
bool solaCe() { return false; }
void solaCitta(const String &) {}
String solaPosto() { return String(); }
void solaRiceve(const char *) {}
char *solaPasso(bool) { return nullptr; }
bool solaLogo(int, LogoSola &) { return false; }
#else
#include "dati.h"
#include "../comune/suono.h"
#include <Preferences.h>
#include <WiFi.h>
#include <cJSON.h>
#include <esp_rom_crc.h>
#include <time.h>

extern const uint8_t PACCO[] asm("_binary_dati_pacco_bin_start");
static constexpr int SVEGLIA = 7 * 60, SILENZIO = 23 * 60, MATTINA = 8 * 60, SERA = 20 * 60, VENTO = 60, SALTO = 5;      // vento: raffiche in km/h; salto: gradi fra oggi e domani
static constexpr uint32_t OGNI = 30 * 60000, RIPROVA = 60000, VECCHIO = 3 * 3600000;
static const char *RADIO_[][2] = {{"Virgin Radio", "http://icy.unitedradio.it/Virgin.mp3"}, {"Radio24", "http://shoutcast.radio24.it:8000/;"}};

/* ---- il pacco: voce e testo di ogni frase */
struct __attribute__((packed)) Clip { char nome[16]; uint16_t tipo, testo; uint32_t misura, dove, byte; };
static const Clip *cerca(const String &n) { if (memcmp(PACCO, "ALP1", 4)) return nullptr; uint32_t q; memcpy(&q, PACCO + 4, 4); const Clip *p = (const Clip *)(PACCO + 8); for (uint32_t i = 0; i < q; i++) if (n == p[i].nome) return p + i; return nullptr; }
bool solaLogo(int i, LogoSola &l) { const Clip *p = cerca("logo" + String(i)); if (!p || p->tipo != 2) return false; l = {PACCO + p->dove, int(p->misura >> 16), int(p->misura & 65535), 0}; l.id = esp_rom_crc32_le(0, l.dati, p->byte); return true; }

static const int16_t PASSI[] = {7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97, 107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796, 876, 963, 1060,
  1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767};
static void scompatta(const uint8_t *d, size_t n, int16_t *o) {      // IMA ADPCM, il primo campione nei bit bassi: come in pacco.py
  static const int8_t SALTI[] = {-1, -1, -1, -1, 2, 4, 6, 8}; int p = 0, i = 0;
  for (size_t k = 0; k < n; k++) { const int c = d[k / 2] >> (k % 2 * 4) & 15, s = PASSI[i]; int e = s >> 3; if (c & 4) e += s; if (c & 2) e += s >> 1; if (c & 1) e += s >> 2; p = constrain(p + (c & 8 ? -e : e), -32768, 32767); i = constrain(i + SALTI[c & 7], 0, 88); o[k] = p; }
}

/* ---- quello che si sa */
static volatile bool nuovaCitta = true;             // arriva anche dalla seriale, cioe' da un altro compito: passa dalla memoria fissa
static bool letto = false, voce = true; static String citta, posto, lat, lon; static uint32_t frase = 0, ultima = 0; static String testo; static bool cambiato = true, tocco = false;
static cJSON *meteo = nullptr; static uint32_t preso = 0, riprova = 0; static String dal, cieli; static int gradi = 0; struct Giornata { int mx, mn, vento; char cielo; }; static std::vector<Giornata> giorni;
bool solaCe() { return true; }
static void leggi() { if (letto) return; letto = true; Preferences p; p.begin("sola", false); voce = p.getBool("voce", true); if (p.isKey("posto")) { posto = p.getString("posto"); lat = p.getString("lat"); lon = p.getString("lon"); } p.end(); }
String solaPosto() { leggi(); return posto; }
void solaCitta(const String &n) { Preferences p; p.begin("sola", false); p.putString("citta", n); p.end(); nuovaCitta = true; }

static String prendi(const char *casa, const String &via) {      // http semplice: niente chiavi e niente di segreto, e la memoria per l'https serve alla radio
  WiFiClient f; if (!f.connect(casa, 80, 5000)) return String(); f.printf("GET %s HTTP/1.0\r\nHost: %s\r\nUser-Agent: alessio\r\nConnection: close\r\n\r\n", via.c_str(), casa);
  String t; t.reserve(8192); uint8_t b[512]; for (const uint32_t da = millis(); millis() - da < 10000 && t.length() < 24000;) { const int n = f.available() ? f.read(b, sizeof b) : 0; if (n > 0) t.concat((const char *)b, n); else if (!f.connected()) break; else delay(5); }
  f.stop(); const int c = t.indexOf("\r\n\r\n"); if (c < 0 || t.substring(t.indexOf(' ') + 1).toInt() != 200) { Serial.printf("sola: %s non risponde bene\n", casa); return String(); } return t.substring(c + 4);
}
static String perUrl(const String &s) { String o; char b[4]; for (uint8_t c : s) if (isalnum(c)) o += char(c); else { snprintf(b, sizeof b, "%%%02X", c); o += b; } return o; }
static const cJSON *v(const cJSON *j, const char *n) { return cJSON_GetObjectItem(j, n); }
static double num(const cJSON *j, int i, double se) { const cJSON *q = cJSON_GetArrayItem(j, i); return cJSON_IsNumber(q) ? q->valuedouble : se; }
static char lettera(int c) { return c <= 1 ? 's' : (c >= 71 && c <= 77) || c == 85 || c == 86 ? 'g' : c >= 95 ? 't' : (c >= 51 && c <= 67) || (c >= 80 && c <= 82) ? 'p' : 'n'; }
static const char *cielo(char c) { return c == 's' ? "sole" : c == 'g' ? "neve" : c == 't' ? "temporale" : c == 'p' ? "pioggia" : "nuvole"; }
static int minuti(const char *s) { const char *t = s ? strchr(s, 'T') : nullptr; return t ? atoi(t + 1) * 60 + atoi(t + 4) : -1; }
static void di(const String &s) { testo = s; frase = ++ultima; cambiato = true; }

static bool trovaCitta() {                           // false = la rete non ha risposto: si riprova
  const String t = prendi("geocoding-api.open-meteo.com", "/v1/search?count=10&language=it&name=" + perUrl(citta)); cJSON *j = t.length() ? cJSON_Parse(t.c_str()) : nullptr; if (!j) return false;
  const cJSON *q, *scelta = nullptr; cJSON_ArrayForEach(q, v(j, "results")) { const char *p = cJSON_GetStringValue(v(q, "country_code")); if (!scelta) scelta = q; if (p && !strcmp(p, "IT")) { scelta = q; break; } }      // a parita' di nome vince l'Italia
  const char *n = cJSON_GetStringValue(v(scelta, "name")); Preferences p; p.begin("sola", false); p.remove("citta");
  if (n) { posto = n; lat = String(v(scelta, "latitude")->valuedouble, 3); lon = String(v(scelta, "longitude")->valuedouble, 3); p.putString("posto", posto); p.putString("lat", lat); p.putString("lon", lon); preso = 0; di("Il meteo adesso è di " + posto + "."); } else di("Non trovo " + citta + ". Scrivila di nuovo dalla pagina Wi-Fi.");
  p.end(); citta = String(); cJSON_Delete(j); return true;
}
static bool prendiMeteo() {
  const String t = prendi("api.open-meteo.com", "/v1/forecast?latitude=" + lat + "&longitude=" + lon + "&timezone=Europe%2FRome&forecast_days=7&current=temperature_2m,weather_code&hourly=temperature_2m,weather_code&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,wind_gusts_10m_max,sunrise,sunset");
  cJSON *j = t.length() ? cJSON_Parse(t.c_str()) : nullptr; const cJSON *a = v(j, "current"), *o = v(j, "hourly"), *d = v(j, "daily"), *q = v(a, "temperature_2m"), *c = v(a, "weather_code"); const char *primo = cJSON_GetStringValue(cJSON_GetArrayItem(v(d, "time"), 0));
  if (!cJSON_IsNumber(q) || !cJSON_IsNumber(c) || !primo || cJSON_GetArraySize(v(o, "temperature_2m")) < 48) { cJSON_Delete(j); return false; }
  gradi = lround(q->valuedouble); dal = primo; cieli = String(); giorni.clear(); cJSON *m = cJSON_CreateObject(), *s = cJSON_AddArrayToObject(m, "settimana"), *oo = cJSON_AddObjectToObject(m, "ore"), *og = cJSON_AddArrayToObject(oo, "gradi");
  cJSON_AddStringToObject(m, "dal", primo); cJSON_AddStringToObject(m, "cielo", cielo(lettera(c->valueint))); cJSON_AddNumberToObject(m, "gradi", gradi);
  for (int i = 0; i < 48; i++) { cJSON_AddItemToArray(og, cJSON_CreateNumber(lround(num(v(o, "temperature_2m"), i, 0)))); cieli += lettera(num(v(o, "weather_code"), i, 3)); } cJSON_AddStringToObject(oo, "cielo", cieli.c_str());
  for (int i = 0; i < 7; i++) {
    const int mx = lround(num(v(d, "temperature_2m_max"), i, 99)), mn = lround(num(v(d, "temperature_2m_min"), i, 99)), ve = lround(num(v(d, "wind_gusts_10m_max"), i, 0)); if (mx == 99 || mn == 99) break; const char k = lettera(num(v(d, "weather_code"), i, 3)); giorni.push_back({mx, mn, ve, k});
    cJSON *g = cJSON_CreateArray(); auto n = [&](int x) { cJSON_AddItemToArray(g, x < -90 ? cJSON_CreateNull() : cJSON_CreateNumber(x)); }; n(mx); n(mn); cJSON_AddItemToArray(g, cJSON_CreateString(cielo(k))); n(lround(num(v(d, "precipitation_probability_max"), i, -99))); n(ve);
    for (const char *x : {"sunrise", "sunset"}) { const int mi = minuti(cJSON_GetStringValue(cJSON_GetArrayItem(v(d, x), i))); n(mi < 0 ? -99 : mi); } cJSON_AddItemToArray(s, g);
  }
  cJSON_Delete(meteo); meteo = m; cJSON_Delete(j); preso = millis() | 1; cambiato = true; Serial.printf("sola: meteo preso, %d giorni\n", int(giorni.size())); return true;
}

/* ---- che cosa dire: al tocco, al mattino, e la sera solo se domani c'e' qualcosa da sapere */
static bool adesso(tm &l) { const time_t u = time(nullptr); localtime_r(&u, &l); return u > 1700000000; }
static bool valido() { return meteo && preso && millis() - preso < VECCHIO; }
static bool brutto(char c) { return c == 'p' || c == 't' || c == 'g'; }
static void parla(const std::vector<String> &nomi, const tm &l) {
  std::vector<const Clip *> q; String s; size_t n = 0; for (auto &x : nomi) if (const Clip *p = cerca(x)) { q.push_back(p); if (s.length()) s += ' '; s += String((const char *)PACCO + p->dove, p->testo); n += p->misura + 2400; } else Serial.printf("sola: manca la frase %s\n", x.c_str());
  if (q.empty()) return; di(s); const int m = l.tm_hour * 60 + l.tm_min; if (!voce || m < SVEGLIA || m >= SILENZIO || !voceInizia(frase, n * 2)) return;
  size_t a = 0; for (auto *p : q) { const size_t b = (p->misura + 2400) * 2; uint8_t *d = voceDove(frase, a, b); if (!d) return; scompatta(PACCO + p->dove + p->testo, p->misura, (int16_t *)d); memset(d + p->misura * 2, 0, 4800); voceArrivata(b); a += b; }      // fra una frase e l'altra 150 ms
}
static void componi(const tm &l, bool toccato) {
  std::vector<String> n; static int salutato = -1; const int h = l.tm_hour, i = (valido() ? giorniDa(dal) : 0) + (h >= 18); const bool dom = h >= 18;
  if (toccato && salutato != l.tm_yday) { n.push_back(l.tm_mon == 11 && l.tm_mday == 25 ? "natale" : !l.tm_yday ? "anno" : h < 5 ? "ciao" : h < 17 ? "giorno" : "sera"); } salutato = l.tm_yday;      // il saluto una volta al giorno: la seconda stanca
  if (!valido() || i >= int(giorni.size())) { if (n.empty()) di("Il meteo non arriva. Riprovo da solo."); else parla(n, l); return; }
  if (toccato) n.push_back("ora_" + String(gradi)); const Giornata &g = giorni[i]; char c = g.cielo; if (!dom && brutto(c)) { bool ancora = false; for (size_t k = giorniDa(dal) * 24 + h; k < cieli.length() && k < size_t(giorniDa(dal) * 24 + 24); k++) ancora |= brutto(cieli[k]); if (!ancora) c = 'n'; }      // ha gia' smesso: niente ombrello
  const String q = dom ? "domani_" : "oggi_"; n.push_back(q + c); if (g.vento >= VENTO) n.push_back(dom ? "vento_domani" : "vento_oggi");
  const int d = dom ? g.mx - giorni[i - 1].mx : 0; if (dom && g.mn <= 0) n.push_back("gelo"); if (abs(d) >= SALTO) n.push_back(d > 0 ? "caldo" : "freddo"); else if (h < 15 || dom) n.push_back("max_" + String(g.mx)); parla(n, l);
}
static void orari() {
  tm l; if (!adesso(l) || frase || !valido()) return; const int m = l.tm_hour * 60 + l.tm_min; static int mattina = -1, sera = -1; const size_t i = giorniDa(dal) + 1;
  if (m >= MATTINA && m < MATTINA + 5 && mattina != l.tm_yday) { mattina = l.tm_yday; componi(l, false); }
  if (m >= SERA && m < SERA + 5 && sera != l.tm_yday) { sera = l.tm_yday; if (i < giorni.size() && (brutto(giorni[i].cielo) || giorni[i].mn <= 0 || giorni[i].vento >= VENTO || abs(giorni[i].mx - giorni[i - 1].mx) >= SALTO)) componi(l, false); }
}

void solaRiceve(const char *t) {
  cJSON *j = cJSON_Parse(t); const char *k = cJSON_GetStringValue(v(j, "t")), *c = cJSON_GetStringValue(v(j, "cosa")), *g = cJSON_GetStringValue(v(j, "gesto")); if (!k) { cJSON_Delete(j); return; }
  if (!strcmp(k, "vista")) { const cJSON *q = v(j, "id"); if (cJSON_IsNumber(q) && q->valuedouble == frase) { frase = 0; cambiato = true; } }
  else if (!strcmp(k, "voce")) { voce = cJSON_IsTrue(v(j, "accesa")); Preferences p; p.begin("sola", false); p.putBool("voce", voce); p.end(); cambiato = true; }
  else if (!strcmp(k, "tocco") && c && g && !strcmp(c, "alessio") && !strcmp(g, "tocco")) tocco = true;
  cJSON_Delete(j);
}

static char *stato() {
  cJSON *j = cJSON_CreateObject(); cJSON_AddStringToObject(j, "t", "stato"); cJSON_AddNullToObject(j, "ora"); cJSON_AddBoolToObject(j, "sola", true); cJSON_AddStringToObject(j, "eta", "bimbo"); cJSON_AddStringToObject(j, "umore", "allegro"); cJSON_AddBoolToObject(j, "voce", voce);
  tm l; const bool so = adesso(l); cJSON_AddStringToObject(j, "festa", so && l.tm_mon == 11 && l.tm_mday >= 24 && l.tm_mday <= 26 ? "natale" : so && l.tm_mon == 9 && l.tm_mday == 31 ? "halloween" : "");      // i costumi solo nei giorni giusti
  const int notte[] = {SILENZIO, SVEGLIA}; cJSON_AddItemToObject(j, "notte", cJSON_CreateIntArray(notte, 2)); if (valido()) cJSON_AddItemReferenceToObject(j, "meteo", meteo); else cJSON_AddObjectToObject(j, "meteo");
  cJSON *r = cJSON_AddArrayToObject(j, "radio"); for (int i = 0; i < 2; i++) { cJSON *q = cJSON_CreateObject(); cJSON_AddStringToObject(q, "nome", RADIO_[i][0]); cJSON_AddStringToObject(q, "url", RADIO_[i][1]); LogoSola g; if (solaLogo(i, g)) cJSON_AddNumberToObject(q, "logo", g.id); cJSON_AddItemToArray(r, q); }
  if (frase) { cJSON *f = cJSON_AddObjectToObject(j, "frase"); cJSON_AddNumberToObject(f, "id", frase); cJSON_AddStringToObject(f, "testo", testo.c_str()); }
  char *t = cJSON_PrintUnformatted(j); cJSON_Delete(j); return t;
}
char *solaPasso(bool daCapo) {
  leggi(); static bool valeva = false; if (daCapo) cambiato = true;
  if (nuovaCitta) { nuovaCitta = false; riprova = 0; Preferences p; p.begin("sola", false); if (p.isKey("citta")) citta = p.getString("citta"); p.end(); }
  if (int32_t(millis() - riprova) >= 0 || !riprova) { bool bene = true; if (citta.length()) bene = trovaCitta(); else if (posto.length() && (!preso || millis() - preso > OGNI)) bene = prendiMeteo(); else if (!posto.length() && daCapo) di("Dimmi in che città sono: tocca i tre puntini, poi Wi-Fi e Cambia."); if (!bene) { riprova = millis() + RIPROVA; if (!riprova) riprova = 1; } else riprova = 0; }
  tm l; adesso(l); if (tocco) { tocco = false; if (!frase) componi(l, true); } orari(); if (valido() != valeva) { valeva = valido(); cambiato = true; }
  static int giorno = -1; if (giorno != l.tm_yday) { giorno = l.tm_yday; cambiato = true; } if (!cambiato) return nullptr; cambiato = false; return stato();
}
#endif
