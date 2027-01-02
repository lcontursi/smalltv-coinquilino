// Alessio in terrazza sulla scheda: ora vera, meteo, casa, musica, foto e frasi dalla app (per ora il simulatore). Protocollo: simulatore/PROTOCOLLO.md.
#include <Arduino.h>
#include <Wire.h>
#include <cJSON.h>
#include "../comune/schermo.h"
#include "../comune/suono.h"
#include "../comune/tocco.h"
#include "radio.h"
#include "scheda.h"
#include "sola.h"

Tela c; Alessio al; Stato S; Casa casa; Terrazza terra;
static constexpr int POSTI = 80 * 1024; static uint16_t *dentro;                // riquadro di lavoro, nella memoria veloce
static Riq prima = {};                                                           // dov'era Alessio nel fotogramma prima

static uint32_t tScena, tAlessio, tInvio, pezzi, fotogrammi, peggio, lenti;
static void copia(uint16_t *dove, int r0, int r1, int c0, int c1) { for (int r = r0; r < r1; r++) memcpy(dove + (r - r0) * (c1 - c0), terra.fondo + r * ALTO + c0, (c1 - c0) * 2); }
static void manda(int x0, int y0, int x1, int y1) { if (x1 > x0 && y1 > y0) schermoMostraDa(terra.fondo, 0, 0, ALTO, x0, y0, x1 - x0, y1 - y0); }

static Riq ingombro() {                              // fin dove puo' arrivare Alessio adesso
  const float k = al.s.x; const int X = al.x.x, Y = al.y.x + al.salto.x * .7f; const bool b = S.bimbo; const int cap = S.festa ? 24 : 0;
  if (S.scena == NOTTE) return {int(X - 92 * k), int(Y - 168), int(X + 156 * k), int(Y + 14 * k)};
  return {int(X - 76 * k), int(Y - ((b ? 138 : 152) + cap) * k), int(X + 76 * k), int(Y + (b ? 32 : S.scena == RIPOSO ? 50 : 66) * k)};
}
static void disegnaLui() {
  c.buio = S.scena == NOTTE ? 6 : 0; al.disegna(c, S); c.buio = 0; if (S.scena != NOTTE) { if (casa.ciuccio || !casa.bolle.empty() || !casa.scoppi.empty()) terra.davanti(c); return; }
  const Testo z(1, 'z'); for (int i = 0; i < 3; i++) { const float u = fmodf(S.t * .22f + i / 3.f, 1); c.alfa(sinf(u * PI) * .8f); scrivi(c, z, false, 14 + lroundf(u * 4) * 4, roundf(al.x.x - 40 - u * 34), roundf(al.y.x - 92 - u * 62), 0x8E84B0, .5f); } c.alfa(1);
}

static void fotogramma() {
  uint32_t t0 = micros(); terra.aggiorna(c, dentro, POSTI); uint32_t t1 = micros();
  const Riq o = ingombro(); int x0 = max(0, min(prima.x0, o.x0)), x1 = min(LARGO, max(prima.x1, o.x1)), y0 = max(0, min(prima.y0, o.y0)), y1 = min(ALTO, max(prima.y1, o.y1)); if (prima.vuoto()) { x0 = max(0, o.x0); y0 = max(0, o.y0); }
  const int c0 = (ALTO - y1) & ~7, c1 = min(ALTO, (ALTO - y0 + 7) & ~7); y0 = ALTO - c1; y1 = ALTO - c0; uint16_t *dove = (x1 - x0) * (c1 - c0) * 2 <= POSTI ? dentro : tela;
  copia(dove, x0, x1, c0, c1); c.schermo(dove, x0, c0, x1 - x0, c1 - c0); disegnaLui(); uint32_t t2 = micros();
  Riq qui = {x0 + c.r0, ALTO - (c0 + c.c1), x0 + c.r1, ALTO - (c0 + c.c0)}; if (c.r1 <= c.r0 || c.c1 <= c.c0) qui = {};
  bool intero = false;                               // se dietro e' cambiato qualcosa, si rimanda tutto il suo riquadro
  for (int i = 0; i < terra.n; i++) {
    const Riq &q = terra.cambiati[i]; if (q.x0 >= x1 || q.x1 <= x0 || q.y0 >= y1 || q.y1 <= y0) { manda(q.x0, q.y0, q.x1, q.y1); continue; }
    intero = true; const int a = max(q.x0, x0), b = min(q.x1, x1); manda(q.x0, q.y0, a, q.y1); manda(b, q.y0, q.x1, q.y1); manda(a, q.y0, b, min(q.y1, y0)); manda(a, max(q.y0, y1), b, q.y1);      // il resto attorno: cosi' lui non sfarfalla
  }
  Riq m = intero ? Riq{x0, y0, x1, y1} : qui.vuoto() ? prima : prima.vuoto() ? qui : Riq{min(qui.x0, prima.x0), min(qui.y0, prima.y0), max(qui.x1, prima.x1), max(qui.y1, prima.y1)};
  if (!m.vuoto()) schermoMostraDa(dove, x0, c0, c1 - c0, m.x0, m.y0, m.x1 - m.x0, m.y1 - m.y0);
  prima = qui; uint32_t t3 = micros(), tutto = t3 - t0; tScena += t1 - t0; tAlessio += t2 - t1; tInvio += t3 - t2; fotogrammi++; peggio = max(peggio, tutto); lenti += tutto > 40000;
}

