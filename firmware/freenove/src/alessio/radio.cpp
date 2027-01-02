#include "radio.h"
#include "../comune/suono.h"
#include <WiFi.h>
#include <libhelix-aac/aacdec.h>
#include <libhelix-mp3/mp3dec.h>

static constexpr size_t GREZZO = 64 * 1024, ONDA = 16384, SCATOLA = 4096;      // flusso compresso (4 secondi a 128 kbit), suono pronto (campioni, potenza di 2), un fotogramma stereo
static constexpr uint32_t FERMO = 15000;
static uint8_t *grezzo; static int16_t *onda, *scatola; static volatile uint32_t messi, presi;
static String chiesto; static portMUX_TYPE chiave = portMUX_INITIALIZER_UNLOCKED; static char via[200]; static volatile uint32_t ordine; static volatile Radio stato = Radio::FERMA;
static volatile uint32_t buchi, lavoro, quadri, peggio, scortaMin = UINT32_MAX, sbagli; static volatile int hz, bps;

static size_t prendi(int16_t *d, size_t n) {         // la chiama chi suona, da un altro processo
  const uint32_t c = messi - presi; if (c < n) return 0; for (size_t i = 0; i < n; i++) d[i] = onda[(presi + i) & (ONDA - 1)]; presi = presi + n; return n;
}
static bool apri(WiFiClient &f, String u, bool &aac, const uint32_t mio) {
  for (int giro = 0; giro < 4; giro++) {             // qualche emittente rimanda a un altro indirizzo
    if (!u.startsWith("http://")) { Serial.println("radio: indirizzo non http"); return false; }
    const int b = u.indexOf('/', 7); String casa = b < 0 ? u.substring(7) : u.substring(7, b), resto = b < 0 ? String("/") : u.substring(b); const int p = casa.indexOf(':'); const int porta = p < 0 ? 80 : casa.substring(p + 1).toInt(); const String nome = p < 0 ? casa : casa.substring(0, p);
    if (!f.connect(nome.c_str(), porta, 5000)) return false;
    f.printf("GET %s HTTP/1.0\r\nHost: %s\r\nUser-Agent: radio\r\nAccept: */*\r\nConnection: close\r\n\r\n", resto.c_str(), casa.c_str());
    String testa; for (const uint32_t t = millis(); !testa.endsWith("\r\n\r\n");) { const int c = f.available() ? f.read() : -1; if (c >= 0) testa += char(c); else delay(5); if (testa.length() > 3000 || millis() - t > 8000 || ordine != mio) { f.stop(); return false; } }
    String bassa = testa; bassa.toLowerCase(); const int codice = testa.substring(testa.indexOf(' ') + 1).toInt();
    if (codice >= 301 && codice <= 308) { const int l = bassa.indexOf("\nlocation:"); f.stop(); if (l < 0) return false; u = testa.substring(l + 10, testa.indexOf('\r', l)); u.trim(); continue; }
    if (codice != 200) { Serial.printf("radio: l'emittente risponde %d\n", codice); f.stop(); return false; }
    const int t = bassa.indexOf("content-type:"); aac = t >= 0 && bassa.substring(t, bassa.indexOf('\r', t)).indexOf("aac") >= 0; return true;
  }
  return false;
}

