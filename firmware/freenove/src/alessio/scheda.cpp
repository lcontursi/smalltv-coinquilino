#include "scheda.h"
#include "radio.h"
#include "ricordo.h"
#include "../comune/schermo.h"
#include "../comune/suono.h"
#include <Preferences.h>
#include <cJSON.h>
#include <esp_timer.h>
#include <time.h>

static constexpr float RITMO = 19, ATTESA = .75f, LUNGA = .65f, TASTO_LUNGO = .4f, TORNA = 30, BARRA_VA = 6;      // lettere al secondo, pausa iniziale, pressione lunga, ritorno a riposo
static constexpr int MAX_PUNTI = 1500, MAX_TRATTI = 200, PASSO_ORA = 29, MAX_ORE = 12; static constexpr uint32_t LOCALE = 0xFFFFFFFF;      // LOCALE: una frase della scheda, non della app
static bool ascolta = false, invia = false; static float aspetta = -1;      // il microfono: si registra, si manda, e fino a quando si aspetta la risposta
static Festa festa = FERIALE; static float aereoDal = -99;
static Dati d; static bool saputo = false; static Faccia umore = ALLEGRO; static Scena pagina = RIPOSO; static float usata = 0;
static int notte[2] = {-1, -1}, oraFinta = -1, minuti = -1; static float oraDa = 0, sveglia = -99, inizio = 0; static uint32_t avvistato = 0, avvisoDetto = 0; static bool apriA = false; static uint32_t letta = 0, vistaB = 0, rispostaA = 0; static bool rispostaSi = false; static std::vector<String> coda;
// la voce: l'interruttore sta nella app; `voluta` e' quello che ha chiesto il dito e che la app non ha ancora confermato (-1 = niente)
static int volume = 40, voluta = -1, canale = 0; static bool muto = false, pulsante = false, pulsGiu = false;      // muto: tutta la scheda tace, radio e timer compresi; la voce di Alessio si accende e si spegne a parte
static bool interruttore = false, partita = false, taciuta = false; static float chiesta = 0, regolato = -9;
// le impostazioni: la luce di giorno (mai sotto 20: la pagina per rialzarla si deve vedere) e di notte; chi e' Alessio, -1 = come dice la app
static int luceG = 100, luceN = 50, aspetto = -1; static float provaN = -9;      // provaN: fino a quando si fa vedere la luce di notte
// le cose che si fanno col dito
static bool ant = false, antGiu = false, sped = false; static float antOre = 0, antFino = 0, solletico = -1, contento = -1, soffia = -1, nbolla = 0, cucu = -9, scade = -1, volMt = -9; static uint32_t puntata = 0;
static struct { bool c = false, corre = false; int i = 4; float t = 0; } carica; static int64_t timer = 0, salvato = 0;      // timer: quando finisce, nell'orologio della scheda in ms; salvato: la stessa cosa in secondi dal 1970
static Tratti disegno, quadro; static int punti = 0; static struct Caduta { bool mano; float da, v; } ciuccio = {}; static bool scoperto = true;

// l'ultimo stato salvato: daMemoria = quello che si vede viene da li', del momento `del` (0 = non si sapeva l'ora)
static bool daMemoria = false; static time_t del = 0, scritto = 0; static String daSalvare, firmaS, dalVero; static constexpr int VECCHIO = 3 * 3600, SALVA = 600;

static int64_t ms() { return esp_timer_get_time() / 1000; }
static bool oraNota() { return time(nullptr) > 1700000000; }
static bool manda(const String &s) { return reteScrivi(s); }
static void dici(const String &s) { if (!manda(s)) { coda.push_back(s); if (coda.size() > 20) coda.erase(coda.begin()); } }      // se la rete manca si dice appena torna
static String citata(const String &s) { cJSON *q = cJSON_CreateString(s.c_str()); char *t = cJSON_PrintUnformatted(q); String o = t ? t : "\"\""; cJSON_free(t); cJSON_Delete(q); return o; }
static void usa() { usata = S.t; }
static float barraFino = -1;                        // a riposo le icone si vedono fino a qui
static void apri(Scena p) { pagina = p; casa.giorno = 0; barraFino = -1; usa(); }
/* la radio la suona la scheda da sola, anche senza la app. Quando c'e', ha lei l'icona, e la pagina della musica c'e' solo mentre suona la casa */
static bool radioVa() { const Radio r = radioStato(); return r == Radio::COLLEGO || r == Radio::SUONA; }
static void suonaRadio() { if (canale < int(d.radio.size())) radioSuona(d.radio[canale].second); }
static std::vector<Scena> fila() { if (d.sola) return {RIPOSO, SETTIMANA, RADIO, ALTRO, DISEGNO}; std::vector<Scena> f = {RIPOSO, SETTIMANA, CASA}; if (!d.radio.empty()) f.push_back(RADIO); if (d.radio.empty() || d.suona) f.push_back(MUSICA); for (Scena s : {ALTRO, FOTO, DISEGNO}) f.push_back(s); return f; }
static void dritta(const String &s, float x, float y) { casa.dritta = s; casa.drittaX = x; casa.drittaY = y; casa.drittaT = S.t; }

/* ---- memoria fissa */
static void tieniTimer() { salvato = timer && oraNota() ? time(nullptr) + (timer - ms()) / 1000 : 0; Preferences p; p.begin("cose", false); if (salvato) p.putLong64("timer", salvato); else if (p.isKey("timer")) p.remove("timer"); p.end(); }
static void tieniQuadro() {
  std::vector<int16_t> b; for (auto &r : quadro) { b.push_back(r.size()); b.insert(b.end(), r.begin(), r.end()); } Preferences p; p.begin("cose", false); if (b.empty() || p.putBytes("quadro", b.data(), b.size() * 2) != b.size() * 2) Serial.println("quadro: non salvato"); p.end();
}
void schedaAccendi() {
  Preferences p; p.begin("voce", false); if (p.isKey("volume")) { volume = constrain(p.getInt("volume"), 0, 100); voluta = p.getBool("spenta") ? 0 : -1; } muto = p.getBool("muto", false); pulsante = p.getBool("pulsante", false); canale = constrain(p.getInt("canale", 0), 0, 3);
  if (p.isKey("luceG")) { luceG = constrain(p.getInt("luceG"), 20, 100); luceN = constrain(p.getInt("luceN", 50), 10, 100); aspetto = constrain(p.getInt("aspetto", -1), -1, 1); } p.end();
  p.begin("cose", false); if (p.isKey("timer")) salvato = p.getLong64("timer");
  if (p.isKey("quadro")) { std::vector<int16_t> b(p.getBytesLength("quadro") / 2); p.getBytes("quadro", b.data(), b.size() * 2); for (size_t i = 0; i < b.size();) { const int n = b[i++]; if (n < 3 || i + n > b.size()) { quadro.clear(); break; } quadro.emplace_back(b.begin() + i, b.begin() + i + n); i += n; } if (!trattiBuoni(quadro)) quadro.clear(); casa.vQuadro++; }
  p.end(); casa.d = &d; casa.disegno = &disegno; casa.quadro = &quadro;
}