static void rapporto() {
  const float n = max<uint32_t>(1, fotogrammi) * 1000.f; static const char *nomi[] = {"riposo", "settimana", "casa", "musica", "altro", "foto", "disegno", "tempi", "impostazioni", "wifi", "radio", "parla", "pensa", "ascolta", "domanda", "ore", "timer", "suona", "bottiglia", "spedire", "notte", "avviso"};
  Serial.printf("%s %s %s: %u fotogrammi | terrazza %.1f + Alessio %.1f + invio %.1f = %.1f ms, il peggiore %.1f, oltre 40 ms: %u | pezzi nuovi %u, %u KB | ram interna libera %u KB, minimo %u, psram %u | luce %u%%\n", casa.ora.c_str(), S.bimbo ? "bimbo" : "ragazzo", nomi[S.scena], fotogrammi, tScena / n, tAlessio / n, tInvio / n, (tScena + tAlessio + tInvio) / n, peggio / 1000.f, lenti,
    c.nuovi - pezzi, c.byte / 1024, heap_caps_get_free_size(MALLOC_CAP_INTERNAL) / 1024, heap_caps_get_minimum_free_size(MALLOC_CAP_INTERNAL) / 1024, heap_caps_get_free_size(MALLOC_CAP_SPIRAM) / 1024, unsigned(ledcRead(7) * 100 / 1023));
  radioRapporto(); tScena = tAlessio = tInvio = fotogrammi = peggio = lenti = 0; pezzi = c.nuovi;
}
static void fotografa() {                            // lo schermo com'e' adesso, per guardarlo dal PC
  const Riq q = prima.vuoto() ? Riq{0, 0, 8, 8} : prima; const int c0 = (ALTO - q.y1) & ~7, c1 = min(ALTO, (ALTO - q.y0 + 7) & ~7); static uint16_t riga[ALTO]; c.posto((q.x1 - q.x0) * (c1 - c0) * 2 + 64); uint16_t *d = (uint16_t *)ps_malloc((q.x1 - q.x0) * (c1 - c0) * 2); if (!d) return;
  copia(d, q.x0, q.x1, c0, c1); c.schermo(d, q.x0, c0, q.x1 - q.x0, c1 - c0); disegnaLui(); Serial.setTxTimeoutMs(2000); Serial.print("\nFOTO\n");
  for (int r = 0; r < LARGO; r++) { memcpy(riga, terra.fondo + r * ALTO, ALTO * 2); if (r >= q.x0 && r < q.x1) memcpy(riga + c0, d + (r - q.x0) * (c1 - c0), (c1 - c0) * 2); for (size_t k = 0; k < sizeof riga;) k += Serial.write((uint8_t *)riga + k, sizeof riga - k); }
  Serial.flush(); Serial.setTxTimeoutMs(5); free(d);
}

static int pronti = 0;                              // quante cose delle altre pagine sono gia' preparate
void eta(bool bimbo) {
  S.bimbo = bimbo; uint32_t p = millis(); const int prima = c.nuovi; c.schermo(dentro, 0, 120, 200, 200); for (Scena s : {PARLA, RIPOSO}) al.prepara(c, bimbo, Alessio::misura(bimbo, s, S.festa), S.festa);
  Serial.printf("%s pronto: %u pezzi in %u ms, %u KB\n", bimbo ? "bimbo" : "ragazzo", c.nuovi - prima, unsigned(millis() - p), c.byte / 1024); pezzi = c.nuovi; pronti = 0;
}
static void prepara() {                              // una cosa per volta, mentre non succede niente: cosi' le pagine si aprono senza scatti
  if (pronti < 13) { if (!terra.anticipa(c, pronti++)) pronti = casa.d ? 13 : 0; return; }
  if (pronti >= 13 + 60) return; const int i = pronti++ - 13; c.schermo(dentro, 0, 120, 200, 200); al.prepara(c, S.bimbo, Alessio::misura(S.bimbo, i < 20 ? SETTIMANA : i < 40 ? DISEGNO : PARLA, S.festa), S.festa, i % 20);      // PARLA per ultima: e' la piu' usata, non deve essere lei a uscire quando la memoria e' piena
}

