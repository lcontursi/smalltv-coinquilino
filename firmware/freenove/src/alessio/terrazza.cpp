#include "terrazza.h"
#include "icone.h"
#include "../comune/schermo.h"
#include <array>

static constexpr int FX = 316, FW = 312, FH = 222;   // il foglio: centro e misure
enum Fase { GIORNO, ALBA, TRAMONTO, SERA };
static const uint32_t PAL[][4] = {{0x86BFCB, 0xA9D3D3, 0x2C7E93, 0x5FA6B0}, {0xF3C6A6, 0xF5DFC4, 0x5C93A0, 0x93BDBF}, {0xF0A07C, 0xF6C292, 0x3F6C86, 0xE2A683}, {0x33426F, 0x45568A, 0x1F3357, 0x3C5583}, {0x090D1C, 0x0B1022, 0x0A1626, 0x10243A}};
static Fase fase(int m) { return m < 390 ? SERA : m < 480 ? ALBA : m < 1080 ? GIORNO : m < 1200 ? TRAMONTO : SERA; }

static int reteX(Scena s) { return inBarra(s) ? 128 : s == RIPOSO || s == NOTTE ? 236 : 210; }      // il segno «senza rete», dove c'e' posto
static Riq cartello(bool riposo) { const int x = riposo ? 86 : 390; return {x - 70, 126 - (riposo ? 0 : 90), x + 76, 126 - (riposo ? 0 : 90) + 134}; }      // dove Alessio non c'e'

bool Terrazza::accendi() {
  const size_t n = LARGO * ALTO * 2; bool ok = (fondo = (uint16_t *)ps_malloc(n)) && (carta16 = (uint16_t *)ps_malloc(FOGLIO_W * FOGLIO_H * 2)); for (auto &c : cieli) ok = ok && (c = (uint16_t *)ps_malloc(n));
  dietro = cieli[0]; if (ok) pulisci(); return ok;
}

void Terrazza::prepara(Tela &c) {
  static uint16_t niente[8]; c.schermo(niente, 0, 0, 1, 8); rFoglio = {0, 0, LARGO, ALTO}; foglio(c, rFoglio);
  for (int q : {34, 60}) { T = fs.x = q; for (const char *s : {"0123456789", "1234567890", ":", "0:"}) { ora = testoDa(s); cifre(c); } }
}