/* ---- la voce */
static bool parlaForte() { return interruttore && voluta != 0; }                 // spegnere vale subito, accendere quando lo dice la app
static void conserva() { Preferences p; p.begin("voce", false); p.putInt("volume", volume); p.putBool("spenta", voluta == 0); p.putBool("muto", muto); p.putBool("pulsante", pulsante); p.putInt("canale", canale); p.putInt("luceG", luceG); p.putInt("luceN", luceN); p.putInt("aspetto", aspetto); p.end(); }
static void chiedi() { chiesta = S.t; manda(voluta ? "{\"t\":\"voce\",\"accesa\":true}" : "{\"t\":\"voce\",\"accesa\":false}"); }
static void nota(int16_t *b, int n, float hz) { for (int i = 0; i < n; i++) b[i] = sinf(i * TWO_PI * hz / 16000) * 9000 * (1 - float(i) / n) * min(1.f, i / 80.f); }
static void blip() { static int16_t b[1600]; if (!b[100]) nota(b, 1600, 880); suonoSuona(b, 1600); }
static void sveglietta() { static int16_t *b = nullptr; if (!b && (b = (int16_t *)ps_malloc(19200))) { nota(b, 3200, 1047); nota(b + 3200, 6400, 1319); } if (b) suonoSuona(b, 9600); }

/* ---- la frase sul foglio */
static void vista(uint32_t id) { manda("{\"t\":\"vista\",\"id\":" + String(id) + "}"); }
static void tuttaLaPagina() { int n = -1; for (auto &r : casa.pagine[casa.pagina]) n += r.size() + 1; casa.lettere = n; inizio = S.t - (casa.pagina ? .15f : ATTESA) - n / RITMO; }
static void zitto() { voceFerma(); if (partita && casa.frase) tuttaLaPagina(); partita = false; taciuta = true; }
static void frase(uint32_t id, const char *testo) { if (S.scena != AVVISO) voceFerma(); partita = taciuta = false; casa.frase = 0; casa.pagine = impagina(testo, 272, 5, 32); casa.pagina = casa.lettere = 0; casa.tira = 0; if (casa.pagine.empty()) { letta = id; vista(id); return; } casa.frase = id; inizio = S.t; }
static void chiudi() { if (!casa.frase) return; voceFerma(); partita = false; const uint32_t f = casa.frase; casa.frase = 0; if (f != LOCALE) { letta = f; vista(f); } usa(); }
static void avanti() { if (!casa.frase) return; if (casa.pagina + 1 < int(casa.pagine.size())) { casa.pagina++; casa.lettere = 0; inizio = S.t; } else chiudi(); }
static void scusa() { frase(LOCALE, d.sola ? "Non sono collegato a internet. Riprovo da solo." : S.bimbo ? "Non sento la casa! Riprovo." : "Adesso non sono collegato. Riprovo da solo."); }
static void toccaCassa() {                           // il muto: subito, anche senza rete, e resta dopo un riavvio
  if (!volume) { volume = 40; muto = false; } else muto = !muto; conserva(); if (!muto && !voceVa() && !radioVa()) blip(); Serial.printf("scheda %s\n", muto ? "muta" : "non piu' muta");
}
static void cambiaVoce() {
  if (parlaForte()) { voluta = 0; zitto(); conserva(); chiedi(); } else if (!reteCollegata()) scusa(); else { voluta = 1; chiedi(); }
  Serial.printf("voce %s\n", voluta == 1 ? "chiesta" : "spenta");
}
static void suFoglio(const char *gesto) { if (casa.frase && casa.frase != LOCALE) dici("{\"t\":\"foglio\",\"id\":" + String(casa.frase) + ",\"gesto\":\"" + gesto + "\"}"); }
static void viaFoglio() { terra.carta.x = -270; terra.carta.v = 0; chiudi(); }

/* ---- l'ultimo stato, per quando si accende senza la app */
static String firmaDi(const cJSON *j) { String o; for (const char *k : {"eta", "voce", "notte", "radio"}) { char *t = cJSON_PrintUnformatted(cJSON_GetObjectItem(j, k)); o += t ? t : "-"; o += '|'; cJSON_free(t); } return o; }
static void salva(cJSON *j) {                        // subito se cambia un'impostazione, altrimenti ogni 10 minuti: la flash si consuma. Si scrive poi, a schermo fermo
  static uint32_t da = 0; const String f = firmaDi(j); if (f == firmaS && scritto && oraNota() && millis() - da < SALVA * 1000u) return;
  firmaS = f; da = millis(); scritto = oraNota() ? time(nullptr) : 0; for (const char *k : {"frase", "domanda", "avviso", "bottiglia", "pensa", "ora"}) cJSON_DeleteItemFromObject(j, k);
  cJSON *o = cJSON_CreateObject(); cJSON_AddNumberToObject(o, "v", 1); cJSON_AddNumberToObject(o, "visto", double(scritto)); cJSON_AddItemReferenceToObject(o, "m", j);
  char *t = cJSON_PrintUnformatted(o); if (t) daSalvare = t; cJSON_free(t); cJSON_Delete(o);
}
static void leggiStato(cJSON *j, bool ricordo);
void schedaRicorda() {
  if (aspetto == 1) eta(true);
  const esp_reset_reason_t r = esp_reset_reason(); if (!ricordoAccendi()) return; if (r == ESP_RST_PANIC || r == ESP_RST_INT_WDT || r == ESP_RST_TASK_WDT || r == ESP_RST_WDT) { Serial.println("ricordo: saltato, l'ultima volta si e' bloccata"); return; }
  char *t = ricordoLeggi(); if (!t) return; cJSON *o = cJSON_Parse(t); free(t); const cJSON *q = cJSON_GetObjectItem(o, "v"), *x = cJSON_GetObjectItem(o, "visto"); cJSON *m = cJSON_GetObjectItem(o, "m");
  if (cJSON_IsNumber(q) && q->valueint == 1 && cJSON_IsObject(cJSON_GetObjectItem(m, "meteo"))) {
    del = cJSON_IsNumber(x) && x->valuedouble > 1700000000 ? time_t(x->valuedouble) : 0; cJSON *mu = cJSON_GetObjectItem(m, "musica"); if (cJSON_GetObjectItem(mu, "suona")) cJSON_ReplaceItemInObject(mu, "suona", cJSON_CreateFalse());
    leggiStato(m, true); dalVero = d.dal; Serial.println("ricordo: riparto dall'ultimo stato");
  }
  cJSON_Delete(o);
}

