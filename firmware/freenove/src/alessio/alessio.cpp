// Alessio, due eta'. Stesse curve, colori e molle di simulatore/web/alessio.js: se cambia la', va cambiato anche qui.
#include "alessio.h"
#include "disegno.h"
#include <array>

static constexpr uint32_t PELLE = 0xFCD3AE, PELLE_O = 0xEDAF87;
static void verso(Molla &m, float a, float k, float d) { m.a = a; m.k = k; m.d = d; }
static float caso(float n) { float s = sinf(n * 127.1f) * 437.585f; return s - floorf(s); }

struct Posto { float x, y, s; };                     // x a riposo e di notte: contata dai due punti dell'ora
static Posto posto(bool b, Scena s) {
  switch (s) {
    case RIPOSO: return b ? Posto{0, 177, 1.2f} : Posto{0, 175, 1.13f}; case NOTTE: return b ? Posto{-44, 172, 1.12f} : Posto{-44, 172, 1.06f};
    case SETTIMANA: case ORE: return b ? Posto{70, 274, .98f} : Posto{64, 260, .8f}; case DISEGNO: return b ? Posto{78, 268, 1.15f} : Posto{76, 238, .95f};
    default: return b ? Posto{80, 256, 1.42f} : Posto{78, 212, 1.2f};
  }
}
float Alessio::misura(bool b, Scena s, Festa f) { return posto(b, s).s * (s != RIPOSO || !f ? 1 : f == HALLOWEEN ? .8f : .88f); }      // a riposo il cappello deve starci