void Terrazza::cielo(Tela &c) {
  const Fase f = fase(k.minuti); const Cielo cl = k.cieloV; const bool sera = f == SERA; const float n = k.notte;
  const uint32_t velo[] = {0, 0x9AA9B4, 0x8A9AA8, 0x4E5B72, 0xE3EAF0}; const float quanto[] = {0, .22f, .12f, .5f, .4f};
  auto col = [&](int i, bool v) { uint32_t q = PAL[f][i]; if (v && cl) q = mix(q, sera ? mix(velo[cl], 0x33426F, .7f) : velo[cl], quanto[cl]); return mix(q, PAL[4][i], n); };
  auto D = [&](uint32_t a, uint32_t b) { return mix(sera ? mix(a, 0x28336B, .6f) : f == TRAMONTO ? mix(a, 0xE08A5A, .16f) : a, b, n); };
  // tre cieli gia' dipinti: trascinando il sole si passa spesso dagli stessi
  int q = 0; for (int i = 0; i < 3; i++) { if (firme[i] == firmaCielo) { dietro = cieli[i]; usati[i] = ++giri; return; } if (usati[i] < usati[q]) q = i; }
  dietro = cieli[q]; firme[q] = firmaCielo; usati[q] = ++giri; c.schermo(dietro, 0, 0, LARGO, ALTO); retto(c, 0, 0, 480, 320, col(0, true));
  Via *p = &c.via(); p->muovi(0, 210); for (int x = 0; x <= 480; x += 40) p->linea(x, 118 + sinf(x * .021f) * 13); p->linea(480, 210); c.riempi(*p, col(1, true));
  retto(c, 0, 178, 480, 96, col(2, false));
  const struct { float x, y, w; uint32_t q; } case_[] = {{-6, 176, 58, 0xF4E1B8}, {48, 200, 44, 0xE88F72}, {88, 186, 36, 0xF9EFD6}, {424, 190, 62, 0xF4E1B8}, {396, 210, 34, 0xF9EFD6}};
  for (auto &h : case_) { Via &v = c.altra(); v.vuota(1); v.rettangolo(h.x, h.y, h.w, 280 - h.y); conOmbra(c, v, D(h.q, 0x121628)); if (cl == NEVE) { v.vuota(1); v.tondo(h.x - 2, h.y - 5, h.w + 4, 9, 4); c.riempi(v, D(0xFFFFFF, 0x2A3040)); } }
  for (auto &w : {std::array<float, 2>{8, 194}, {28, 194}, {60, 216}, {98, 204}, {436, 208}, {456, 208}}) { p = &c.via(); p->tondo(w[0], w[1], 10, 15, 5); p->rettangolo(w[0], w[1] + 7, 10, 8); c.riempi(*p, mix(sera ? 0xFFD777 : 0x3C6E86, 0x6B5320, n)); }
  c.alfa(.25f); retto(c, 0, 254, 480, 8, OMBRA); c.alfa(1); retto(c, 0, 261, 480, 60, D(0xC24E37, 0x170F18)); retto(c, 0, 261, 480, 9, cl == NEVE ? D(0xF4F8FB, 0x2A3040) : D(0xDB6B4C, 0x1F1420));
  for (int i = 0; i < 7; i++) retto(c, i * 76 - 20, 288 + i % 2 * 4, 44, 3, D(0xA63E2C, 0x110B13));
  if (n > .5f) { c.alfa(.75f); p = &c.via(); p->ellisse(66, 62, 20, 20); c.riempi(*p, 0xC9A85A); c.alfa(1); p = &c.via(); p->ellisse(75, 56, 18, 18); c.riempi(*p, col(0, true)); }
}

void Terrazza::sporca(Riq r) {
  r = {max(0, r.x0), max(0, r.y0), min(LARGO, r.x1), min(ALTO, r.y1)}; if (r.vuoto()) return;
  auto area = [](const Riq &a) { return (a.x1 - a.x0) * (a.y1 - a.y0); };
  for (int i = 0; i < n; i++) {                      // due riquadri diventano uno solo se conviene: la pioggia sfiora il foglio, ma non deve ridisegnarlo tutto
    Riq &q = cambiati[i]; const Riq u = {min(q.x0, r.x0), min(q.y0, r.y0), max(q.x1, r.x1), max(q.y1, r.y1)};
    if (n < 20 && area(u) > area(q) + area(r)) continue;
    r = u; q = cambiati[--n]; i = -1;
  }
  if (n < 20) cambiati[n++] = r;
}
void Terrazza::segna(int i, uint32_t f, const Riq &r) { if (strato[i].firma == f) return; sporca(strato[i].r); sporca(r); strato[i] = {f, r}; }

