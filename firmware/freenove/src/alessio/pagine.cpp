// Le pagine oltre a quella di riposo (previsioni, casa, musica, foto, disegno) e quello che si vede usando il dito.
#include "terrazza.h"
#include "icone.h"
#include <functional>
#include "../comune/schermo.h"

const uint8_t MINUTI[19] = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 15, 20, 25, 30, 40, 45, 60, 90};
static constexpr uint32_t ACQUA = 0x2C7E93;
static float lerp(float a, float b, float u) { return a + (b - a) * u; }
static Testo T_(const String &s) { return testoDa(s.c_str()); }

Riq tastoDove(Tasto q) {
  if (q == T_PULS) return {170, 192, 462, 230}; if (q == T_DISEGNO_) return {170, 24, 462, 86}; if (q == T_RETE) return {372, 164, 462, 226}; if (q == T_CAMBIA) return {170, 164, 462, 226}; if (q == T_IMPOSTA) return {170, 164, 364, 226};
  if (q >= R_GIU) return q == R_GIU ? Riq{170, 142, 240, 226} : q == R_SU ? Riq{392, 142, 462, 226} : Riq{248, 142, 384, 226}; if (q >= T_TIMER_) { const int x = q == T_TIMER_ ? 170 : 320; return {x, 94, x + 142, 156}; }
  if (q == PAUSA) return {396, 24, 462, 90}; if (q == AVANTI) return {396, 98, 462, 164};
  if (q == VISTO) return {162, 178, 470, 246}; if (q == T_FOTO || q == T_DISEGNO) { const int x = q == T_FOTO ? 170 : 320; return {x, 24, x + 142, 86}; } if (q == T_TIMER) return {170, 94, 462, 156}; if (q == T_MINUTI) return {170, 164, 462, 226};
  if (q >= T_ETA) { const int x = q == T_ETA ? 170 : 320; return {x, 149, x + 142, 187}; } if (q >= VOL_GIU) { const int i = q - VOL_GIU, x = i % 2 ? 394 : 170, y = 20 + i / 2 * 43; return {x, y, x + 68, y + 39}; }
  if (q >= MIN5) { const int i = q - MIN5, x = 170 + i % 2 * 150, y = 24 + i / 2 * 70; return {x, y, x + 142, y + 62}; }
  if (q >= COL0) { const int x = 164 + (q - COL0) * 62; return {x, 256, x + 58, 314}; }
  return q == SI || q == VIA || q == TIENI || q == APPENDI ? Riq{162, 178, 310, 246} : Riq{322, 178, 470, 246};
}
Riq finestraDove(int i, int n) { const int x = 170 + i % 2 * 150, p = n < 5 ? 95 : 62, y = 26 + i / 2 * p; return {x, y, x + 142, y + (n < 5 ? 87 : 56)}; }      // con quattro stanze o meno sono piu' alte
String durata(int s) { char b[16]; if (s >= 3600) snprintf(b, sizeof b, "%d:%02d:%02d", s / 3600, s / 60 % 60, s % 60); else snprintf(b, sizeof b, "%d:%02d", s / 60, s % 60); return b; }

static void segni(Tela &c, const std::vector<int16_t> &r, size_t da, float largo) {      // a pezzetti: una linea lunga non sta in una Via sola
  if (r.size() < 3) return; Via &p = c.via(); size_t i = max<size_t>(1, da); int n = 0; p.muovi(r[i], r[i + 1]); if (i + 2 >= r.size()) p.linea(r[i] + .1f, r[i + 1]);
  for (i += 2; i + 1 < r.size(); i += 2) { p.linea(r[i], r[i + 1]); if (++n == 12 && i + 2 < r.size()) { c.tratto(p, largo, COLORI[r[0]]); p.vuota(c.ingrandimento()); p.muovi(r[i], r[i + 1]); n = 0; } }
  c.tratto(p, largo, COLORI[r[0]]);
}
static void tratti(Tela &c, const Tratti &t, float largo) { for (auto &r : t) segni(c, r, 1, largo); }

/* un cartellino con una scritta: x, y del centro */
static void pillola(Tela &c, const String &s, float x, float y, int px = 26, uint32_t col = CARTA, uint32_t ink = INK, int minimo = 0) {
  const Testo q = T_(s); const float w = max<float>(minimo, ceilf(scrittaLarga(q, false, px) / 2) * 2 + 28), h = px + 16; x = roundf(constrain(x, w / 2 + 6, LARGO - w / 2 - 8));
  Via &p = c.altra(); p.vuota(1); p.tondo(x - w / 2, y - h / 2, w, h, 9); conOmbra(c, p, col, 3); scrivi(c, q, false, px, x, roundf(y) + px * .36f, ink, .5f);
}
static void bottiglia(Tela &c, float x, float y, float rot, float k) {
  c.salva(); c.sposta(x, y); c.gira(rot); c.scala(k, k); Via &p = c.altra(); p.vuota(k); p.tondo(-34, -15, 52, 30, 12); conOmbra(c, p, 0x8FD0B4, 3); p.vuota(k); p.tondo(14, -7, 22, 14, 3); c.riempi(p, 0x8FD0B4);
  tondino(c, -24, -8, 32, 16, 4, CARTA); retto(c, -10, -8, 4, 16, ROSSO); tondino(c, 33, -6, 9, 12, 2, 0xA9713F); Via &v = c.via(); v.muovi(-24, -11); v.linea(2, -11); c.tratto(v, 3, 0xD8F3E6); c.torna();
}
static void spillo(Tela &c, float x, float y, float k) {
  c.salva(); c.sposta(x, y); c.scala(k, k); Via &v = c.via(); v.muovi(0, 6); v.linea(-7, 24); c.tratto(v, 4, 0xDDE3EA); Via &p = c.altra(); p.vuota(k); p.ellisse(1, 5, 16, 7, .25f); conOmbra(c, p, 0xA82424, 2);
  p.vuota(k); p.tondo(-7, -17, 17, 22, 5); conOmbra(c, p, ROSSO, 1); p.vuota(k); p.ellisse(3, -17, 14, 7, .2f); conOmbra(c, p, 0xF0705E, 1); c.torna();
}
static void icona(Tela &c, Cielo t, float X, float Y, float r, uint32_t c1, uint32_t c2) {
  c.salva(); c.sposta(X, Y);
  if (t == SOLE) { Via &v = c.via(); for (int i = 0; i < 8; i++) { const float a = i * TWO_PI / 8; v.muovi(cosf(a) * r * .78f, sinf(a) * r * .78f); v.linea(cosf(a) * r * 1.05f, sinf(a) * r * 1.05f); } c.tratto(v, r * .2f, c1); tondo(c, 0, 0, r * .55f, c1); c.torna(); return; }
  const float g = t == NUVOLE ? 0 : -r * .22f; tondo(c, -r * .45f, g + r * .15f, r * .38f, c2); tondo(c, r * .05f, g - r * .12f, r * .52f, c2); tondo(c, r * .55f, g + r * .17f, r * .36f, c2); retto(c, -r * .45f, g + r * .1f, r, r * .43f, c2);
  if (t == PIOGGIA) { Via &v = c.via(); for (float i : {-.5f, 0.f, .5f}) { v.muovi(i * r + r * .08f, r * .56f); v.linea(i * r - r * .08f, r * .98f); } c.tratto(v, r * .19f, c1); }
  if (t == NEVE) for (float i : {-.5f, 0.f, .5f}) retto(c, i * r - 1.5f, r * (.6f + fabsf(i) * .5f), 3, 3, c1);
  if (t == TEMPORALE) forma(c, {{r * .15f, r * .35f}, {-r * .25f, r * .8f}, {r * .02f, r * .78f}, {-r * .12f, r * 1.15f}, {r * .32f, r * .66f}, {r * .05f, r * .67f}}, c1);
  c.torna();
}
void Terrazza::tasto(Tela &c, Tasto q, const char *testo, uint32_t col) {
  const Riq b = tastoDove(q); const bool giu = k.premuto == q; const float w = b.x1 - b.x0, h = b.y1 - b.y0;
  c.salva(); c.sposta(b.x0 + w / 2, b.y0 + h / 2 + (giu ? 3 : 0)); c.pezzo(chiaveDa(firma({int(firmaT(testo, 7 + giu + (col << 1))), int(w), int(h)})), w + 12, h + 12, [&] {
    Via &p = c.altra(); p.vuota(1); p.tondo(-w / 2, -h / 2, w, h, 16); conOmbra(c, p, giu ? mix(col, INK, .25f) : col, giu ? 1 : 4); const uint32_t B = 0xFFFFFF; Via &v = c.via();
    if (q == R_VAI) c.scala(1.5f, 1.5f);
    if (q == FATTO) { v.muovi(-14, 1); v.linea(-4, 11); v.linea(15, -11); c.tratto(v, 7, B); } else if (q == GOMMA) { v.muovi(-11, -11); v.linea(11, 11); v.muovi(11, -11); v.linea(-11, 11); c.tratto(v, 6, B); }
    else if ((q >= VOL_GIU && q <= BUIO_SU) || q == R_GIU || q == R_SU) { tondino(c, -13, -4, 26, 8, 3, B); if (*testo == '+') tondino(c, -4, -13, 8, 26, 3, B); }
    else if (!strcmp(testo, "pausa")) { retto(c, -12, -14, 8, 28, B); retto(c, 4, -14, 8, 28, B); } else if (q == PAUSA || q == AVANTI || q == R_VAI) { const float o = q == AVANTI ? -5 : 2; forma(c, {{o - 10, -15}, {o + 14, 0}, {o - 10, 15}}, B); if (q == AVANTI) retto(c, 10, -14, 6, 28, B); }
    else { const Testo t = testoDa(testo); scrivi(c, t, true, (q >= T_FOTO && q <= T_TIMER) || q == T_CAMBIA || q == T_DISEGNO_ || q == T_TIMER_ || q == T_MUSICA ? 32 : q == T_IMPOSTA || q == T_RETE ? 29 : q >= T_ETA ? 27 : t.size() > 6 ? 30 : t.size() > 4 ? 33 : 38, 0, 13, B, .5f); }
  }); c.torna();
}