void Alessio::passo(Stato &S, float dt) {
  const Scena sc = S.scena; const bool b = S.bimbo, no = sc == NOTTE, pa = sc == PARLA, rel = no || sc == RIPOSO, mu = diMusica(sc) && S.suona, su_ = sc == SETTIMANA || sc == ORE || sc == CASA; const float T = S.t - S.tap; const Posto P = posto(b, sc);
  if (S.t > S.prossimo) { S.batti = S.t; S.prossimo = S.t + 2.2f + fabsf(sinf(S.t * 91)) * 3.5f; }
  float u = (S.t - S.batti) / .16f; S.chiusi = u < 1 ? sinf(u * PI) : 0;
  verso(x, P.x + (rel ? S.colonna : 0), 45, 12); verso(y, P.y, 70, 14); s.x = s.a = misura(b, sc, S.festa); s.v = 0; verso(su, b || rel || S.preso, 80, 15);      // la misura cambia di colpo: i pezzi pronti valgono per una sola
  const bool rid = T < 1.3f && !no && !pa; verso(ride, rid, 170, 18); verso(salto, T < .35f && !no ? -22 * sinf(T / .35f * PI) : 0, 420, 24); verso(nota, S.dito || S.faccia == SORPRESO, 90, 12);
  if (S.preso) { x.a = S.px - S.dx; y.a = S.py - S.dy; x.k = y.k = 260; x.d = y.d = 25; }
  else if (S.t - S.caduta < 1.1f) { x.k = 90; x.d = 13; y.k = 150; y.d = 9; }
  verso(penzola, S.preso ? constrain(-x.v * .05f, -16.f, 16.f) : 0, 120, 9);
  const float o = sinf(S.t * 15) * 6; float Lx, Ly, Rx, Ry;
  const float g = S.bocca * 9, bal = sinf(S.t * 7.2f) * 7;
  if (b) { Lx = -17; Ly = -13; Rx = 17; Ry = -15; if (rid) { Lx = -55; Ly = -50 + o; Rx = 55; Ry = -50 - o; } else if (pa) { Lx = -41; Ly = -16 - g; Rx = 47; Ry = -22 - g * 1.2f; } else if (mu) { Lx = -48; Ly = -34 + bal; Rx = 48; Ry = -34 - bal; } else if (sc == ASCOLTA) { Rx = 50; Ry = -52; } else if (su_) { Rx = 50; Ry = -44; } else if (S.dito) { Rx = 44; Ry = -20; } }
  else { Lx = -34; Ly = -1; Rx = 34; Ry = -1; if (rid) { Rx = 54 + o; Ry = -76; } else if (sc == ASCOLTA) { Rx = 47; Ry = -76; } else if (sc == PENSA) { Lx = -30; Ly = -8; Rx = 22; Ry = -44; } else if (mu) { Lx = -42; Ly = -30 + bal; Rx = 42; Ry = -30 - bal; } else if (pa || sc == DOMANDA || sc == AVVISO) { Lx = -33; Ly = -8; Rx = 52; Ry = -42 - g; } else if (su_) { Lx = -32; Ly = -8; Rx = 53; Ry = -72; } else if (!rel) { Lx = -33; Ly = -6; Rx = 33; Ry = -6; } }
  if (S.preso) { float k = sinf(S.t * 13) * 7; Lx = b ? -46 : -50; Ly = (b ? -58 : -78) + k; Rx = -Lx; Ry = (b ? -58 : -78) - k; }
  if (sc == SUONA) { Lx = b ? -52 : -54; Ly = -70 + o * 1.6f; Rx = -Lx; Ry = -70 - o * 1.6f; }
  if (S.coperto && !no) { Lx = -15; Rx = 15; Ly = Ry = -72; }
  verso(lx, Lx, 130, 15); verso(ly, Ly, 130, 15); verso(rx, Rx, 130, 15); verso(ry, Ry, 130, 15);
  float e0, e1;
  if (S.dito || S.segue) { float dx = (S.dito ? S.px : S.ax) - x.x, dy = (S.dito ? S.py : S.ay) - (y.x - 90), l = hypotf(dx, dy); if (l < 1) l = 1; float m = min(1.f, l / 70); e0 = dx / l * m; e1 = dy / l * m; }
  else { float k = floorf(S.t / 2.6f); if (caso(k) < .45f) e0 = e1 = 0; else { e0 = (caso(k + 7) - .5f) * 1.5f; e1 = (caso(k + 13) - .5f) * .8f; } if (su_ || sc == FOTO) { e0 = .75f; e1 = -.55f; } else if (sc == PENSA) { e0 = .5f; e1 = -.95f; } else if (!rel) e0 = max(.15f, e0); }
  const float v = !S.parla ? S.faccia == TRISTE && S.senza ? .4f + .4f * fabsf(sinf(S.t * 5)) : 0 : S.forza >= 0 ? S.forza : .25f + .75f * fabsf(sinf(S.t * 11) * sinf(S.t * 6.3f + 1)); S.bocca += (v - S.bocca) * min(1.f, dt * 22);
  verso(ex, e0, 170, 19); verso(ey, e1, 170, 19);
  for (Molla *m : {&x, &y, &s, &su, &ride, &salto, &nota, &penzola, &lx, &ly, &rx, &ry, &ex, &ey}) { if (!pronto) m->x = m->a; m->passo(dt); }
  pronto = true;
}

void Alessio::braccio(Tela &c, float sx, float sy, float hx, float hy, uint32_t col, uint32_t om, bool punta) {
  const float w = 15, lato = sx < 0 ? -1 : 1, mx = (sx + hx) / 2 + lato * 9, my = (sy + hy) / 2 + 5, a = atan2f(hy - my, hx - mx), px = hx + cosf(a) * w * .5f, py = hy + sinf(a) * w * .5f, r = w * .5f;
  Via *p = &c.via(); p->ellisse(px + 1, py + 1, r, r); c.riempi(*p, PELLE_O); p = &c.via(); p->ellisse(px, py, r, r); c.riempi(*p, PELLE);
  p = &c.via(); p->muovi(px, py); p->linea(px + cosf(a - lato * 1.3f) * r * 1.15f, py + sinf(a - lato * 1.3f) * r * 1.15f); c.tratto(*p, r * .72f, PELLE);
  if (punta) { p = &c.via(); p->muovi(px, py); p->linea(px + cosf(a) * r * 1.9f, py + sinf(a) * r * 1.9f); c.tratto(*p, r * .62f, PELLE); }
  else { p = &c.via(); for (float k : {-.45f, .05f}) { p->muovi(px + cosf(a + k) * r * .55f, py + sinf(a + k) * r * .55f); p->linea(px + cosf(a + k) * r * .98f, py + sinf(a + k) * r * .98f); } c.tratto(*p, 1.1f, PELLE_O); }
  auto manica = [&](uint32_t q, float ww, float d) { Via &v = c.via(); v.muovi(sx + d, sy + d); v.quad(mx + d, my + d, hx + d, hy + d); c.tratto(v, ww, q); };
  manica(om, w, 0); manica(col, w - 3.5f, -1.2f);
}

