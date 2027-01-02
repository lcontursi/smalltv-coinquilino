// Quello che manda la app (lo `stato` di simulatore/PROTOCOLLO.md), gia' controllato e pronto da disegnare.
#pragma once
#include "scritte.h"

enum Cielo { SOLE, NUVOLE, PIOGGIA, TEMPORALE, NEVE };
using Tratti = std::vector<std::vector<int16_t>>;    // [colore, x, y, x, y, ...], sul foglio 312x222
struct Stanza { String nome, avviso; float gradi = NAN; int luce = -1; };      // NAN = niente termometro, -1 = niente luci, 2 = non rispondono
struct Piano { String nome; int da, n; };            // n = 0: il riassunto di tutta la casa
struct Giorno { int mx, mn; Cielo cielo; int acqua = -1, vento = -1, alba = -1, tramonto = -1; };      // -1 = non si sa
struct Dati {
  String dal, ore; std::vector<Giorno> settimana; std::vector<int8_t> gradiOre;
  std::vector<String> persone, guasti, fuori; std::vector<Stanza> stanze; std::vector<Piano> piani; uint32_t firmaCasa = 1;
  bool suona = false; String titolo, artista, dove; int durata = 1, volume = 0, altre = 0;      // dove = in quali stanze; altre = altre musiche in casa
  uint32_t copertina = 0, foto = 0;
  uint32_t avviso = 0; bool avvisoVisto = false; std::vector<Testo> righeA; int pxA = 36; String doveA; uint32_t firmaA = 1;      // gas, acqua...: 0 = niente
  uint32_t domanda = 0; std::vector<Testo> righeD;
  uint32_t bottiglia = 0; String da, testoB; Tratti trattiB;
  std::vector<std::pair<String, String>> radio;      // nome e indirizzo; vuoto = non c'e'
  uint32_t logo[4] = {};                             // i loro loghi; 0 = si scrive il nome
  bool pensa = false, sola = false;                  // sola: niente casa dietro, solo internet
};
struct cJSON;
void datiLeggi(Dati &d, const cJSON *j);
Cielo cieloDa(const char *nome);
int giorniDa(const String &data);                    // quanti giorni fa era AAAA-MM-GG; 0 se non si sa che giorno e'; "?" = 99, cioe' nessun giorno
String nomeGiorno(int fra);
std::vector<String> dettaglioGiorno(const Giorno &g, int fra);      // le righe del foglio sotto i giorni; vuoto = niente da dire
bool trattiBuoni(const Tratti &t);
String trattiJson(const Tratti &t);
