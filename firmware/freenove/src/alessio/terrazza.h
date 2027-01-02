// La terrazza: cielo e mare secondo l'ora, il tempo appeso al filo, l'ora in piedi sul muretto, il foglio con la frase
// (terrazza.cpp); le altre pagine e quello che si muove col dito (pagine.cpp).
// Stesse misure e colori di simulatore/web/scena.js e giochi.js: se cambia la', va cambiato anche qui.
#pragma once
#include "alessio.h"
#include "dati.h"
#include "disegno.h"
#include "rete.h"

enum Tasto { NESSUNO, SI, NO, PAUSA, AVANTI, VIA, TIENI, APPENDI, LASCIA, FERMA, SPEDISCI, COL0, COL1, COL2, GOMMA, FATTO, VISTO, T_FOTO, T_DISEGNO, T_TIMER, MIN5, MIN10, MIN15, MIN30, T_MINUTI, T_IMPOSTA, VOL_GIU, VOL_SU, LUCE_GIU, LUCE_SU, BUIO_GIU, BUIO_SU, T_ETA, T_VOCE, T_TIMER_, T_MUSICA, R_GIU, R_SU, R_VAI, T_RETE, T_CAMBIA, T_DISEGNO_, T_PULS };      // T_TIMER_: piu' stretto, quando accanto c'e' la musica; T_DISEGNO_: piu' largo, quando le foto non ci sono
Riq tastoDove(Tasto t);
Riq finestraDove(int i, int n);                      // la stanza i di n, sulla facciata
static constexpr int FOGLIO_X = 160, FOGLIO_Y = 15, FOGLIO_W = 312, FOGLIO_H = 222;      // dove si disegna
static constexpr int PULS_X = 428, PULS_Y = 114, PULS_R = 40;      // il pulsantone: la barra in alto, sullo schermo, nel cielo a destra dell'ora
static constexpr int SEGNO_X = 444, SEGNO_Y = 38;      // il «!» di un avviso gia' visto che dura ancora
// le icone sul pavimento: l'ora (torna a riposo), quattro pagine e la voce. A riposo compaiono al primo tocco
inline bool inBarra(Scena s) { return s >= SETTIMANA && s <= RADIO && s != DISEGNO; }
static constexpr int BARRA_Y = 258; constexpr int iconaX(int i) { return 266 + i * 47; }
inline int cassaX(Scena s) { return s == RIPOSO || s == NOTTE || inBarra(s) ? iconaX(4) : 160; }      // l'altoparlante: ultimo della fila, o accanto all'ora dove la fila non c'e'
extern const uint8_t MINUTI[19];
String durata(int secondi);
void icona24(Tela &c, const uint8_t *d, size_t quanti, float k, uint32_t col);      // una di icone.h, col centro in 0,0

struct Attesa { String stanza; bool accesa; float t; };
struct Bolla { float x, y, r, vx, f, t; };
struct Casa {                                        // quel che si mostra: tutto qui
  const Dati *d = nullptr; Scena scena = RIPOSO;
  String ora = "--:--", gradi = "–"; int minuti = 720; Cielo cielo = NUVOLE, cieloV = NUVOLE; String gradiV = "–"; bool staccata = true, notte = false, vecchio = true;
  bool voce = false; int volume = 40, mostra = -1, luceG = 100, luceN = 50; bool bimbo = false;   // l'altoparlante; il numero grande mentre si regola, -1 = no
  uint32_t frase = 0; bool locale = false, puntata = false; std::vector<std::vector<Testo>> pagine; int pagina = 0, lettere = 0; float tira = 0;      // 0 = nessuna frase
  int piano = 0; float tiraP = 0; std::vector<Attesa> attese; Tasto premuto = NESSUNO; bool barra = false;      // barra: le quattro icone si vedono
  int carica = -1, timer = -1; bool corre = false;   // quale dei MINUTI, secondi che mancano
  float ore = 0; int fra = 0;                        // il sole trascinato
  int giorno = 0; std::vector<String> righeG;        // previsioni: il giorno scelto e il suo foglio
  float giro = 0, brano = 0; int volumeM = -1;
  bool pulsante = false, pulsGiu = false;            // il pulsantone: se lo si vuole, e se e' premuto
  int canale = 0; bool muto = false;                 // quale radio; muto = tutta la scheda, la voce e' un'altra cosa
  int radio = 0, radioVol = -1;                      // 0 ferma, 1 si collega, 2 suona, 3 non risponde; il volume mentre si regola, -1 = no
  const Tratti *disegno = nullptr, *quadro = nullptr; int vDisegno = 0, vQuadro = 0, colore = 0; bool vuoto = true; float lancio = -9;
  bool apriB = false; float volo = -9, strappo = -9, strappoY = 0; std::vector<Testo> strappate;
  bool segnoA = false; String dritta; float drittaX = 0, drittaY = 0, drittaT = -9;
  Festa festa = FERIALE; bool aereo = false; float aereoX = 0, aereoY = 0; Testo aereoDa, aereoA;      // lo striscione: da dove a dove
  float sente = 0;                                 // quanto e' forte la voce che arriva al microfono
  bool ciuccio = false; float ciuccioX = 0, ciuccioY = 0; std::vector<Bolla> bolle, scoppi;
};