/* ---- previsioni: sette magliette stese */
static float filo(float x) { return 26 + 14 * sinf(x / LARGO * PI); }
void Terrazza::panni(Tela &c, const Riq &r) {
  const int y0 = y(PANNI); if (y0 < -262) return;
  if (tocca(r, strato[21].r)) {
    c.salva(); c.sposta(240, y0 + 34); c.pezzo(0x90000001u, 480, 40, [&] { Via &v = c.via(); for (int x = 0; x <= 480; x += 20) v.linea(x - 240, filo(x) - 34); c.tratto(v, 2.4f, 0xFBF7EC); }); c.torna();
    if (!k.d || giorni >= int(k.d->settimana.size())) { c.salva(); c.sposta(240, y0 + 74); c.pezzo(0x90000002u, 400, 70, [&] { Via &p = c.altra(); p.vuota(1); p.tondo(-194, -28, 384, 54, 6); conOmbra(c, p, CARTA, 4); scrivi(c, testoDa("Il meteo è rimasto indietro"), false, 27, -2, 9, INK, .5f); }); c.torna(); }
  }
  if (!k.righeG.empty() && tocca(r, strato[56].r)) {
    c.salva(); c.sposta(316, y0 + 208); uint32_t f = 12; for (auto &q : k.righeG) f = firmaT(q, f);
    c.pezzo(chiaveDa(f), 324, 116, [&] { static constexpr int B = 156; Via &p = c.altra(); p.rettangolo(-B, -52, B * 2, 102); conOmbra(c, p, CARTA, 4); int i = 0; for (auto &q : k.righeG) { const Testo t = T_(q); scrivi(c, t, !i, adatta(t, !i, i ? 25 : 28, 286), -143, -20 + i * 32, INK); i++; } }); c.torna();
  }
  for (int i = 0; k.d && i < 7 && giorni + i < int(k.d->settimana.size()); i++) if (tocca(r, strato[14 + i].r)) {
    const Giorno &g = k.d->settimana[giorni + i]; const int x = 36 + i * 68, v = panno[i]; const bool scelto = !k.righeG.empty() && i == k.giorno; const String nome = nomeGiorno(i);
    c.salva(); c.sposta(x, roundf(y0 + filo(x)) + 52); c.pezzo(chiaveDa(firma({9, int(firmaT(nome)), g.mx, g.mn, g.cielo, v, scelto})), 82, 130, [&] {
      c.sposta(0, -52); c.gira(v * .018f); Via &p = c.altra(); p.vuota(1); p.muovi(-15, 0); p.quad(0, 9, 15, 0); for (auto &q : {std::pair<float, float>{33, 15}, {26, 32}, {22, 30}, {23, 108}, {-23, 108}, {-22, 30}, {-26, 32}, {-33, 15}}) p.linea(q.first, q.second);
      const float u = constrain((g.mx - 3) / 18.f, 0.f, 1.f); conOmbra(c, p, u > .5f ? mix(0xFFE9B8, 0xF59B3A, (u - .5f) * 2) : mix(0x9CC8E6, 0xFFE9B8, u * 2), 4); retto(c, -13, -6, 4, 12, ROSSO); retto(c, 9, -6, 4, 12, ROSSO);
      if (scelto) tondino(c, -22, 10, 44, 20, 7, ROSSO); scrivi(c, T_(nome), false, 17, 0, 25, scelto ? 0xFFFFFF : INK, .5f); icona(c, g.cielo, 0, 44, 14, g.cielo == SOLE ? ROSSO : g.cielo == NEVE ? 0xFFFFFF : 0x2C6FA8, 0x5B6B8C); const String mx(g.mx); scrivi(c, T_(mx + "°"), true, mx.length() > 2 ? 24 : 28, 2, 82, INK, .5f); scrivi(c, T_(String(g.mn) + "°"), false, 19, 2, 102, INK, .5f);
    }); c.torna();
  }
}