void Alessio::gambe(Tela &c, const Stato &S) {
  for (int l : {-1, 1}) {
    if (S.bimbo) {
      float k = scalcia(S, l) * .7f + sinf(S.t * 2.3f + l) * 1.6f + ride.x * sinf(S.t * 17 + l * 2) * 4; const float z = c.ingrandimento(); const int passo = lroundf(k * z); const bool calma = !S.preso && fabsf(ride.x) < .02f && abs(passo) <= 3;
      auto gamba = [&] { Via *p = &c.via(); p->muovi(l * 13, -3); p->quad(l * 28, -4, l * 28, 6 + k); c.tratto(*p, 21, 0x6A789B); p = &c.via(); p->muovi(l * 13, -4); p->quad(l * 27, -5, l * 27, 4 + k); c.tratto(*p, 17, 0x8391B2);
      p = &c.via(); p->ellisse(l * 30, 9 + k, 10, 12, l * .35f); c.volume(*p, 0xFBF6EA, 0xDCD3C2, -2, -2); };
      if (!calma) { gamba(); continue; }              // da fermo si muove di pochi pixel: le pose sono poche e restano pronte
      k = passo / z; c.salva(); c.sposta(l * 22, 4); c.pezzo(chiaveDa(firma({63, l, passo, int(lroundf(z * 100)), c.buio})), 60, 60, [&] { c.sposta(-l * 22, -4); gamba(); }); c.torna(); continue;
    }
    float sw = sinf(S.t * 2 + (l > 0 ? 2.2f : 0)) * 5 * su.x + scalcia(S, l), kx = l * (12 + 3 * su.x), ky = 18 - 13 * su.x, fx = kx + sw * .7f + l * .5f, fy = 42 - 12 * su.x - fabsf(sw) * .25f;
    Via *p = &c.via(); p->muovi(l * 11, -2); p->linea(kx, ky); p->linea(fx, fy - 6); c.tratto(*p, 21, 0x2C4780);
    p = &c.via(); p->muovi(l * 11 - 1.5f, -3); p->linea(kx - 1.5f, ky - 1); p->linea(fx - 1.5f, fy - 7); c.tratto(*p, 17, 0x3F62A3);
    p = &c.via(); p->tondo(fx - 11, fy - 3, 22, 6, 3); c.riempi(*p, 0x6C8AC0);
    p = &c.via(); p->muovi(fx - 11, fy + 10); p->curva(fx - 13, fy - 2, fx + 11, fy - 2, fx + 12 + l * 2, fy + 10); c.volume(*p, 0xE4503B, 0xB93628, -2, -1);
    p = &c.via(); p->tondo(fx - 13, fy + 8, 27, 6, 3); c.riempi(*p, 0xFFF8EA); p = &c.via(); p->muovi(fx - 4, fy + 3); p->linea(fx + 5, fy + 3); c.tratto(*p, 2, 0xFFF8EA);
  }
}

