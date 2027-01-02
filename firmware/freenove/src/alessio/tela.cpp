#include "tela.h"
#include <algorithm>

static constexpr int LATI = 900, MASCHERA = 15 * 1024, LAVORO = 330 * 300, VOCI = 400, TETTO = 4300 * 1024;
static inline uint16_t gira16(uint16_t v) { return v << 8 | v >> 8; }

void Via::quad(float cx, float cy, float X, float Y) {
  float x0 = x[n - 1], y0 = y[n - 1]; int k = constrain(int(sqrtf((hypotf(cx - x0, cy - y0) + hypotf(X - cx, Y - cy)) * passi) * .9f), 3, 14);
  for (int i = 1; i <= k; i++) { float t = float(i) / k, u = 1 - t; metti(u * u * x0 + 2 * u * t * cx + t * t * X, u * u * y0 + 2 * u * t * cy + t * t * Y); }
}
void Via::curva(float ax, float ay, float bx, float by, float X, float Y) {
  float x0 = x[n - 1], y0 = y[n - 1]; int k = constrain(int(sqrtf((hypotf(ax - x0, ay - y0) + hypotf(bx - ax, by - ay) + hypotf(X - bx, Y - by)) * passi) * 1.1f), 4, 18);
  for (int i = 1; i <= k; i++) { float t = float(i) / k, u = 1 - t, A = u * u * u, B = 3 * u * u * t, C = 3 * u * t * t, D = t * t * t; metti(A * x0 + B * ax + C * bx + D * X, A * y0 + B * ay + C * by + D * Y); }
}
void Via::ellisse(float cx, float cy, float rx, float ry, float rot, float a0, float a1, bool nuovo) {
  int k = constrain(int(sqrtf(max(rx, ry) * passi) * 5.5f * (a1 - a0) / TWO_PI), 4, 44); float cr = cosf(rot), sr = sinf(rot); bool giro = a1 - a0 > TWO_PI - .01f;
  for (int i = 0; i < (giro ? k : k + 1); i++) { float a = a0 + (a1 - a0) * i / k, X = cosf(a) * rx, Y = sinf(a) * ry; X = (i || !nuovo) ? X : X; float px = cx + X * cr - Y * sr, py = cy + X * sr + Y * cr; if (!i && nuovo) muovi(px, py); else linea(px, py); }
}
void Via::tondo(float X, float Y, float w, float h, float r) {
  ellisse(X + w - r, Y + r, r, r, 0, -HALF_PI, 0); ellisse(X + w - r, Y + h - r, r, r, 0, 0, HALF_PI, false); ellisse(X + r, Y + h - r, r, r, 0, HALF_PI, PI, false); ellisse(X + r, Y + r, r, r, 0, PI, PI + HALF_PI, false);
}

bool Tela::accendi() {
  const auto DENTRO = MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT;
  lati = (Lato *)heap_caps_malloc(LATI * sizeof(Lato), DENTRO); conto = (float *)heap_caps_calloc(520, 4, DENTRO); vivi = (uint16_t *)heap_caps_malloc(LATI * 2, DENTRO);
  maschera = (uint8_t *)heap_caps_malloc(MASCHERA, DENTRO); lavoro = (uint32_t *)ps_malloc(LAVORO * 4); p32 = nullptr;
  return lati && conto && vivi && maschera && lavoro;
}
void Tela::schermo(uint16_t *dove, int r, int c, int righe, int colonne) {
  p16 = dove; p32 = nullptr; w = colonne; h = righe; ns = 0; s = {{0, 1, -1, 0, 320.f - c, -float(r)}, 1, false}; azzera(); libera();
}
void Tela::limita(float x0, float y0, float x1, float y1) {      // solo senza rotazioni: lo schermo girato di un quarto
  const float a = s.m.c * y0 + s.m.e, b = s.m.c * y1 + s.m.e, p = s.m.b * x0 + s.m.f, q = s.m.b * x1 + s.m.f;
  lc0 = max(0, int(lroundf(min(a, b)))); lc1 = min(w, int(lroundf(max(a, b)))); lr0 = max(0, int(lroundf(min(p, q)))); lr1 = min(h, int(lroundf(max(p, q))));
}
void Tela::immagine(const uint16_t *d, int larga, int alta, float X, float Y, int salta) {
  const int y = lroundf(X + s.m.f), x = lroundf(s.m.e - Y) - alta, ca = max(lc0, x), cb = min(lc1, x + alta), ra = max(lr0, y), rb = min(lr1, y + larga); if (ca >= cb || ra >= rb || p32) return;
  for (int r = ra; r < rb; r++) { const uint16_t *q = d + (r - y) * alta - x; uint16_t *z = p16 + r * w; if (salta < 0) memcpy(z + ca, q + ca, (cb - ca) * 2); else for (int c = ca; c < cb; c++) if (q[c] != salta) z[c] = q[c]; }
  c0 = min(c0, ca); c1 = max(c1, cb); r0 = min(r0, ra); r1 = max(r1, rb);
}
void Tela::gira(float r) { float c = cosf(r), n = sinf(r); Matrice m = s.m; s.m.a = m.a * c + m.c * n; s.m.b = m.b * c + m.d * n; s.m.c = m.c * c - m.a * n; s.m.d = m.d * c - m.b * n; }

