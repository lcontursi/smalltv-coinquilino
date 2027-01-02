/* Alessio: un bambino disegnato, in due eta' (ragazzo, bimbo). Origine: il sedere, y negativa in alto.
   Testa, capelli e busto sono pezzi pronti in memoria; occhi, bocca, braccia e gambe si disegnano al volo. */
const POSTO = { // x, y, scala per scena
  ragazzo: { riposo: [0, 175, 1.13], notte: [-44, 172, 1.06], altre: [78, 212, 1.2], settimana: [64, 260, .8], ore: [64, 260, .8], disegno: [76, 238, .95] },
  bimbo: { riposo: [0, 177, 1.2], notte: [-44, 172, 1.12], altre: [80, 256, 1.42], settimana: [70, 274, .98], ore: [70, 274, .98], disegno: [78, 268, 1.15] },
};
class Alessio {
  constructor(pezzi) { this.m = {}; this.pz = pezzi; this.scuro = true; this.colX = 290; }
  mo(n, a, k, d) { const m = this.m[n] || (this.m[n] = new Molla(a, k, d)); m.a = a; return m; }
  q(col) { return this.buio ? mix(col, '#0A0D1A', .66 * this.buio) : col; }
  passo(S, dt) {
    const s = S.scena, b = S.eta === 'bimbo', m = this.m, T = S.tap ? S.t - S.tap.t : 9, dorme = s === 'notte';
    this.mo('notte', dorme ? 1 : 0, 30, 11); this.buio = Math.round(clamp(m.notte.x, 0, 1) * 6) / 6 * (1 - .45 * S.luce);
    const P = POSTO[S.eta][s] || POSTO[S.eta].altre, rel = s === 'riposo' || dorme;
    this.mo('x2', P[0] + (rel ? this.colX : 0), 45, 12); this.mo('y2', P[1], 70, 14); this.mo('s2', P[2] * (s === 'riposo' && S.festa ? (S.festa === 'halloween' ? .8 : .88) : 1), 60, 14);      // col cappello deve starci
    const rid = T < 1.3 && !dorme && s !== 'parla'; this.mo('ride', rid ? 1 : 0, 170, 18); this.mo('su', b || rel ? 1 : 0, 80, 15);
    this.mo('salto', T < .35 && !dorme ? -22 * Math.sin(T / .35 * Math.PI) : 0, 420, 24); this.mo('nota', S.vede || S.faccia === 'sorpreso' ? 1 : 0, 90, 12);
    // in mano: segue il dito e scalcia; lasciato, ricade con un rimbalzo
    if (S.preso) { m.x2.a = S.dito.x - S.preso.dx; m.y2.a = S.dito.y - S.preso.dy; m.su.a = 1; for (const k of ['x2', 'y2']) { m[k].k = 260; m[k].d = 25; } } else { const giu = S.t - S.caduta < 1.1; m.x2.k = giu ? 90 : 45; m.x2.d = giu ? 13 : 12; m.y2.k = giu ? 150 : 70; m.y2.d = giu ? 9 : 14; }
    this.mo('penzola', S.preso ? clamp(-m.x2.v * .05, -16, 16) : 0, 120, 9);
    const o = Math.sin(S.t * 15) * 6, g = S.bocca * 9, bal = Math.sin(S.t * 7.2) * 7; let L, R;
    if (b) { L = [-17, -13]; R = [17, -15]; if (rid) { L = [-55, -50 + o]; R = [55, -50 - o]; } else if (s === 'parla') { L = [-41, -16 - g]; R = [47, -22 - g * 1.2]; } else if (['musica', 'radio'].includes(s) && S.suona) { L = [-48, -34 + bal]; R = [48, -34 - bal]; } else if (s === 'ascolta') R = [50, -52]; else if (s === 'settimana' || s === 'ore' || s === 'casa') R = [50, -44]; else if (S.vede) R = [44, -20]; }
    else { L = [-34, -1]; R = [34, -1]; if (rid) R = [54 + o, -76]; else if (s === 'ascolta') R = [47, -76]; else if (s === 'pensa') { L = [-30, -8]; R = [22, -44]; } else if (['musica', 'radio'].includes(s) && S.suona) { L = [-42, -30 + bal]; R = [42, -30 - bal]; } else if (s === 'parla' || s === 'domanda' || s === 'avviso') { L = [-33, -8]; R = [52, -42 - g]; } else if (s === 'settimana' || s === 'ore' || s === 'casa') { L = [-32, -8]; R = [53, -72]; } else if (!rel) { L = [-33, -6]; R = [33, -6]; } }
    if (S.preso) { const k = Math.sin(S.t * 13) * 7; L = b ? [-46, -58 + k] : [-50, -78 + k]; R = b ? [46, -58 - k] : [50, -78 - k]; }
    if (s === 'suona') { L = [b ? -52 : -54, -70 + o * 1.6]; R = [b ? 52 : 54, -70 - o * 1.6]; } if (S.coperto && !dorme) { L = [-15, -72]; R = [15, -72]; }
    this.mo('lx', L[0], 130, 15); this.mo('ly', L[1], 130, 15); this.mo('rx', R[0], 130, 15); this.mo('ry', R[1], 130, 15);
    const e = S.guarda(m.x2.x, m.y2.x - 90); if (!S.vede) { if (s === 'settimana' || s === 'ore' || s === 'casa' || s === 'foto') { e[0] = .75; e[1] = -.55; } else if (s === 'pensa') { e[0] = .5; e[1] = -.95; } else if (!rel) e[0] = Math.max(.15, e[0]); }
    this.mo('ex', e[0], 170, 19); this.mo('ey', e[1], 170, 19); for (const k in m) m[k].step(dt);
  }
  /* volume con due toni: chiaro spostato verso la luce, in alto a sinistra */
  vol(c, p, col, om, dx = -4, dy = -3) { c.save(); c.fillStyle = this.q(om); c.fill(p); c.clip(p); c.translate(dx, dy); c.fillStyle = this.q(col); c.fill(p); c.restore(); }
  braccio(c, sx, sy, hx, hy, w, col, om, pelle, omP, punta) {
    const lato = Math.sign(sx), mx = (sx + hx) / 2 + lato * 9, my = (sy + hy) / 2 + 5; c.lineCap = 'round';
    const tr = (cc, ww, d) => { c.strokeStyle = this.q(cc); c.lineWidth = ww; c.beginPath(); c.moveTo(sx + d, sy + d); c.quadraticCurveTo(mx + d, my + d, hx + d, hy + d); c.stroke(); };
    const a = Math.atan2(hy - my, hx - mx), px = hx + Math.cos(a) * w * .5, py = hy + Math.sin(a) * w * .5, r = w * .5;
    c.fillStyle = this.q(omP); c.beginPath(); c.arc(px + 1, py + 1, r, 0, TAU); c.fill(); c.fillStyle = this.q(pelle); c.beginPath(); c.arc(px, py, r, 0, TAU); c.fill();
    c.strokeStyle = this.q(pelle); c.lineWidth = r * .72; c.beginPath(); c.moveTo(px, py); c.lineTo(px + Math.cos(a - lato * 1.3) * r * 1.15, py + Math.sin(a - lato * 1.3) * r * 1.15); c.stroke();
    if (punta) { c.lineWidth = r * .62; c.beginPath(); c.moveTo(px, py); c.lineTo(px + Math.cos(a) * r * 1.9, py + Math.sin(a) * r * 1.9); c.stroke(); }
    else { c.strokeStyle = this.q(omP); c.lineWidth = 1.1; c.beginPath(); for (const k of [-.45, .05]) { c.moveTo(px + Math.cos(a + k) * r * .55, py + Math.sin(a + k) * r * .55); c.lineTo(px + Math.cos(a + k) * r * .98, py + Math.sin(a + k) * r * .98); } c.stroke(); }
    tr(om, w, 0); tr(col, w - 3.5, -1.2);
  }
  scalcia(S, s) { return this.m.penzola.x + (S.preso ? Math.sin(S.t * 14 + s * 1.6) * 6 : 0); }
  gambe(c, S, b, G, Go, Sc, So) {
    const su = this.m.su.x; c.lineCap = 'round';
    if (b) { // seduto con le gambette aperte in avanti: si vedono i piedi
      for (const s of [-1, 1]) { const k = this.scalcia(S, s) * .7 + Math.sin(S.t * 2.3 + s) * 1.6 + (this.m.ride.x * Math.sin(S.t * 17 + s * 2) * 4); c.strokeStyle = this.q(Go); c.lineWidth = 21; c.beginPath(); c.moveTo(s * 13, -3); c.quadraticCurveTo(s * 28, -4, s * 28, 6 + k); c.stroke(); c.strokeStyle = this.q(G); c.lineWidth = 17; c.beginPath(); c.moveTo(s * 13, -4); c.quadraticCurveTo(s * 27, -5, s * 27, 4 + k); c.stroke(); const p = new Path2D(); p.ellipse(s * 30, 9 + k, 10, 12, s * .35, 0, TAU); this.vol(c, p, Sc, So, -2, -2); }
      return;
    }
    for (const s of [-1, 1]) {
      const sw = Math.sin(S.t * 2 + (s > 0 ? 2.2 : 0)) * 5 * su + this.scalcia(S, s), kx = lerp(s * 12, s * 15, su), ky = lerp(18, 5, su), fx = kx + sw * .7 + s * .5, fy = lerp(42, 30, su) - Math.abs(sw) * .25;
      c.strokeStyle = this.q(Go); c.lineWidth = 21; c.beginPath(); c.moveTo(s * 11, -2); c.lineTo(kx, ky); c.lineTo(fx, fy - 6); c.lineJoin = 'round'; c.stroke(); c.strokeStyle = this.q(G); c.lineWidth = 17; c.beginPath(); c.moveTo(s * 11 - 1.5, -3); c.lineTo(kx - 1.5, ky - 1); c.lineTo(fx - 1.5, fy - 7); c.stroke();
      c.fillStyle = this.q('#6C8AC0'); c.beginPath(); c.roundRect(fx - 11, fy - 3, 22, 6, 3); c.fill();
      const p = new Path2D(); p.moveTo(fx - 11, fy + 10); p.bezierCurveTo(fx - 13, fy - 2, fx + 11, fy - 2, fx + 12 + s * 2, fy + 10); p.closePath(); this.vol(c, p, Sc, So, -2, -1); c.fillStyle = this.q('#FFF8EA'); c.beginPath(); c.roundRect(fx - 13, fy + 8, 27, 6, 3); c.fill(); c.strokeStyle = this.q('#FFF8EA'); c.lineWidth = 2; c.beginPath(); c.moveTo(fx - 4, fy + 3); c.lineTo(fx + 5, fy + 3); c.stroke();
    }
  }
  disegna(c, S) {
    const m = this.m, b = S.eta === 'bimbo', no = S.scena === 'notte', resp = Math.round(Math.sin(S.t * (no ? 1.4 : 1.9)) * 3) / 3, pelle = '#FCD3AE', omP = '#EDAF87';
    const M = b ? '#8E9DBD' : '#F7BC37', Mo = b ? '#7282A5' : '#D9942A'; 
    const salto = m.salto.x * .7; c.save(); c.translate(Math.round(m.x2.x), Math.round(m.y2.x + salto)); c.scale(m.s2.x, m.s2.x); this.sc = m.s2.a;
    if (!no && S.scena !== 'riposo' && !S.preso && S.t - S.caduta > .5) { c.fillStyle = 'rgba(40,12,20,.28)'; c.beginPath(); c.ellipse(2, (b ? 17 : 56) - salto / m.s2.x, b ? 46 : 31, 5, 0, 0, TAU); c.fill(); }
    if (no) { this.dorme(c, S, b, M, Mo, pelle, omP, resp); c.restore(); return; }
    if (!b) this.gambe(c, S, b, '#3F62A3', '#2C4780', '#E4503B', '#B93628');
    // busto
    const sp = b ? -43 : -55, q = resp * .7;
    c.save(); c.translate(0, -22); this.pz.usa(c, `busto ${S.eta} ${resp} ${this.buio}`, 84, 80, c => { c.translate(0, 22); const p = new Path2D();
    if (b) { p.moveTo(-14, sp); p.bezierCurveTo(-27, sp + 5, -35 - q, -18, -31, 1); p.bezierCurveTo(-26, 12, 26, 12, 31, 1); p.bezierCurveTo(35 + q, -18, 27, sp + 5, 14, sp); }
    else { p.moveTo(-14, sp); p.bezierCurveTo(-25, sp + 4, -27, -40, -30 - q, -18); p.bezierCurveTo(-32 - q, 0, -28, 7, -22, 8); p.bezierCurveTo(-8, 12, 10, 12, 22, 8); p.bezierCurveTo(28, 7, 32 + q, 0, 30 + q, -18); p.bezierCurveTo(27, -40, 25, sp + 4, 14, sp); }
    p.closePath(); this.vol(c, p, M, Mo, -6, -3); c.save(); c.clip(p);
    if (b) { c.fillStyle = this.q('#7282A5'); c.beginPath(); c.ellipse(0, sp + 1, 15, 6, 0, 0, TAU); c.fill(); c.fillStyle = this.q('#C07C45'); c.beginPath(); c.arc(0, -26, 6, 0, TAU); c.arc(-4.5, -31, 2.6, 0, TAU); c.arc(4.5, -31, 2.6, 0, TAU); c.fill(); c.fillStyle = this.q('#F1D3B0'); c.beginPath(); c.ellipse(0, -24, 2.8, 2.1, 0, 0, TAU); c.fill(); }
    else { c.strokeStyle = this.q('#FFF6E2'); c.lineWidth = 6; c.beginPath(); for (const y of [-33, -17]) { c.moveTo(-50, y - 6); c.quadraticCurveTo(0, y + 10, 50, y - 6); } c.stroke(); c.strokeStyle = this.q(Mo); c.lineWidth = 2; c.beginPath(); c.moveTo(-26, 4); c.quadraticCurveTo(0, 10, 26, 4); c.stroke(); } c.restore(); }, this.sc); c.restore();
    if (b) this.gambe(c, S, b, '#8391B2', '#6A789B', '#FBF6EA', '#DCD3C2');
    // collo e testa
    c.fillStyle = this.q(omP); c.beginPath(); c.ellipse(0, sp + 1, 11, 7, 0, 0, TAU); c.fill();
    const w = b ? 15 : 15, sx = b ? 21 : 21, indica = (S.scena === 'settimana' || S.scena === 'ore') && !(m.ride.x > .4);
    const braccia = () => { this.braccio(c, -sx, sp + 11, m.lx.x, m.ly.x, w, M, Mo, pelle, omP, false); this.braccio(c, sx, sp + 11, m.rx.x, m.ry.x, w, M, Mo, pelle, omP, indica && !b); };
    if (!S.coperto) braccia(); c.save();
    c.translate(0, sp - (b ? 29 : 31) + resp * .8); this.testa(c, S, b, pelle, omP, m.ex.x * .09 + Math.sin(S.t * .9) * .025 + m.ride.x * Math.sin(S.t * 9) * .04 + (['musica', 'radio'].includes(S.scena) && S.suona ? Math.sin(S.t * 7.2) * .07 : 0) + clamp(m.penzola.x * .012, -.2, .2)); c.restore(); if (S.coperto) braccia(); c.restore();
    if (b && S.scena === 'parla' && S.t - S.ts > .45 && S.t - S.ts < 9) { const u = S.t - S.ts - .45; this.ciuccio(c, 108 + Math.min(u, .62) * 44, Math.min(268, 165 - 170 * u + 460 * u * u), 1.35); }
  }
  testa(c, S, b, pelle, omP, rot) {
    rot = Math.round(rot / .025) * .025; const kt = `${S.eta} ${rot.toFixed(3)} ${this.buio}`, sc = this.sc;
    const m = this.m, no = S.scena === 'notte', ri = clamp(m.ride.x, 0, 1), ex = m.ex.x, ey = m.ey.x, H = b ? '#50301F' : '#7A4A2B', Ho = b ? '#392014' : '#5C351D', Hl = b ? '#74492F' : '#A56C40';
    const L = b ? 41 : 35; this.pz.usa(c, 'testa ' + kt, 112, 92, c => { c.rotate(rot); for (const s of [-1, 1]) { const o = new Path2D(); o.ellipse(s * (L + 1), 7, 7.5, 9.5, s * .2, 0, TAU); this.vol(c, o, pelle, omP, -1.5, -1); c.fillStyle = this.q(omP); c.beginPath(); c.ellipse(s * (L + 1.5), 7.5, 3.2, 5, s * .2, 0, TAU); c.fill(); }
    const f = new Path2D();
    if (b) { f.moveTo(0, -40); f.bezierCurveTo(27, -40, 41, -22, 41, -1); f.bezierCurveTo(41, 6, 42, 11, 40, 18); f.bezierCurveTo(35, 33, 15, 38, 0, 38); f.bezierCurveTo(-15, 38, -35, 33, -40, 18); f.bezierCurveTo(-42, 11, -41, 6, -41, -1); f.bezierCurveTo(-41, -22, -27, -40, 0, -40); }
    else { f.moveTo(0, -38); f.bezierCurveTo(23, -38, 35, -22, 35, -4); f.bezierCurveTo(35, 3, 39, 9, 37, 19); f.bezierCurveTo(33, 33, 14, 39, 0, 39); f.bezierCurveTo(-14, 39, -33, 33, -37, 19); f.bezierCurveTo(-39, 9, -35, 3, -35, -4); f.bezierCurveTo(-35, -22, -23, -38, 0, -38); }
    this.vol(c, f, pelle, omP, -3.5, -3); }, sc);
    c.rotate(rot); const um = S.faccia, stanco = um === 'stanco', triste = um === 'triste';
    c.save(); for (const [r, a] of [[14, .22], [10.5, .3], [7, .3]]) { c.globalAlpha = a; c.fillStyle = this.q('#F0634F'); for (const s of [-1, 1]) { c.beginPath(); c.ellipse(s * (b ? 27 : 25) + ex * 2, 18 - ri * 2, r * (b ? .92 : .86), r * (b ? .74 : .72), 0, 0, TAU); c.fill(); } } c.globalAlpha = 1; c.restore();
    const dx = b ? 17 : 14.5, y = b ? 5 : 3, rx = b ? 7.2 : 5.9, ry = b ? 8.4 : 7.6, px = ex * 4, py = ey * 3, v = m.nota.x, ch = no ? 1 : Math.max(S.chiusi, ri, stanco ? .42 : um === 'felice' && (S.carezza > S.t || !S.vede && S.scena !== 'parla') ? .9 : 0), scu = '#3A2119'; c.lineCap = 'round';
    for (const s of [-1, 1]) {
      c.save(); c.translate(s * dx + px, y + py);
      if (ch > .75) { c.strokeStyle = this.q(scu); c.lineWidth = 2.6; c.beginPath(); if ((ri > .5 || um === 'felice') && !no) c.arc(0, 4, 6.2, Math.PI + .35, TAU - .35); else c.arc(0, -3, 6.2, .4, Math.PI - .4); c.stroke(); }
      else { c.scale(1, 1 - ch); c.fillStyle = this.q('#FFFDF8'); c.beginPath(); c.ellipse(0, 0, rx + 1.8, ry + 1.1 + v, 0, 0, TAU); c.fill(); c.fillStyle = this.q('#7F8A35'); c.beginPath(); c.ellipse(ex * 1.8, ey * 1.4, rx - .2, ry - .6 + v * .6, 0, 0, TAU); c.fill(); c.fillStyle = this.q('#1D0F0C'); c.beginPath(); c.ellipse(ex * 1.8, ey * 1.4, rx * (b ? .54 : .5), ry * (b ? .54 : .5), 0, 0, TAU); c.fill(); c.fillStyle = this.q('#FFFFFF'); c.beginPath(); c.arc(ex * 1.8 + 2.2, ey * 1.4 - 2.8, b ? 2.5 : 2.1, 0, TAU); c.arc(ex * 1.8 - 2.2, ey * 1.4 + 3, 1.1, 0, TAU); c.fill(); c.strokeStyle = scu; c.lineWidth = 2.2; c.beginPath(); c.ellipse(0, 0, rx + 1.8, ry + 1.1 + v, 0, Math.PI + .3, TAU - .3); c.stroke(); }
      c.restore();
      c.strokeStyle = this.q(b ? '#7A5138' : H); c.lineWidth = b ? 2.2 : 3.2; c.beginPath(); const by = y - ry - 6 - v * 3 - ri * 2 + py * .4; const giu = triste ? 5 : stanco ? 3 : 0; c.moveTo(s * (dx - 6) + px * .6, by + (s > 0 ? -.5 : 1) - giu * .6); c.quadraticCurveTo(s * (dx + 1) + px * .6, by - 4 + giu * .5, s * (dx + 7) + px * .6, by + 1.5 + giu * .7); c.stroke();
    }
    const nx = px * 1.25, ny = 14 + py; c.fillStyle = this.q('#EFA47C'); c.beginPath(); c.ellipse(nx, ny, b ? 4 : 4.6, b ? 3 : 3.6, 0, 0, TAU); c.fill(); c.fillStyle = this.q('#FFE6CF'); c.beginPath(); c.ellipse(nx - 1.2, ny - 1.4, 1.6, 1, 0, 0, TAU); c.fill();
    const cx = px * .95, cy = (b ? 25 : 24) + py * .8, ci = b && !(S.scena === 'parla' && S.t - S.ts > .45) && !(ri > .4) && !S.ciuccio && !(S.soffia > S.t);
    if (ci) this.ciuccio(c, cx, cy - 1 + Math.sin(S.t * (no ? 1.4 : 3.1)) * .7, .92);
    else if (S.bocca > .12 || ri > .4) { const a = Math.max(S.bocca, ri * .8), k = ri > .4 ? 10 : 6.5; const p = new Path2D(); p.moveTo(cx - k, cy - 2); p.quadraticCurveTo(cx, cy - 4 + (ri > .4 ? 3 : -1), cx + k, cy - 2); p.bezierCurveTo(cx + k, cy + 3 + a * 9, cx - k, cy + 3 + a * 9, cx - k, cy - 2); c.fillStyle = this.q('#7C1F2A'); c.fill(p); c.save(); c.clip(p); c.fillStyle = this.q('#F0705E'); c.beginPath(); c.ellipse(cx, cy + 5 + a * 4, k * .7, 4, 0, 0, TAU); c.fill(); c.fillStyle = this.q('#FFFFFF'); if (b) c.fillRect(cx - 3, cy - 5, 6, 4.4); else c.fillRect(cx - k, cy - 6, k * 2, 5); c.restore(); }
    else { c.strokeStyle = this.q('#8C3B30'); c.lineWidth = 2.5; c.beginPath(); if (no) c.arc(cx, cy - 1, 3.5, .3, Math.PI - .3); else if (um === 'sorpreso') c.ellipse(cx, cy + 1, 4, 5, 0, 0, TAU); else if (triste) { c.moveTo(cx - 8, cy + 3); c.quadraticCurveTo(cx, cy - 4, cx + 8, cy + 3); } else if (stanco) { c.moveTo(cx - 6, cy + 1); c.lineTo(cx + 6, cy); } else { c.moveTo(cx - 9, cy - 2); c.quadraticCurveTo(cx, cy + 7 + v * 2, cx + 10, cy - 3.5); } c.stroke(); }
    if (triste && !no) { const u = (S.t * .45) % 1; c.fillStyle = this.q('#7CC4EE'); c.beginPath(); c.ellipse(-dx - 4 + px, 15 + u * 16, 2.4, 3.4, 0, 0, TAU); c.fill(); }
    // capelli: ciocche morbide
    c.rotate(-rot); c.save(); c.translate(0, -26); this.pz.usa(c, 'capelli ' + kt, 116, 80, c => { c.translate(0, 26); c.rotate(rot); const h = new Path2D();
    if (b) { h.moveTo(-42, 0); h.bezierCurveTo(-48, -35, -27, -51, -2, -50); h.bezierCurveTo(0, -55, 6, -57, 9, -55); h.bezierCurveTo(7, -53, 7, -51, 8, -49.5); h.bezierCurveTo(30, -48, 47, -31, 42, 1); h.bezierCurveTo(40, -9, 38, -17, 33, -24); h.bezierCurveTo(33, -19, 32, -16, 30, -13); h.bezierCurveTo(29, -23, 25, -29, 19, -32); h.bezierCurveTo(19, -25, 17, -20, 14, -17); h.bezierCurveTo(14, -25, 10, -30, 4, -32); h.bezierCurveTo(2, -25, -3, -19, -9, -16); h.bezierCurveTo(-7, -23, -9, -29, -12, -31); h.bezierCurveTo(-16, -23, -22, -16, -28, -13); h.bezierCurveTo(-27, -18, -28, -22, -30, -24); h.bezierCurveTo(-37, -17, -40, -9, -42, 0); }
    else { h.moveTo(-37, 4); h.bezierCurveTo(-45, -30, -27, -53, 0, -51); h.bezierCurveTo(4, -58, 14, -61, 20, -57); h.bezierCurveTo(15, -56, 13, -53, 13, -50); h.bezierCurveTo(36, -47, 44, -24, 37, 4); h.bezierCurveTo(36, -4, 34, -11, 30, -17); h.bezierCurveTo(27, -12, 20, -12, 14, -20); h.bezierCurveTo(11, -11, -2, -9, -10, -18); h.bezierCurveTo(-13, -10, -22, -8, -28, -13); h.bezierCurveTo(-33, -9, -35, -3, -37, 4); }
    h.closePath(); this.vol(c, h, H, Ho, -3, -3); c.strokeStyle = this.q(Hl); c.lineWidth = 2.4; c.beginPath(); c.moveTo(-28, -26); c.quadraticCurveTo(-22, -41, -7, -43); c.moveTo(-19, -26); c.quadraticCurveTo(-14, -34, -5, -36); c.stroke(); }, sc); c.restore(); c.rotate(rot);
    if (!no) this.cappello(c, S, b); if (['musica', 'radio'].includes(S.scena)) this.cuffie(c, b);
  }
  ciuccio(c, x, y, s) {
    c.save(); c.translate(x, y); c.scale(s, s); c.strokeStyle = this.q('#D2E1F0'); c.lineWidth = 2.4; c.beginPath(); c.arc(0, 8, 6.5, 0, TAU); c.stroke();
    const p = new Path2D(); p.ellipse(-6, 0, 8, 7.4, 0, 0, TAU); p.ellipse(6, 0, 8, 7.4, 0, 0, TAU); this.vol(c, p, '#FBFAF6', '#D9DFE8', -1, -1.5); c.fillStyle = this.q('#DDE3EA'); c.beginPath(); c.arc(0, 0, 4.4, 0, TAU); c.fill(); c.restore();
  }
  cappello(c, S, b) {
    const L = b ? 41 : 36; c.save(); c.translate(0, b ? -27 : -28); let p = new Path2D();
    if (S.festa === 'natale') { p.moveTo(-L + 2, 0); p.bezierCurveTo(-L + 4, -34, 4, -46, 26, -30); p.quadraticCurveTo(46, -20, 47, -2); p.quadraticCurveTo(36, -14, L - 4, 0); p.closePath(); this.vol(c, p, '#DB3B34', '#A82424', -3, -3); p = new Path2D(); p.roundRect(-L - 3, -5, L * 2 + 4, 13, 6.5); this.vol(c, p, '#FFFFFF', '#D9DFE8', -1, -2); p = new Path2D(); p.arc(47, 0, 7, 0, TAU); this.vol(c, p, '#FFFFFF', '#D9DFE8', -1, -2); }
    if (S.festa === 'compleanno') { p.moveTo(-17, -10); p.lineTo(5, -48); p.lineTo(21, -8); p.quadraticCurveTo(2, -2, -17, -10); this.vol(c, p, '#3FA7C4', '#2B7D97', -4, 0); c.save(); c.clip(p); c.strokeStyle = '#FFE08A'; c.lineWidth = 5; c.beginPath(); c.moveTo(-20, -18); c.lineTo(24, -26); c.moveTo(-14, -32); c.lineTo(20, -40); c.stroke(); c.restore(); c.fillStyle = '#F0705E'; c.beginPath(); c.arc(5, -48, 5, 0, TAU); c.fill(); }
    if (S.festa === 'halloween') { p.moveTo(-22, -6); p.quadraticCurveTo(-8, -26, 2, -50); p.quadraticCurveTo(12, -48, 20, -40); p.quadraticCurveTo(12, -36, 24, -6); p.closePath(); this.vol(c, p, '#4B3A78', '#33265A', -4, 0); c.fillStyle = '#F08A32'; c.fillRect(-20, -14, 42, 7); p = new Path2D(); p.ellipse(0, -4, L + 8, 7, 0, 0, TAU); this.vol(c, p, '#4B3A78', '#33265A', -1, -3); }
    c.restore();
  }
  cuffie(c, b) { const L = b ? 42 : 37; c.strokeStyle = '#2B3A66'; c.lineWidth = 6; c.lineCap = 'round'; c.beginPath(); c.arc(0, -4, L + 5, Math.PI + .12, TAU - .12); c.stroke(); for (const s of [-1, 1]) { const p = new Path2D(); p.roundRect(s * (L + 3) - 8, -9, 16, 27, 8); this.vol(c, p, '#E4503B', '#B93628', -2, -2); } }
  /* di notte: raggomitolato sulle cifre, sotto la coperta */
  dorme(c, S, b, M, Mo, pelle, omP, resp) {
    const r = resp * 2.2, p = new Path2D(); p.moveTo(0, 6); p.bezierCurveTo(12, -34 - r, 46, -40 - r, 74, -30 - r); p.bezierCurveTo(100, -40 - r * .6, 138, -30, 146, 6); p.closePath();
    this.vol(c, p, '#4E63C4', '#33449A', -4, 5); c.save(); c.clip(p); c.fillStyle = this.q('#F1C65B'); for (const [x, y] of [[44, -20], [72, -8], [96, -21], [124, -8], [52, 0]]) { c.beginPath(); c.arc(x, y - r * .5, 3, 0, TAU); c.fill(); } c.restore();
    c.strokeStyle = this.q('#DDE3F5'); c.lineWidth = 8; c.lineCap = 'round'; c.beginPath(); c.moveTo(14, 1); c.quadraticCurveTo(22, -22 - r, 44, -32 - r); c.stroke();
    c.save(); c.translate(-6, b ? -31 : -30); this.testa(c, S, b, pelle, omP, -.34); c.restore();
    c.fillStyle = this.q(M); c.beginPath(); c.roundRect(-30, -5, 46, 13, 6.5); c.fill(); c.fillStyle = this.q(pelle); c.beginPath(); c.arc(-32, 1, 7.5, 0, TAU); c.fill();
  }
}