void Alessio::busto(Tela &c, const Stato &S, int ir) {
  const bool b = S.bimbo; const float sp = b ? -43 : -55, q = ir / 3.f * .7f; const uint32_t serie = (b ? 1 : 0) | uint32_t(lroundf(c.ingrandimento() * 100)) << 1;
  const uint32_t M = b ? 0x8E9DBD : 0xF7BC37, Mo = b ? 0x7282A5 : 0xD9942A;
  c.salva(); c.sposta(0, -22);
  c.pezzo(0x10000000u | serie << 8 | (ir + 8), 84, 80, [&] {
    c.sposta(0, 22); Via &p = c.altra(); p.vuota(c.ingrandimento()); p.muovi(-14, sp);
    if (b) { p.curva(-27, sp + 5, -35 - q, -18, -31, 1); p.curva(-26, 12, 26, 12, 31, 1); p.curva(35 + q, -18, 27, sp + 5, 14, sp); }
    else { p.curva(-25, sp + 4, -27, -40, -30 - q, -18); p.curva(-32 - q, 0, -28, 7, -22, 8); p.curva(-8, 12, 10, 12, 22, 8); p.curva(28, 7, 32 + q, 0, 30 + q, -18); p.curva(27, -40, 25, sp + 4, 14, sp); }
    c.volume(p, M, Mo, -6, -3); c.salva(); c.ritaglia(p); Via *v;
    if (b) {
      v = &c.via(); v->ellisse(0, sp + 1, 15, 6); c.riempi(*v, 0x7282A5);
      for (auto &o : {std::array<float, 3>{0, -26, 6}, {-4.5f, -31, 2.6f}, {4.5f, -31, 2.6f}}) { v = &c.via(); v->ellisse(o[0], o[1], o[2], o[2]); c.riempi(*v, 0xC07C45); }
      v = &c.via(); v->ellisse(0, -24, 2.8f, 2.1f); c.riempi(*v, 0xF1D3B0);
    } else {
      for (float y : {-33.f, -17.f}) { v = &c.via(); v->muovi(-50, y - 6); v->quad(0, y + 10, 50, y - 6); c.tratto(*v, 6, 0xFFF6E2); }
      v = &c.via(); v->muovi(-26, 4); v->quad(0, 10, 26, 4); c.tratto(*v, 2, Mo);
    }
    c.torna();
  });
  c.torna();
}

void Alessio::prepara(Tela &c, bool bimbo, float k, Festa festa, int uno) {
  Stato S; S.bimbo = bimbo; S.festa = festa; c.salva(); c.sposta(100, 100); c.scala(k, k); c.intero();
  for (int i = 0; i < 20; i++) if (uno < 0 || uno == i) { if (bimbo) { S.t = i * .137f; gambe(c, S); } if (i < 7) busto(c, S, i - 3); else testa(c, S, (i - 13) * .025f); }
  c.torna();
}

void Alessio::disegna(Tela &c, const Stato &S) {
  const bool b = S.bimbo; const int ir = lroundf(sinf(S.t * (S.scena == NOTTE ? 1.4f : 1.9f)) * 3); const float resp = ir / 3.f, sp = b ? -43 : -55;
  const uint32_t M = b ? 0x8E9DBD : 0xF7BC37, Mo = b ? 0x7282A5 : 0xD9942A;
  c.salva(); c.sposta(roundf(x.x), roundf(y.x + salto.x * .7f)); c.scala(s.x, s.x); c.intero();
  if (S.scena == NOTTE) { dorme(c, S); c.torna(); return; }
  if (S.scena != RIPOSO && !S.preso && S.t - S.caduta > .5f) { c.alfa(.28f); Via &o = c.via(); o.ellisse(2, (b ? 17 : 56) - salto.x * .7f / s.x, b ? 46 : 31, 5); c.riempi(o, 0x280C14); c.alfa(1); }
  if (!b) gambe(c, S);
  busto(c, S, ir);
  if (b) gambe(c, S);
  Via &collo = c.via(); collo.ellisse(0, sp + 1, 11, 7); c.riempi(collo, PELLE_O);
  auto braccia = [&] { braccio(c, -21, sp + 11, lx.x, ly.x, M, Mo); braccio(c, 21, sp + 11, rx.x, ry.x, M, Mo, !b && ride.x <= .4f && (S.scena == SETTIMANA || S.scena == ORE)); };
  if (!S.coperto) braccia();
  c.salva(); c.sposta(0, sp - (b ? 29 : 31) + resp * .8f); c.intero();
  testa(c, S, ex.x * .09f + sinf(S.t * .9f) * .025f + ride.x * sinf(S.t * 9) * .04f + (diMusica(S.scena) && S.suona ? sinf(S.t * 7.2f) * .07f : 0) + constrain(penzola.x * .012f, -.2f, .2f)); c.torna(); if (S.coperto) braccia(); c.torna();
}