/* ---- la casa: la facciata sta ferma, le pagine (riassunto e piani) scorrono in verticale dentro */
static uint32_t firmaAttese(const Casa &k) { uint32_t f = 77; for (auto &a : k.attese) f = firmaT(a.stanza, f); return f; }
static String inCasa(const Dati &d) { if (d.persone.empty()) return "Fuori tutti"; String s = "In casa: "; for (size_t i = 0; i < d.persone.size(); i++) s += (i ? ", " : "") + d.persone[i]; return s; }
void Terrazza::facciata(Tela &c) { c.pezzo(0x90000003u, 328, 252, [&] { c.sposta(-316, -126); Via &p = c.altra(); p.vuota(1); p.rettangolo(160, 14, 312, 234); conOmbra(c, p, 0xE88F72, 4); retto(c, 156, 8, 320, 10, 0xC76B50); }); }
void Terrazza::unPiano(Tela &c, int quale) {
  const Dati &d = *k.d; const Piano &P = d.piani[quale];
  c.pezzo(chiaveDa(firma({3, int(d.firmaCasa), quale, k.vecchio, int(firmaAttese(k))})), 312, 196, [&] {
    c.sposta(-316, -116); auto T = [&](const String &s, float yy, float px, uint32_t col, float x = 176, float largo = 282) { const Testo q = T_(s); scrivi(c, q, false, adatta(q, false, px, largo), x, yy, col); };
    if (!P.n && d.piani.size() > 1) {                 // la prima pagina: chi c'e', quante luci, e solo le cose fuori posto
      if (k.vecchio) { T("Non so com'è la casa", 100, 27, 0xFFFFFF); T("Aspetto che torni la rete", 136, 23, CARTA); return; }
      int su = 0, mute = 0; std::vector<String> fuori = d.fuori; for (auto &g : d.guasti) fuori.push_back(g + " non risponde"); for (auto &s : d.stanze) { su += s.luce == 1; mute += s.luce == 2; if (s.avviso.length()) fuori.push_back(s.nome + ": " + s.avviso); }
      T(inCasa(d), 50, 26, 0xFFFFFF); T(mute == int(d.stanze.size()) && mute ? String("Le luci non rispondono") : mute ? "Luci: non so in " + String(mute) + " stanze" : su ? su == 1 ? String("Luci accese in una stanza") : "Luci accese in " + String(su) + " stanze" : String("Luci tutte spente"), 80, 23, CARTA);
      const int q = fuori.size(), n = q > 3 ? 2 : q; tondino(c, 170, 94, 292, q ? 14 + min(3, q) * 33 : 48, 8, CARTA); if (!q) { T("Tutto a posto", 126, 26, VERDE, 184); return; }
      for (int i = 0; i < n; i++) { tondo(c, 187, 118 + i * 33, 6, ROSSO); T(fuori[i], 126 + i * 33, 23, INK, 201, 252); } if (q > 3) T("e altre " + String(q - 2) + " cose", 192, 23, INK, 201, 252); return;
    }
    const bool piani = d.piani.size() > 1, alta = piani && P.n < 5; float Q = alta ? 23 : 21; if (piani) for (int i = 0; i < P.n; i++) Q = min(Q, adatta(T_(d.stanze[P.da + i].nome), false, Q, 126, 12));      // coi piani: nome sopra, gradi sotto, stessa misura per tutte
    for (int i = 0; i < P.n; i++) {
      const Stanza &s = d.stanze[P.da + i]; const Riq b = finestraDove(i, piani ? P.n : 6); const bool buia = s.luce < 0, luce = s.luce == 1 && !k.vecchio; bool att = false; for (auto &a : k.attese) att |= a.stanza == s.nome; const uint32_t vetro = att ? 0x9A9277 : buia ? 0xA85F4A : s.luce == 2 && !k.vecchio ? 0x6B7690 : luce ? 0xFFD977 : 0x3B5277;
      tondino(c, b.x0, b.y0, b.x1 - b.x0, b.y1 - b.y0, 16, vetro); tondino(c, b.x0, b.y0 + 24, b.x1 - b.x0, b.y1 - b.y0 - 24, 4, vetro);
      const uint32_t ink = luce && !buia ? 0x3A2A18 : 0xFFFFFF; const Testo nome = T_(s.nome); scrivi(c, nome, false, piani ? Q : adatta(nome, false, 20, 74, 11), b.x0 + 9, b.y0 + (alta ? 30 : piani ? 23 : 36), ink);
      scrivi(c, T_(k.vecchio ? String("?") : isnan(s.gradi) ? String() : String(int(lroundf(s.gradi))) + "°"), true, alta ? 38 : 27, b.x0 + 137, b.y0 + (alta ? 74 : piani ? 50 : 38), ink, 1);
      if (s.avviso.length() && !k.vecchio) { const float ax = b.x0 + 22, ay = b.y0 + (alta ? 61 : piani ? 41 : 10), q = alta ? 14 : 11; tondo(c, ax, ay, q, CARTA); tondo(c, ax, ay, q - 2, ROSSO); scrivi(c, testoDa("!"), true, q + 6, ax, ay + q * .55f, 0xFFFFFF, .5f); }
    }
  });
}
void Terrazza::casa(Tela &c) {
  const int yy = y(CASE); if (yy < -260) return; c.salva(); c.sposta(316, yy + 126); facciata(c); c.torna(); if (!k.d || k.d->piani.empty()) return;
  const int n = k.d->piani.size(); const float v = constrain(piano.x + k.tiraP, -.3f, n - .7f); const bool una = n < 2;
  c.limita(160, yy + 18, 472, yy + 212); for (int q = max(0, int(floorf(v))); q <= min(n - 1, int(ceilf(v))); q++) { c.salva(); c.sposta(316, yy + 116 + roundf((v - q) * 194)); unPiano(c, q); c.torna(); } c.libera();
  const String s = !una ? k.d->piani[min(k.piano, n - 1)].nome : k.vecchio ? "Non so chi c'è" : inCasa(*k.d); const bool giu = k.piano > 0, su = k.piano < n - 1;
  c.salva(); c.sposta(316, yy + 230); c.pezzo(chiaveDa(firma({4, int(firmaT(s)), una, giu, su})), 312, 36, [&] {
    const Testo q = T_(s); scrivi(c, q, false, adatta(q, false, 24, una ? 296 : 190), 0, 6, CARTA, .5f); if (una) return;
    for (int l : {-1, 1}) { const float x = l * 126, d = -l; c.alfa((l < 0 ? giu : su) ? 1 : .3f); forma(c, {{x - 15, -2 - d * 9}, {x + 15, -2 - d * 9}, {x, -2 + d * 10}}, CARTA); } c.alfa(1);
  }); c.torna();
}

