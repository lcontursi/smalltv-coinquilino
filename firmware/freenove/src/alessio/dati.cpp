#include "dati.h"
#include "disegno.h"
#include <cJSON.h>
#include <time.h>

static const cJSON *v(const cJSON *j, const char *n) { return cJSON_GetObjectItem(j, n); }
static String testo(const cJSON *q, size_t max = 300) { const char *s = cJSON_GetStringValue(q); String r = s ? s : ""; if (r.length() > max) r.remove(max); return r; }
static int numero(const cJSON *q, int a, int b, int se) { return cJSON_IsNumber(q) ? int(lround(constrain(q->valuedouble, double(a), double(b)))) : se; }
static uint32_t id(const cJSON *q) { return cJSON_IsNumber(q) && q->valuedouble > 0 && q->valuedouble < 4294967296. ? uint32_t(q->valuedouble) : 0; }

Cielo cieloDa(const char *q) { static const char *n[] = {"sole", "nuvole", "pioggia", "temporale", "neve"}; for (int i = 0; q && i < 5; i++) if (!strcmp(q, n[i])) return Cielo(i); return NUVOLE; }

bool trattiBuoni(const Tratti &t) {
  size_t punti = 0; if (t.size() > 200) return false;
  for (auto &r : t) { punti += r.size() / 2; if (r.size() < 3 || r.size() % 2 == 0 || punti > 1500 || r[0] < 0 || r[0] > 2) return false; for (size_t i = 1; i < r.size(); i += 2) if (r[i] < 0 || r[i] > 312 || r[i + 1] < 0 || r[i + 1] > 222) return false; }
  return true;
}
String trattiJson(const Tratti &t) {
  String o; size_t n = 2; for (auto &r : t) n += r.size() * 4 + 3;
  o.reserve(n); o = "["; for (size_t i = 0; i < t.size(); i++) { o += i ? ",[" : "["; for (size_t k = 0; k < t[i].size(); k++) { if (k) o += ','; o += int(t[i][k]); } o += ']'; } return o += ']';
}

/* La casa a pagine, dal basso in alto: prima il riassunto, poi un piano alla volta; oltre sei stanze il piano si divide. */
static void pagineCasa(Dati &d, const cJSON *piani) {
  d.piani.clear(); const int tot = d.stanze.size(); if (!cJSON_IsArray(piani)) { d.piani.push_back({"", 0, min(6, tot)}); return; }
  d.piani.push_back({"Tutta la casa", 0, 0}); int i = 0; const cJSON *p;
  cJSON_ArrayForEach(p, piani) {
    const String nome = testo(cJSON_GetArrayItem(p, 0), 60); const int n = min(numero(cJSON_GetArrayItem(p, 1), 0, 200, 0), tot - i); if (n <= 0) continue;
    const int q = (n + 5) / 6, k = (n + q - 1) / q; for (int j = 0; j < q; j++) d.piani.push_back({q > 1 ? nome + " " + (j + 1) + "/" + q : nome, i + j * k, min(k, n - j * k)}); i += n;
  }
}