/* ---- dalla app: lo stato completo */
void schedaStato(const char *testo) {
  cJSON *j = cJSON_Parse(testo); const char *t = cJSON_GetStringValue(cJSON_GetObjectItem(j, "t")); if (t && !strcmp(t, "stato")) { leggiStato(j, false); if (reteCollegata()) salva(j); }
  else if (t && !strcmp(t, "aereo")) { const char *a = cJSON_GetStringValue(cJSON_GetObjectItem(j, "da")), *b = cJSON_GetStringValue(cJSON_GetObjectItem(j, "a")); if (a && b && *a && *b) { casa.aereoDa = testoDa(a); casa.aereoA = testoDa(b); for (auto *q : {&casa.aereoDa, &casa.aereoA}) if (q->size() > 24) q->resize(24); casa.aereo = true; aereoDal = S.t; } }
  cJSON_Delete(j);
}
static void leggiStato(cJSON *j, bool ricordo) {
  auto v = [&](const cJSON *q, const char *n) { return cJSON_GetObjectItem(q, n); };
  const cJSON *o = v(j, "ora"); const int f = cJSON_IsNumber(o) ? constrain(o->valueint, 0, 1439) : -1; if (f != oraFinta) { oraFinta = f; oraDa = S.t; }
  const char *e = cJSON_GetStringValue(v(j, "eta")); const bool b = e && !strcmp(e, "bimbo"); const bool vale = aspetto < 0 ? b : aspetto; if (vale != S.bimbo) eta(vale);      // quella scelta sulla scheda vince su quella della app
  const char *u = cJSON_GetStringValue(v(j, "umore")); static const char *um[] = {"allegro", "felice", "stanco", "triste", "sorpreso"}; umore = ALLEGRO; for (int i = 0; u && i < 5; i++) if (!strcmp(u, um[i])) umore = Faccia(i);
  const char *fe = cJSON_GetStringValue(v(j, "festa")); static const char *fn[] = {"", "natale", "compleanno", "halloween"}; festa = FERIALE; for (int i = 1; fe && i < 4; i++) if (!strcmp(fe, fn[i])) festa = Festa(i);
  const cJSON *m = v(j, "meteo"), *g = v(m, "gradi"); casa.cielo = cieloDa(cJSON_GetStringValue(v(m, "cielo"))); casa.gradi = cJSON_IsNumber(g) ? String(int(lround(constrain(g->valuedouble, -60., 60.)))) : String("?");
  const cJSON *n = v(j, "notte"); notte[0] = notte[1] = -1; if (cJSON_GetArraySize(n) == 2) for (int i = 0; i < 2; i++) notte[i] = cJSON_GetArrayItem(n, i)->valueint;
  const bool suonava = d.suona; const String titolo = d.titolo; const uint32_t avv = d.avviso; const auto radio_ = d.radio; datiLeggi(d, j); if (d.radio != radio_ && radioStato() != Radio::FERMA) radioFerma(); if (d.radio.empty() ? pagina == RADIO : canale >= int(d.radio.size())) { if (d.radio.empty()) pagina = RIPOSO; else canale = 0; } if (d.avviso != avv) { apriA = false; if (d.avviso && !d.avvisoVisto && partita) zitto(); } if (d.titolo != titolo) casa.brano = 0; if (d.suona && !suonava && saputo && !daMemoria && pagina == RIPOSO) apri(MUSICA);
  casa.piano = min(casa.piano, int(d.piani.size()) - 1);
  interruttore = cJSON_IsTrue(v(j, "voce"));          // manca o non si sa = zitto
  saputo = true; daMemoria = ricordo; if (ricordo) return;      // a ricordi niente frasi, risposte o comandi
  if (voluta >= 0 && interruttore == bool(voluta)) { const bool spenta = !voluta; voluta = -1; if (spenta) conserva(); }
  if (voluta == 0 && S.t - chiesta > 2) chiedi();    // spenta mentre la rete era giu': lo si ridice, e intanto si sta zitti
  if (!parlaForte() && (partita || S.scena == AVVISO)) zitto();
  if (d.avviso && d.avviso == avvistato && !d.avvisoVisto) { d.avvisoVisto = true; dici("{\"t\":\"vista\",\"id\":" + String(avvistato) + "}"); }      // visto mentre la rete era giu': lo si ridice
  if (d.domanda && d.domanda == rispostaA) { manda("{\"t\":\"risposta\",\"id\":" + String(rispostaA) + ",\"si\":" + (rispostaSi ? "true}" : "false}")); d.domanda = 0; }
  const cJSON *fr = v(j, "frase"), *id = v(fr, "id"); const char *te = cJSON_GetStringValue(v(fr, "testo"));
  if (!cJSON_IsNumber(id) || !te) { if (casa.frase && casa.frase != LOCALE) { voceFerma(); partita = false; casa.frase = 0; } } else { const uint32_t k = id->valuedouble; if (k == letta) vista(k); else if (k != casa.frase) frase(k, te); }      // letta mentre la rete era giu': si ridice
  if (d.pensa || (casa.frase && casa.frase != LOCALE)) aspetta = -1;
  for (auto &s : d.stanze) for (size_t i = 0; i < casa.attese.size(); i++) if (casa.attese[i].stanza == s.nome && s.luce == int(casa.attese[i].accesa)) casa.attese.erase(casa.attese.begin() + i--);
  if (d.bottiglia && d.bottiglia == vistaB) { dici("{\"t\":\"vista\",\"id\":" + String(vistaB) + "}"); d.bottiglia = 0; } if (!d.bottiglia) casa.apriB = false;
  if (reteCollegata() && !coda.empty()) { auto q = coda; coda.clear(); for (auto &x : q) dici(x); }
}

/* ---- il dito: che cosa c'e' sotto, e che cosa succede se lo tiri, lo strofini o lo lasci */
enum Cosa { NIENTE, ALESSIO, FOGLIO, CIELO, CASSA, CIUCCIO, TASTO, TEMPO_SCADUTO, LETTERA, RITORNA, SCELTA, PUNTINA, TIMER, CARTA_, BOLLA, BOTTIGLIA_, ARIA, CIFRE, FINESTRA, PIANO_GIU, PIANO, PIANO_SU, GIRADISCHI, COPERTINA, BUIO, GIORNO, ALTRA_, SEGNO_A, ORA_, VAI, CANALE, PULSANTE };
static const char *NOMI[] = {"niente", "Alessio", "foglio", "cielo", "altoparlante", "ciuccio", "tasto", "tempo scaduto", "lettera", "ritorna", "minuti", "puntina", "timer", "carta", "bolla", "bottiglia", "aria", "cifre", "finestra", "piano sotto", "piano", "piano sopra", "disco", "copertina", "notte", "giorno", "altra musica", "avviso", "ora", "icona", "nome della radio", "pulsantone"};
enum Modo { FERMO, M_SOLE, M_ALESSIO, M_FOGLIO, M_PIANO, M_CARICA, M_DISCO, M_VOLUME, M_CASSA, M_CIUCCIO, M_DISEGNA, M_SCORRI, M_NIENTE };
static struct { bool c = false, fatto = false, su = false, chiaro = false; float x, y, px, py, t, strada, ore0, dy0, a; int i0, v0, finestra, giorno; Scena vai; Cosa cosa; Modo modo; } g;