/* ---- la radio: il nome, che cosa sta facendo (o il volume mentre si regola), meno, play e piu' */
const Immagine *Terrazza::logo() const {             // quello della radio scelta, se e' arrivato
  if (!k.d || k.canale >= int(k.d->radio.size())) return nullptr; const uint32_t id = k.d->logo[k.canale]; for (auto &i : logo_) if (id && i.dati && i.id == id) return &i; return nullptr;
}
void Terrazza::paginaRadio(Tela &c) {
  const bool altre = k.d->radio.size() > 1; const Testo n = T_(k.d->radio[k.canale].first); const int su = altre ? 302 : 316; const Immagine *i = logo();
  if (i) c.immagine(i->dati, i->largo, i->alto, su - i->largo / 2, 62 - i->alto / 2); else scrivi(c, n, true, adatta(n, true, 62, altre ? 250 : 282), su, 84, INK, .5f);
  if (altre) forma(c, {{442, 48}, {460, 64}, {442, 80}}, ROSSO);
  static const char *fa[] = {"Spenta", "Mi collego…", "In diretta", "Non risponde"}; const String v = k.radioVol >= 0 ? "Volume " + String(k.radioVol) : String(k.radio == 2 && k.muto ? "Muto" : fa[k.radio]); scrivi(c, T_(v), false, 30, i ? su : 316, i ? 133 : 124, k.radioVol < 0 && k.radio == 3 ? ROSSO : ACQUA, .5f);
  tasto(c, R_GIU, "-", ACQUA); tasto(c, R_SU, "+", ACQUA); tasto(c, R_VAI, k.radio == 1 || k.radio == 2 ? "pausa" : "suona", VERDE);
}
/* ---- il Wi-Fi: com'e' messo, oppure il codice da inquadrare col telefono */
static int segnale() { const int s = reteSegnale(); return !s ? 0 : s > -60 ? 3 : s > -72 ? 2 : 1; }
void Terrazza::paginaRete(Tela &c) {
  const Portale p = portale(); auto T = [&](const Testo &t, bool g, int px, int largo, float x, float y, uint32_t col) { scrivi(c, t, g, adatta(t, g, px, largo), x, y, col, .5f); };
  if (p == Portale::APERTO || p == Portale::FALLITO || p == Portale::TELEFONO) {
    const bool te = p == Portale::TELEFONO; const int n = portaleQr(), u = te ? 6 : 5, l = n * u + 20; c.salva(); c.sposta(168 + l / 2, 12 + l / 2);
    c.pezzo(chiaveDa(firma({61, int(firmaT(portaleChiave())), n, te})), l + 2, l + 2, [&] { const float o = -l / 2; retto(c, o, o, l, l, 0xFFFFFF); for (int y = 0; y < n; y++) for (int x = 0; x < n; x++) if (portaleQr(x, y)) { int b = x; while (b < n && portaleQr(b, y)) b++; retto(c, o + 10 + x * u, o + 10 + y * u, (b - x) * u, u, 0x000000); x = b; } }); c.torna();
    const int no = te ? 2 : p == Portale::FALLITO; static const char *fa[3][3] = {{"Inquadra", "il codice", "col telefono"}, {"Non va.", "Password", "giusta?"}, {"Inquadra", "ancora", "col telefono"}}; for (int i = 0; i < 3; i++) T(testoDa(fa[no][i]), true, 27, 124, 400, 58 + i * 36, no == 1 ? ROSSO : INK);
    if (te) { T(testoDa("e scegli il tuo Wi-Fi"), false, 32, 290, 316, 199, INK); T(testoDa("oppure apri 192.168.4.1"), false, 26, 290, 316, 229, INK); return; }
    T(T_(String("Rete ") + portaleNome()), false, 26, 290, 316, 199, INK); T(T_(String("Password ") + portaleChiave()), false, 26, 290, 316, 227, INK); return;
  }
  if (p != Portale::SPENTO) { T(testoDa(p == Portale::CERCO ? "Cerco le reti…" : "Mi collego…"), true, 40, 282, 316, 128, INK); return; }
  static const char *fa[] = {"Non collegato", "Segnale debole", "Segnale discreto", "Segnale buono"}; const int s = segnale(); const Testo n = *reteNome() ? T_(reteNome()) : testoDa("Nessuna rete");
  T(n, true, 50, 282, 316, 80, INK); T(testoDa(fa[s]), false, 32, 282, 316, 132, s > 1 ? 0x2E8B6A : ROSSO); tasto(c, T_CAMBIA, *reteNome() ? "Cambia rete" : "Scegli la rete", ACQUA);
}
/* ---- musica e foto */
const Immagine *Terrazza::trova(uint32_t id, bool f) { Immagine *v = f ? foto_ : cop_; for (int i = 0; i < 2; i++) if (v[i].dati && v[i].id == id) return v + i; return v[1].dati ? v + 1 : v[0].dati ? v : nullptr; }      // se non c'e' ancora: l'ultima
void Terrazza::arrivata(const Immagine &i) {
  if (i.logo >= 0) { free(logo_[i.logo].dati); logo_[i.logo] = i; reteHo(4 + i.logo, i.id); return; }      // la firma della pagina se ne accorge da sola
  Immagine *v = i.foto ? foto_ : cop_; free(v[0].dati); v[0] = v[1]; v[1] = i; for (int q = 0; q < 2; q++) { reteHo(q, foto_[q].dati ? foto_[q].id : 0); reteHo(q + 2, cop_[q].dati ? cop_[q].id : 0); } strato[i.foto ? 23 : 24].firma = 0;
}
void Terrazza::paginaMusica(Tela &c) {               // titolo e artista
  c.salva(); c.sposta(320, y(DISCO) + 192); c.pezzo(chiaveDa(firma({5, int(firmaT(k.d->titolo)), int(firmaT(k.d->artista)), int(firmaT(k.d->dove)), k.d->altre > 0})), 300, 90, [&] { const Testo a = T_(k.d->titolo), b = T_(k.d->artista);
    if (k.d->dove.length()) {                         // musica in piu' stanze: dove suona, e la freccia se ce n'e' un'altra
      scrivi(c, a, true, adatta(a, true, 28, 282, 14), -144, -13, INK); scrivi(c, b, false, adatta(b, false, 21, 282, 14), -144, 9, INK);
      const Testo q = T_(k.d->dove); scrivi(c, q, false, adatta(q, false, 22, k.d->altre ? 250 : 282, 13), -144, 32, ACQUA); if (k.d->altre) forma(c, {{122, 15}, {138, 24}, {122, 33}}, ACQUA); return;
    }
    scrivi(c, a, true, adatta(a, true, 31, 282, 14), -144, -4, INK); scrivi(c, b, false, adatta(b, false, 24, 282, 14), -144, 23, INK); }); c.torna();
}
void Terrazza::musica(Tela &c, const Riq &r) {
  const int yy = y(DISCO); if (yy < -260 || !k.d) return; appesa(c, yy, 236); c.salva(); c.sposta(0, yy);
  if (tocca(r, strato[25].r)) {
    c.salva(); c.sposta(318, 88); c.pezzo(0x90000004u, 124, 124, [&] { tondo(c, 0, 0, 60, 0x26222E); for (int q : {28, 36, 44, 52}) { Via &v = c.via(); v.ellisse(0, 0, q, q, 0, 0, TWO_PI - .02f); c.tratto(v, 1.5f, 0x3B3645); } tondo(c, 0, 0, 19, ROSSO); tondo(c, 0, 0, 4, CARTA); });
    Via &v = c.via(); for (float a : {0.f, float(PI)}) v.ellisse(0, 0, 48, 48, 0, k.giro + a, k.giro + a + .5f); c.tratto(v, 3, 0x8A8398); c.torna();
  }
  c.alfa(.28f); retto(c, 179, 27, 128, 128, OMBRA); c.alfa(1);
  if (const Immagine *i = k.d->copertina ? trova(k.d->copertina, false) : nullptr) { c.limita(175, 22, 303, 150); c.immagine(i->dati, i->largo, i->alto, 239 - i->largo / 2, 86 - i->alto / 2); c.libera(); } else retto(c, 175, 22, 128, 128, 0x5B6B8C);
  tasto(c, PAUSA, k.d->suona ? "pausa" : "suona", ACQUA); tasto(c, AVANTI, "avanti", ACQUA); c.torna(); paginaMusica(c);
  const int bar = k.d->dove.length() ? 232 : 226; c.salva(); c.sposta(0, yy); tondino(c, 176, bar, 282, 8, 4, SABBIA); tondino(c, 176, bar, max(8.f, roundf(282 * constrain(k.brano / k.d->durata, 0.f, 1.f))), 8, 4, ROSSO);
  if (k.volumeM >= 0) { c.alfa(.86f); retto(c, 175, 22, 128, 128, INK); c.alfa(1); const float h = roundf(1.28f * k.volumeM); if (h) retto(c, 175, 150 - h, 14, h, 0xFFD25E); scrivi(c, T_(String(k.volumeM)), true, 50, 246, 98, 0xFFFFFF, .5f); scrivi(c, testoDa("volume"), false, 21, 246, 128, 0xFFFFFF, .5f); }
  c.torna();
}
void Terrazza::foto(Tela &c) {
  const int yy = y(FOTOG); if (yy < -260) return; const Immagine *i = k.d ? trova(k.d->foto, true) : nullptr;
  if (!i) { appesa(c, yy, 222); scrivi(c, testoDa(k.staccata ? "Senza rete" : k.d->foto ? "La foto sta" : "L'album"), false, 30, 316, yy + 112, INK, .5f); scrivi(c, testoDa(k.staccata ? "niente foto" : k.d->foto ? "arrivando" : "è vuoto"), false, 30, 316, yy + 150, INK, .5f); return; }
  c.salva(); c.sposta(316, yy + 130); Via &p = c.altra(); p.vuota(1); p.rettangolo(-156, -116, 312, 230); conOmbra(c, p, 0xFFFDF6, 4); c.limita(-150, -108, 150, 108); c.immagine(i->dati, i->largo, i->alto, -i->largo / 2, -i->alto / 2 - (i->alto < 216 ? 1 : 0)); c.libera(); retto(c, -34, -122, 68, 18, 0xEBD9A8); c.torna();
}

