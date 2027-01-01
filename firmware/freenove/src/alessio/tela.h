// Una "canvas" ridotta all'osso: curve piene e tratti col bordo morbido, direttamente coi pixel girati del pannello.
#pragma once
#include <Arduino.h>

struct Matrice { float a, b, c, d, e, f; };
struct Via {                                        // un disegno: uno o piu' contorni, sempre chiusi quando si riempie
  static constexpr int MAX = 420;
  float x[MAX], y[MAX]; int n = 0, da[14], sotto = 0;
  float passi = 1;                                  // ingrandimento: quante spezzate servono
  Via &vuota(float k) { n = sotto = 0; passi = k; return *this; }
  void muovi(float X, float Y) { if (sotto < 14) da[sotto++] = n; metti(X, Y); }
  void linea(float X, float Y) { if (!sotto) muovi(X, Y); else metti(X, Y); }
  void quad(float cx, float cy, float X, float Y);
  void curva(float ax, float ay, float bx, float by, float X, float Y);
  void ellisse(float cx, float cy, float rx, float ry, float rot = 0, float a0 = 0, float a1 = TWO_PI, bool nuovo = true);
  void rettangolo(float X, float Y, float w, float h) { muovi(X, Y); metti(X + w, Y); metti(X + w, Y + h); metti(X, Y + h); }
  void tondo(float X, float Y, float w, float h, float r);
private:
  void metti(float X, float Y) { if (n < MAX) { x[n] = X; y[n++] = Y; } }
};

struct Pezzo { uint16_t *col = nullptr; uint8_t *alfa = nullptr; int w = 0, h = 0, byte = 0; uint32_t usato = 0; };   // gia' disegnato, in PSRAM

class Tela {
public:
  bool accendi();
  // si disegna su un riquadro dello schermo: righe r0.. (x) e colonne c0.. (319 - y) del pannello
  void schermo(uint16_t *dove, int r0, int c0, int righe, int colonne);
  void salva() { if (ns < 12) pila[ns++] = s; }
  void torna() { if (ns) s = pila[--ns]; }
  void sposta(float x, float y) { s.m.e += s.m.a * x + s.m.c * y; s.m.f += s.m.b * x + s.m.d * y; }
  void scala(float x, float y) { s.m.a *= x; s.m.b *= x; s.m.c *= y; s.m.d *= y; }
  void gira(float r);
  void intero() { s.m.e = roundf(s.m.e); s.m.f = roundf(s.m.f); }   // viso e pezzi pronti sullo stesso pixel
  float ingrandimento() const { return sqrtf(fabsf(s.m.a * s.m.d - s.m.b * s.m.c)); }
  void limita(float x0, float y0, float x1, float y1);               // da qui in poi si disegna solo in questo rettangolo; fino a libera()
  void libera1();                                                   // butta il pezzo che non si usa da piu' tempo
  void posto(size_t b);                                             // fa posto a b byte di fila nella memoria grande
  void libera() { lc0 = lr0 = 0; lc1 = w; lr1 = h; }
  void immagine(const uint16_t *d, int larga, int alta, float x, float y, int salta = -1);      // gia' girata come il pannello; `salta` = colore che non si copia
  Via &altra() { static Via v[4]; static int i = 0; return v[i++ & 3].vuota(1); }      // quando `via` e' occupata: quattro a rotazione, 3,4 KB l'una di memoria interna
  Via &via() { return v.vuota(ingrandimento()); }
  void alfa(float a) { s.al = a; }
  int buio = 0;                                     // 0-6: di notte i colori di Alessio si spengono
  void riempi(const Via &p, uint32_t col);
  void tratto(const Via &p, float largo, uint32_t col);             // punte e angoli tondi
  void ritaglia(const Via &p);
  void volume(const Via &p, uint32_t col, uint32_t ombra, float dx = -4, float dy = -3);
  template <class F> void pezzo(uint32_t chiave, float w, float h, F disegna) {
    Pezzo *p = cerca(chiave); float k = ingrandimento();
    if (!p) { if (!(p = comincia(chiave, w * k, h * k))) return; scala(k, k); disegna(); finisci(p); }
    incolla(*p);
  }
  int c0, c1, r0, r1;                               // quel che e' stato toccato davvero, in coordinate del riquadro
  void azzera() { c0 = r0 = 9999; c1 = r1 = -1; }
  uint32_t nuovi = 0, byte = 0;
private:
  struct Stato { Matrice m; float al; bool taglio; } s, pila[12]; int ns = 0;
  uint16_t *p16; uint32_t *p32; int w, h;           // p32: pezzo in lavorazione, premoltiplicato
  int lc0 = 0, lc1 = 0, lr0 = 0, lr1 = 0, fl[4];
  Via v, bordo; uint8_t *maschera; int mc0, mc1, mr0, mr1;
  struct Lato { float x0, y0, x1, y1, verso; } *lati; float *conto; uint16_t *vivi;
  template <class F> void copri(const Via &p, F riga);
  void incolla(const Pezzo &p);
  Pezzo *cerca(uint32_t chiave); Pezzo *comincia(uint32_t chiave, float pw, float ph); void finisci(Pezzo *p);
  struct Voce { uint32_t chiave; Pezzo p; } voci[400]; int nv = 0; uint32_t orologio = 0; uint32_t *lavoro;
  Stato fuori; uint16_t *f16; int fw, fh, fns, fb[4];
};