static int finto = -1, fx = 0, fy = 0;                // il dito dalla seriale: -1 = comanda quello vero
static int tasto = -1;                                // il tasto BOOT dalla seriale: -1 = comanda quello vero
static constexpr int BARRA = 45, BOOT_ = 0;           // la barra in alto sulla custodia: due interruttori in parallelo fra IO45 (verde) e GND (nero); il tasto BOOT fa lo stesso
static volatile bool colpo = false; static void IRAM_ATTR sentito() { colpo = true; }      // un colpo piu' breve di un fotogramma non si perde
static bool tastoVero() {                            // dopo averlo lasciato, 150 ms in cui i rimbalzi non contano
  static uint32_t giu = 0; const bool b = !digitalRead(BARRA) || !digitalRead(BOOT_), c = colpo; colpo = false; const bool si = b || (c && millis() - giu > 150); if (si) giu = millis(); return si;
}
static uint32_t spiaFino = 0;
static void spia() {                                 // `i`: per due minuti dice se la barra o BOOT arrivano alla scheda
  static int prima = -1; if (millis() > spiaFino) { prima = -1; return; } const int ora = !digitalRead(BARRA) | !digitalRead(BOOT_) << 1; if (ora != prima) Serial.printf("barra: %s, BOOT: %s\n", ora & 1 ? "premuta" : "su", ora & 2 ? "premuto" : "su"); prima = ora;
}
static void seriale() {                              // comandi da una lettera; W{...} = rete; S{...} = uno stato; Gx,y e G = dito finto giu' e su; Yhttp://... = radio, Y = ferma; Croma = la citta' del meteo, per chi ha solo internet
  static String riga;
  while (Serial.available()) {
    const char q = Serial.read();
    if (riga.length()) {
      if (q != '\n') { if (riga.length() < 12000) riga += q; continue; }
      if (riga[0] == 'C') { riga.trim(); solaCitta(riga.substring(1)); } else if (riga[0] == 'Y') { riga.trim(); if (riga.length() > 1) radioSuona(riga.substring(1)); else radioFerma(); } else if (riga[0] == 'S') schedaStato(riga.c_str() + 1); else if (riga[0] == 'G') { finto = riga.length() > 1 && sscanf(riga.c_str() + 1, "%d,%d", &fx, &fy) == 2; riga = ""; return; }
      else if (riga == "W{}") { reteDimentica(); Serial.println("rete: dimenticata"); } else Serial.println(reteImposta(riga.c_str() + 1) ? "rete: impostazioni salvate" : "rete: impostazioni non valide");
      riga = ""; continue;
    }
    switch (q) { case 'W': case 'C': case 'Y': case 'S': case 'G': riga = q; break; case 'r': rapporto(); break; case 'f': fotografa(); break; case 'k': tasto = 1; break; case 'l': tasto = 0; break; case 'i': spiaFino = millis() + 120000; break; default: schedaComando(q); }
  }
}

void setup() {
  cJSON_Hooks m_ = {ps_malloc, free}; cJSON_InitHooks(&m_); heap_caps_malloc_extmem_enable(64);      // testi e liste nella memoria grande: quella interna serve al Wi-Fi
  Serial.setRxBufferSize(4096); Serial.begin(115200); Serial.setTxTimeoutMs(5); const bool ok = schermoAccendi(); ledcSetup(7, 5000, 10); ledcAttachPin(41, 7); ledcWrite(7, 1023); Wire.begin(38, 39, 400000); const bool t = toccoAccendi();
  dentro = (uint16_t *)heap_caps_malloc(POSTI, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT); const bool m = c.accendi() && terra.accendi();
  while (!ok || !dentro || !m) { Serial.printf("non parte: schermo %d, memoria %d %d\n", ok, !!dentro, m); delay(2000); }
  for (int q : {BARRA, BOOT_}) { pinMode(q, INPUT_PULLUP); attachInterrupt(q, sentito, FALLING); } schedaAccendi();
  if (!suonoAccendi() || !voceAccendi()) Serial.println("altoparlante: non parte");
  terra.prepara(c); eta(false); schedaRicorda(); Serial.printf("ALESSIO VIVO, touch %d, ram interna libera %u KB\n", t, heap_caps_get_free_size(MALLOC_CAP_INTERNAL) / 1024); reteAccendi(); radioAccendi();
}

void loop() {
  static uint32_t prima = micros(), rap; const uint32_t ora = micros();
  if (ora - prima < 33333) { if (33333 - (ora - prima) > 1500) delay(1); return; }                // 30 al secondo
  const float dt = min(.05f, (ora - prima) * 1e-6f); prima = ora; S.t += dt;
  while (char *m = reteLeggi()) { schedaStato(m); free(m); }
  if (const size_t n = reteVuole()) c.posto(n);
  for (Immagine i; reteImmagine(i);) terra.arrivata(i);
  { int x = fx, y = fy; bool giu = toccoLeggi(x, y); if (finto >= 0) { x = fx; y = fy; giu = finto; if (!finto) finto = -1; } schedaDito(giu, x, y); }
  spia(); schedaTasto(tasto < 0 ? tastoVero() : tasto); if (!tasto) tasto = -1;
  const Scena prima_ = S.scena; schedaPasso(dt); if (S.scena != prima_) { const Scena s = S.scena; S.scena = prima_; rapporto(); S.scena = s; }
  terra.passo(casa, S, dt); al.passo(S, dt); fotogramma(); if (schedaFerma()) prepara(); seriale();
  if (millis() - rap > 10000) { rap = millis(); rapporto(); }
}