void Terrazza::passo(const Casa &nuova, Stato &S, float dt) {
  t = S.t; n = 0; const int vecchie = k.lettere, vecchia = k.pagina; const uint32_t frase = k.frase;
  // la frase letta resta scritta mentre il foglio se ne va
  auto righe = nuova.frase ? std::vector<std::vector<Testo>>() : k.pagine; const int qp = k.pagina, let = k.lettere; k = nuova; if (!k.frase) { k.pagine = righe; k.pagina = qp; k.lettere = let; }
  const Scena sc = k.scena; const bool ri = sc == RIPOSO, no = sc == NOTTE, pa = sc == PARLA || sc == PENSA || sc == ASCOLTA; if (pa) pensa = sc == PENSA ? 1 : sc == ASCOLTA ? 2 : 0;      // 1 ci penso, 2 ti ascolto
  struct { float T, x, y; } O = {60, 316, 312}; if (ri || no) O = {126, 240, 265}; else if ((sc == SETTIMANA && k.righeG.empty()) || sc == ORE) O = {104, 312, sc == ORE ? 262.f : 250.f}; else if (sc == DISEGNO) O = {48, 78, 50}; else if (inBarra(sc)) O = {34, 190, 306};
  T = O.T; ora = testoDa(k.ora.c_str()); const float larga = scrittaLarga(ora, true, T) + (ri ? 40 : 0);
  auto va = [&](Molla &m, float a, float K, float d) { m.a = a; m.k = K; m.d = d; if (!pronto) m.x = a; m.passo(dt); if (fabsf(m.a - m.x) < .2f && fabsf(m.v) < 1) { m.x = m.a; m.v = 0; } };
  va(fs, T, 70, 15); va(cx, ri ? 480 - 12 - larga / 2 : O.x, 70, 15); va(cy, O.y, 70, 15); if (ri) sinistra = cx.a - larga / 2; va(gap, ri ? 20 : 0, 70, 15); va(nuvola, ri || sc == ORE ? 0 : -190, 60, 12); va(sole, k.ore * 29, 200, 24); va(piano, k.piano, 110, 17); va(fila, k.barra ? 0 : 64, 90, 16);
  const bool ex = sc == CARICA || sc == SUONA || sc == BOTTIGLIA || sc == SPEDIRE || sc == AVVISO || sc == ALTRO || sc == TEMPI || sc == IMPOSTA || sc == WIFI_ || sc == RADIO; if (ex) ultimaE = sc;
  const bool qui[QUANTE] = {sc == SETTIMANA, sc == CASA, sc == MUSICA, sc == FOTO, sc == DOMANDA, ex, sc == DISEGNO}; for (int i = 0; i < QUANTE; i++) va(pag[i], qui[i] ? 0 : -270, i ? 60 : 55, i ? 11 : 10);
  va(carta, pa ? 0 : -270, 60, 11);
  size_t i = 0; while (i < ora.size() && ora[i] != ':') i++;
  const Testo prima(ora.begin(), ora.begin() + i), punti(1, ':'); S.colonna = cx.a - larga / 2 + scrittaLarga(prima, true, T) + (ri ? 20 : 0) + scrittaLarga(punti, true, T) / 2;

  const uint32_t fc = firma({fase(k.minuti), k.cieloV, k.notte}); const bool tutto = fc != firmaCielo; firmaCielo = fc;
  const int ny = roundf(nuvola.x), fy = roundf(carta.x + (sc == PARLA ? k.tira : 0)), ox = roundf(sole.x), osc = lroundf(sinf(t * .8f) * 2);
  segna(0, k.notte ? 1 : firma({int(t * 3)}), {126, 186, 396, 214});
  const bool cade = !k.notte && (k.cieloV == PIOGGIA || k.cieloV == TEMPORALE || k.cieloV == NEVE); segna(1, cade ? firma({int(t * 1000)}) : 1, cade ? Riq{ox + 8, 80, ox + 180, 190} : Riq{});
  segna(2, firma({ny, ox, osc, k.cieloV, int(firma({int(k.gradiV.toInt()), int(k.gradiV.length())}))}), ny > -180 ? Riq{ox + 2, ny - 38, ox + 166, ny + 138} : Riq{});
  const bool lampo = !k.notte && k.cieloV == TEMPORALE && ny > -180 && fmodf(t, 7) < .12f; segna(3, lampo + 2, lampo ? Riq{0, 150, 480, 178} : Riq{});
  const float w = scrittaLarga(ora, true, T) * fs.x / T + gap.x * 2; rOra = {int(cx.x - w / 2) - 6, int(cy.x - fs.x * .78f), int(cx.x + w / 2) + 10, int(cy.x + fs.x * .1f) + 4};
  uint32_t fo = firma({int(fs.x * 10), int(cx.x * 4), int(cy.x * 4), int(gap.x * 4), k.notte}); for (uint16_t q : ora) fo = fo * 31 + q; segna(4, fo | 1, rOra);
  rFoglio = fy > -260 ? Riq{FX - 166, fy - 18, FX + 166, fy + 14 + FH + 22} : Riq{};
  segna(5, firma({fy, int(k.frase ? k.frase : frase), k.pagina, pensa, sc == PARLA ? int(max(0.f, k.tira - 40)) : 0}), rFoglio);
  segna(39, pensa && !rFoglio.vuoto() ? firma({int(t * 15)}) : 1, pensa && !rFoglio.vuoto() ? pensa == 2 ? Riq{232, fy + 122, 396, fy + 194} : Riq{260, fy + 128, 372, fy + 172} : Riq{});
  if (!pensa && k.lettere != vecchie && k.pagina == vecchia && !rFoglio.vuoto() && k.pagina < int(k.pagine.size())) {          // solo le righe dove sono arrivate lettere nuove
    int da = 0, r = 0; for (auto &q : k.pagine[k.pagina]) { const int a = da + q.size() + 1; if (k.lettere > da && vecchie < a) sporca({176, fy + 72 + r * 37 - 32, 470, fy + 72 + r * 37 + 14}); da = a; r++; }
  }
  { const int q = reteX(sc); segna(6, k.staccata ? firma({q}) : 1, k.staccata ? Riq{q - 16, 284, q + 18, 312} : Riq{}); }
  const bool cassa = sc != DISEGNO && sc != SPEDIRE; const int vx = cassaX(sc), yf_ = roundf(fila.x); segna(7, !cassa ? 1 : firma({k.muto || !k.volume, k.notte, vx}), cassa ? Riq{vx - 22, 272, vx + 22, 316} : Riq{});
  const bool su = yf_ < 48 && !no; segna(38, su ? firma({yf_, inBarra(sc) ? int(sc) : 0, k.d && k.d->sola}) : 1, su ? Riq{iconaX(0) - 22, 272 + yf_, iconaX(3) + 22, 320} : Riq{});
  segna(8, k.mostra < 0 ? 1 : firma({k.mostra, ri}), k.mostra < 0 ? Riq{} : cartello(ri));
  segnaPagine();
  if (tutto || !pronto) { n = 0; sporca({0, 0, LARGO, ALTO}); }
  pronto = true; rifai = tutto;
}

