#include "scritte.h"

extern const uint8_t font[] asm("_binary_dati_fredoka_bin_start");
struct Voce { uint16_t cp; int16_t largo; uint32_t dove; };
static const Voce *cerca(uint16_t cp, bool grassa) {
  const uint16_t *n = (const uint16_t *)font; const Voce *v = (const Voce *)(font + 4) + (grassa ? n[0] : 0); int q = grassa ? n[1] : n[0];
  for (int i = 0; i < q; i++) if (v[i].cp == cp) return v + i;
  return nullptr;
}
Testo testoDa(const char *s) {
  Testo t; const uint8_t *p = (const uint8_t *)s;
  while (*p) {
    uint32_t c = *p++; int n = c < 0x80 ? 0 : c < 0xC0 ? -1 : c < 0xE0 ? 1 : c < 0xF0 ? 2 : 3; if (n < 0) continue;
    if (n) { c &= 0x3F >> n; while (n-- && (*p & 0xC0) == 0x80) c = c << 6 | (*p++ & 0x3F); }
    if (c == '\n' || c == 0xA0) c = ' ';
    if (c < 0x10000 && cerca(c, false)) t.push_back(c);                                          // faccine e segni che il carattere non ha: via
  }
  return t;
}
float scrittaLarga(const Testo &t, bool grassa, float px) { float w = 0; for (uint16_t q : t) if (auto *v = cerca(q, grassa)) w += v->largo; return w * px / 1000; }

float adatta(const Testo &t, bool g, float px, float largo, float minimo) { const float w = scrittaLarga(t, g, px); return w <= largo ? px : max(minimo, floorf(px * largo / w)); }

static void lettera(Tela &c, const Voce *v, float px, float x, float y, uint32_t col) {
  const int16_t *d = (const int16_t *)(font + v->dove); int nc = *d++; if (!nc) return; Via &p = c.via(); const float k = px / 1000;
  while (nc--) {                                     // TrueType: fra due punti di controllo ce n'e' uno sottinteso a meta'
    int n = *d++; const int16_t *q = d; d += n * 2;
    auto X = [&](int i) { return x + (q[i % n * 2] >> 1) * k; }; auto Y = [&](int i) { return y - q[i % n * 2 + 1] * k; }; auto su = [&](int i) { return q[i % n * 2] & 1; };
    int a = 0; while (a < n && !su(a)) a++;
    if (a == n) continue;                            // prepara.py mette sempre almeno un punto sulla curva
    p.muovi(X(a), Y(a));
    for (int i = a + 1; i <= a + n;) {
      if (su(i)) { if (i < a + n) p.linea(X(i), Y(i)); i++; }
      else if (su(i + 1)) { p.quad(X(i), Y(i), X(i + 1), Y(i + 1)); i += 2; }
      else { p.quad(X(i), Y(i), (X(i) + X(i + 1)) / 2, (Y(i) + Y(i + 1)) / 2); i++; }
    }
  }
  c.riempi(p, col);
}
void scrivi(Tela &c, const Testo &t, bool grassa, float px, float x, float y, uint32_t col, float centro, int quante) {
  if (centro) x -= scrittaLarga(t, grassa, px) * centro;
  for (uint16_t q : t) { if (quante-- <= 0) return; if (auto *v = cerca(q, grassa)) { lettera(c, v, px, x, y, col); x += v->largo * px / 1000; } }
}
void scriviPronta(Tela &c, const Testo &t, int px, float x, float y, uint32_t col, int quante) {
  for (uint16_t q : t) {
    if (quante-- <= 0) return; auto *v = cerca(q, false); if (!v) continue; const float w = v->largo * px / 1000.f;
    if (q != ' ') {
      const int lx = (int(w) / 2 + 3) * 2, ix = floorf(x), quarto = (x - ix) * 4; c.salva(); c.sposta(ix + lx / 2 - 3, roundf(y) - px * 3 / 8); c.intero();
      c.pezzo(0x70000000u | uint32_t(quarto) << 24 | uint32_t(px) << 16 | q, lx, px * 3 / 2 & ~1, [&] { lettera(c, v, px, quarto / 4.f - lx / 2 + 3, px * 3 / 8, col); }); c.torna();
    }
    x += w;
  }
}

std::vector<std::vector<Testo>> impagina(const char *utf8, float largo, int maxR, float px) {
  const Testo t = testoDa(utf8); std::vector<std::vector<Testo>> pag;
  auto avvolgi = [&](const Testo &f) {
    std::vector<Testo> righe; Testo r; size_t i = 0;
    while (i < f.size()) {
      size_t j = i; while (j < f.size() && f[j] != ' ') j++;
      Testo p(f.begin() + i, f.begin() + j); i = j + 1; if (p.empty()) continue;
      Testo n = r; if (!n.empty()) n.push_back(' '); n.insert(n.end(), p.begin(), p.end());
      if (scrittaLarga(n, false, px) <= largo) { r = n; continue; }
      if (!r.empty()) righe.push_back(r);
      while (scrittaLarga(p, false, px) > largo) { size_t k = p.size() - 1; while (k > 1 && scrittaLarga(Testo(p.begin(), p.begin() + k), false, px) > largo) k--; righe.emplace_back(p.begin(), p.begin() + k); p.erase(p.begin(), p.begin() + k); }
      r = p;
    }
    if (!r.empty() || righe.empty()) righe.push_back(r);
    return righe;
  };
  Testo acc; size_t i = 0; auto fine = [](uint16_t q) { return q == '.' || q == '!' || q == '?'; };
  while (i < t.size()) {
    size_t j = i; while (j < t.size() && !fine(t[j])) j++;
    while (j < t.size() && fine(t[j])) j++;
    Testo f(t.begin() + i, t.begin() + j); i = j;
    while (!f.empty() && f.front() == ' ') f.erase(f.begin());
    while (!f.empty() && f.back() == ' ') f.pop_back();
    if (f.empty()) continue;
    Testo u = acc; if (!u.empty()) u.push_back(' '); u.insert(u.end(), f.begin(), f.end());
    if (int(avvolgi(u).size()) <= maxR) { acc = u; continue; }
    if (!acc.empty()) pag.push_back(avvolgi(acc));
    acc.clear(); auto R = avvolgi(f);
    if (int(R.size()) <= maxR) acc = f; else for (size_t k = 0; k < R.size(); k += maxR) pag.emplace_back(R.begin() + k, R.begin() + min(k + maxR, R.size()));
  }
  if (!acc.empty()) pag.push_back(avvolgi(acc));
  return pag;
}