static bool buio() { const int m = minuti, a = notte[0], b = notte[1]; return m >= 0 && a >= 0 && b >= 0 && (a > b ? m >= a || m < b : m >= a && m < b); }
static bool lontano(float x, float y, float a, float b, float r) { return hypotf(x - a, y - b) >= r; }
static void bocca(float &x, float &y) { x = al.x.x; y = al.y.x - al.s.x * 47; }
static bool suAlessio(float x, float y) { return fabsf(x - al.x.x) < 66 && y < al.y.x + 40 && y > al.y.x - 175; }
static int stanzeQui() { return d.piani.empty() ? 0 : d.piani[casa.piano].n; }
static const Stanza *stanza(int i) { return i >= 0 && i < stanzeQui() ? &d.stanze[d.piani[casa.piano].da + i] : nullptr; }
static bool previsioni() { return !casa.vecchio && minuti >= 0 && int(d.gradiOre.size()) > giorniDa(d.dal) * 24 + minuti / 60 + MAX_ORE; }
static std::vector<Tasto> tasti() {
  switch (S.scena) { case AVVISO: return {VISTO}; case DOMANDA: return {SI, NO}; case MUSICA: return {PAUSA, AVANTI}; case RADIO: return {R_GIU, R_SU, R_VAI}; case ALTRO: if (d.sola) return {T_DISEGNO_, T_TIMER, T_IMPOSTA, T_RETE}; return !d.radio.empty() && d.suona ? std::vector<Tasto>{T_FOTO, T_DISEGNO, T_TIMER_, T_MUSICA, T_IMPOSTA, T_RETE} : std::vector<Tasto>{T_FOTO, T_DISEGNO, T_TIMER, T_IMPOSTA, T_RETE}; case IMPOSTA: return {VOL_GIU, VOL_SU, LUCE_GIU, LUCE_SU, BUIO_GIU, BUIO_SU, T_ETA, T_VOCE, T_PULS}; case WIFI_: return portale() == Portale::SPENTO ? std::vector<Tasto>{T_CAMBIA} : std::vector<Tasto>{}; case TEMPI: return {MIN5, MIN10, MIN15, MIN30, T_MINUTI}; case SPEDIRE: return {APPENDI, SPEDISCI}; case DISEGNO: return {COL0, COL1, COL2, GOMMA, FATTO};
    case CARICA: return carica.corre ? std::vector<Tasto>{TIENI, FERMA} : std::vector<Tasto>{VIA, LASCIA}; default: return {}; }
}
static Cosa cosa(float x, float y) {
  const Scena s = S.scena; const int n = d.piani.size();
  if (casa.segnoA && !lontano(x, y, SEGNO_X, SEGNO_Y, 34)) return SEGNO_A; if (pulsante && s == RIPOSO && !lontano(x, y, PULS_X, PULS_Y, PULS_R + 6)) return PULSANTE;
  if (s != NOTTE && casa.ciuccio && !lontano(x, y, casa.ciuccioX, casa.ciuccioY, 40)) return CIUCCIO;
  if (s != DISEGNO && s != SPEDIRE && y > BARRA_Y && fabsf(x - cassaX(s)) < (cassaX(s) > 200 ? 24 : 34)) return CASSA; if (s == NOTTE) return BUIO; if (casa.premuto) return TASTO;
  if (s == SUONA) return TEMPO_SCADUTO; if (s == BOTTIGLIA) return LETTERA; if (s == SPEDIRE && x > 160 && y < 172) return RITORNA; if (s == CARICA && x > 160 && y < 172) return SCELTA;
  if (s == PARLA) { if (casa.frase != LOCALE && !d.sola && Riq{410, 256, 474, 318}.dentro(x, y)) return PUNTINA; if (x > 154 && y < 244) return FOGLIO; }
  if (s > RADIO) return suAlessio(x, y) ? ALESSIO : NIENTE;
  if (casa.barra && y > BARRA_Y && x > 242) { const int i = lroundf((x - iconaX(0)) / 47); if (i < 4 && !(d.sola && !i)) { g.vai = d.sola && i == 1 ? SETTIMANA : i == 2 && !d.radio.empty() ? RADIO : Scena(SETTIMANA + i); return VAI; } }
  if (terra.suOra(x, y)) return ORA_;
  if (timer && (s == RIPOSO ? Riq{16, 270, 136, 320} : Riq{6, 276, 118, 320}).dentro(x, y)) return TIMER;
  if (s == DISEGNO && Riq{FOGLIO_X, FOGLIO_Y, FOGLIO_X + FOGLIO_W, FOGLIO_Y + FOGLIO_H}.dentro(x, y)) return CARTA_;
  if (s == RIPOSO) {
    for (size_t i = 0; i < casa.bolle.size(); i++) { Bolla b = casa.bolle[i]; if (lontano(x, y, b.x, b.y, b.r + 14)) continue; b.t = S.t; casa.scoppi.push_back(b); casa.bolle.erase(casa.bolle.begin() + i); return BOLLA; }
    if (d.bottiglia && Riq{136, 262, 234, 320}.dentro(x, y)) return BOTTIGLIA_;
  }
  if (s == SETTIMANA && y < 148) { g.giorno = constrain(int(lroundf((x - 36) / 68)), 0, 6); return giorniDa(d.dal) + g.giorno < int(d.settimana.size()) ? GIORNO : NIENTE; }
  if (suAlessio(x, y)) { float a, b; bocca(a, b); return S.bimbo && !casa.ciuccio && !lontano(x, y, a, b, 24) ? CIUCCIO : ALESSIO; }
  if (s == RIPOSO) return x < 166 && y < 136 ? CIELO : y < 150 ? ARIA : y < 268 && x > terra.sinistra - 8 ? CIFRE : NIENTE;
  if (s == CASA) { if (n > 1 && x > 160 && y >= 210 && y < 252) return x < 236 ? PIANO_GIU : x > 396 ? PIANO_SU : PIANO; const int q = stanzeQui(); for (int i = 0; i < q; i++) if (finestraDove(i, n > 1 ? q : 6).dentro(x, y)) { g.finestra = i; return FINESTRA; } return x > 160 && y < 252 ? PIANO : NIENTE; }
  if (s == RADIO && d.radio.size() > 1 && x > 162 && y < 134) return CANALE;
  if (s == MUSICA && d.altre && x > 168 && y >= 166 && y < 246) return ALTRA_;
  if (s == MUSICA && y > 14 && y < 158) return x > 306 && x < 388 ? GIRADISCHI : x > 168 && x <= 306 ? COPERTINA : NIENTE;
  return NIENTE;
}
static int16_t sulX(float x) { return constrain(int(lroundf(x)) - FOGLIO_X, 0, FOGLIO_W); }
static int16_t sulY(float y) { return constrain(int(lroundf(y)) - FOGLIO_Y, 0, FOGLIO_H); }
static void giu(float x, float y) {
  casa.premuto = NESSUNO; for (Tasto q : tasti()) if (tastoDove(q).dentro(x, y)) { casa.premuto = q; break; }
  g.finestra = -1; const Cosa k = cosa(x, y); g.c = true; g.fatto = false; g.x = g.px = x; g.y = g.py = y; g.t = S.t; g.strada = 0; g.modo = FERMO; g.cosa = k; g.su = k == ALESSIO || (k == BUIO && suAlessio(x, y)) || (k == CIUCCIO && !casa.ciuccio); if (k != TASTO) casa.premuto = NESSUNO; pulsGiu = k == PULSANTE; if (S.scena == RIPOSO && !pulsGiu) barraFino = S.t + BARRA_VA;
  if (k == CIUCCIO && casa.ciuccio) { g.modo = M_CIUCCIO; casa.ciuccioX = x; casa.ciuccioY = y; ciuccio = {true, S.t, 0}; }
  if (k == CARTA_) { g.modo = M_DISEGNA; if (disegno.size() < MAX_TRATTI && punti < MAX_PUNTI) { disegno.push_back({int16_t(casa.colore), sulX(x), sulY(y)}); punti++; terra.segno(c, disegno.back(), 1); } else g.modo = M_NIENTE; }
  Serial.printf("tocco %d,%d su %s\n", int(x), int(y), NOMI[k]);
}
/* il dito si e' mosso abbastanza: che gesto e'? */
static Modo inizia(float dx, float dy, float ax, float ay) {
  const Cosa k = g.cosa; g.su = false; if (S.scena == CASA && ay > ax && k >= FINESTRA && k <= PIANO_SU && d.piani.size() > 1) return M_PIANO;
  if (k == CASSA) { g.v0 = volume; return M_CASSA; } if (k == CIELO && ax > ay && previsioni()) { g.ore0 = ant ? antOre : 0; return M_SOLE; }
  if (k == CIFRE && dy > ax) { carica.c = true; carica.corre = false; carica.i = g.i0 = 4; carica.t = S.t; g.dy0 = dy; return M_CARICA; } if (k == SCELTA && carica.c && !carica.corre) { g.i0 = carica.i; g.dy0 = dy; return M_CARICA; }
  if (k == CIUCCIO) { casa.ciuccio = true; casa.ciuccioX = g.px; casa.ciuccioY = g.py; ciuccio = {true, S.t, 0}; return M_CIUCCIO; }      // si stacca solo tirandolo: il tocco resta di Alessio
  if (k == ALESSIO) return S.scena == PENSA || S.scena == ASCOLTA ? M_NIENTE : M_ALESSIO; if (k == FOGLIO && ay > ax) { if (partita) zitto(); return M_FOGLIO; } if (k == GIRADISCHI) { g.a = atan2f(g.y - 88, g.x - 318); return M_DISCO; }
  if (k == COPERTINA && ay > ax) { g.v0 = casa.volumeM >= 0 ? casa.volumeM : d.volume; return M_VOLUME; } return k == TASTO || k == BUIO || k == PULSANTE ? M_NIENTE : M_SCORRI;
}
/* sullo stesso posto e' una carezza, o il solletico se fai in fretta; tirandolo via lo prendi in mano */
static void strofina(float dx, float dy) {
  if (S.preso) return; if (hypotf(dx, dy) > 52) { S.preso = true; S.dx = g.x - al.x.x; S.dy = g.y - al.y.x; S.carezza = -1; S.tap = -9; Serial.println("preso in mano"); return; }
  if (g.strada < 50) return; const float v = (g.strada - 14) / max(.05f, S.t - g.t); if (v > 230) { if (S.t > solletico) Serial.println("solletico"); solletico = S.t + .5f; S.carezza = -1; } else if (S.t > solletico) { if (S.carezza < S.t) Serial.println("carezza"); S.carezza = S.t + .9f; }
}
static void muovi(float x, float y) {
  if (casa.premuto && !tastoDove(casa.premuto).dentro(x, y)) casa.premuto = NESSUNO; if (!g.c || g.fatto) return;
  g.strada += hypotf(x - g.px, y - g.py); const float dx = x - g.x, dy = y - g.y, ax = fabsf(dx), ay = fabsf(dy); g.px = x; g.py = y; if (g.modo == FERMO && hypotf(dx, dy) > 14) g.modo = inizia(dx, dy, ax, ay); usa();
  switch (g.modo) {
    case M_SOLE: ant = antGiu = true; antOre = constrain(g.ore0 + dx / PASSO_ORA, 0.f, float(MAX_ORE)); break;
    case M_ALESSIO: strofina(dx, dy); break; case M_FOGLIO: casa.tira = constrain(dy, -110.f, 110.f); break;
    case M_PIANO: casa.tiraP = constrain(dy / 186, -casa.piano - .25f, int(d.piani.size()) - 1 - casa.piano + .25f); break;      // si trascina la casa: in giu' si vede il piano di sopra
    case M_CARICA: carica.i = constrain(g.i0 + int(lroundf((dy - g.dy0) / 12)), 0, 18); carica.t = S.t; break;
    case M_DISCO: { const float a = atan2f(y - 88, x - 318), q = atan2f(sinf(a - g.a), cosf(a - g.a)); g.a = a; casa.giro += q; casa.brano = constrain(casa.brano + q / TWO_PI * 20, 0.f, float(d.durata)); break; }
    case M_VOLUME: casa.volumeM = constrain(int(lroundf(g.v0 - dy / 1.4f)), 0, 100); volMt = S.t; break;
    case M_CASSA: muto = false; volume = constrain(g.v0 + int((ax > ay ? dx : -dy) / 1.4f), 0, 100); regolato = S.t; break;      // in su o a destra alza, in giu' o a sinistra abbassa
    case M_CIUCCIO: casa.ciuccioX = x; casa.ciuccioY = y; break;
    case M_DISEGNA: if (!disegno.empty() && punti < MAX_PUNTI) { auto &r = disegno.back(); const size_t n = r.size(); const int16_t a = sulX(x), b = sulY(y); if (hypotf(a - r[n - 2], b - r[n - 1]) > 3) { r.push_back(a); r.push_back(b); punti++; terra.segno(c, r, n - 2); } } break;
    default: break;
  }
}
static void vaiPiano(int v) { casa.piano = constrain(casa.piano + v, 0, max(0, int(d.piani.size()) - 1)); }
static void luce(int i) {                            // la finestra si accende solo quando la app conferma
  const Stanza *s = stanza(i); if (!s) return; for (auto &a : casa.attese) if (a.stanza == s->nome) return; if (s->luce < 0) return dritta("Qui niente luci", 316, 262); if (s->luce == 2) return dritta("Adesso non rispondono", 316, 262);
  const bool su = !s->luce; if (casa.vecchio || !manda("{\"t\":\"luce\",\"stanza\":" + citata(s->nome) + ",\"accesa\":" + (su ? "true}" : "false}"))) return scusa(); casa.attese.push_back({s->nome, su, S.t});
}
static void dettaglio(const Stanza &s) {             // tenendo premuta una stanza: che cosa si sa
  if (casa.vecchio) return frase(LOCALE, (s.nome + ": adesso non lo so.").c_str()); String p = s.nome + ": "; if (!isnan(s.gradi)) p += String(int(lroundf(s.gradi))) + " gradi, "; p += s.luce < 0 ? "niente luci" : s.luce == 2 ? "luci che non rispondono" : s.luce ? "luce accesa" : "luce spenta"; if (s.avviso.length()) p += ", " + s.avviso; frase(LOCALE, (p + ".").c_str());
}
static void via() { timer = ms() + MINUTI[carica.i] * 60000LL; carica.c = false; tieniTimer(); if (pagina == TEMPI) apri(RIPOSO); }
static void pulisci() { disegno.clear(); punti = 0; casa.vDisegno++; terra.pulisci(); }
static void spedisci(bool amico) {
  const String m = String("{\"t\":\"disegno\",\"dove\":\"") + (amico ? "amico" : "terrazza") + "\",\"tratti\":" + trattiJson(disegno) + "}";
  if (amico) { if (!manda(m)) return scusa(); casa.lancio = S.t; } else { quadro = disegno; casa.vQuadro++; manda(m); tieniQuadro(); } pulisci(); casa.colore = 0; sped = false; apri(RIPOSO);
}
/* a passi di dieci, sulla scheda, anche senza rete. La luce di notte si fa vedere per un attimo */
static void regola(int quale, bool su) {
  int &v = quale == 0 ? volume : quale == 1 ? luceG : luceN; const int fondo = quale == 1 ? 20 : quale == 2 ? 10 : 0; provaN = quale == 2 ? S.t + 2.5f : -9;
  if (!quale) muto = false; v = constrain(su ? v / 10 * 10 + 10 : (v + 9) / 10 * 10 - 10, fondo, 100); conserva(); if (!quale && !voceVa() && !radioVa()) blip(); Serial.printf("volume %d, luce %d, di notte %d\n", volume, luceG, luceN);
}
static void premi(Tasto q) {
  switch (q) {
    case T_MUSICA: return apri(MUSICA); case R_GIU: case R_SU: regolato = S.t; return regola(0, q == R_SU); case R_VAI: if (radioVa()) radioFerma(); else { if (muto) { muto = false; conserva(); } suonaRadio(); } return;
    case T_RETE: return apri(WIFI_); case T_CAMBIA: radioFerma(); return portaleApri();
    case T_IMPOSTA: return apri(IMPOSTA); case VOL_GIU: case VOL_SU: case LUCE_GIU: case LUCE_SU: case BUIO_GIU: case BUIO_SU: return regola((q - VOL_GIU) / 2, (q - VOL_GIU) % 2);
    case T_ETA: aspetto = !S.bimbo; conserva(); eta(aspetto); return; case T_VOCE: return cambiaVoce(); case T_PULS: pulsante = !pulsante; conserva(); return;
    case VISTO: apriA = false; voceFerma(); if (d.avviso && !d.avvisoVisto) { d.avvisoVisto = true; avvistato = d.avviso; dici("{\"t\":\"vista\",\"id\":" + String(avvistato) + "}"); } return;
    case T_FOTO: return apri(FOTO); case T_DISEGNO: case T_DISEGNO_: return apri(DISEGNO); case T_TIMER: case T_TIMER_: if (timer) { carica.c = carica.corre = true; carica.t = S.t; } else apri(TEMPI); return;
    case T_MINUTI: carica.c = true; carica.corre = false; carica.i = 4; carica.t = S.t; return; case MIN5: case MIN10: case MIN15: case MIN30: { static const uint8_t I[] = {4, 9, 11, 14}; carica.i = I[q - MIN5]; return via(); }      // quali dei MINUTI
    case VIA: return via(); case LASCIA: case TIENI: carica.c = false; return; case FERMA: timer = 0; carica.c = false; tieniTimer(); return; case COL0: case COL1: case COL2: casa.colore = q - COL0; return; case GOMMA: pulisci(); return;
    case FATTO: if (punti > 1 && d.sola) return spedisci(false); if (punti > 1) { sped = true; casa.vDisegno++; } else dritta("Prima disegna!", 316, 130); return; case APPENDI: case SPEDISCI: return spedisci(q == SPEDISCI);
    case PAUSA: case AVANTI: if (!manda(String("{\"t\":\"tocco\",\"cosa\":\"musica\",\"gesto\":\"") + (q == PAUSA ? "pausa\"}" : "avanti\"}"))) scusa(); return;
    case SI: case NO: if (!d.domanda) return; if (!manda("{\"t\":\"risposta\",\"id\":" + String(d.domanda) + ",\"si\":" + (q == SI ? "true}" : "false}"))) return scusa(); rispostaA = d.domanda; rispostaSi = q == SI; d.domanda = 0; return; default: return;
  }
}
static void tocca(Tasto q) {
  if (q) return premi(q);
  if (ascolta && g.cosa != CASSA) return ascoltaFerma();
  switch (g.cosa) {
    case BUIO: if (!d.radio.empty() && (radioVa() || g.chiaro)) apri(RADIO); return;      // di notte: se suona si apre subito, se no al secondo tocco
    case CANALE: canale = (canale + 1) % d.radio.size(); conserva(); if (radioVa()) suonaRadio(); return;
    case SEGNO_A: apriA = true; return; case ORA_: return apri(RIPOSO); case VAI: return apri(g.vai);
    case ALTRA_: if (!manda("{\"t\":\"tocco\",\"cosa\":\"musica\",\"gesto\":\"altra\"}")) scusa(); return;
    case CASSA: return toccaCassa(); case FINESTRA: return luce(g.finestra); case PIANO_GIU: return vaiPiano(-1); case PIANO_SU: return vaiPiano(1); case FOGLIO: if (partita) zitto(); else avanti(); return;
    case PUNTINA: if (puntata != casa.frase) { puntata = casa.frase; contento = S.t + 1.6f; suFoglio("ricorda"); } return; case TEMPO_SCADUTO: scade = -1; return;
    case LETTERA: if (d.bottiglia) { vistaB = d.bottiglia; dici("{\"t\":\"vista\",\"id\":" + String(vistaB) + "}"); d.bottiglia = 0; } casa.apriB = false; return; case BOTTIGLIA_: casa.apriB = true; return; case RITORNA: sped = false; return; case TIMER: carica.c = carica.corre = true; carica.t = S.t; return;
    case CIELO: return apri(SETTIMANA); case GIORNO: casa.giorno = g.giorno; return; case ARIA: soffia = S.t + .9f; return;
    case CIUCCIO: case ALESSIO: if (S.bimbo && S.t - S.tap < .45f) { cucu = S.t; S.tap = -9; scoperto = false; return; } S.tap = S.t; manda("{\"t\":\"tocco\",\"cosa\":\"alessio\",\"gesto\":\"tocco\"}"); return; default: return;
  }
}
static void scorri(int v) { if (S.scena == TEMPI || S.scena == IMPOSTA || S.scena == WIFI_) apri(ALTRO); else if (S.scena <= RADIO) { const auto f = fila(); const int n = f.size(); int i = std::find(f.begin(), f.end(), S.scena) - f.begin(); if (i == n) i = v > 0 ? 3 : 4; apri(f[(i + v + n) % n]); } else if (S.scena == PARLA) { if (partita) zitto(); if (v > 0) avanti(); else if (casa.pagina) { casa.pagina--; casa.lettere = 0; inizio = S.t; } } }
static void alza() {
  const Tasto q = casa.premuto; casa.premuto = NESSUNO; pulsGiu = false; if (!g.c) return; g.c = false; usa(); if (S.preso) { S.preso = false; S.caduta = S.t; Serial.println("lasciato"); } if (g.fatto || g.cosa == PULSANTE) return; const float dx = g.px - g.x, dy = g.py - g.y;
  switch (g.modo) {
    case FERMO: return tocca(q); case M_SOLE: antGiu = false; antFino = S.t + 1.8f; return; case M_CARICA: carica.t = S.t; return;
    case M_FOGLIO: { const float t = casa.tira; if (t < -55) { casa.volo = S.t; viaFoglio(); } else if (t > 70) { casa.strappo = S.t; casa.strappoY = t; casa.strappate = casa.pagine[casa.pagina]; suFoglio("basta"); viaFoglio(); } else terra.carta.x += t; casa.tira = 0; return; }
    case M_PIANO: { const float v = casa.tiraP; terra.piano.x += v; casa.tiraP = 0; if (fabsf(v) > .2f) vaiPiano(v > 0 ? 1 : -1); return; }
    case M_DISCO: if (!manda("{\"t\":\"musica_va\",\"secondi\":" + String(int(casa.brano)) + "}")) scusa(); return; case M_VOLUME: if (!manda("{\"t\":\"volume\",\"valore\":" + String(casa.volumeM) + "}")) scusa(); return;
    case M_CASSA: regolato = S.t; conserva(); if (!voceVa() && !radioVa()) blip(); Serial.printf("volume %d\n", volume); return;
    case M_CIUCCIO: { float a, b; bocca(a, b); if (!lontano(g.px, g.py, a, b, 44)) { casa.ciuccio = false; S.carezza = S.t + 1.2f; } else ciuccio = {false, S.t, 0}; return; }
    case M_SCORRI: if (fabsf(dx) > 50 && fabsf(dx) > fabsf(dy) * 1.3f) scorri(dx < 0 ? 1 : -1); return; default: return;
  }
}
void schedaDito(bool ora, int x, int y) {
  static bool era = false; S.dito = ora && S.scena != NOTTE; if (ora) { S.px = x; S.py = y; if (!era) g.chiaro = S.t - sveglia < 8; sveglia = S.t; if (era) muovi(x, y); else giu(x, y); } else if (era) alza(); era = ora;
}