void Terrazza::appeso(Tela &c) {
  const int y = roundf(nuvola.x); if (y < -180) return; const int osc = lroundf(sinf(t * .8f) * 2); const Testo g = testoDa((k.gradiV + "°").c_str());
  c.salva(); c.sposta(84 + roundf(sole.x), y + 50); c.pezzo(0x40000000u | uint32_t(k.cieloV) << 24 | (firma({int(k.gradiV.toInt()), int(k.gradiV.length())}) & 0x1FFF) << 4 | (osc + 2), 164, 172, [&] {
    c.sposta(0, -50); c.gira(osc * .014f); Via *v = &c.via(); v->muovi(-30, -60); v->linea(-30, 40); v->muovi(34, -60); v->linea(34, 40); c.tratto(*v, 1.4f, 0xF7F1E3); Via &p = c.altra(); p.vuota(1);
    if (k.cieloV == SOLE) {
      for (int i = 0; i < 24; i++) { float r = i % 2 ? 47 : 60, q = i * TWO_PI / 24; p.linea(3 + cosf(q) * r, 62 + sinf(q) * r); } conOmbra(c, p, 0xF5A63A, 4);
      v = &c.via(); v->ellisse(3, 62, 42, 42); c.riempi(*v, 0xFFD25E); scrivi(c, g, false, 38, 7, 75, 0x4A2A14, .5f); return;
    }
    const bool te = k.cieloV == TEMPORALE; if (te) { Via &b = c.altra(); b.vuota(1); const float B[][2] = {{26, 70}, {2, 100}, {18, 99}, {8, 122}, {42, 90}, {26, 91}, {38, 70}}; for (auto &q : B) b.linea(q[0], q[1]); conOmbra(c, b, 0xFFD25E, 2); }
    p.muovi(-62, 78); p.curva(-78, 48, -46, 32, -34, 42); p.curva(-26, 10, 26, 10, 32, 38); p.curva(62, 30, 76, 62, 58, 78); conOmbra(c, p, te ? 0x6F7D96 : 0xFBF7EC, 4); scrivi(c, g, false, 40, 3, 71, te ? 0xFFFFFF : 0x2A3A5E, .5f);
  }); c.torna();
}