/* ---- domanda, timer, lettera nella bottiglia, a chi mandare il disegno */
void Terrazza::domanda(Tela &c) {
  const int yy = y(DOM); if (yy < -260 || !k.d || k.d->righeD.empty()) return; appesa(c, yy, 152); c.salva(); c.sposta(322, yy + 84); uint32_t f = 6; for (auto &r : k.d->righeD) for (uint16_t q : r) f = f * 31 + q;
  c.pezzo(chiaveDa(f), 296, 116, [&] { int i = 0; for (auto &r : k.d->righeD) scrivi(c, r, false, 28, -144, -20 + 33 * i++, INK); }); c.torna(); c.salva(); c.sposta(0, yy); tasto(c, SI, "Sì", VERDE); tasto(c, NO, "No", ROSSO); c.torna();
}
void Terrazza::extra(Tela &c) {
  const int yy = y(EXTRA); if (yy < -260) return; const Scena s = ultimaE; appesa(c, yy, s == CARICA || s == SPEDIRE || s == AVVISO ? 152 : 222); c.salva(); c.sposta(0, yy);
  if (s == CARICA && k.carica >= 0) {
    const bool corre = k.corre && k.timer >= 0; const Testo q = T_(corre ? durata(k.timer) : String(MINUTI[k.carica])); scrivi(c, q, true, 88, corre ? 316 : 292, 114, INK, .5f);
    if (!corre) { scrivi(c, testoDa("min"), false, 32, 300 + scrittaLarga(q, true, 88) / 2, 112, INK); for (int d : {-1, 1}) { const float y = d < 0 ? 58 : 122; forma(c, {{192, y + d * 13}, {178, y - d * 4}, {206, y - d * 4}}, ROSSO); } }
    tasto(c, corre ? TIENI : VIA, corre ? "Ok" : "Via", VERDE); tasto(c, corre ? FERMA : LASCIA, corre ? "Ferma" : "Lascia", ROSSO);
  }
  if (s == AVVISO && k.d) {
    const Dati &d = *k.d; const bool una = d.righeA.size() < 2; c.salva(); c.sposta(316, 93); c.pezzo(chiaveDa(firma({14, int(d.firmaA)})), 300, 138, [&] {
      c.sposta(-316, -93); tondino(c, 168, 26, 296, 134, 8, ROSSO); auto T = [&](const Testo &q, bool g, float px, float y) { scrivi(c, q, g, adatta(q, g, px, 276), 316, y, 0xFFFFFF, .5f); };
      if (una) { if (!d.righeA.empty()) T(d.righeA[0], true, 48, 86); } else for (size_t i = 0; i < 2; i++) T(d.righeA[i], false, d.pxA, 66 + i * 38); T(T_(d.doveA), false, 30, una ? 134 : 144);
    }); c.torna(); tasto(c, VISTO, "Ho visto", INK);
  }
  if (s == ALTRO) { if (k.d && k.d->sola) tasto(c, T_DISEGNO_, "Disegno", ACQUA); else { tasto(c, T_FOTO, "Foto", ACQUA); tasto(c, T_DISEGNO, "Disegno", ACQUA); } if (k.d && !k.d->radio.empty() && k.d->suona) { tasto(c, T_TIMER_, "Timer", ACQUA); tasto(c, T_MUSICA, "Musica", ACQUA); } else tasto(c, T_TIMER, "Timer", ACQUA); tasto(c, T_IMPOSTA, "Impostazioni", ACQUA); tasto(c, T_RETE, "Wi-Fi", ACQUA); }
  if (s == WIFI_) paginaRete(c);
  if (s == RADIO && k.d && k.canale < int(k.d->radio.size())) paginaRadio(c);
  if (s == IMPOSTA) {                                // volume, luce di giorno, luce di notte; poi chi e' Alessio e se parla
    const int valori[] = {k.volume, k.luceG, k.luceN}; for (int i = 0; i < 3; i++) {
      tasto(c, Tasto(VOL_GIU + i * 2), "-", ACQUA); tasto(c, Tasto(VOL_SU + i * 2), "+", ACQUA); const int yy = 40 + i * 43;
      c.salva(); c.sposta(262, yy); c.pezzo(0x90000080u | i, 40, 40, [&] { if (i == 0) icona24(c, I_VOCE, sizeof I_VOCE, 1.5f, INK); else if (i == 1) icona24(c, I_SOLE, sizeof I_SOLE, 1.5f, INK); else icona24(c, I_LUNA, sizeof I_LUNA, 1.5f, INK); }); c.torna();
      scrivi(c, testoDa(String(valori[i]).c_str()), true, 48, 337, yy + 17, INK, .5f);
    }
    tasto(c, T_ETA, k.bimbo ? "Bambino" : "Ragazzino", ACQUA); tasto(c, T_VOCE, k.voce ? "Voce sì" : "Voce no", k.voce ? VERDE : 0x8A93A6); tasto(c, T_PULS, k.pulsante ? "Pulsantone sì" : "Pulsantone no", k.pulsante ? VERDE : 0x8A93A6);
  }
  if (s == TEMPI) { tasto(c, MIN5, "5 min", ACQUA); tasto(c, MIN10, "10 min", ACQUA); tasto(c, MIN15, "15 min", ACQUA); tasto(c, MIN30, "30 min", ACQUA); tasto(c, T_MINUTI, "Altro tempo", VERDE); }
  if (s == SUONA) { scrivi(c, testoDa("Tempo"), true, 50, 316, 88, INK, .5f); scrivi(c, testoDa("scaduto!"), true, 50, 316, 138, INK, .5f); scrivi(c, testoDa("Tocca per fermarmi"), false, 25, 316, 196, INK, .5f); }
  if (s == BOTTIGLIA && k.d) {
    c.salva(); c.sposta(316, 122); c.pezzo(chiaveDa(firma({8, int(k.d->bottiglia)})), 304, 212, [&] { c.salva(); c.sposta(-110, -96); c.scala(.7f, .7f); tratti(c, k.d->trattiB, 6); c.torna(); const Testo q = T_(k.d->da + ": " + k.d->testoB); scrivi(c, q, false, adatta(q, false, 27, 284, 14), 0, 94, INK, .5f); }); c.torna();
  }
  if (s == SPEDIRE && k.disegno) { c.salva(); c.sposta(316, 95); c.pezzo(chiaveDa(firma({10, k.vDisegno})), 200, 146, [&] { c.sposta(-97, -67); c.scala(.6f, .6f); tratti(c, *k.disegno, 7); }); c.torna(); tasto(c, APPENDI, "Appendi", VERDE); tasto(c, SPEDISCI, "Spedisci", ACQUA); }
  c.torna();
}

