// Piccole cose comuni a terrazza.cpp e pagine.cpp.
#pragma once
#include "tela.h"
#include <initializer_list>

static constexpr uint32_t INK = 0x26315A, ROSSO = 0xD8432F, OMBRA = 0x14122D, CARTA = 0xFFF6E0, VERDE = 0x2E8B6A, SABBIA = 0xE3D3AE;
static constexpr uint32_t COLORI[] = {0x26315A, 0xD8432F, 0x2E8B6A};
struct Riq { int x0, y0, x1, y1; bool vuoto() const { return x1 <= x0 || y1 <= y0; } bool dentro(float x, float y, int b = 4) const { return x >= x0 - b && x <= x1 + b && y >= y0 - b && y <= y1 + b; } };
inline uint32_t mix(uint32_t a, uint32_t b, float t) { uint32_t v = 0; t = constrain(t, 0.f, 1.f); for (int i = 16; i >= 0; i -= 8) { int x = a >> i & 255, y = b >> i & 255; v |= uint32_t(lroundf(x + (y - x) * t)) << i; } return v; }
inline uint32_t firma(std::initializer_list<int> v) { uint32_t f = 2166136261u; for (int q : v) for (int i = 0; i < 4; i++) f = (f ^ (q >> i * 8 & 255)) * 16777619u; return f | 1; }
inline uint32_t firmaT(const String &s, uint32_t f = 2166136261u) { for (const char *p = s.c_str(); *p; p++) f = (f ^ uint8_t(*p)) * 16777619u; return f; }
inline uint32_t chiaveDa(uint32_t f) { return (f ^ f >> 17) | 0x80000000u; }      // pezzi pronti con una firma al posto del nome
inline bool tocca(const Riq &a, const Riq &b) { return !a.vuoto() && !b.vuoto() && a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1; }
inline void conOmbra(Tela &c, const Via &p, uint32_t col, float o = 3) { c.salva(); c.sposta(o, o + 1); c.alfa(.28f); c.riempi(p, OMBRA); c.torna(); c.riempi(p, col); }
inline void retto(Tela &c, float x, float y, float w, float h, uint32_t col) { Via &v = c.via(); v.rettangolo(x, y, w, h); c.riempi(v, col); }
inline void tondo(Tela &c, float x, float y, float r, uint32_t col) { Via &v = c.via(); v.ellisse(x, y, r, r); c.riempi(v, col); }
inline void tondino(Tela &c, float x, float y, float w, float h, float r, uint32_t col) { Via &v = c.via(); v.tondo(x, y, w, h, r); c.riempi(v, col); }
inline void forma(Tela &c, std::initializer_list<std::initializer_list<float>> q, uint32_t col, float ombra = 0) { Via &p = c.altra(); p.vuota(1); for (auto &a : q) p.linea(a.begin()[0], a.begin()[1]); if (ombra) conOmbra(c, p, col, ombra); else c.riempi(p, col); }