void Terrazza::pioggia(Tela &c) {
  Via &v = c.via(); const float ox = roundf(sole.x);
  if (k.cieloV == NEVE) { for (int i = 0; i < 12; i++) { float u = fmodf(t * .16f + i * .37f, 1), x = ox + 20 + i * 13 % 122 + sinf(t + i) * 5; v.ellisse(x, 82 + u * 96, 2.6f, 2.6f); } c.riempi(v, 0xFFFFFF); return; }
  for (int i = 0; i < 11; i++) { float u = fmodf(t * .75f + i * .37f, 1), x = ox + 24 + i * 13 % 116 + i % 3 * 8 - u * 10, y = 84 + u * 92; v.muovi(x, y); v.linea(x - 2.5f, y + 9); }
  c.tratto(v, 2.4f, 0xD7EEF0);
}

void Terrazza::cifre(Tela &c) {
  const float r = fs.x / T; float x = cx.x - (scrittaLarga(ora, true, T) * r + gap.x * 2) / 2; int i = 0;
  for (uint16_t ch : ora) {
    const Testo una(1, ch); const float w0 = scrittaLarga(una, true, T), w = w0 * r; const int q = i++ % 2; if (ch == ':') x += gap.x; const uint32_t col = mix(q ? 0xFFE3A6 : 0xFFF4DA, 0x7A6238, k.notte);
    auto disegna = [&] { c.gira(q ? .012f : -.014f); c.alfa(.32f); scrivi(c, una, true, T, T * .032f, T * .04f, OMBRA, .5f); c.alfa(1); scrivi(c, una, true, T, 0, 0, col, .5f); };
    c.salva(); c.sposta(roundf(x + w / 2), roundf(cy.x));
    if (fabsf(r - 1) > .01f) { c.scala(r, r); disegna(); }                                       // mentre cambia misura: curve vere
    else { const int su = int(T * .34f); c.sposta(0, -su); c.pezzo(0x50000000u | uint32_t(k.notte) << 27 | uint32_t(T) << 9 | q << 8 | (ch & 255), (int(w0 / 2) + 8) * 2, int(T * .6f) * 2, [&] { c.sposta(0, su); disegna(); }); }
    c.torna(); x += w + (ch == ':' ? gap.x : 0);
  }
}

void Terrazza::foglio(Tela &c, const Riq &r) {
  if (!tocca(r, rFoglio)) return; const int y = rFoglio.y0 + 18; appesa(c, y, FH);
  if (k.scena == PARLA && k.tira > 40) { const int q = ceilf((k.tira - 40) / 70 * 8); Via &v = c.via(); v.muovi(316, y + 16); for (int i = 1; i <= q; i++) v.linea(316 + (i % 2 ? 8 : -6), y + 16 + i * 27); c.tratto(v, 3, 0x8A7748); }
  if (pensa) { c.salva(); c.sposta(316, y + 80); c.pezzo(chiaveDa(firma({62, pensa})), 282, 60, [&] { scrivi(c, testoDa(pensa == 2 ? "Ti ascolto" : "Ci penso"), false, 42, 0, 12, INK, .5f); }); c.torna(); }      // pronta: qui sotto si ridisegna quindici volte al secondo
  if (pensa == 2) {                                  // le barre seguono la voce: se non si muovono, non ti sente
    Via &v = c.via();
    for (int i = 0; i < 7; i++) { const float h = 14 + roundf(min(1.f, k.sente * 1.3f) * (.45f + .55f * fabsf(sinf(t * 7 + i * 1.7f))) * 52); v.tondo(238 + i * 23, y + 158 - h / 2, 14, h, 6.9f); } c.riempi(v, ROSSO); return;
  }
  if (pensa) { for (int i = 0; i < 3; i++) { const float u = max(0.f, sinf(t * 5 - i * .8f)); tondo(c, 276 + i * 40, y + 156 - u * 12, 11, mix(SABBIA, ROSSO, u)); } return; }
  if (k.pagina >= int(k.pagine.size())) return; int n = k.lettere, i = 0;
  for (auto &q : k.pagine[k.pagina]) { const int b = y + 72 + 37 * i++; if (n > 0 && b - 32 < r.y1 && b + 14 > r.y0) scriviPronta(c, q, 32, 180, b, INK, n); n -= q.size() + 1; }
  const int p = k.pagine.size(); if (p > 1) for (int i = 0; i < p; i++) { Via &v = c.via(); v.ellisse(316 + (i - (p - 1) / 2.f) * 16, y + 249, 5, 5); c.riempi(v, i == k.pagina ? ROSSO : 0xE3D3AE); }
}

