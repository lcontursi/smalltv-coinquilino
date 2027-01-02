/* Pezzi comuni: misure, molle, conti. La tela e' quella vera della scheda: 480x320. */
const W = 480, H = 320, TAU = Math.PI * 2;
const lerp = (a, b, t) => a + (b - a) * t, clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const smooth = t => { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); };
const mix = (a, b, t) => {
  const p = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)), x = p(a), y = p(b);
  return '#' + x.map((v, i) => Math.round(lerp(v, y[i], clamp(t, 0, 1))).toString(16).padStart(2, '0')).join('');
};
class Molla {
  constructor(x = 0, k = 120, d = 14) { this.x = x; this.v = 0; this.a = x; this.k = k; this.d = d; }
  step(dt) { this.v += ((this.a - this.x) * this.k - this.v * this.d) * dt; this.x += this.v * dt; return this.x; }
}
const GIORNI = ['dom', 'lun', 'mar', 'mer', 'gio', 'ven', 'sab'];
/* quanti giorni sono passati da una data AAAA-MM-GG: senza rete le previsioni invecchiano */
const giorniDa = d => { const p = String(d).split('-').map(Number); if (p.length !== 3) return 0; const o = new Date(); return Math.max(0, Math.round((new Date(o.getFullYear(), o.getMonth(), o.getDate()) - new Date(p[0], p[1] - 1, p[2])) / 864e5)); };
const MESI = ['gennaio', 'febbraio', 'marzo', 'aprile', 'maggio', 'giugno', 'luglio', 'agosto', 'settembre', 'ottobre', 'novembre', 'dicembre'], INTERI = ['Domenica', 'Lunedì', 'Martedì', 'Mercoledì', 'Giovedì', 'Venerdì', 'Sabato'];
const dataGiorno = i => { const o = new Date(), d = new Date(o.getFullYear(), o.getMonth(), o.getDate() + i); return `${i ? INTERI[d.getDay()] : 'Oggi,'} ${d.getDate()} ${MESI[d.getMonth()]}`; };
/* le righe del foglio sotto i giorni; quello che non si sa non si scrive */
function dettaglioGiorno(g, i) {
  if (!g) return []; const [, , cielo, acqua, vento, alba, tramonto] = g, n = Number.isFinite, h = m => `${m / 60 | 0}:${String(m % 60).padStart(2, '0')}`, r = [];
  if (n(acqua)) r.push(`${cielo === 'neve' ? 'Neve' : 'Pioggia'} ${acqua}%`); if (n(vento)) r.push(`${r.length ? 'vento' : 'Vento'} ${vento} km/h`);
  const righe = [r.join(', '), n(alba) && n(tramonto) ? `Sole dalle ${h(alba)} alle ${h(tramonto)}` : ''].filter(Boolean); return righe.length ? [dataGiorno(i), ...righe] : [];
}
const giorno = i => i === 0 ? 'oggi' : GIORNI[(new Date().getDay() + i) % 7];
/* una frase per pagina, se ci sta: non si volta pagina a meta' di un discorso */
function impagina(testo, largo, maxR, misura) {
  const avvolgi = t => {
    const righe = []; let r = '';
    for (let p of t.split(' ')) {
      const n = r ? r + ' ' + p : p;
      if (misura(n) <= largo) { r = n; continue; }
      if (r) righe.push(r);
      while (misura(p) > largo) { let k = p.length - 1; while (k > 1 && misura(p.slice(0, k)) > largo) k--; righe.push(p.slice(0, k)); p = p.slice(k); }
      r = p;
    }
    righe.push(r); return righe;
  };
  const pag = []; let acc = '';
  for (const f of (testo.match(/[^.!?]+[.!?]*/g) || [testo]).map(f => f.trim()).filter(Boolean)) {
    const u = acc ? acc + ' ' + f : f; if (avvolgi(u).length <= maxR) { acc = u; continue; }
    if (acc) pag.push(avvolgi(acc)); acc = ''; const R = avvolgi(f);
    if (R.length <= maxR) acc = f; else for (let i = 0; i < R.length; i += maxR) pag.push(R.slice(i, i + maxR));
  }
  if (acc) pag.push(avvolgi(acc)); return pag.length ? pag : [['']];
}
function icona(ctx, tipo, x, y, r, c1, c2) {
  ctx.save(); ctx.translate(x, y); ctx.lineCap = 'round';
  if (tipo === 'sole') {
    ctx.strokeStyle = c1; ctx.lineWidth = r * .2; ctx.beginPath();
    for (let i = 0; i < 8; i++) { const a = i * TAU / 8; ctx.moveTo(Math.cos(a) * r * .78, Math.sin(a) * r * .78); ctx.lineTo(Math.cos(a) * r * 1.05, Math.sin(a) * r * 1.05); }
    ctx.stroke(); ctx.fillStyle = c1; ctx.beginPath(); ctx.arc(0, 0, r * .55, 0, TAU); ctx.fill();
  } else {
    const g = tipo === 'nuvole' ? 0 : -r * .22;
    ctx.fillStyle = c2; ctx.beginPath(); ctx.arc(-r * .45, g + r * .15, r * .38, 0, TAU); ctx.arc(r * .05, g - r * .12, r * .52, 0, TAU); ctx.arc(r * .55, g + r * .17, r * .36, 0, TAU); ctx.rect(-r * .45, g + r * .1, r, r * .43); ctx.fill();
    ctx.strokeStyle = c1; ctx.fillStyle = c1; ctx.lineWidth = r * .19; ctx.beginPath();
    if (tipo === 'pioggia') { for (const i of [-.5, 0, .5]) { ctx.moveTo(i * r + r * .08, r * .56); ctx.lineTo(i * r - r * .08, r * .98); } ctx.stroke(); }
    if (tipo === 'neve') { for (const i of [-.5, 0, .5]) ctx.rect(i * r - 1.5, r * (.6 + Math.abs(i) * .5), 3, 3); ctx.fill(); }
    if (tipo === 'temporale') { ctx.moveTo(r * .15, r * .35); ctx.lineTo(-r * .25, r * .8); ctx.lineTo(r * .02, r * .78); ctx.lineTo(-r * .12, r * 1.15); ctx.lineTo(r * .32, r * .66); ctx.lineTo(r * .05, r * .67); ctx.fill(); }
  }
  ctx.restore();
}
/* I pezzi gia' disegnati che la scheda tiene in PSRAM. Oltre il tetto si butta il piu' vecchio. */
class Pezzi {
  constructor(tetto = 4 * 1024 * 1024) { this.m = new Map(); this.byte = 0; this.tetto = tetto; this.fatti = 0; }
  /* disegna fn una volta sola, poi copia. Origine al centro del riquadro w x h (misure della scena). */
  usa(c, chiave, w, h, fn, sc = 1, alfa = true) {
    const k = chiave + '|' + sc.toFixed(2); let p = this.m.get(k);
    if (p) { this.m.delete(k); this.m.set(k, p); }
    else {
      const cv = document.createElement('canvas'); cv.width = Math.max(1, Math.ceil(w * sc)); cv.height = Math.max(1, Math.ceil(h * sc));
      const g = cv.getContext('2d'); g.scale(sc, sc); g.translate(w / 2, h / 2); fn(g); p = { cv, b: cv.width * cv.height * (alfa ? 3 : 2) };
      this.m.set(k, p); this.byte += p.b; this.fatti++;
      while (this.byte > this.tetto && this.m.size > 1) { const [v, q] = this.m.entries().next().value; this.m.delete(v); this.byte -= q.b; }
    }
    c.drawImage(p.cv, -w / 2, -h / 2, w, h);
  }
}