/* ---- il foglio da disegno: i segni stanno in un'immagine loro, del colore della carta dove e' vuota */
static constexpr uint16_t BIANCO = (0xFFF6E0 >> 19 & 31) << 11 | (0xFFF6E0 >> 10 & 63) << 5 | (0xFFF6E0 >> 3 & 31), VUOTO = uint16_t(BIANCO << 8 | BIANCO >> 8);
void Terrazza::pulisci() { for (int i = 0; i < FOGLIO_W * FOGLIO_H; i++) carta16[i] = VUOTO; segnato = {FOGLIO_X, FOGLIO_Y, FOGLIO_X + FOGLIO_W, FOGLIO_Y + FOGLIO_H}; }
void Terrazza::segno(Tela &c, const std::vector<int16_t> &r, size_t da) {
  c.schermo(carta16, 0, 0, FOGLIO_W, FOGLIO_H); c.sposta(0, 320 - FOGLIO_H); segni(c, r, da, 5); Riq q = {999, 999, -1, -1};
  for (size_t i = max<size_t>(1, da); i + 1 < r.size(); i += 2) q = {min(q.x0, int(r[i])), min(q.y0, int(r[i + 1])), max(q.x1, int(r[i])), max(q.y1, int(r[i + 1]))};
  q = {q.x0 + FOGLIO_X - 4, q.y0 + FOGLIO_Y - 4, q.x1 + FOGLIO_X + 5, q.y1 + FOGLIO_Y + 5}; segnato = segnato.vuoto() ? q : Riq{min(q.x0, segnato.x0), min(q.y0, segnato.y0), max(q.x1, segnato.x1), max(q.y1, segnato.y1)};
}
void Terrazza::disegnare(Tela &c, const Riq &r) {
  const int yy = y(DIS); if (yy >= -260 && tocca(r, strato[30].r)) { appesa(c, yy, 222); if (k.vuoto) scrivi(c, testoDa("Disegna qui"), false, 32, 316, yy + 136, 0xB9A878, .5f); else c.immagine(carta16, FOGLIO_W, FOGLIO_H, FOGLIO_X, yy + FOGLIO_Y, VUOTO); }
  if (k.scena != DISEGNO || !tocca(r, strato[31].r)) return;
  for (int i = 0; i < 3; i++) { const Riq b = tastoDove(Tasto(COL0 + i)); const bool su = k.colore == i; c.alfa(.28f); tondo(c, b.x0 + 31, b.y0 + 32, su ? 26 : 19, OMBRA); c.alfa(1); if (su) tondo(c, b.x0 + 29, b.y0 + 29, 26, CARTA); tondo(c, b.x0 + 29, b.y0 + 29, 19, COLORI[i]); }
  tasto(c, GOMMA, "gomma", 0x6B7690); tasto(c, FATTO, "fatto", VERDE);
}

/* ---- dietro ad Alessio, sulla terrazza */
static void dovLancio(float l, float &x, float &y, float &rot, float &s) { const float u = l / 2.2f; if (u < .6f) { const float v = u / .6f; x = lerp(300, 150, v); y = lerp(120, 232, v) - sinf(v * PI) * 60; rot = -v * 6; s = lerp(1, .5f, v); } else { x = 150 - (u - .6f) * 40; y = 234 + sinf(l * 7) * 2; rot = .3f; s = .5f * (1.6f - u); } }
/* la festa: un oggetto sul muretto, a sinistra, dove altrimenti sta il disegno appeso */
void Terrazza::festa(Tela &c) {
  c.salva(); c.sposta(58, 226); c.pezzo(chiaveDa(firma({12, k.festa})), 90, 98, [&] {
    auto carta = [&](Via &p, uint32_t col, float o = 3) { conOmbra(c, p, col, o); };
    if (k.festa == NATALE) {
      retto(c, -3, 27, 10, 14, 0x5A3520); retto(c, -5, 24, 10, 14, 0x7A4A2B); const float R[][2] = {{26, 34}, {6, 27}, {-12, 20}}; for (auto &q : R) forma(c, {{-q[1], q[0]}, {q[1], q[0]}, {0, q[0] - 28}}, 0x2E8060, 2);
      const float P[][2] = {{-16, 20}, {6, 22}, {18, 18}, {-8, 2}, {9, 0}, {0, -16}}; for (auto &q : P) tondo(c, q[0], q[1], 3.2f, 0xFFD25E); tondo(c, 0, -40, 5, 0xFFD25E);
    } else if (k.festa == COMPLEANNO) {
      Via &p = c.altra(); p.rettangolo(-27, -6, 54, 42); carta(p, 0x3FA7C4); p.vuota(1); p.rettangolo(-31, -16, 62, 13); carta(p, 0x4DBAD6, 2); retto(c, -5, -16, 10, 52, 0xFFE08A);
      Via &v = c.via(); v.ellisse(-10, -24, 10, 6, .4f, 0, TWO_PI - .02f); v.ellisse(10, -24, 10, 6, -.4f, 0, TWO_PI - .02f); c.tratto(v, 5, 0xFFE08A);
    } else {
      const float Z[][2] = {{-14, 18}, {14, 18}, {0, 17}}; for (auto &q : Z) { Via &p = c.altra(); p.ellisse(q[0], 12, q[1], 25); carta(p, q[0] ? 0xE07B26 : 0xF08A32, 1); } retto(c, -3, -24, 7, 13, 0x4B7A3A);
      forma(c, {{-17, 6}, {-7, 6}, {-12, -4}}, 0x4A1E10); forma(c, {{7, 6}, {17, 6}, {12, -4}}, 0x4A1E10); Via &v = c.via(); v.ellisse(0, 15, 14, 14, 0, .15f, PI - .15f); c.riempi(v, 0x4A1E10);
    }
  }); c.torna();
}

/* un aereo con lo striscione: da dove viene e dove va. La freccia e' disegnata: il carattere non ce l'ha */
float striscione(const Casa &k, float &px, float &da) {
  px = 25; float a; do { da = scrittaLarga(k.aereoDa, false, px); a = scrittaLarga(k.aereoA, false, px); } while (da + a > 640 && --px > 13); return da + a + 36 + 26;
}
void Terrazza::aereo(Tela &c) {
  float px, da; const float w = striscione(k, px, da), largo = w + 100, mezzo = 44 - largo / 2; uint32_t f = 13; for (auto *t : {&k.aereoDa, &k.aereoA}) { for (uint16_t q : *t) f = f * 31 + q; f = f * 31 + 7; }
  c.salva(); c.sposta(roundf(k.aereoX + mezzo), k.aereoY); c.pezzo(chiaveDa(firma({13, int(f)})), ceilf(largo), 56, [&] {
    c.sposta(-mezzo, 0); Via &v = c.via(); v.muovi(-26, 3); v.linea(-52, 3); c.tratto(v, 2, 0xFFFFFF); forma(c, {{-50, -15}, {-50, 20}, {-50 - w, 20}, {-40 - w, 3}, {-50 - w, -15}}, CARTA, 2);
    const float x = -60 - (w - 26); scrivi(c, k.aereoDa, false, px, x, 11, ROSSO); const float q = x + da + 8; retto(c, q, 1, 14, 4, ROSSO); forma(c, {{q + 11, -5}, {q + 20, 3}, {q + 11, 11}}, ROSSO); scrivi(c, k.aereoA, false, px, x + da + 36, 11, ROSSO);
    forma(c, {{36, 4}, {-30, -20}, {-18, 3}}, 0xFFFFFF, 2); forma(c, {{36, 4}, {-18, 3}, {-22, 20}}, 0xD5DEE8, 2);
  }); c.torna();
}