/* un foglio appeso, sempre uguale: ci si scrive sopra */
void Terrazza::appesa(Tela &c, float y, int alta) {
  c.salva(); c.sposta(FX, roundf(y) + 14 + alta / 2); c.pezzo(0x60000000u | alta, FW + 16, alta + 60, [&] {
    const float w = FW / 2, h = alta / 2; Via *v = &c.via(); for (int x : {-130, 134}) { v->muovi(x, -h - 30); v->linea(x, -h + 10); } c.tratto(*v, 2, 0xF7F1E3);
    Via &p = c.altra(); p.vuota(1); p.muovi(-w, -h + 4); p.linea(w, -h); p.linea(w - 4, h - 4); p.linea(-w + 5, h); conOmbra(c, p, 0xFFF6E0, 5); v = &c.via(); for (int x : {-130, 134}) v->ellisse(x, -h + 13, 4.5f, 4.5f); c.riempi(*v, ROSSO);
  }); c.torna();
}

void icona24(Tela &c, const uint8_t *d, size_t quanti, float k, uint32_t col) {
  Via &v = c.altra(); v.vuota(1); bool capo = true; for (size_t i = 0; i < quanti; i += 2) { if (d[i] == 255) { capo = true; i--; continue; } const float a = (d[i] * .1f - 12) * k, b = (d[i + 1] * .1f - 12) * k; if (capo) v.muovi(a, b); else v.linea(a, b); capo = false; } c.riempi(v, col);
}
/* le icone sul pavimento: quella della pagina aperta e' piena, con una lineetta; l'altoparlante c'e' sempre: un tocco zittisce tutta la scheda, trascinandolo cambia il volume */
void Terrazza::barra(Tela &c, const Riq &r) {
  const uint32_t col = mix(CARTA, 0x7A6238, k.notte);
  auto una = [&](int quale, const uint8_t *d, size_t quanti, int x, int y, bool su) {
    c.salva(); c.sposta(x, 294 + y); c.pezzo(0x90000040u | quale << 2 | su << 1 | k.notte, 46, 52, [&] {
      c.alfa(su ? 1 : .62f); icona24(c, d, quanti, 1.25f, col);
      if (su) tondino(c, -9, 19, 18, 4, 2, col);
    }); c.torna();
  };
  const Scena s = k.scena; const int y = roundf(fila.x), radio = k.d && !k.d->radio.empty(), qui = !inBarra(s) ? -1 : s == RADIO ? 2 : s == MUSICA && radio ? 3 : s >= ALTRO ? 3 : s - SETTIMANA;
  if (tocca(r, strato[38].r)) { const bool sola = k.d && k.d->sola; una(0, I_SETTIMANA, sizeof I_SETTIMANA, iconaX(sola), y, qui == 0); if (!sola) una(1, I_CASA, sizeof I_CASA, iconaX(1), y, qui == 1); if (radio) una(6, I_RADIO, sizeof I_RADIO, iconaX(2), y, qui == 2); else una(2, I_MUSICA, sizeof I_MUSICA, iconaX(2), y, qui == 2); una(3, I_ALTRO, sizeof I_ALTRO, iconaX(3), y, qui == 3); }
  if (tocca(r, strato[7].r)) { if (!k.muto && k.volume) una(4, I_VOCE, sizeof I_VOCE, cassaX(s), 0, false); else una(5, I_MUTA, sizeof I_MUTA, cassaX(s), 0, false); }
}

