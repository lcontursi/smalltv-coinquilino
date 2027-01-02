// Codec ES8311 (0x18) e amplificatore (GPIO 1, attivo basso). Registri dal driver ES8311 di Espressif (Apache 2.0).
#include "suono.h"
#include <Wire.h>
#include "driver/i2s.h"

static constexpr int AMPLI = 1;
static QueueHandle_t coda;
static volatile bool occupato;
struct Brano { const int16_t *pcm; size_t n; uint32_t voce; };
static constexpr size_t VOCE_MAX = 900 * 1024;
static uint8_t *voce; static volatile uint32_t id, suonaId; static volatile size_t totale, arrivati, detti; static volatile float forza; static volatile uint32_t partenza, arrivo;      // quando si e' cominciato a ricevere, quando e' arrivato l'ultimo pezzo

static constexpr int HZ = 16000, PEZZO = 256, MASSIMO = 15 * HZ / PEZZO, ACCENDE = 10, FONDO = 15, ZITTO = 5 * HZ / PEZZO, FINE = 13 * HZ / 10 / PEZZO;      // in pezzi da 16 ms: i primi scattano e si buttano, poi si misura il rumore di fondo; 5 secondi senza una parola = nessuno parla; 1,3 in silenzio = ha finito
static volatile Ascolto sento = SPENTO; static volatile bool preso = false, basta = false, mano = false, lasciato = false; static volatile size_t registrati; static volatile float sentoForza;

static bool reg(uint8_t r, uint8_t v) { Wire.beginTransmission(0x18); Wire.write(r); Wire.write(v); return Wire.endTransmission() == 0; }

static Ascolto registra(int16_t *st) {
  size_t f; int16_t *dove = (int16_t *)voce; while (i2s_read(I2S_NUM_0, st, PEZZO * 4, &f, 0) == ESP_OK && f);      // via quello di prima
  float fondo = 0, cima = 0; int voceDa = -1, ultima = 0, forti = 0;
  for (int k = -ACCENDE; k < MASSIMO; k++) {
    if (basta || uxQueueMessagesWaiting(coda)) return INTERROTTO; if (lasciato) break;
    if (i2s_read(I2S_NUM_0, st, PEZZO * 4, &f, pdMS_TO_TICKS(200)) != ESP_OK || f != PEZZO * 4) return INTERROTTO;
    if (k < 0) continue;
    int32_t media = 0; uint32_t somma = 0; for (int i = 0; i < PEZZO; i++) media += st[i * 2]; media /= PEZZO;
    for (int i = 0; i < PEZZO; i++) { const int16_t v = st[i * 2]; dove[k * PEZZO + i] = v; somma += abs(v - media); }
    const float q = float(somma) / PEZZO; registrati = (k + 1) * PEZZO; sentoForza = min(1.f, sqrtf(max(0.f, q - 25) / 2500)); cima = max(cima, q);
    if (k < FONDO) { fondo += q / FONDO; continue; }
    if (q < fondo) fondo = max(5.f, q); else fondo *= 1.002f;                    // un rumore che resta diventa fondo
    forti = q > max(30.f, fondo * 3.5f) ? forti + 1 : 0; if (forti >= 4) { if (voceDa < 0) voceDa = k; ultima = k; }      // 64 ms di fila: un colpetto non e' una parola
    if (!mano && (voceDa < 0 ? k > ZITTO : k - ultima > FINE)) break;
  }
  Serial.printf("microfono: %.1f s, fondo %.0f, massimo %.0f, %s\n", registrati / float(HZ), fondo, cima, voceDa < 0 ? "nessuna voce" : "sentito");
  if (voceDa < 0) return NULLA; registrati = min(int(registrati), (ultima + 20) * PEZZO); return FINITO;
}

