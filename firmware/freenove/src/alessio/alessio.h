#pragma once
#include "tela.h"

struct Molla { float x = 0, v = 0, a = 0, k = 120, d = 14; void passo(float dt) { v += ((a - x) * k - v * d) * dt; x += v * dt; } };

enum Scena { RIPOSO, SETTIMANA, CASA, MUSICA, ALTRO, FOTO, DISEGNO, TEMPI, IMPOSTA, WIFI_, RADIO, PARLA, PENSA, ASCOLTA, DOMANDA, ORE, CARICA, SUONA, BOTTIGLIA, SPEDIRE, NOTTE, AVVISO };      // fino a RADIO sono le pagine; TEMPI, IMPOSTA e WIFI_ si aprono solo da ALTRO, RADIO ha la sua icona; con la radio, MUSICA c'e' solo mentre suona la casa
inline bool diMusica(Scena s) { return s == MUSICA || s == RADIO; }
enum Festa { FERIALE, NATALE, COMPLEANNO, HALLOWEEN };
enum Faccia { ALLEGRO, FELICE, STANCO, TRISTE, SORPRESO };
struct Stato {                                      // quel che succede alla scheda
  Scena scena = RIPOSO; float ts = 0, colonna = 290; float forza = -1; bool parla = false;      // da quando, dove sono i due punti dell'ora, se la bocca va e quanto e' forte la voce (-1 = non c'e')
  float t = 0, tap = -9, chiusi = 0, batti = -9, prossimo = 2, caduta = -9, bocca = 0;
  bool bimbo = false, dito = false, preso = false; float dx = 0, dy = 0, px = 0, py = 0;
  Faccia faccia = ALLEGRO; bool suona = false, coperto = false, senza = false, soffia = false; float carezza = -1; Festa festa = FERIALE; bool segue = false; float ax = 0, ay = 0;      // segue: guarda l'aereo in ax, ay
       // musica, cucu', ciuccio tolto, bolle, fino a quando e' accarezzato
};

class Alessio {                                     // simulatore/web/alessio.js
public:
  void passo(Stato &S, float dt);
  void disegna(Tela &c, const Stato &S);
  void prepara(Tela &c, bool bimbo, float k, Festa festa, int uno = -1);       // busto e testa in tutte le pose comuni: fatti prima, non a meta' di un movimento
  static float misura(bool bimbo, Scena s, Festa festa); static void ciuccio(Tela &c, float x, float y, float s);
  Molla x, y, s, su, ride, salto, nota, penzola, lx, ly, rx, ry, ex, ey;
  bool pronto = false;
private:
  void dorme(Tela &c, const Stato &S); void busto(Tela &c, const Stato &S, int respiro); void gambe(Tela &c, const Stato &S); void braccio(Tela &c, float sx, float sy, float hx, float hy, uint32_t col, uint32_t om, bool punta = false);
  void testa(Tela &c, const Stato &S, float rot); void cappello(Tela &c, const Stato &S);
  float scalcia(const Stato &S, int l) { return penzola.x + (S.preso ? sinf(S.t * 14 + l * 1.6f) * 6 : 0); }
};