/* di notte: raggomitolato sulle cifre, sotto la coperta */
void Alessio::dorme(Tela &c, const Stato &S) {
  const float r = lroundf(sinf(S.t * 1.4f) * 3) / 3.f * 2.2f; Via &p = c.altra(); p.vuota(c.ingrandimento());
  p.muovi(0, 6); p.curva(12, -34 - r, 46, -40 - r, 74, -30 - r); p.curva(100, -40 - r * .6f, 138, -30, 146, 6); c.volume(p, 0x4E63C4, 0x33449A, -4, 5);
  const float B[][2] = {{44, -20}, {72, -8}, {96, -21}, {124, -8}, {52, 0}}; Via *v = &c.via(); for (auto &o : B) v->ellisse(o[0], o[1] - r * .5f, 3, 3); c.riempi(*v, 0xF1C65B);
  v = &c.via(); v->muovi(14, 1); v->quad(22, -22 - r, 44, -32 - r); c.tratto(*v, 8, 0xDDE3F5);
  c.salva(); c.sposta(-6, S.bimbo ? -31 : -30); c.intero(); testa(c, S, -.34f); c.torna();
  v = &c.via(); v->tondo(-30, -5, 46, 13, 6.5f); c.riempi(*v, S.bimbo ? 0x8E9DBD : 0xF7BC37); v = &c.via(); v->ellisse(-32, 1, 7.5f, 7.5f); c.riempi(*v, PELLE);
}