void Terrazza::sotto(Tela &c, const Riq &r) {
  if (tocca(r, strato[9].r)) { c.salva(); c.sposta(64, 224); c.pezzo(chiaveDa(firma({11, k.vQuadro})), 112, 88, [&] { Via &p = c.altra(); p.vuota(1); p.rettangolo(-49, -36, 98, 72); conOmbra(c, p, 0xFFFDF6, 3); c.salva(); c.sposta(-45, -32); c.scala(.288f, .288f); tratti(c, *k.quadro, 9); c.torna(); tondo(c, 0, -36, 5, ROSSO); }); c.torna(); }
  if (tocca(r, strato[10].r)) pillola(c, k.fra ? k.fra == 1 ? String("Fra un'ora") : "Fra " + String(k.fra) + " ore" : String("Adesso"), 312, 294);
  if (tocca(r, strato[11].r)) bottiglia(c, 184, 290 + roundf(sinf(t * 2) * 2), .16f, 1);
  if (tocca(r, strato[12].r)) { float x, y, rot, s; dovLancio(t - k.lancio, x, y, rot, s); bottiglia(c, x, y, rot, s); }
  if (tocca(r, strato[13].r)) { const bool ri = k.scena == RIPOSO, ba = inBarra(k.scena); pillola(c, durata(k.timer), ri ? 76 : ba ? 62 : 434, ba ? 298 : 296, ri ? 28 : ba ? 20 : 23, ROSSO, 0xFFFFFF, 74); }
}

/* ---- davanti a tutto */
void Terrazza::davanti(Tela &c) {
  if (k.ciuccio) Alessio::ciuccio(c, k.ciuccioX, k.ciuccioY - 4, 1.35f);
  for (auto &b : k.bolle) { Via &v = c.via(); v.ellisse(roundf(b.x), roundf(b.y), b.r, b.r, 0, 0, TWO_PI - .02f); c.tratto(v, 2, 0xEAF8FF); tondo(c, roundf(b.x - b.r * .4f), roundf(b.y - b.r * .4f), b.r * .2f, 0xFFFFFF); }
  for (auto &b : k.scoppi) { const float u = (t - b.t) / .22f; Via &v = c.via(); for (int i = 0; i < 8; i++) { const float a = i * TWO_PI / 8; v.muovi(b.x + cosf(a) * b.r * (.8f + u * .5f), b.y + sinf(a) * b.r * (.8f + u * .5f)); v.linea(b.x + cosf(a) * b.r * (1 + u), b.y + sinf(a) * b.r * (1 + u)); } c.tratto(v, 2.6f, 0xFFFFFF); }
}
static void dovVolo(float v, float &x, float &y, float &rot) { const float u = v / 1.2f; x = lerp(316, 540, u * u); y = lerp(100, 40, u) + sinf(u * 5) * 16; rot = -.35f + u * .3f; }
void Terrazza::sopra(Tela &c, const Riq &r) {
  if (tocca(r, strato[32].r)) { if (k.puntata) spillo(c, 316, 26, 1.1f); else spillo(c, 440, 284, 1.15f); }
  if (tocca(r, strato[35].r)) { float x, y, rot; dovVolo(t - k.volo, x, y, rot); c.salva(); c.sposta(x, y); c.gira(rot); c.scala(1.5f, 1.5f); forma(c, {{36, 4}, {-30, -20}, {-18, 3}}, CARTA, 2); forma(c, {{36, 4}, {-18, 3}, {-22, 20}}, SABBIA, 2); c.torna(); }
  if (tocca(r, strato[36].r)) {                      // strappato: le due meta' cadono, ognuna con le sue lettere
    const float q = t - k.strappo; for (int l : {-1, 1}) {
      c.salva(); c.sposta(316 + l * (6 + q * 40), 126 + k.strappoY + q * 60 + q * q * 420); c.gira(l * q * .7f); Via &p = c.altra(); p.vuota(1); p.muovi(0, -111); for (int i = 1; i <= 8; i++) p.linea(i % 2 ? 7 : -5, -111 + i * 27.7f); p.linea(l * 154, 109); p.linea(l * 154, -109); conOmbra(c, p, CARTA, 4);
      float yy = -54; for (auto &s : k.strappate) { Testo m; float x = -136, da = 0; bool gia = false; for (uint16_t ch : s) { const float w = scrittaLarga(Testo(1, ch), false, 32); if ((x + w / 2 < 0) == (l < 0)) { if (!gia) { da = x; gia = true; } m.push_back(ch); } x += w; } scrivi(c, m, false, 32, da, yy, INK); yy += 37; }
      c.torna();
    }
  }
  if (tocca(r, strato[37].r)) pillola(c, k.dritta, k.drittaX, k.drittaY, 26, 0xFFD25E, 0x3A2A18);
  if (tocca(r, strato[34].r)) { tondo(c, SEGNO_X, SEGNO_Y, 25, CARTA); tondo(c, SEGNO_X, SEGNO_Y, 21, ROSSO); scrivi(c, testoDa("!"), true, 34, SEGNO_X, SEGNO_Y + 12, 0xFFFFFF, .5f); }
  davanti(c);
}
void Terrazza::pagine(Tela &c, const Riq &r) {
  if (tocca(r, strato[22].r)) casa(c); if (tocca(r, strato[23].r)) foto(c); if (tocca(r, strato[24].r)) musica(c, r); if (tocca(r, strato[28].r)) domanda(c);
  foglio(c, r); if (tocca(r, strato[29].r)) extra(c); disegnare(c, r); sopra(c, r);
}