/* Quanta parte di ogni pixel e' coperta: area con segno, riga per riga (il metodo di font-rs). */
template <class F> void Tela::copri(const Via &p, F riga) {
  int nl = 0; float x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9; const Matrice &m = s.m;
  for (int k = 0; k < p.sotto; k++) {
    int da = p.da[k], a = k + 1 < p.sotto ? p.da[k + 1] : p.n; if (a - da < 2) continue;
    float px = m.a * p.x[a - 1] + m.c * p.y[a - 1] + m.e, py = m.b * p.x[a - 1] + m.d * p.y[a - 1] + m.f;
    for (int i = da; i < a; i++) {
      float x = m.a * p.x[i] + m.c * p.y[i] + m.e, y = m.b * p.x[i] + m.d * p.y[i] + m.f;
      x0 = min(x0, x); x1 = max(x1, x); y0 = min(y0, y); y1 = max(y1, y);
      if (y != py && nl < LATI) lati[nl++] = y > py ? Lato{px, py, x, y, 1} : Lato{x, y, px, py, -1};
      px = x; py = y;
    }
  }
  int ra = max(lr0, int(floorf(y0))), rb = min(lr1, int(ceilf(y1))), ca = max(lc0, int(floorf(x0))), cb = min(lc1, int(ceilf(x1)));
  if (!nl || ra >= rb || ca >= cb) return;
  std::sort(lati, lati + nl, [](const Lato &a, const Lato &b) { return a.y0 < b.y0; });
  int nv = 0, pr = 0; const float W = cb - ca;
  for (int r = ra; r < rb; r++) {
    while (pr < nl && lati[pr].y0 < r + 1) vivi[nv++] = pr++;
    for (int i = 0; i < nv;) {
      const Lato &l = lati[vivi[i]]; if (l.y1 <= r) { vivi[i] = vivi[--nv]; continue; } i++;
      float ya = max(l.y0, float(r)), yb = min(l.y1, float(r + 1)), dy = yb - ya; if (dy <= 0) continue;
      float pend = (l.x1 - l.x0) / (l.y1 - l.y0), xa = l.x0 + (ya - l.y0) * pend - ca, xb = l.x0 + (yb - l.y0) * pend - ca; if (xa > xb) std::swap(xa, xb);
      xa = constrain(xa, 0.f, W); xb = constrain(xb, 0.f, W); float d = dy * l.verso; int i0 = xa, i1 = ceilf(xb); float xf = xa - i0;
      if (i1 <= i0 + 1) { float q = .5f * (xa + xb) - i0; conto[i0] += d - d * q; conto[i0 + 1] += d * q; }
      else {
        float z = 1 / (xb - xa), a0 = .5f * z * (1 - xf) * (1 - xf), f1 = xb - i1 + 1, am = .5f * z * f1 * f1; conto[i0] += d * a0;
        if (i1 == i0 + 2) conto[i0 + 1] += d * (1 - a0 - am);
        else { float a1 = z * (1.5f - xf); conto[i0 + 1] += d * (a1 - a0); for (int q = i0 + 2; q < i1 - 1; q++) conto[q] += d * z; conto[i1 - 1] += d * (1 - (a1 + (i1 - i0 - 3) * z) - am); }
        conto[i1] += d * am;
      }
    }
    riga(r, ca, cb);
  }
  c0 = min(c0, ca); c1 = max(c1, cb); r0 = min(r0, ra); r1 = max(r1, rb);
}

static inline uint16_t mischia(uint16_t sotto, int R, int G, int B, int a) {     // R G B gia' in 5-6-5, a 0-256; pixel coi byte scambiati
  uint16_t d = gira16(sotto); int r = d >> 11, g = d >> 5 & 63, b = d & 31;
  return gira16((r + ((R - r) * a + 128 >> 8)) << 11 | (g + ((G - g) * a + 128 >> 8)) << 5 | (b + ((B - b) * a + 128 >> 8)));
}