void Alessio::testa(Tela &c, const Stato &S, float rot) {
  const bool b = S.bimbo; const int ig = lroundf(rot / .025f); rot = ig * .025f; const float ri = constrain(ride.x, 0.f, 1.f), ex = this->ex.x, ey = this->ey.x, L = b ? 41 : 35;
  const uint32_t H = b ? 0x50301F : 0x7A4A2B, Ho = b ? 0x392014 : 0x5C351D, Hl = b ? 0x74492F : 0xA56C40, chiave = ((b ? 1 : 0) | uint32_t(lroundf(c.ingrandimento() * 100)) << 1) << 8 | (ig + 64);
  c.pezzo(0x20000000u | chiave, 112, 92, [&] {
    c.gira(rot); Via &f = c.altra();
    for (int l : {-1, 1}) { f.vuota(c.ingrandimento()).ellisse(l * (L + 1), 7, 7.5f, 9.5f, l * .2f); c.volume(f, PELLE, PELLE_O, -1.5f, -1); Via &o = c.via(); o.ellisse(l * (L + 1.5f), 7.5f, 3.2f, 5, l * .2f); c.riempi(o, PELLE_O); }
    f.vuota(c.ingrandimento());
    if (b) { f.muovi(0, -40); f.curva(27, -40, 41, -22, 41, -1); f.curva(41, 6, 42, 11, 40, 18); f.curva(35, 33, 15, 38, 0, 38); f.curva(-15, 38, -35, 33, -40, 18); f.curva(-42, 11, -41, 6, -41, -1); f.curva(-41, -22, -27, -40, 0, -40); }
    else { f.muovi(0, -38); f.curva(23, -38, 35, -22, 35, -4); f.curva(35, 3, 39, 9, 37, 19); f.curva(33, 33, 14, 39, 0, 39); f.curva(-14, 39, -33, 33, -37, 19); f.curva(-39, 9, -35, 3, -35, -4); f.curva(-35, -22, -23, -38, 0, -38); }
    c.volume(f, PELLE, PELLE_O, -3.5f, -3);
  });
  c.salva(); c.gira(rot); Via *p;
  const float R[][2] = {{14, .22f}, {10.5f, .3f}, {7, .3f}};
  const int z = lroundf(c.ingrandimento() * 100);
  for (int l : {-1, 1}) {
    c.salva(); c.sposta(l * (b ? 27 : 25) + ex * 2, 18 - ri * 2);
    c.pezzo(chiaveDa(firma({64, b, z, ig, c.buio})), 32, 32, [&] { c.gira(rot); for (auto &g : R) { c.alfa(g[1]); Via &q = c.via(); q.ellisse(0, 0, g[0] * (b ? .92f : .86f), g[0] * (b ? .74f : .72f)); c.riempi(q, 0xF0634F); } }); c.torna();
  }
  const bool no = S.scena == NOTTE, stanco = S.faccia == STANCO && !no, triste = S.faccia == TRISTE && !no, fe = S.faccia == FELICE && !no; const float giu = triste ? 5 : stanco ? 3 : 0;
  const float dx = b ? 17 : 14.5f, y = b ? 5 : 3, rx = b ? 7.2f : 5.9f, ry = b ? 8.4f : 7.6f, px = ex * 4, py = ey * 3, v = nota.x, ch = S.scena == NOTTE ? 1 : max(max(S.chiusi, ri), stanco ? .42f : fe && (S.carezza > S.t || (!S.dito && S.scena != PARLA)) ? .9f : 0), k = b ? .54f : .5f;
  for (int l : {-1, 1}) {
    c.salva(); c.sposta(l * dx + px, y + py);
    if (ch > .75f) { p = &c.via(); if ((ri > .5f || fe) && !no) p->ellisse(0, 4, 6.2f, 6.2f, 0, PI + .35f, TWO_PI - .35f); else p->ellisse(0, -3, 6.2f, 6.2f, 0, .4f, PI - .4f); c.tratto(*p, 2.6f, 0x3A2119); }
    else {
      c.scala(1, 1 - ch);
      p = &c.via(); p->ellisse(0, 0, rx + 1.8f, ry + 1.1f + v); c.riempi(*p, 0xFFFDF8); p = &c.via(); p->ellisse(ex * 1.8f, ey * 1.4f, rx - .2f, ry - .6f + v * .6f); c.riempi(*p, 0x7F8A35);
      p = &c.via(); p->ellisse(ex * 1.8f, ey * 1.4f, rx * k, ry * k); c.riempi(*p, 0x1D0F0C); p = &c.via(); p->ellisse(ex * 1.8f + 2.2f, ey * 1.4f - 2.8f, b ? 2.5f : 2.1f, b ? 2.5f : 2.1f); p->ellisse(ex * 1.8f - 2.2f, ey * 1.4f + 3, 1.1f, 1.1f); c.riempi(*p, 0xFFFFFF);
      p = &c.via(); p->ellisse(0, 0, rx + 1.8f, ry + 1.1f + v, 0, PI + .3f, TWO_PI - .3f); c.tratto(*p, 2.2f, 0x3A2119);
    }
    c.torna(); const float by = y - ry - 6 - v * 3 - ri * 2 + py * .4f;
    p = &c.via(); p->muovi(l * (dx - 6) + px * .6f, by + (l > 0 ? -.5f : 1) - giu * .6f); p->quad(l * (dx + 1) + px * .6f, by - 4 + giu * .5f, l * (dx + 7) + px * .6f, by + 1.5f + giu * .7f); c.tratto(*p, b ? 2.2f : 3.2f, b ? 0x7A5138 : H);
  }
  const float nx = px * 1.25f, ny = 14 + py, cx = px * .95f, cy = (b ? 25 : 24) + py * .8f;
  p = &c.via(); p->ellisse(nx, ny, b ? 4 : 4.6f, b ? 3 : 3.6f); c.riempi(*p, 0xEFA47C); p = &c.via(); p->ellisse(nx - 1.2f, ny - 1.4f, 1.6f, 1); c.riempi(*p, 0xFFE6CF);
  if (b && ri <= .4f && !S.senza && !S.soffia && !(S.scena == PARLA && S.t - S.ts > .45f) && !(S.scena == AVVISO && S.parla)) { c.salva(); c.sposta(cx, cy - 1 + sinf(S.t * (S.scena == NOTTE ? 1.4f : 3.1f)) * .7f); c.pezzo(chiaveDa(firma({65, z, ig, c.buio})), 40, 44, [&] { c.gira(rot); ciuccio(c, 0, 0, .92f); }); c.torna(); }
  else if (S.bocca > .12f || ri > .4f) {
    const float a = max(S.bocca, ri * .8f), q = ri > .4f ? 10 : 6.5f; Via &m = c.altra(); m.vuota(c.ingrandimento());
    m.muovi(cx - q, cy - 2); m.quad(cx, cy - 4 + (ri > .4f ? 3 : -1), cx + q, cy - 2); m.curva(cx + q, cy + 3 + a * 9, cx - q, cy + 3 + a * 9, cx - q, cy - 2); c.riempi(m, 0x7C1F2A); c.salva(); c.ritaglia(m);
    p = &c.via(); p->ellisse(cx, cy + 5 + a * 4, q * .7f, 4); c.riempi(*p, 0xF0705E); p = &c.via(); if (b) p->rettangolo(cx - 3, cy - 5, 6, 4.4f); else p->rettangolo(cx - q, cy - 6, q * 2, 5); c.riempi(*p, 0xFFFFFF); c.torna();
  } else if (S.scena == NOTTE) { p = &c.via(); p->ellisse(cx, cy - 1, 3.5f, 3.5f, 0, .3f, PI - .3f); c.tratto(*p, 2.5f, 0x8C3B30); }
  else {
    p = &c.via(); if (S.faccia == SORPRESO) p->ellisse(cx, cy + 1, 4, 5, 0, 0, TWO_PI - .02f); else if (triste) { p->muovi(cx - 8, cy + 3); p->quad(cx, cy - 4, cx + 8, cy + 3); } else if (stanco) { p->muovi(cx - 6, cy + 1); p->linea(cx + 6, cy); } else { p->muovi(cx - 9, cy - 2); p->quad(cx, cy + 7 + v * 2, cx + 10, cy - 3.5f); }
    c.tratto(*p, 2.5f, 0x8C3B30);
  }
  if (triste) { p = &c.via(); p->ellisse(-dx - 4 + px, 15 + fmodf(S.t * .45f, 1) * 16, 2.4f, 3.4f); c.riempi(*p, 0x7CC4EE); }
  c.torna(); c.salva(); c.sposta(0, -26);
  c.pezzo(0x30000000u | chiave, 116, 80, [&] {
    c.sposta(0, 26); c.gira(rot); Via &h = c.altra(); h.vuota(c.ingrandimento());
    if (b) { h.muovi(-42, 0); h.curva(-48, -35, -27, -51, -2, -50); h.curva(0, -55, 6, -57, 9, -55); h.curva(7, -53, 7, -51, 8, -49.5f); h.curva(30, -48, 47, -31, 42, 1); h.curva(40, -9, 38, -17, 33, -24); h.curva(33, -19, 32, -16, 30, -13); h.curva(29, -23, 25, -29, 19, -32); h.curva(19, -25, 17, -20, 14, -17); h.curva(14, -25, 10, -30, 4, -32); h.curva(2, -25, -3, -19, -9, -16); h.curva(-7, -23, -9, -29, -12, -31); h.curva(-16, -23, -22, -16, -28, -13); h.curva(-27, -18, -28, -22, -30, -24); h.curva(-37, -17, -40, -9, -42, 0); }
    else { h.muovi(-37, 4); h.curva(-45, -30, -27, -53, 0, -51); h.curva(4, -58, 14, -61, 20, -57); h.curva(15, -56, 13, -53, 13, -50); h.curva(36, -47, 44, -24, 37, 4); h.curva(36, -4, 34, -11, 30, -17); h.curva(27, -12, 20, -12, 14, -20); h.curva(11, -11, -2, -9, -10, -18); h.curva(-13, -10, -22, -8, -28, -13); h.curva(-33, -9, -35, -3, -37, 4); }
    c.volume(h, H, Ho, -3, -3); Via &l = c.via(); l.muovi(-28, -26); l.quad(-22, -41, -7, -43); l.muovi(-19, -26); l.quad(-14, -34, -5, -36); c.tratto(l, 2.4f, Hl);
  });
  c.torna();
  if (S.festa && S.scena != NOTTE) {
    c.salva(); c.sposta(0, -50); c.pezzo(0x74000000u | uint32_t(S.festa) << 18 | chiave, 128, 92, [&] { c.sposta(0, 50); c.gira(rot); cappello(c, S); }); c.torna();
  }
  if (diMusica(S.scena)) {                           // le cuffie
    const float L = b ? 42 : 37; c.salva(); c.gira(rot); p = &c.via(); p->ellisse(0, -4, L + 5, L + 5, 0, PI + .12f, TWO_PI - .12f); c.tratto(*p, 6, 0x2B3A66);
    for (int l : {-1, 1}) { Via &q = c.altra(); q.vuota(c.ingrandimento()); q.tondo(l * (L + 3) - 8, -9, 16, 27, 7.9f); c.volume(q, 0xE4503B, 0xB93628, -2, -2); } c.torna();
  }
}