/* ---- il microfono: parte tenendo premuto Alessio, finisce da solo quando smetti di parlare; un tocco lascia perdere */
static void iniziaAscolto(bool tasto = false) {
  if (!reteCollegata()) return scusa(); if (invia) return; chiudi(); if (!ascoltaInizia(tasto)) return dritta("Il microfono non va", 316, 292);
  ascolta = true; manda("{\"t\":\"tocco\",\"cosa\":\"alessio\",\"gesto\":\"lungo\"}");
}
static void passoAscolto() {
  if (ascolta) {
    casa.sente = ascoltaForza(); usa(); if (!reteCollegata()) ascoltaFerma(); const Ascolto a = ascoltaStato(); if (a == SENTE) return;
    ascolta = false; casa.sente = 0; ascoltaSpegni();
    if (a == FINITO && reteParlato(ascoltaDati(), ascoltaByte())) { invia = true; aspetta = S.t + 20; return; }
    ascoltaLibera(); if (a == NULLA) dritta("Non ho sentito niente", 316, 292); else if (a == FINITO || !reteCollegata()) scusa();
  }
  if (invia && reteInvio() != INVIA) { invia = false; ascoltaLibera(); if (reteInvio() == PERSO) { aspetta = -1; scusa(); } }
  if (aspetta > 0 && S.t > aspetta) { aspetta = -1; dritta("Nessuna risposta", 316, 292); }
}

