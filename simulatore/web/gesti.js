/* I gesti: cosa c'e' sotto il dito e cosa succede se lo tiri, lo strofini o lo lasci. Un dito solo.
   Tutto parte sulla scheda, senza aspettare la rete. Si aggiunge a Scheda (vedi in fondo). */
const MINUTI = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 15, 20, 25, 30, 40, 45, 60, 90];
const COLORI = ['#26315A', '#D8432F', '#2E8B6A'], MAX_PUNTI = 1500, MAX_TRATTI = 200;
const PASSO_ORA = 29, MAX_ORE = 12;                          // pixel per ogni ora, trascinando il sole
const finestra = i => [170 + i % 2 * 150, 26 + (i / 2 | 0) * 62, 142, 56];
const DISEGNO = { x: 160, y: 15, w: 312, h: 222 };
const Gesti = {
  bocca() { const a = this.scena.al.m; return { x: a.x2.x, y: a.y2.x - a.s2.x * 47 }; },
  /* che cosa c'e' sotto il dito */
  cosa(p) {
    const S = this.S, s = S.scena, vicino = (x, y, r) => Math.hypot(p.x - x, p.y - y) < r;
    if (s === 'notte') return 'notte'; if (S.ciuccio && vicino(S.ciuccio.x, S.ciuccio.y, 40)) return 'ciuccio';
    if (S.premuto) return 'tasto'; if (s === 'suona') return 'suona'; if (s === 'bottiglia') return 'lettera'; if (s === 'spedire' && p.x > 160 && p.y < 172) return 'ritorna'; if (s === 'carica' && p.x > 160 && p.y < 172) return 'minuti';
    if (s === 'parla') { if (!S.locale && dentro([410, 256, 64, 62], p)) return 'puntina'; if (p.x > 154 && p.y < 244) return 'foglio'; }
    if (!PAGINE.includes(s)) return this.suAlessio(p) ? 'alessio' : 'niente';
    if (S.timer && dentro(s === 'riposo' ? [16, 270, 120, 50] : [396, 270, 84, 50], p)) return 'timer';
    if (s === 'disegno' && dentro([DISEGNO.x, DISEGNO.y, DISEGNO.w, DISEGNO.h], p)) return 'carta';
    if (s === 'riposo') { const i = S.bolle.findIndex(b => vicino(b.x, b.y, b.r + 14)); if (i >= 0) { S.scoppi.push({ ...S.bolle[i], t: S.t }); S.bolle.splice(i, 1); return 'bolla'; } if (S.bottiglia && dentro([350, 262, 110, 58], p)) return 'bottiglia'; }
    if (S.eta === 'bimbo' && !S.ciuccio && this.suAlessio(p)) { const b = this.bocca(); if (vicino(b.x, b.y, 24)) return 'ciuccio'; }
    if (this.suAlessio(p)) return 'alessio';
    if (s === 'riposo') return p.x < 166 && p.y < 136 ? 'cielo' : p.y < 150 ? 'aria' : p.y < 268 && p.x > this.scena.sinistra - 8 ? 'cifre' : 'niente';
    if (s === 'casa') { const i = S.stanze.slice(0, 6).findIndex((_, k) => dentro(finestra(k), p)); return i < 0 ? 'niente' : 'finestra' + i; }
    if (s === 'musica' && p.y > 14 && p.y < 158) return p.x > 306 && p.x < 388 ? 'disco' : p.x > 168 && p.x <= 306 ? 'copertina' : 'niente';
    return 'niente';
  },
  giu(x, y) {
    const S = this.S, p = S.dito = { x, y, giu: true }; S.premuto = this.tasti().find(k => dentro(TASTI[k], p)) || '';
    const g = this.gesto = { x, y, px: x, py: y, t: S.t, strada: 0, modo: '', cosa: this.cosa(p) }; g.su = g.cosa === 'alessio' || g.cosa === 'ciuccio' && !S.ciuccio; if (g.cosa !== 'tasto') S.premuto = '';
    if (g.cosa === 'ciuccio' && S.ciuccio) { g.modo = 'ciuccio'; S.ciuccio = { x, y, mano: true, da: S.t, v: 0 }; }
    if (g.cosa === 'carta') { g.modo = 'disegna'; if (S.dis.tratti.length < MAX_TRATTI && S.dis.n < MAX_PUNTI) { S.dis.tratti.push([S.dis.col, ...this.sulFoglio(p)]); S.dis.n++; } }
  },
  sulFoglio(p) { return [clamp(Math.round(p.x - DISEGNO.x), 0, DISEGNO.w), clamp(Math.round(p.y - DISEGNO.y), 0, DISEGNO.h)]; },
  muovi(x, y) {
    const S = this.S, d = S.dito, g = this.gesto; d.x = x; d.y = y; if (S.premuto && !dentro(TASTI[S.premuto], d)) S.premuto = ''; if (!g || g.fatto) return;
    g.strada += Math.hypot(x - g.px, y - g.py); const dx = x - g.x, dy = y - g.y, ax = Math.abs(dx), ay = Math.abs(dy);
    if (!g.modo && Math.hypot(dx, dy) > 14) g.modo = this.inizia(g.cosa, dx, dy, ax, ay); this.usa();
    if (g.modo === 'sole') S.ant = { ore: clamp(g.ore0 + dx / PASSO_ORA, 0, MAX_ORE), giu: true, fino: 0 };
    else if (g.modo === 'alessio') this.strofina(g, x, y, dx, dy);
    else if (g.modo === 'foglio') S.tira = clamp(dy, -110, 110);
    else if (g.modo === 'carica') { S.carica.i = clamp(g.i0 + Math.round((dy - g.dy0) / 12), 0, MINUTI.length - 1); S.carica.t = S.t; }
    else if (g.modo === 'disco') { const a = Math.atan2(y - 88, x - 318), da = Math.atan2(Math.sin(a - g.a), Math.cos(a - g.a)); g.a = a; S.giro += da; S.brano = clamp(S.brano + da / TAU * 20, 0, S.musica.durata); }
    else if (g.modo === 'volume') S.vol = { v: Math.round(clamp(g.v0 - dy / 1.4, 0, 100)), t: S.t };
    else if (g.modo === 'ciuccio') { S.ciuccio.x = x; S.ciuccio.y = y; }
    else if (g.modo === 'disegna') { const [a, b] = this.sulFoglio(d), t = S.dis.tratti[S.dis.tratti.length - 1]; if (t && S.dis.n < MAX_PUNTI && Math.hypot(a - t[t.length - 2], b - t[t.length - 1]) > 3) { t.push(a, b); S.dis.n++; } }
    g.px = x; g.py = y;
  },
  /* il dito si e' mosso abbastanza: che gesto e'? */
  inizia(cosa, dx, dy, ax, ay) {
    const S = this.S, g = this.gesto; g.su = false;
    if (cosa === 'cielo' && ax > ay && this.previsioni()) { g.ore0 = S.ant ? S.ant.ore : 0; return 'sole'; }
    if (cosa === 'cifre' && dy > ax) { S.carica = { i: 4, t: S.t }; g.i0 = 4; g.dy0 = dy; return 'carica'; }
    if (cosa === 'minuti' && S.carica && !S.carica.corre) { g.i0 = S.carica.i; g.dy0 = dy; return 'carica'; }
    if (cosa === 'ciuccio') { S.ciuccio = { x: S.dito.x, y: S.dito.y, mano: true, da: S.t, v: 0 }; return 'ciuccio'; }      // si stacca solo tirandolo: tocco e pressione lunga restano di Alessio
    if (cosa === 'alessio') return S.scena === 'pensa' ? 'fermo' : 'alessio';
    if (cosa === 'foglio' && ay > ax) return 'foglio';
    if (cosa === 'disco') { g.a = Math.atan2(g.y - 88, g.x - 318); return 'disco'; }
    if (cosa === 'copertina' && ay > ax) { g.v0 = S.vol ? S.vol.v : S.musica.volume || 0; return 'volume'; }
    return cosa === 'tasto' ? 'fermo' : 'scorri';
  },
  /* sullo stesso posto e' una carezza, o il solletico se fai in fretta; tirandolo via lo prendi in mano */
  strofina(g, x, y, dx, dy) {
    const S = this.S, a = this.scena.al.m;
    if (S.preso) return; if (Math.hypot(dx, dy) > 52) { S.preso = { dx: g.x - a.x2.x, dy: g.y - a.y2.x }; S.carezza = -1; S.tap = null; return; }
    if (g.strada < 50) return; const v = (g.strada - 14) / Math.max(.05, S.t - g.t); if (v > 230) { S.solletico = S.t + .5; S.carezza = -1; } else if (S.t > S.solletico) S.carezza = S.t + .9;
  },
  alza() {
    const S = this.S, g = this.gesto, d = S.dito, k = S.premuto; d.giu = false; S.premuto = ''; this.gesto = null; if (!g) return; this.usa();
    if (S.preso) { S.preso = null; S.caduta = S.t; } if (g.fatto) return;
    const dx = d.x - g.x, dy = d.y - g.y;
    switch (g.modo) {
      case 'sole': S.ant.giu = false; S.ant.fino = S.t + 1.8; return;
      case 'foglio': { const t = S.tira; if (t < -55) this.aeroplanino(); else if (t > 70) this.strappa(); else this.scena.m.foglio.x += t; S.tira = 0; return; }
      case 'carica': S.carica.t = S.t; return;
      case 'disco': if (!this.rete.manda({ t: 'musica_va', secondi: Math.round(S.brano) })) this.scusa(); return;
      case 'volume': if (S.vol && !this.rete.manda({ t: 'volume', valore: S.vol.v })) this.scusa(); return;
      case 'ciuccio': { const b = this.bocca(); if (Math.hypot(b.x - d.x, b.y - d.y) < 44) { S.ciuccio = null; S.carezza = S.t + 1.2; } else { S.ciuccio.mano = false; S.ciuccio.da = S.t; } return; }
      case 'scorri': if (Math.abs(dx) > 50 && Math.abs(dx) > Math.abs(dy) * 1.3) this.scorri(dx < 0 ? 1 : -1); return;
      case '': this.tocca(g, d, k);
    }
  },
  scorri(v) {
    const S = this.S, s = S.scena, n = PAGINE.length; if (PAGINE.includes(s)) this.apri(PAGINE[(PAGINE.indexOf(s) + v + n) % n]);
    else if (s === 'parla') { if (v > 0) this.avantiPagina(); else if (S.pag) { S.pag--; S.tp = S.t; } }
  },
  tocca(g, d, k) {
    const S = this.S; if (k) return this.tasto(k); if (g.cosa.startsWith('finestra')) return this.luce(+g.cosa.slice(8));
    switch (g.cosa) {
      case 'notte': S.luceFino = S.t + 6; return;
      case 'foglio': return this.avantiPagina();
      case 'puntina': return this.puntina();
      case 'suona': S.scade = -1; return;
      case 'lettera': this.dici({ t: 'vista', id: S.bottiglia.id }); this.vistaB = S.bottiglia.id; S.bottiglia = null; S.apriB = false; return;
      case 'bottiglia': S.apriB = true; return;
      case 'ritorna': S.sped = false; return;
      case 'timer': S.carica = { i: 4, t: S.t, corre: true }; return;
      case 'cielo': return this.dritta(this.previsioni() ? 'Trascinami!' : 'Non so che tempo fa', 100, 152);
      case 'cifre': return this.dritta('Tirami giù: timer', 330, 292);
      case 'aria': S.soffia = S.t + .9; return;
      case 'ciuccio': case 'alessio': if (S.scena === 'ascolta') { S.ascoltaFino = -1; return; } if (S.eta === 'bimbo' && S.tap && S.t - S.tap.t < .45) { S.cucu = S.t; S.tap = null; return; } S.tap = { x: d.x, y: d.y, t: S.t }; this.rete.manda({ t: 'tocco', cosa: 'alessio', gesto: 'tocco' }); return;
      default: if (S.scena === 'ascolta') S.ascoltaFino = -1;
    }
  },
  annulla() { const S = this.S; S.dito.giu = false; S.premuto = ''; S.tira = 0; if (S.preso) { S.preso = null; S.caduta = S.t; } if (S.ant) { S.ant.giu = false; S.ant.fino = S.t; } if (S.ciuccio) S.ciuccio.mano = false; this.gesto = null; },
  dritta(testo, x, y) { this.S.dritta = { testo, x, y, t: this.S.t }; },
  /* ---- le cose da dire alla app: se la rete manca si dicono appena torna */
  dici(m) { if (!this.rete.manda(m)) this.coda = [...this.coda, m].slice(-20); },
  /* ---- foglio */
  puntina() { const S = this.S; if (S.puntata === S.frase.id) return; S.puntata = S.frase.id; S.contento = S.t + 1.6; this.dici({ t: 'foglio', id: S.frase.id, gesto: 'ricorda' }); },
  viaFoglio() { const m = this.scena.m.foglio; m.x = -270; m.v = 0; this.letta(); },
  aeroplanino() { const S = this.S; S.volo = { t: S.t }; this.viaFoglio(); },
  strappa() { const S = this.S; S.strappo = { t: S.t, y: S.tira, righe: S.pagine[S.pag] }; if (!S.locale) this.dici({ t: 'foglio', id: S.frase.id, gesto: 'basta' }); this.viaFoglio(); },
  /* ---- luci: si accende la finestra solo quando la app conferma */
  luce(i) { const S = this.S, x = S.stanze[i]; if (!x || S.attese[x[0]]) return; if (S.vecchio || !this.rete.manda({ t: 'luce', stanza: x[0], accesa: !x[2] })) return this.scusa(); S.attese[x[0]] = { v: !x[2], t: S.t }; },
  /* ---- timer: vive sulla scheda, anche senza rete */
  via() { const S = this.S, n = MINUTI[S.carica.i]; S.timer = { fine: this.adesso() + n * 60e3, min: n }; S.carica = null; this.tieni(); },
  /* ---- disegni */
  spedisci(dove) {
    const S = this.S, tratti = S.dis.tratti; if (dove === 'amico') { if (!this.rete.manda({ t: 'disegno', dove, tratti })) return this.scusa(); S.lancio = S.t; } else { S.quadro = tratti; this.rete.manda({ t: 'disegno', dove, tratti }); this.tieni(); }
    S.dis = { tratti: [], n: 0, col: 0 }; S.sped = false; this.apri('riposo');
  },
  /* ---- le previsioni ora per ora, contate dalla mezzanotte di meteo.dal */
  previsioni() { const S = this.S, o = S.meteo.ore; return !S.vecchio && o && o.gradi.length > giorniDa(S.meteo.dal) * 24 + Math.floor(S.minuti / 60) + MAX_ORE ? o : null; },
  fra(ore) { const S = this.S, o = this.previsioni(); if (!o || !ore) return null; const i = giorniDa(S.meteo.dal) * 24 + Math.floor(S.minuti / 60) + ore; return { gradi: o.gradi[i], cielo: { s: 'sole', n: 'nuvole', p: 'pioggia', t: 'temporale', g: 'neve' }[o.cielo[i]] || 'nuvole' }; },
  /* ---- un passo delle cose che si muovono da sole */
  passoGesti(dt) {
    const S = this.S;
    if (S.solletico > S.t) S.tap = { x: 0, y: 0, t: S.t - .36 };
    if (S.ant && !S.ant.giu && S.t > S.ant.fino) { S.ant.ore -= dt * 16; if (S.ant.ore <= 0) S.ant = null; }
    if (S.ciuccio && !S.ciuccio.mano) { const c = S.ciuccio; c.v += 1100 * dt; c.y = Math.min(300, c.y + c.v * dt); if (S.t - c.da > 20 || S.eta !== 'bimbo') S.ciuccio = null; }      // dopo 20 secondi se lo riprende da solo
    if (S.timer && this.adesso() >= S.timer.fine) { S.timer = null; S.scade = S.t + 60; S.carica = null; this.tieni(); }
    if (S.carica && !(S.dito.giu) && S.t - S.carica.t > 20) S.carica = null; if (S.carica && S.carica.corre && !S.timer) S.carica = null;
    for (const [k, a] of Object.entries(S.attese)) if (S.t - a.t > 4) { delete S.attese[k]; this.dritta(k + ' non risponde', 316, 262); }
    if (S.vol && S.t - S.vol.t > 1.5 && !S.dito.giu) S.vol = null;
    if (S.soffia > S.t && S.t > S.nbolla && S.bolle.length < 9) { const b = this.bocca(); S.nbolla = S.t + .16; S.semina = (S.semina * 73 + 41) % 997; const u = S.semina / 997; S.bolle.push({ x: b.x + 8, y: b.y, r: 9 + u * 13, vx: (u + .25) * 110, f: u * 6 }); }
    S.bolle = S.scena === 'riposo' ? S.bolle.filter(b => { b.x += (b.vx + Math.sin(S.t * 2 + b.f) * 12) * dt; b.vx *= 1 - .5 * dt; b.y -= (16 + (22 - b.r)) * dt; return b.y > -30 && b.x > -30 && b.x < W + 30; }) : []; S.scoppi = S.scoppi.filter(b => S.t - b.t < .22);
    const cu = S.t - S.cucu; S.coperto = cu < 1.1; if (!S.scoperto && cu >= 1.1 && cu < 2) { S.scoperto = true; S.tap = { x: 0, y: 0, t: S.t }; this.dritta('Cucù!', this.scena.al.m.x2.x - 105, 90); } if (cu < 1) S.scoperto = false;
    S.faccia = S.preso ? 'sorpreso' : S.ciuccio && !S.ciuccio.mano ? 'triste' : S.carezza > S.t || S.contento > S.t || S.scena === 'suona' ? 'felice' : S.soffia > S.t ? 'sorpreso' : S.umore;
  },
};