void Alessio::cappello(Tela &c, const Stato &S) {
  const float L = S.bimbo ? 41 : 36; c.salva(); c.sposta(0, S.bimbo ? -27 : -28); Via &p = c.altra(); auto via = [&]() -> Via & { return p.vuota(c.ingrandimento()); }; via();
  if (S.festa == NATALE) {
    p.muovi(-L + 2, 0); p.curva(-L + 4, -34, 4, -46, 26, -30); p.quad(46, -20, 47, -2); p.quad(36, -14, L - 4, 0); c.volume(p, 0xDB3B34, 0xA82424, -3, -3);
    via().tondo(-L - 3, -5, L * 2 + 4, 13, 6.5f); c.volume(p, 0xFFFFFF, 0xD9DFE8, -1, -2); via().ellisse(47, 0, 7, 7); c.volume(p, 0xFFFFFF, 0xD9DFE8, -1, -2);
  } else if (S.festa == COMPLEANNO) {
    p.muovi(-17, -10); p.linea(5, -48); p.linea(21, -8); p.quad(2, -2, -17, -10); c.volume(p, 0x3FA7C4, 0x2B7D97, -4, 0); c.salva(); c.ritaglia(p);
    Via &v = c.via(); v.muovi(-20, -18); v.linea(24, -26); v.muovi(-14, -32); v.linea(20, -40); c.tratto(v, 5, 0xFFE08A); c.torna(); Via &q = c.via(); q.ellisse(5, -48, 5, 5); c.riempi(q, 0xF0705E);
  } else {
    p.muovi(-22, -6); p.quad(-8, -26, 2, -50); p.quad(12, -48, 20, -40); p.quad(12, -36, 24, -6); c.volume(p, 0x4B3A78, 0x33265A, -4, 0);
    Via &v = c.via(); v.rettangolo(-20, -14, 42, 7); c.riempi(v, 0xF08A32); via().ellisse(0, -4, L + 8, 7); c.volume(p, 0x4B3A78, 0x33265A, -1, -3);
  }
  c.torna();
}

void Alessio::ciuccio(Tela &c, float x, float y, float s) {
  c.salva(); c.sposta(x, y); c.scala(s, s); Via *p = &c.via(); p->ellisse(0, 8, 6.5f, 6.5f, 0, 0, TWO_PI - .02f); c.tratto(*p, 2.4f, 0xD2E1F0);
  Via &q = c.altra(); q.vuota(c.ingrandimento()); q.ellisse(-6, 0, 8, 7.4f); q.ellisse(6, 0, 8, 7.4f); c.volume(q, 0xFBFAF6, 0xD9DFE8, -1, -1.5f); p = &c.via(); p->ellisse(0, 0, 4.4f, 4.4f); c.riempi(*p, 0xDDE3EA); c.torna();
}