void Terrazza::strati(Tela &c, const Riq &r) {
  const Fase f = fase(k.minuti); if (tocca(r, {126, 186, 396, 214})) for (int i = 0; i < 6; i++) retto(c, 128 + int(roundf(i * 97 + t * 3)) % 232, 188 + i % 3 * 11, 34, 2, mix(PAL[f][3], PAL[4][3], k.notte));
  if (!k.notte && k.cieloV >= PIOGGIA && tocca(r, strato[1].r)) pioggia(c);
  if (tocca(r, strato[2].r)) appeso(c);
  if (strato[3].firma == 3) retto(c, 0, 150, 480, 28, 0xFFF6D8);
  barra(c, r);
  if (tocca(r, strato[59].r)) {                      // il pulsantone
    const bool giu = k.pulsGiu, sola = k.d && k.d->sola; c.salva(); c.sposta(PULS_X, PULS_Y + (giu ? 3 : 0)); c.pezzo(chiaveDa(firma({66, giu, sola})), PULS_R * 2 + 14, PULS_R * 2 + 14, [&] {
      Via &p = c.altra(); p.vuota(1); p.ellisse(0, 0, PULS_R, PULS_R); conOmbra(c, p, giu ? mix(ROSSO, INK, .25f) : ROSSO, giu ? 1 : 4); if (sola) icona24(c, I_VOCE, sizeof I_VOCE, 2.3f, 0xFFFFFF); else icona24(c, I_PARLAGLI, sizeof I_PARLAGLI, 2.3f, 0xFFFFFF);
    }); c.torna();
  }
  if (tocca(r, strato[57].r)) festa(c);
  sotto(c, r); if (tocca(r, strato[58].r)) aereo(c); panni(c, r); if (tocca(r, rOra)) cifre(c);
  pagine(c, r);
  if (k.mostra >= 0 && tocca(r, strato[8].r)) {
    const float x = (strato[8].r.x0 + strato[8].r.x1) / 2, y = strato[8].r.y0 + 4; Via &v = c.altra(); v.vuota(1); v.tondo(x - 68, y, 136, 122, 14); conOmbra(c, v, 0xFFF6E0, 4);
    scrivi(c, testoDa(String(k.mostra).c_str()), true, 72, x, y + 70, INK, .5f); retto(c, x - 52, y + 90, 104, 12, 0xE3D3AE); if (k.mostra) retto(c, x - 52, y + 90, 1.04f * k.mostra, 12, ROSSO);
  }
  if (k.staccata && tocca(r, strato[6].r)) { c.salva(); c.sposta(reteX(k.scena), 298); if (k.notte) c.alfa(.45f); Via *v = &c.via(); for (int q : {6, 12}) v->ellisse(0, 6, q, q, 0, -2.3f, -.84f); v->muovi(-10, -8); v->linea(10, 10); c.tratto(*v, 2.6f, 0xFFF4DA); v = &c.via(); v->ellisse(0, 6, 2.2f, 2.2f); c.riempi(*v, 0xFFF4DA); c.torna(); }
}

void Terrazza::aggiorna(Tela &c, uint16_t *lavoro, int posti) {
  if (rifai) { rifai = false; cielo(c); }
  for (int i = 0; i < n; i++) {
    Riq &q = cambiati[i]; const int c0 = (ALTO - q.y1) & ~7, c1 = min(ALTO, (ALTO - q.y0 + 7) & ~7), w = c1 - c0, passo = posti / 2 / w; q.y0 = ALTO - c1; q.y1 = ALTO - c0;
    for (int x = q.x0; x < q.x1; x += passo) {       // a strisce che stanno nella memoria veloce
      const int x1 = min(q.x1, x + passo); for (int r = x; r < x1; r++) memcpy(lavoro + (r - x) * w, dietro + r * ALTO + c0, w * 2);
      c.schermo(lavoro, x, c0, x1 - x, w); strati(c, {x, q.y0, x1, q.y1});
      for (int r = x; r < x1; r++) memcpy(fondo + r * ALTO + c0, lavoro + (r - x) * w, w * 2);
    }
  }
}