void Tela::riempi(const Via &p, uint32_t col) {
  int R = col >> 16 & 255, G = col >> 8 & 255, B = col & 255; if (buio) { const int q = buio * 28; R += (10 - R) * q >> 8; G += (13 - G) * q >> 8; B += (26 - B) * q >> 8; }
  const int r5 = R >> 3, g6 = G >> 2, b5 = B >> 3; uint16_t pieno = gira16(r5 << 11 | g6 << 5 | b5); const float K = 256 * s.al;
  copri(p, [&](int r, int ca, int cb) {
    float somma = 0; const uint8_t *t = nullptr; bool fuori = false;
    if (s.taglio) { if (r < mr0 || r >= mr1) fuori = true; else t = maschera + (r - mr0) * (mc1 - mc0) - mc0; }
    uint16_t *q = p32 ? nullptr : p16 + r * w; uint32_t *z = p32 ? p32 + r * w : nullptr;
    for (int c = ca; c < cb; c++) {
      somma += conto[c - ca]; conto[c - ca] = 0; float f = fabsf(somma); int a = int((f > 1 ? 1 : f) * K + .5f);
      if (fuori || a < 2) continue;
      if (t) { if (c < mc0 || c >= mc1) continue; a = a * (t[c] + (t[c] >> 7)) >> 8; if (a < 2) continue; }
      if (q) q[c] = a >= 254 ? pieno : mischia(q[c], r5, g6, b5, a);
      else { uint32_t d = z[c]; int i = 256 - a; z[c] = min<uint32_t>(255, (255 * a + (d >> 24) * i) >> 8) << 24 | (R * a + (d >> 16 & 255) * i >> 8) << 16 | (G * a + (d >> 8 & 255) * i >> 8) << 8 | (B * a + (d & 255) * i >> 8); }
    }
    conto[cb - ca] = conto[cb - ca + 1] = 0;
  });
}

void Tela::ritaglia(const Via &p) {
  int o[] = {c0, c1, r0, r1}; azzera(); mr0 = mr1 = mc0 = mc1 = 0; bool primo = true; s.taglio = true;
  copri(p, [&](int r, int ca, int cb) {
    if (primo) { primo = false; mc0 = ca; mc1 = cb; mr0 = r; }
    float somma = 0; bool sta = (r - mr0 + 1) * (cb - ca) <= MASCHERA; uint8_t *t = maschera + (r - mr0) * (cb - ca);
    for (int c = ca; c < cb; c++) { somma += conto[c - ca]; conto[c - ca] = 0; if (sta) t[c - ca] = min(255, int(fabsf(somma) * 255)); }
    conto[cb - ca] = conto[cb - ca + 1] = 0; if (sta) mr1 = r + 1;
  });
  c0 = o[0]; c1 = o[1]; r0 = o[2]; r1 = o[3];
}

void Tela::volume(const Via &p, uint32_t col, uint32_t ombra, float dx, float dy) {
  salva(); riempi(p, ombra); ritaglia(p); sposta(dx, dy); riempi(p, col); torna();
}

/* Un tratto e' un contorno: avanti da un lato, mezzo giro in punta, indietro dall'altro. */
void Tela::tratto(const Via &p, float largo, uint32_t col) {
  const float R = largo / 2; bordo.vuota(ingrandimento());
  for (int k = 0; k < p.sotto; k++) {
    int da = p.da[k], n = (k + 1 < p.sotto ? p.da[k + 1] : p.n) - da; if (n < 2) continue;
    const float *x = p.x + da, *y = p.y + da; float a0 = 0; bool primo = true;
    auto arco = [&](float cx, float cy, float a, float b) { int q = max(1, int(ceilf(fabsf(b - a) * sqrtf(R * bordo.passi) * .9f))); for (int i = 0; i <= q; i++) { float t = a + (b - a) * i / q, X = cx + cosf(t) * R, Y = cy + sinf(t) * R; if (primo) { bordo.muovi(X, Y); primo = false; } else bordo.linea(X, Y); } };
    for (int verso = 0; verso < 2; verso++) for (int i = 0; i < n - 1; i++) {
      int A = verso ? n - 1 - i : i, B = verso ? A - 1 : A + 1; if (hypotf(x[B] - x[A], y[B] - y[A]) < 1e-4f) continue;
      float a = atan2f(y[B] - y[A], x[B] - x[A]) + HALF_PI;
      if (primo) { a0 = a; arco(x[A], y[A], a, a); }
      else { float giro = a - a0; while (giro > PI) giro -= TWO_PI; while (giro < -PI) giro += TWO_PI; if (i == 0 && verso) giro = -PI; if (giro < 0) arco(x[A], y[A], a0, a0 + giro); else { arco(x[A], y[A], a0, a0); arco(x[A], y[A], a, a); } a0 = a; }
      arco(x[B], y[B], a, a);
    }
    if (!primo) arco(x[0], y[0], a0, a0 - PI);
  }
  riempi(bordo, col);
}