/* ---- il tasto BOOT: va anche col dito altrove. Breve: silenzio, e la volta dopo torna l'audio; se suona solo il timer ferma quello. Tenuto: parlagli, e lasciando risponde */
static void tastoBreve() {
  if (ascolta) return ascoltaFerma(); if (S.t < scade) { scade = -1; if (!radioVa()) return; }
  toccaCassa(); dritta(muto ? "Muto" : "Audio acceso", 316, 292);
}
void schedaTasto(bool giu) {                         // la barra, BOOT o il pulsantone sullo schermo
  giu |= pulsGiu;
  static bool era = true, fatto = true; static float da = 0;      // se e' gia' giu' all'accensione non vale
  if (giu && !era) { da = S.t; fatto = false; }
  if (giu && !fatto && !ascolta && !d.sola && S.t - da > TASTO_LUNGO) { fatto = true; if (S.scena <= PARLA || S.scena == NOTTE) iniziaAscolto(true); }
  if (!giu && era) { if (!fatto) tastoBreve(); else if (ascolta) ascoltaFine(); fatto = true; }
  era = giu;
}

/* ---- le cose che si muovono da sole */
static void passoGesti(float dt) {
  if (solletico > S.t) S.tap = S.t - .36f; if (ant && !antGiu && S.t > antFino && (antOre -= dt * 16) <= 0) ant = false;
  if (casa.ciuccio && !ciuccio.mano) { ciuccio.v += 1100 * dt; casa.ciuccioY = min(300.f, casa.ciuccioY + ciuccio.v * dt); if (S.t - ciuccio.da > 20 || !S.bimbo) casa.ciuccio = false; }      // dopo 20 secondi se lo riprende da solo
  if (salvato && !timer && oraNota()) { const int64_t r = salvato - time(nullptr); if (r > 0 && r < 90 * 60) timer = ms() + r * 1000; else tieniTimer(); } if (timer && !salvato && oraNota()) tieniTimer();      // acceso da poco: si aspetta di sapere l'ora
  if (timer && ms() >= timer) { timer = 0; scade = S.t + 60; carica.c = false; casa.apriB = false; tieniTimer(); } static float suonata = -9; if (S.t < scade && S.t - suonata > 1.5f) { suonata = S.t; sveglietta(); }
  if (carica.c && ((!g.c && S.t - carica.t > 20) || (carica.corre && !timer))) carica.c = false;
  for (size_t i = 0; i < casa.attese.size(); i++) if (S.t - casa.attese[i].t > 4) { dritta(casa.attese[i].stanza + " non risponde", 316, 262); casa.attese.erase(casa.attese.begin() + i--); }
  if (casa.volumeM >= 0 && S.t - volMt > 1.5f && !g.c) casa.volumeM = -1;
  if (soffia > S.t && S.t > nbolla && casa.bolle.size() < 9) { float a, b; bocca(a, b); nbolla = S.t + .16f; const float u = random(1000) / 1000.f; casa.bolle.push_back({a + 8, b, 9 + u * 13, (u + .25f) * 110, u * 6, 0}); }
  for (size_t i = 0; i < casa.bolle.size(); i++) { Bolla &b = casa.bolle[i]; b.x += (b.vx + sinf(S.t * 2 + b.f) * 12) * dt; b.vx *= 1 - .5f * dt; b.y -= (16 + (22 - b.r)) * dt; if (S.scena != RIPOSO || b.y < -30 || b.x < -30 || b.x > 510) casa.bolle.erase(casa.bolle.begin() + i--); }
  while (!casa.scoppi.empty() && S.t - casa.scoppi[0].t > .22f) casa.scoppi.erase(casa.scoppi.begin());
  const float cu = S.t - cucu; S.coperto = cu < 1.1f; if (!scoperto && cu >= 1.1f) { scoperto = true; S.tap = S.t; dritta("Cucù!", al.x.x - 105, 90); }
  S.senza = casa.ciuccio; S.soffia = soffia > S.t; S.suona = S.scena == RADIO ? radioStato() == Radio::SUONA : d.suona; S.faccia = S.preso || S.scena == AVVISO ? SORPRESO : casa.ciuccio && !ciuccio.mano ? TRISTE : S.carezza > S.t || contento > S.t || S.scena == SUONA ? FELICE : S.soffia ? SORPRESO : umore;
  if (d.suona) { casa.giro = fmodf(casa.giro + dt * 3.4f, TWO_PI); if (!(g.c && g.modo == M_DISCO)) casa.brano = fmodf(casa.brano + dt, d.durata); }
}