/* che cosa e' cambiato dall'ultimo fotogramma */
void Terrazza::segnaPagine() {
  const Scena s = k.scena; const Riq via = {}; const Dati *d = k.d; auto se = [&](int i, bool c_, uint32_t f, const Riq &r) { segna(i, c_ ? f : 1, c_ ? r : via); }; auto foglio_ = [](int y, int alta) { return Riq{150, y - 20, 480, y + 14 + alta + 22}; };
  const bool ri = s == RIPOSO, ex = s == CARICA || s == SUONA || s == BOTTIGLIA || s == SPEDIRE || s == AVVISO; const int pr = k.premuto;
  se(57, ri && k.festa && (!k.quadro || k.quadro->empty()), firma({k.festa}), {10, 176, 106, 276});
  { float px, da; const float w = k.aereo ? striscione(k, px, da) : 0; const int x = roundf(k.aereoX), y = k.aereoY; se(58, ri && k.aereo, firma({x, y}), {int(x - w) - 58, y - 30, x + 44, y + 30}); }
  se(59, ri && k.pulsante, firma({k.pulsGiu, d && d->sola}), {PULS_X - PULS_R - 2, PULS_Y - PULS_R - 2, PULS_X + PULS_R + 8, PULS_Y + PULS_R + 10});
  se(9, ri && k.quadro && !k.quadro->empty(), firma({k.vQuadro}), {8, 180, 124, 270}); se(10, s == ORE, firma({k.fra}), {190, 266, 434, 320});
  se(11, ri && d && d->bottiglia, firma({int(roundf(sinf(t * 2) * 2))}), {130, 262, 242, 318}); const float l = t - k.lancio; { float x, y, q, z; dovLancio(l, x, y, q, z); se(12, ri && l < 2.2f, firma({int(t * 1000)}), {int(x - 50 * z) - 2, int(y - 50 * z) - 2, int(x + 50 * z) + 6, int(y + 50 * z) + 6}); }
  se(13, k.timer >= 0 && s != NOTTE && !ex && s != PARLA && s != DISEGNO, firma({k.timer, ri, inBarra(s)}), ri ? Riq{6, 270, 148, 320} : inBarra(s) ? Riq{2, 276, 124, 320} : Riq{372, 270, 480, 320});
  const int yp = y(PANNI); const bool pa = yp > -262; if (pa && d) giorni = giorniDa(d->dal); se(21, pa, firma({yp, giorni, d ? int(d->settimana.size()) : 0}), {0, yp + 10, 480, yp + 112});
  for (int i = 0; i < 7; i++) { const bool c_ = pa && d && giorni + i < int(d->settimana.size()); if (c_) { const Giorno &g = d->settimana[giorni + i]; panno[i] = lroundf(sinf(t * 1.3f + i * .8f) * 2); const int x = 36 + i * 68, yy = yp + filo(x); segna(14 + i, firma({yp, panno[i], giorni, g.mx, g.mn, g.cielo, k.righeG.empty() ? -1 : int(i == k.giorno)}), {x - 42, yy - 14, x + 43, yy + 120}); } else segna(14 + i, 1, via); }
  { uint32_t f = 12; for (auto &q : k.righeG) f = firmaT(q, f); se(56, pa && !k.righeG.empty(), firma({yp, int(f)}), {156, yp + 148, 480, yp + 268}); }
  const int yc = y(CASE); se(22, yc > -260, d ? firma({yc, int(d->firmaCasa), k.vecchio, k.piano, int(roundf((piano.x + k.tiraP) * 194)), int(firmaAttese(k))}) : firma({yc}), {154, yc + 6, 480, yc + 256});
  const int yf = y(FOTOG); const Immagine *im = d ? trova(d->foto, true) : nullptr; se(23, yf > -260, firma({yf, im ? int(im->id) : 0, !im && k.staccata}), {150, yf - 20, 480, yf + 256});
  const int ym = y(DISCO); const bool mu = ym > -260 && d; im = d && d->copertina ? trova(d->copertina, false) : nullptr;
  se(25, mu, firma({ym, int(k.giro * 200)}), {250, ym + 24, 382, ym + 152}); se(24, mu, d ? firma({ym, int(firmaT(d->titolo)), int(firmaT(d->artista)), int(firmaT(d->dove)), d->altre > 0, im ? int(im->id) : 0, d->suona, pr}) : 1, foglio_(ym, 236)); se(26, mu, d ? firma({int(282 * k.brano / d->durata)}) : 1, {170, ym + 224, 464, ym + 243}); se(27, mu, firma({k.volumeM}), {175, ym + 22, 303, ym + 150});
  const int yd = y(DOM); se(28, yd > -260 && d, d ? firma({yd, int(d->domanda ? d->domanda : 3), pr}) : 1, foglio_(yd, 236));
  const int ye = y(EXTRA); const bool conta = ultimaE == CARICA; se(29, ye > -260, firma({ye, ultimaE, conta ? k.carica : 0, conta && k.corre ? k.timer : 0, pr, ultimaE == AVVISO && d ? int(d->firmaA) : 0, ultimaE == IMPOSTA ? int(firma({k.volume, k.luceG, k.luceN, k.bimbo, k.voce, k.pulsante})) : 0, ultimaE == WIFI_ ? int(firma({int(portale()), int(firmaT(reteNome())), segnale(), int(firmaT(portaleChiave()))})) : 0, ultimaE == RADIO && d && k.canale < int(d->radio.size()) ? int(firma({int(firmaT(d->radio[k.canale].first)), int(d->radio.size()), k.radio, k.radioVol, k.muto, logo() ? int(logo()->id) : 0})) : 0, ultimaE == ALTRO && d ? d->sola * 2 + (!d->radio.empty() && d->suona) : 0}), foglio_(ye, 236));
  const int yi = y(DIS); se(30, yi > -260, firma({yi, k.vuoto}), foglio_(yi, 222)); if (yi > -260 && !segnato.vuoto()) sporca({segnato.x0, segnato.y0 + yi, segnato.x1, segnato.y1 + yi}); segnato = {};
  se(34, k.segnoA, 2, {SEGNO_X - 27, SEGNO_Y - 27, SEGNO_X + 28, SEGNO_Y + 28});
  se(31, s == DISEGNO, firma({k.colore, pr}), {158, 250, 480, 320});
  se(32, s == PARLA && !k.locale && !(d && d->sola), firma({k.puntata}), k.puntata ? Riq{294, 0, 340, 58} : Riq{416, 258, 466, 318});
  se(33, k.ciuccio, firma({int(k.ciuccioX), int(k.ciuccioY)}), {int(k.ciuccioX) - 22, int(k.ciuccioY) - 20, int(k.ciuccioX) + 23, int(k.ciuccioY) + 22});
  for (int i = 0; i < 9; i++) { const bool c_ = i < int(k.bolle.size()); const Bolla b = c_ ? k.bolle[i] : Bolla{}; se(40 + i, c_, firma({int(roundf(b.x)), int(roundf(b.y))}), {int(b.x - b.r) - 3, int(b.y - b.r) - 3, int(b.x + b.r) + 4, int(b.y + b.r) + 4}); }
  for (int i = 0; i < 6; i++) { const bool c_ = i < int(k.scoppi.size()); const Bolla b = c_ ? k.scoppi[i] : Bolla{}; const float q = b.r * 2 + 3; se(50 + i, c_, firma({int(t * 1000)}), {int(b.x - q), int(b.y - q), int(b.x + q) + 1, int(b.y + q) + 1}); }
  { float x, y, q; dovVolo(t - k.volo, x, y, q); se(35, t - k.volo < 1.2f, firma({int(t * 1000)}), {int(x) - 64, int(y) - 64, int(x) + 66, int(y) + 66}); }
  const float q = t - k.strappo; se(36, q < 1, firma({int(t * 1000)}), {int(130 - q * 60), int(k.strappoY + q * 60 + q * q * 420 - q * 80), 480, 320});
  se(37, t - k.drittaT < 2.2f && k.dritta.length(), firma({int(firmaT(k.dritta)), int(k.drittaX)}), {int(constrain(k.drittaX - 150, 0.f, 480.f)), int(k.drittaY) - 23, int(constrain(k.drittaX + 160, 0.f, 480.f)), int(k.drittaY) + 27});
}

bool Terrazza::anticipa(Tela &c, int i) {
  static uint16_t niente[8]; c.schermo(niente, 0, 0, 1, 8); if (!k.d) return false; const Riq tutto = {0, 0, LARGO, ALTO}; auto vecchi = [&](int q, float v, std::function<void()> f) { const float x = pag[q].x; pag[q].x = v; f(); pag[q].x = x; };
  if (i == 0) facciata(c); else if (i <= 2) { if (i <= int(k.d->piani.size())) unPiano(c, i - 1); } else if (i == 3) appesa(c, 0, 236); else if (i == 4) { const Riq o = strato[25].r; strato[25].r = tutto; vecchi(DISCO, 0, [&] { musica(c, tutto); }); strato[25].r = o; }
  else if (i == 5) appesa(c, 0, 152); else if (i <= 12) { const int q = i - 6; giorni = giorniDa(k.d->dal); const Riq o = strato[14 + q].r; const int p = panno[q]; strato[14 + q].r = tutto; panno[q] = 0; vecchi(PANNI, 0, [&] { panni(c, tutto); }); strato[14 + q].r = o; panno[q] = p; } else return false;
  return true;
}