static bool suonaFinoA(const uint32_t mio) {         // true = ha suonato almeno un po'
  WiFiClient f; bool aac = false, suonato = false; if (!apri(f, via, aac, mio)) return false;
  HAACDecoder da = aac ? AACInitDecoder() : nullptr; HMP3Decoder dm = aac ? nullptr : MP3InitDecoder(); if (!da && !dm) { Serial.println("radio: memoria finita"); return false; }
  size_t a = 0, b = 0; uint32_t arrivo = millis(), muta = 0; bool parte = false; int male = 0; messi = presi = 0; bps = 0;
  while (ordine == mio) {
    if (a > GREZZO / 2) { memmove(grezzo, grezzo + a, b - a); b -= a; a = 0; }
    bool fatto = false; const int c = f.available(); if (c > 0 && b < GREZZO) { const int k = f.read(grezzo + b, min<size_t>({size_t(c), GREZZO - b, 4096})); if (k > 0) { b += k; arrivo = millis(); fatto = true; } }
    if (c <= 0 && !f.connected()) { Serial.println("radio: flusso finito"); break; } if (b < GREZZO && millis() - arrivo > FERMO) { Serial.println("radio: niente dati da 15 secondi"); break; }
    const size_t scorta = (bps ? bps : aac ? 48000 : 128000) / 8 * 3 / 2;        // un secondo e mezzo prima di partire
    if (!parte && b - a < scorta) { if (!fatto) delay(5); continue; }
    if (!parte) { parte = true; }
    if (suonoOccupato() && bps) {                    // mentre Alessio parla o ascolta la diretta va avanti, ma non si decodifica: il processore serve allo schermo
      const uint32_t o = millis(); if (muta) { const uint32_t k = min<uint32_t>(b - a, uint64_t(o - muta) * bps / 8000); a += k; if (k) muta = o; } else muta = o; if (!fatto) delay(10); continue;
    }
    if (muta) { muta = 0; presi = messi; }
    if (ONDA - (messi - presi) < SCATOLA / 2) { if (!fatto) delay(4); continue; }
    if (b - a < 2048) { if (messi - presi < 1024) { buchi = buchi + 1; parte = false; stato = Radio::COLLEGO; } else if (!fatto) delay(2); continue; }
    scortaMin = min<uint32_t>(uint32_t(scortaMin), b - a); uint8_t *p = grezzo + a; int n = b - a; const int s = aac ? AACFindSyncWord(p, n) : MP3FindSyncWord(p, n); if (s < 0) { a = b - 1; continue; } p += s; n -= s; uint8_t *q = p;
    const uint32_t t = micros(); const int e = aac ? AACDecode(da, &q, &n, scatola) : MP3Decode(dm, &q, &n, scatola, 0); int canali, campioni, ritmo, flusso;
    if (e) { a = (p - grezzo) + (e == -2 && !aac ? max<int>(1, q - p) : 1); sbagli = sbagli + 1; if (++male > 400) { Serial.printf("radio: formato non capito (%d)\n", e); break; } continue; }
    if (aac) { AACFrameInfo i; AACGetLastFrameInfo(da, &i); canali = i.nChans; campioni = i.outputSamps; ritmo = i.sampRateOut; flusso = i.bitRate; } else { MP3FrameInfo i; MP3GetLastFrameInfo(dm, &i); canali = i.nChans; campioni = i.outputSamps; ritmo = i.samprate; flusso = i.bitrate; }
    a = q - grezzo; male = 0; if (campioni <= 0 || canali < 1) continue; const int m = campioni / canali;
    for (int i = 0; i < m; i++) onda[(messi + i) & (ONDA - 1)] = canali == 2 ? (scatola[i * 2] + scatola[i * 2 + 1]) / 2 : scatola[i * canali]; messi = messi + m;
    const uint32_t d = micros() - t; lavoro = lavoro + d; quadri = quadri + 1; peggio = max<uint32_t>(uint32_t(peggio), d); if (flusso > 0) bps = flusso;
    if (stato != Radio::SUONA && messi - presi > 3000) { if (!suonato) Serial.printf("radio: %s, %d Hz, %d canali, %d kbit\n", aac ? "AAC" : "MP3", ritmo, canali, flusso / 1000); hz = ritmo; suonoFlusso(prendi, ritmo); stato = Radio::SUONA; suonato = true; }
  }
  suonoFlusso(nullptr, 0); if (da) AACFreeDecoder(da); if (dm) MP3FreeDecoder(dm); return suonato;
}
static void vita(void *) {
  uint32_t mio = 0; int prove = 0;
  for (;;) {
    if (mio != ordine) { mio = ordine; prove = 0; portENTER_CRITICAL(&chiave); stato = via[0] ? Radio::COLLEGO : Radio::FERMA; portEXIT_CRITICAL(&chiave); }
    if (stato != Radio::COLLEGO) { delay(50); continue; }
    if (WiFi.status() == WL_CONNECTED && suonaFinoA(mio)) prove = 0; if (mio != ordine) continue;
    if (++prove > 3) { stato = Radio::ERRORE; Serial.println("radio: non risponde"); continue; }
    stato = Radio::COLLEGO; for (int i = 0; i < 30 && mio == ordine; i++) delay(100);
  }
}
void radioAccendi() {
  grezzo = (uint8_t *)ps_malloc(GREZZO); onda = (int16_t *)ps_malloc(ONDA * 2); scatola = (int16_t *)heap_caps_malloc(SCATOLA * 2, MALLOC_CAP_SPIRAM);
  if (!grezzo || !onda || !scatola) { Serial.println("radio: memoria finita"); return; } xTaskCreatePinnedToCore(vita, "radio", 8192, nullptr, 2, nullptr, 0);
}
static void ordina(const char *u) { portENTER_CRITICAL(&chiave); strlcpy(via, u, sizeof via); ordine = ordine + 1; stato = *u ? Radio::COLLEGO : Radio::FERMA; portEXIT_CRITICAL(&chiave); }
void radioSuona(const String &u) { if (u.length() && u.length() < sizeof via) ordina(u.c_str()); }
void radioFerma() { ordina(""); }
Radio radioStato() { return stato; }
void radioRapporto() {
  if (stato == Radio::FERMA || !hz) return; static uint32_t prima; const uint32_t o = millis();
  Serial.printf("radio: %s, %u quadri, %.2f ms l'uno, il peggiore %.1f, nucleo %.0f%% | buchi %u, a secco %u, errori %u | scorta minima %u byte\n", stato == Radio::SUONA ? "suona" : "ferma", quadri, quadri ? lavoro / 1000.f / quadri : 0, peggio / 1000.f, lavoro / 10.f / max<uint32_t>(1, o - prima), buchi, suonoASecco(), sbagli, scortaMin);
  prima = o; quadri = lavoro = peggio = 0; scortaMin = UINT32_MAX;
}