static void parla() {                                // le lettere della pagina, e la bocca
  if (!taciuta && parlaForte() && voceDi() == casa.frase && !partita) {              // la voce e' annunciata: il foglio la aspetta, ma non per sempre
    casa.lettere = 0; if (S.t - inizio > .5f && vocePronta()) { voceParti(); partita = true; } else if (S.t - inizio > 8) { taciuta = true; inizio = S.t; } return;
  }
  if (partita && voceVa()) {                         // le parole escono insieme alla voce, e la bocca segue il suono
    int somma = 0; for (auto &p : casa.pagine) for (auto &r : p) somma += r.size() + 1; int n = min(1.f, voceA() * 1.04f) * somma, p = 0;
    for (; p + 1 < int(casa.pagine.size()); p++) { int q = 0; for (auto &r : casa.pagine[p]) q += r.size() + 1; if (n < q) break; n -= q; }
    casa.pagina = p; casa.lettere = n; S.parla = true; S.forza = voceForza(); return;
  }
  if (partita) { casa.pagina = casa.pagine.size() - 1; tuttaLaPagina(); partita = false; taciuta = true; }
  S.forza = -1; int tot = -1; for (auto &r : casa.pagine[casa.pagina]) tot += r.size() + 1;
  const float n = max(0.f, (S.t - inizio - (casa.pagina ? .15f : ATTESA)) * RITMO); casa.lettere = min(int(n), tot); S.parla = n > 0 && n < tot; if (g.c) { if (n > tot) inizio = S.t - (casa.pagina ? .15f : ATTESA) - tot / RITMO; }      // col dito sopra, il foglio non scappa
  else if (n > tot + RITMO * (casa.pagina + 1 < int(casa.pagine.size()) ? 2.2f : 4)) avanti();
}