static size_t (*volatile flusso)(int16_t *, size_t); static volatile int flussoHz; static volatile uint32_t secco;
static void ritmo(int hz) { static int ora = HZ; if (hz != ora) { ora = hz; i2s_set_sample_rates(I2S_NUM_0, hz); } }
static void suonaFlusso(int16_t *st) {               // finche' non arriva altro da suonare; entra ed esce sfumando
  int16_t m[PEZZO]; size_t f; float k = 0; int vuoti = 0; ritmo(flussoHz); i2s_zero_dma_buffer(I2S_NUM_0); digitalWrite(AMPLI, LOW);
  for (bool via = false; !via;) {
    const auto dammi = flusso; via = !dammi || uxQueueMessagesWaiting(coda); const size_t n = dammi ? dammi(m, PEZZO) : 0;
    if (!n) { if (via) break; if (!vuoti++) secco = secco + 1; if (vuoti > 200) break; k = 0; vTaskDelay(pdMS_TO_TICKS(5)); continue; }
    vuoti = 0; const float passo = via ? -k / PEZZO : 1.f / (PEZZO * 40); for (int i = 0; i < PEZZO; i++) { k = max(0.f, min(1.f, k + passo)); st[i * 2] = st[i * 2 + 1] = m[i] * k; }
    i2s_write(I2S_NUM_0, st, PEZZO * 4, &f, portMAX_DELAY);
  }
  vTaskDelay(pdMS_TO_TICKS(60)); i2s_zero_dma_buffer(I2S_NUM_0); ritmo(HZ); if (!uxQueueMessagesWaiting(coda)) digitalWrite(AMPLI, HIGH);
}

static void suona(void *) {
  Brano b; int16_t st[512]; size_t fatti;
  for (;;) {
    if (!xQueueReceive(coda, &b, pdMS_TO_TICKS(flusso ? 10 : 100))) { if (flusso && !preso) suonaFlusso(st); continue; } occupato = true;
    if (!b.pcm) { const Ascolto e = registra(st); sentoForza = 0; occupato = false; sento = e; continue; }
    int vuoti = 0, salti = 0; uint32_t fermo = 0, prima = 0, peggio = 0; digitalWrite(AMPLI, LOW); vTaskDelay(pdMS_TO_TICKS(30));
    for (size_t i = 0; i < b.n && !uxQueueMessagesWaiting(coda); i += 256) {
      size_t n = min<size_t>(256, b.n - i); uint32_t somma = 0;
      if (b.voce) {                                 // rete lenta: cinque secondi di pazienza, poi resta scritta
        const uint32_t q = millis(); if (arrivati < (i + n) * 2) vuoti++;
        if (arrivati < (i + n) * 2) { forza = 0; const size_t scorta = min(size_t(totale), i * 2 + 24000); for (int k = 0; k < 500 && suonaId == b.voce && arrivati < scorta; k++) vTaskDelay(pdMS_TO_TICKS(10)); }      // una pausa sola, non un pezzetto alla volta: quello e' balbettare
        fermo += millis() - q; if (suonaId != b.voce || arrivati < (i + n) * 2) break;
      }
      for (size_t k = 0; k < n; k++) { int16_t v = b.pcm[i + k]; st[k * 2] = st[k * 2 + 1] = v; somma += abs(v); }
      const uint32_t ora = millis(); if (prima && ora - prima > peggio) peggio = ora - prima; if (prima && ora - prima > 80) salti++; i2s_write(I2S_NUM_0, st, n * 4, &fatti, portMAX_DELAY); prima = millis();      // l'altoparlante ha 96 ms di scorta
      if (b.voce) { detti = i + n; forza = min(1.f, somma / n / 4000.f); }
    }
    if (b.voce) Serial.printf("voce: %.1f s, arrivata in %.1f, %d vuoti per %u ms, %d salti, il peggiore %u ms\n", b.n / 16000.f, (arrivo - partenza) / 1000.f, vuoti, unsigned(fermo), salti, unsigned(peggio));
    forza = 0; if (b.voce && suonaId == b.voce) suonaId = 0;
    vTaskDelay(pdMS_TO_TICKS(150));                 // finisce quello che e' gia' in viaggio
    i2s_zero_dma_buffer(I2S_NUM_0);
    if (!uxQueueMessagesWaiting(coda)) digitalWrite(AMPLI, HIGH);
    occupato = false;
  }
}