void datiLeggi(Dati &d, const cJSON *j) {
  const cJSON *q; d.sola = cJSON_IsTrue(v(j, "sola")); d.radio.clear(); cJSON_ArrayForEach(q, v(j, "radio")) { const String n = testo(v(q, "nome"), 24), u = testo(v(q, "url")); if (n.length() && u.startsWith("http://") && u.length() <= 190 && d.radio.size() < 4) { d.logo[d.radio.size()] = id(v(q, "logo")); d.radio.push_back({n, u}); } }
  const cJSON *m = v(j, "meteo"), *o = v(m, "ore"); uint32_t f = 2166136261u; auto segna = [&](const String &s) { for (const char *p = s.c_str();; p++) { f = (f ^ uint8_t(*p)) * 16777619u; if (!*p) break; } };
  d.dal = testo(v(m, "dal"), 10); d.settimana.clear(); cJSON_ArrayForEach(q, v(m, "settimana")) if (d.settimana.size() < 7) {
    auto n = [&](int i, int a, int b, int se) { return numero(cJSON_GetArrayItem(q, i), a, b, se); }; Giorno g; g.mx = n(0, -60, 60, 0); g.mn = n(1, -60, 60, 0); g.cielo = cieloDa(cJSON_GetStringValue(cJSON_GetArrayItem(q, 2)));
    g.acqua = n(3, 0, 100, -1); g.vento = n(4, 0, 400, -1); g.alba = n(5, 0, 1439, -1); g.tramonto = n(6, 0, 1439, -1); d.settimana.push_back(g);
  }
  d.gradiOre.clear(); cJSON_ArrayForEach(q, v(o, "gradi")) if (d.gradiOre.size() < 240) d.gradiOre.push_back(numero(q, -60, 60, 0));
  d.ore = testo(v(o, "cielo")); if (d.ore.length() < d.gradiOre.size()) d.gradiOre.clear();
  d.persone.clear(); cJSON_ArrayForEach(q, v(j, "persone")) if (d.persone.size() < 12) { d.persone.push_back(testo(q, 40)); segna(d.persone.back()); }
  d.guasti.clear(); cJSON_ArrayForEach(q, v(j, "guasti")) if (d.guasti.size() < 8) { d.guasti.push_back(testo(q, 40)); segna("!" + d.guasti.back()); }
  d.fuori.clear(); cJSON_ArrayForEach(q, v(j, "fuori")) if (d.fuori.size() < 8) { d.fuori.push_back(testo(q, 60)); segna("?" + d.fuori.back()); }
  d.stanze.clear(); cJSON_ArrayForEach(q, v(j, "stanze")) if (d.stanze.size() < 120) {
    Stanza s; s.nome = testo(cJSON_GetArrayItem(q, 0), 60); const cJSON *g = cJSON_GetArrayItem(q, 1), *l = cJSON_GetArrayItem(q, 2); if (cJSON_IsNumber(g)) s.gradi = g->valuedouble; if (cJSON_IsBool(l)) s.luce = cJSON_IsTrue(l); else if (cJSON_IsString(l)) s.luce = 2; s.avviso = testo(cJSON_GetArrayItem(q, 3), 60);
    segna(s.nome + (isnan(s.gradi) ? String("-") : String(int(lroundf(s.gradi)))) + "," + s.luce + "," + s.avviso); d.stanze.push_back(s);
  }
  pagineCasa(d, v(j, "piani")); for (auto &p : d.piani) segna(p.nome + p.n); d.firmaCasa = f | 1;
  m = v(j, "musica"); d.suona = cJSON_IsTrue(v(m, "suona")); d.titolo = testo(v(m, "titolo"), 120); d.artista = testo(v(m, "artista"), 120); d.dove = testo(v(m, "dove"), 60); d.altre = numero(v(m, "altre"), 0, 99, 0); d.durata = numero(v(m, "durata"), 1, 86400, 1); d.volume = numero(v(m, "volume"), 0, 100, 0); d.copertina = id(v(m, "copertina"));
  d.foto = id(v(j, "foto")); d.pensa = cJSON_IsTrue(v(j, "pensa"));
  q = v(j, "avviso"); d.avviso = id(v(q, "id")); d.avvisoVisto = cJSON_IsTrue(v(q, "visto")); if (d.avviso) {
    const String a = testo(v(q, "titolo"), 60); d.doveA = testo(v(q, "dove"), 60); const uint32_t fa = firmaT(a, firmaT(d.doveA, 5)) | 1;
    if (fa != d.firmaA) { d.firmaA = fa; for (d.pxA = 36;; d.pxA -= 4) { auto p = impagina(a.c_str(), 272, 2, d.pxA); if (p.size() < 2 || d.pxA <= 20) { d.righeA = p.empty() ? std::vector<Testo>() : p[0]; break; } } }
  }
  q = v(j, "domanda"); const uint32_t dom = id(v(q, "id")); if (dom && dom != d.domanda) { auto p = impagina(testo(v(q, "testo")).c_str(), 278, 3, 28); d.righeD = p.empty() ? std::vector<Testo>() : p[0]; } d.domanda = dom;
  q = v(j, "bottiglia"); const uint32_t bot = id(v(q, "id")); if (bot && bot != d.bottiglia) {
    d.da = testo(v(q, "da"), 40); d.testoB = testo(v(q, "testo")); d.trattiB.clear(); const cJSON *r, *n; cJSON_ArrayForEach(r, v(q, "tratti")) { std::vector<int16_t> t; cJSON_ArrayForEach(n, r) { if (t.size() > 3001) break; t.push_back(numero(n, -1, 999, -1)); } d.trattiB.push_back(t); if (d.trattiB.size() > 200) break; }
    if (!trattiBuoni(d.trattiB)) d.trattiB.clear();
  } d.bottiglia = bot;
}

static bool oggi(tm &l) { const time_t u = time(nullptr); localtime_r(&u, &l); return u > 1700000000; }
int giorniDa(const String &s) {
  if (s == "?") return 99;                            // giorni ricordati, ma oggi non si sa che giorno e': meglio niente
  tm a = {}, o; if (!oggi(o) || sscanf(s.c_str(), "%d-%d-%d", &a.tm_year, &a.tm_mon, &a.tm_mday) != 3) return 0;
  a.tm_year -= 1900; a.tm_mon--; a.tm_hour = o.tm_hour = 12; a.tm_isdst = o.tm_isdst = -1; o.tm_min = o.tm_sec = 0; return max(0, int(lround(difftime(mktime(&o), mktime(&a)) / 86400)));
}
String nomeGiorno(int i) { static const char *G[] = {"dom", "lun", "mar", "mer", "gio", "ven", "sab"}; tm o; oggi(o); return i ? G[(o.tm_wday + i) % 7] : "oggi"; }
std::vector<String> dettaglioGiorno(const Giorno &g, int i) {
  static const char *G[] = {"Domenica", "Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì", "Sabato"}, *M[] = {"gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"};
  tm o; if (!oggi(o)) return {}; std::vector<String> r; String a; char b[40];
  if (g.acqua >= 0) a = String(g.cielo == NEVE ? "Neve " : "Pioggia ") + g.acqua + "%"; if (g.vento >= 0) a += String(a.length() ? ", vento " : "Vento ") + g.vento + " km/h"; if (a.length()) r.push_back(a);
  if (g.alba >= 0 && g.tramonto >= 0) { snprintf(b, sizeof b, "Sole dalle %d:%02d alle %d:%02d", g.alba / 60, g.alba % 60, g.tramonto / 60, g.tramonto % 60); r.push_back(b); } if (r.empty()) return r;
  o.tm_mday += i; o.tm_hour = 12; o.tm_isdst = -1; mktime(&o); r.insert(r.begin(), String(i ? G[o.tm_wday] : "Oggi,") + " " + o.tm_mday + " " + M[o.tm_mon]); return r;
}