void Tela::libera1() { int v = 0; for (int i = 1; i < nv; i++) if (voci[i].p.usato < voci[v].p.usato) v = i; free(voci[v].p.col); byte -= voci[v].p.byte; voci[v] = voci[--nv]; }
void Tela::posto(size_t b) { while (nv && heap_caps_get_largest_free_block(MALLOC_CAP_SPIRAM) < b) libera1(); }
Pezzo *Tela::cerca(uint32_t k) { k |= uint32_t(buio) << 20; orologio++; for (int i = 0; i < nv; i++) if (voci[i].chiave == k) { voci[i].p.usato = orologio; return &voci[i].p; } return nullptr; }
Pezzo *Tela::comincia(uint32_t chiave, float pw, float ph) {
  int cw = ceilf(ph), rh = ceilf(pw); if (cw * rh > LAVORO || p32) return nullptr;            // girato: larghezza e altezza si scambiano
  const int b = cw * rh * 3; chiave |= uint32_t(buio) << 20;
  while (nv && (nv >= VOCI || byte + b > TETTO)) libera1();
  Pezzo p; while (!(p.col = (uint16_t *)ps_malloc(b))) { if (!nv) return nullptr; libera1(); }      // memoria a pezzetti: si libera finche' ci sta tutto di fila
  p.alfa = (uint8_t *)(p.col + cw * rh); p.w = cw; p.h = rh; p.byte = b; p.usato = orologio; byte += b; nuovi++; voci[nv] = {chiave, p};
  fuori = s; fns = ns; f16 = p16; fw = w; fh = h; fb[0] = c0; fb[1] = c1; fb[2] = r0; fb[3] = r1;
  fl[0] = lc0; fl[1] = lc1; fl[2] = lr0; fl[3] = lr1;
  p32 = lavoro; w = cw; h = rh; libera(); memset(lavoro, 0, cw * rh * 4); s = {{0, 1, -1, 0, cw / 2.f, rh / 2.f}, 1, false}; return &voci[nv++].p;
}
void Tela::finisci(Pezzo *p) {
  for (int i = 0; i < p->w * p->h; i++) {
    uint32_t v = lavoro[i]; int a = v >> 24; p->alfa[i] = a; if (!a) { p->col[i] = 0; continue; }
    auto g = [&](int c) { return min(255, (c * 255 + a / 2) / a); }; p->col[i] = gira16((g(v >> 16 & 255) >> 3) << 11 | (g(v >> 8 & 255) >> 2) << 5 | g(v & 255) >> 3);
  }
  p32 = nullptr; p16 = f16; w = fw; h = fh; lc0 = fl[0]; lc1 = fl[1]; lr0 = fl[2]; lr1 = fl[3]; s = fuori; ns = fns; c0 = fb[0]; c1 = fb[1]; r0 = fb[2]; r1 = fb[3];
}
void Tela::incolla(const Pezzo &p) {
  int x = roundf(s.m.e - p.w / 2.f), y = roundf(s.m.f - p.h / 2.f), ca = max(lc0, x), cb = min(lc1, x + p.w), ra = max(lr0, y), rb = min(lr1, y + p.h); if (ca >= cb || ra >= rb) return;
  for (int r = ra; r < rb; r++) {
    const uint16_t *q = p.col + (r - y) * p.w - x; const uint8_t *a = p.alfa + (r - y) * p.w - x; uint16_t *d = p16 + r * w;
    for (int c = ca; c < cb; c++) {
      if (c + 4 <= cb) { uint32_t g; memcpy(&g, a + c, 4); if (!g) { c += 3; continue; } if (g == 0xFFFFFFFFu) { memcpy(d + c, q + c, 8); c += 3; continue; } }      // quattro alla volta dove e' tutto pieno o tutto vuoto
      int k = a[c]; if (!k) continue; if (k > 252) d[c] = q[c]; else { uint16_t v = gira16(q[c]); d[c] = mischia(d[c], v >> 11, v >> 5 & 63, v & 31, k + (k >> 7)); } }
  }
  c0 = min(c0, ca); c1 = max(c1, cb); r0 = min(r0, ra); r1 = max(r1, rb);
}