void schedaPasso(float dt) {
  const time_t u = time(nullptr); tm l; int m = -1; if (oraFinta >= 0) m = (oraFinta + int((S.t - oraDa) / 60)) % 1440; else if (oraNota()) { localtime_r(&u, &l); m = l.tm_hour * 60 + l.tm_min; } minuti = m;
  static int detto = -1; const int vol = muto ? 0 : volume; if (vol != detto) { detto = vol; suonoVolume(vol); } if (voluta == 1 && S.t - chiesta > 4) { voluta = -1; if (!interruttore) scusa(); }      // la app non conferma: resta spenta
  static uint32_t visto = 0; static bool prima = true; casa.staccata = !reteCollegata(); if (!casa.staccata) visto = millis(); casa.vecchio = !saputo || (daMemoria ? !del || !oraNota() || llabs(int64_t(u) - del) > VECCHIO : casa.staccata && millis() - visto > VECCHIO * 1000u);      // dopo 3 ore non vale piu' niente; e neanche se non si sa che ore sono
  { const Festa f = casa.vecchio ? FERIALE : festa; if (f != S.festa) { S.festa = f; eta(S.bimbo); } casa.festa = f; }      // una festa vecchia non vale piu'
  if (casa.aereo) { float px, da; const float w = striscione(casa, px, da), x = -60 + (S.t - aereoDal) * 97; casa.aereo = x < LARGO + w + 60; casa.aereoX = roundf(x); casa.aereoY = 34 + roundf(sinf(S.t * 1.6f) * 4); }
  if (daMemoria) d.dal = oraNota() ? dalVero : String("?"); static uint32_t scrittoA = 0; if (daSalvare.length() && (radioStato() != Radio::SUONA || millis() - scrittoA > 3600000u) && !g.c && !partita && !ascolta && !invia && S.t - S.ts > 1.5f && S.t - usata > .5f) { ricordoScrivi(daSalvare.c_str()); daSalvare = String(); scrittoA = millis(); }      // scrivere ferma la radio per un attimo: mentre suona, al massimo una volta all'ora
  if (casa.staccata) { d.pensa = false; if (!invia) aspetta = -1; if (!prima) for (auto &a : casa.attese) a.t = min(a.t, S.t - 3.5f); } prima = casa.staccata;
  if (g.c && !g.fatto && g.modo == FERMO && S.t - g.t > LUNGA) { if (g.cosa == FINESTRA) { g.fatto = true; if (auto *s = stanza(g.finestra)) dettaglio(*s); } else if (g.su && !d.sola && (S.scena <= PARLA || S.scena == NOTTE)) { g.fatto = true; iniziaAscolto(); } }
  const bool allarme = d.avviso && (!d.avvisoVisto || apriA); if (allarme && ascolta) ascoltaFerma();      // il microfono non resta acceso dietro al cartello
  passoAscolto();
  { static bool proposta = false; if (reteNuova() && !proposta) { proposta = true; apri(WIFI_); portaleApri(); } }      // mai collegata: lo chiede da sola
  if (portale() != Portale::SPENTO) { if (pagina == WIFI_) usa(); else portaleChiudi(); }      // uscendo dalla pagina la rete di Alessio si spegne
  passoGesti(dt); if (S.t - usata > (pagina == DISEGNO ? 90 : TORNA) && !g.c) pagina = RIPOSO;
  const bool b = buio(), loc = casa.frase == LOCALE, disegna = pagina == DISEGNO && (g.c || S.t - usata < 20) && !loc;      // mentre disegni non ti interrompe
  const Scena s = allarme ? AVVISO : S.t < scade ? SUONA : ascolta ? ASCOLTA : carica.c ? CARICA : casa.apriB && d.bottiglia ? BOTTIGLIA : ant && pagina == RIPOSO && !b ? ORE : d.pensa || aspetta > 0 ? PENSA : disegna ? sped ? SPEDIRE : DISEGNO : casa.frase && (!b || loc) ? PARLA : d.domanda && !b ? DOMANDA : b && pagina != RADIO && pagina != WIFI_ ? NOTTE : pagina == DISEGNO && sped ? SPEDIRE : pagina;
  S.segue = casa.aereo && s == RIPOSO && casa.aereoX < LARGO + 40; S.ax = casa.aereoX; S.ay = casa.aereoY;
  if (s != S.scena) { if (partita) zitto(); S.scena = s; S.ts = S.t; if (s == PARLA) { casa.pagina = casa.lettere = 0; inizio = S.t; } if (s <= RADIO) usa(); }
  casa.barra = inBarra(s) || (s == RIPOSO && S.t < barraFino); casa.scena = s; casa.notte = s == NOTTE; casa.locale = loc; casa.puntata = casa.frase && puntata == casa.frase; casa.voce = parlaForte(); casa.volume = volume; casa.muto = muto; casa.pulsante = pulsante; casa.pulsGiu = pulsGiu; casa.canale = canale; casa.luceG = luceG; casa.luceN = luceN; casa.bimbo = S.bimbo; casa.radio = int(radioStato()); casa.radioVol = S.t - regolato < 1.2f ? volume : -1; casa.mostra = s != IMPOSTA && s != RADIO && S.t - regolato < 1.2f ? volume : -1;
  casa.carica = carica.c ? carica.i : -1; casa.corre = carica.corre; casa.timer = timer ? max<int64_t>(0, (timer - ms() + 999) / 1000) : -1; casa.vuoto = !punti; casa.ore = ant ? antOre : 0;
  casa.segnoA = d.avviso && d.avvisoVisto && !casa.vecchio && (s == RIPOSO || s == NOTTE);
  S.parla = false; if (s == PARLA) parla();
  else if (s == AVVISO) { if (parlaForte() && !d.avvisoVisto && voceDi() == d.avviso && avvisoDetto != d.avviso && vocePronta()) { voceParti(); avvisoDetto = d.avviso; } S.parla = voceVa(); S.forza = S.parla ? voceForza() : -1; }
  // che cosa si vede: adesso, o le ore dopo
  casa.fra = ant ? lroundf(antOre) : 0; char t[8]; if (m < 0) strcpy(t, "--:--"); else { casa.minuti = m; snprintf(t, sizeof t, "%d:%02d", m / 60, m % 60); }
  casa.cieloV = casa.vecchio && saputo ? NUVOLE : casa.cielo; casa.gradiV = casa.vecchio && saputo ? String("?") : casa.gradi;
  if (s == ORE && casa.fra && previsioni()) { const int i = giorniDa(d.dal) * 24 + m / 60 + casa.fra, h = (m / 60 + casa.fra) % 24; casa.minuti = h * 60; snprintf(t, sizeof t, "%d:00", h); casa.gradiV = String(int(d.gradiOre[i])); switch (d.ore[i]) { case 's': casa.cieloV = SOLE; break; case 'p': casa.cieloV = PIOGGIA; break; case 't': casa.cieloV = TEMPORALE; break; case 'g': casa.cieloV = NEVE; break; default: casa.cieloV = NUVOLE; } }
  casa.ora = t; { const size_t q = giorniDa(d.dal); if (q + casa.giorno >= d.settimana.size()) casa.giorno = 0; casa.righeG.clear(); if (q + casa.giorno < d.settimana.size()) casa.righeG = dettaglioGiorno(d.settimana[q + casa.giorno], casa.giorno); }
  static float luce = 1; const bool bassa = S.t < provaN || (b && !(s == NOTTE && S.t - sveglia <= 8)); const float meta = s == AVVISO ? 1 : (bassa ? luceN : luceG) / 100.f; luce += (meta - luce) * .12f; ledcWrite(7, luce > .99f ? 1023 : int(luce * 1023));
}
bool schedaFerma() { return S.scena == RIPOSO && !g.c && S.t - S.ts > 1.5f && S.t - usata > .5f; }

void schedaComando(char q) {
  switch (q) { case 'b': eta(!S.bimbo); break; case 't': S.tap = S.t; break; case 'a': if (partita) zitto(); else avanti(); break; case 'z': toccaCassa(); break; case 'v': cambiaVoce(); break; case '+': case '-': muto = false; volume = constrain(volume + (q == '+' ? 10 : -10), 0, 100); regolato = S.t; conserva(); if (!radioVa()) blip(); break;
    case 'w': apri(WIFI_); break;
    case 'n': case 'N': reteProva(q == 'n'); Serial.println(q == 'n' ? "rete: spenta per prova" : "rete: riaccesa"); break;
    case 'q': { quadro.clear(); casa.vQuadro++; Preferences p; p.begin("cose", false); if (p.isKey("quadro")) p.remove("quadro"); p.end(); break; }      // toglie il disegno appeso
    case '0': case '1': case '2': case '3': case '4': case '5': case '6': case '7': case '8': case '9': apri(Scena(q - '0')); break; }
}