float striscione(const Casa &k, float &misura, float &da);      // quanto e' lungo lo striscione dell'aereo, e quanto e' largo il primo nome
class Terrazza {
public:
  bool accendi();
  void prepara(Tela &c);                             // foglio e cifre piccole: pronti prima che serva
  bool anticipa(Tela &c, int i);                     // un pezzo delle altre pagine, mentre non succede niente; false = finiti
  void passo(const Casa &k, Stato &S, float dt);     // muove tutto e segna i pezzi di schermo cambiati
  void aggiorna(Tela &c, uint16_t *lavoro, int posti);      // li ridisegna in `fondo`
  void davanti(Tela &c);                             // ciuccio e bolle: anche sopra Alessio
  void arrivata(const Immagine &i);                  // foto o copertina: due per uso, quella mostrata e la nuova; i loghi, uno per radio
  void segno(Tela &c, const std::vector<int16_t> &t, size_t da); void pulisci();      // il foglio da disegno: si aggiunge solo l'ultimo pezzo di linea
  bool suOra(float x, float y) const { return k.scena == DISEGNO ? x < 156 && y < 62 : inBarra(k.scena) && (T > 60 ? fabsf(x - cx.x) < 150 && y > 160 && y <= BARRA_Y : x > 136 && x <= 242 && y > BARRA_Y); }      // l'ora piccola riporta a riposo
  uint16_t *fondo = nullptr;                         // tutto meno Alessio, 320x480 come il pannello
  Riq cambiati[20]; int n = 0; float sinistra = 100; Molla carta, piano;
private:
  enum { PANNI, CASE, DISCO, FOTOG, DOM, EXTRA, DIS, QUANTE };
  void cielo(Tela &c); void strati(Tela &c, const Riq &r); void sporca(Riq r); void segna(int quale, uint32_t firma, const Riq &r); void segnaPagine(); void pagine(Tela &c, const Riq &r);
  void appeso(Tela &c); void cifre(Tela &c); void foglio(Tela &c, const Riq &r); void pioggia(Tela &c); void barra(Tela &c, const Riq &r);
  void appesa(Tela &c, float y, int alta); void panni(Tela &c, const Riq &r); void casa(Tela &c); void unPiano(Tela &c, int quale); void facciata(Tela &c); void musica(Tela &c, const Riq &r); void foto(Tela &c); void domanda(Tela &c); void extra(Tela &c); void disegnare(Tela &c, const Riq &r);
  void festa(Tela &c); void aereo(Tela &c); void sotto(Tela &c, const Riq &r); void sopra(Tela &c, const Riq &r); void tasto(Tela &c, Tasto t, const char *testo, uint32_t col); void paginaMusica(Tela &c); void paginaRadio(Tela &c); void paginaRete(Tela &c);
  const Immagine *trova(uint32_t id, bool foto); const Immagine *logo() const; float y(int q) const { return roundf(pag[q].x); }
  uint16_t *dietro = nullptr, *cieli[3] = {}, *carta16 = nullptr; uint32_t firme[3] = {}, usati[3] = {}, giri = 0;
  Casa k; Testo ora; Molla cx, cy, fs, gap, nuvola, sole, fila, pag[QUANTE]; float t = 0, T = 126; bool pronto = false, rifai = true; int pensa = 0; uint32_t firmaCielo = 0; Scena ultimaE = CARICA; Riq segnato = {};
  Immagine foto_[2], cop_[2], logo_[4]; int panno[7] = {}; int giorni = 0;
  struct { uint32_t firma; Riq r; } strato[64] = {}; Riq rOra, rFoglio;
};