bool suonoAccendi() {
  pinMode(AMPLI, OUTPUT); digitalWrite(AMPLI, HIGH);
  i2s_config_t c = {};
  c.mode = i2s_mode_t(I2S_MODE_MASTER | I2S_MODE_TX | I2S_MODE_RX); c.sample_rate = 16000; c.bits_per_sample = I2S_BITS_PER_SAMPLE_16BIT;
  c.channel_format = I2S_CHANNEL_FMT_RIGHT_LEFT; c.communication_format = I2S_COMM_FORMAT_STAND_I2S;
  c.dma_buf_count = 6; c.dma_buf_len = 256; c.tx_desc_auto_clear = true; c.mclk_multiple = I2S_MCLK_MULTIPLE_256;
  i2s_pin_config_t p = {}; p.mck_io_num = 17; p.bck_io_num = 18; p.ws_io_num = 21; p.data_out_num = 15; p.data_in_num = 16;
  if (i2s_driver_install(I2S_NUM_0, &c, 0, nullptr) != ESP_OK || i2s_set_pin(I2S_NUM_0, &p) != ESP_OK) return false;
  i2s_zero_dma_buffer(I2S_NUM_0);
  if (!reg(0x00, 0x1F)) return false;
  delay(20);
  static const uint8_t R[][2] = {{0x00, 0x00}, {0x00, 0x80}, {0x01, 0x3F}, {0x02, 0x00}, {0x03, 0x10}, {0x04, 0x10}, {0x05, 0x00}, {0x06, 0x03}, {0x07, 0x00}, {0x08, 0xFF},
    {0x09, 0x0C}, {0x0A, 0x0C}, {0x0D, 0x01}, {0x0E, 0x02}, {0x12, 0x00}, {0x13, 0x10}, {0x14, 0x00}, {0x17, 0x00}, {0x1C, 0x6A}, {0x37, 0x08}};
  for (auto &r : R) if (!reg(r[0], r[1])) return false;
  coda = xQueueCreate(1, sizeof(Brano));
  xTaskCreatePinnedToCore(suona, "suono", 5120, nullptr, 10, nullptr, 0);
  return true;
}

/* il microfono: guadagno d'ingresso 30 dB, piu' 12 dal convertitore; da spento l'ingresso e' scollegato e il volume a zero */
static bool micro(bool su) { return reg(0x14, su ? 0x1A : 0x00) & reg(0x16, 0x24) & reg(0x17, su ? 0xD7 : 0x00); }
bool ascoltaInizia(bool tenuto) {
  if (!voce || !coda || preso) return false;
  preso = true; id = 0; suonaId = 0; basta = lasciato = false; mano = tenuto; registrati = 0; if (!micro(true)) { micro(false); preso = false; return false; }
  sento = SENTE; Brano b{nullptr, 0, 0}; xQueueOverwrite(coda, &b); return true;
}
void ascoltaFine() { lasciato = true; }
void ascoltaFerma() { basta = true; }
void ascoltaSpegni() { micro(false); sento = SPENTO; }
void ascoltaLibera() { if (registrati) memset(voce, 0, registrati * 2); registrati = 0; preso = false; }
Ascolto ascoltaStato() { return sento; }
float ascoltaForza() { return sentoForza; }
const uint8_t *ascoltaDati() { return voce; }
size_t ascoltaByte() { return registrati * 2; }

void suonoVolume(int v) { reg(0x32, v <= 0 ? 0 : 0xBF - (100 - v) * 9 / 10); }     // mezzo decibel a passo: da -45 a 0 dB
void suonoSuona(const int16_t *pcm, size_t n) { Brano b{pcm, n, 0}; xQueueOverwrite(coda, &b); }
bool suonoOccupato() { return occupato; }
void suonoFlusso(size_t (*d)(int16_t *, size_t), int hz) { flussoHz = hz; flusso = d; }
uint32_t suonoASecco() { return secco; }

bool voceAccendi() { return (voce = (uint8_t *)ps_malloc(VOCE_MAX)); }
bool voceInizia(uint32_t quale, size_t byte) {
  if (!voce || preso || !quale || byte < 2 || byte > VOCE_MAX) return false;
  id = 0; suonaId = 0; for (int i = 0; i < 100 && occupato; i++) delay(10);      // chi sta suonando legge da li'
  totale = byte & ~1; arrivati = detti = 0; partenza = arrivo = millis(); id = quale; return true;
}
uint8_t *voceDove(uint32_t quale, size_t pos, size_t n) { return quale && quale == id && pos == arrivati && pos + n <= totale ? voce + pos : nullptr; }
void voceArrivata(size_t n) { arrivati = arrivati + n; arrivo = millis(); }
uint32_t voceDi() { return id; }
bool vocePronta() {                                  // si parte quando, alla velocita' di adesso, il resto arriva prima che serva
  if (!id || arrivati >= totale) return id; if (arrivati <= 16000) return false;
  return float(totale - arrivati) * (millis() - partenza) / arrivati * 1.4f < totale / 32.f;
}
void voceParti() { if (!id || !coda) return; suonaId = id; Brano b{(const int16_t *)voce, totale / 2, id}; xQueueOverwrite(coda, &b); }
void voceFerma() { suonaId = 0; }
bool voceVa() { return suonaId; }
float voceA() { return totale ? detti * 2.f / totale : 0; }
float voceForza() { return forza; }
