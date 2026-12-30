/* La terrazza: ambiente e contenuti. Lo sfondo e gli oggetti fermi sono pezzi gia' pronti (Pezzi.usa);
   a ogni fotogramma si copiano, e si disegna solo quello che si muove. */
const PAL = {
  giorno: ['#86BFCB', '#A9D3D3', '#2C7E93', '#5FA6B0'], alba: ['#F3C6A6', '#F5DFC4', '#5C93A0', '#93BDBF'],
  tramonto: ['#F0A07C', '#F6C292', '#3F6C86', '#E2A683'], sera: ['#33426F', '#45568A', '#1F3357', '#3C5583'],
  notte: ['#090D1C', '#0B1022', '#0A1626', '#10243A'],
};
const fase = min => min < 390 ? 'sera' : min < 480 ? 'alba' : min < 1080 ? 'giorno' : min < 1200 ? 'tramonto' : 'sera';
const VELO = { nuvole: ['#9AA9B4', .22], pioggia: ['#8A9AA8', .12], temporale: ['#4E5B72', .5], neve: ['#E3EAF0', .4] };
const FOGLIO = { x: 316, y: 126, w: 312, h: 222 };        // il foglio: centro e misure
const TASTI = { si: [162, 178, 148, 68], no: [322, 178, 148, 68], pausa: [396, 24, 66, 66], avanti: [396, 98, 66, 66] };
for (const [k, q] of [['via', 'si'], ['tieni', 'si'], ['appendi', 'si'], ['lascia', 'no'], ['ferma', 'no'], ['spedisci', 'no']]) TASTI[k] = TASTI[q];
['col0', 'col1', 'col2', 'gomma', 'fatto'].forEach((k, i) => { TASTI[k] = [164 + i * 62, 256, 58, 58]; });
const dentro = ([x, y, w, h], p) => p.x >= x - 4 && p.x <= x + w + 4 && p.y >= y - 4 && p.y <= y + h + 4;
const INK = '#26315A', ROSSO = '#D8432F';

class Scena {
  constructor(pezzi, rete, adesso = Date.now) { this.adesso = adesso; this.sinistra = 100; this.pz = pezzi; this.rete = rete; this.m = {}; this.al = new Alessio(pezzi); this.largh = {}; }
  mo(n, a, k, d) { const m = this.m[n] || (this.m[n] = new Molla(a, k, d)); m.a = a; return m; }
  passo(S, dt) {
    const s = S.scena, su = q => s === q ? 0 : -270;
    this.mo('notte', s === 'notte' ? 1 : 0, 30, 11); this.mo('panni', su('settimana'), 55, 10);
    this.mo('foglio', ['parla', 'ascolta', 'pensa'].includes(s) ? 0 : -270, 60, 11);
    for (const q of ['casa', 'musica', 'foto', 'domanda']) this.mo(q, su(q), 60, 11);
    this.mo('nuvola', s === 'riposo' || s === 'ore' ? 0 : -190, 60, 12); this.passoGiochi(S);
    const O = { riposo: [126, 0, 265], notte: [126, W / 2, 265], settimana: [104, 312, 262], ore: [104, 312, 262], disegno: [48, 78, 50] }[s] || [60, 316, 312];
    this.fsT = O[0]; const larga = this.misura(S.testoOra, O[0]) + (s === 'riposo' ? 40 : 0);
    this.mo('fs', O[0], 70, 15); this.mo('cx', s === 'riposo' ? W - 12 - larga / 2 : O[1], 70, 15); this.mo('cy', O[2], 70, 15); this.mo('gap', s === 'riposo' ? 20 : 0, 70, 15);
    if (s === 'riposo') this.sinistra = this.m.cx.a - larga / 2;
    // dove stanno i due punti: li' in mezzo si siede Alessio
    const i = S.testoOra.indexOf(':'), pr = this.misura(S.testoOra.slice(0, i), O[0]), dp = this.misura(':', O[0]);
    if (s === 'riposo' || s === 'notte') this.al.colX = this.m.cx.a - larga / 2 + pr + (s === 'riposo' ? 20 : 0) + dp / 2;
    for (const k in this.m) this.m[k].step(dt); this.al.passo(S, dt);
    this.n = Math.round(clamp(this.m.notte.x, 0, 1) * 6) / 6 * (1 - .45 * S.luce); this.n = Math.round(this.n * 20) / 20;
  }
  misura(t, fs) { const k = t + fs; if (!this.largh[k]) { if (Object.keys(this.largh).length > 400) this.largh = {}; const c = this.mis || (this.mis = document.createElement('canvas').getContext('2d')); c.font = `700 ${fs}px Fredoka`; this.largh[k] = c.measureText(t).width; } return this.largh[k]; }
  carta(c, p, col, o = 3) { c.save(); c.translate(o, o + 1); c.fillStyle = 'rgba(20,18,45,.28)'; c.fill(p); c.restore(); c.fillStyle = col; c.fill(p); }

  sfondo(c, S) {
    const n = this.n, f = fase(S.minutiV), cl = S.cieloV, k = `sfondo ${f} ${cl} ${n}`;
    c.save(); c.translate(W / 2, H / 2);
    this.pz.usa(c, k, W, H, c => {
      c.translate(-W / 2, -H / 2); const v = VELO[cl], buioF = f === 'sera';
      const col = (i, vel) => mix(v && vel ? mix(PAL[f][i], buioF ? mix(v[0], '#33426F', .7) : v[0], v[1]) : PAL[f][i], PAL.notte[i], n);
      const D = (a, b) => mix(buioF ? mix(a, '#28336B', .6) : f === 'tramonto' ? mix(a, '#E08A5A', .16) : a, b, n);
      c.fillStyle = col(0, 1); c.fillRect(0, 0, W, H);
      c.fillStyle = col(1, 1); c.beginPath(); c.moveTo(0, 210); for (let x = 0; x <= W; x += 40) c.lineTo(x, 118 + Math.sin(x * .021) * 13); c.lineTo(W, 210); c.fill();
      c.fillStyle = col(2); c.fillRect(0, 178, W, 96);
      const casa = (x, y, w, q) => { const p = new Path2D(); p.rect(x, y, w, 280 - y); this.carta(c, p, D(q, '#121628')); if (cl === 'neve') { c.fillStyle = D('#FFFFFF', '#2A3040'); c.beginPath(); c.roundRect(x - 2, y - 5, w + 4, 9, 4); c.fill(); } };
      casa(-6, 176, 58, '#F4E1B8'); casa(48, 200, 44, '#E88F72'); casa(88, 186, 36, '#F9EFD6'); casa(424, 190, 62, '#F4E1B8'); casa(396, 210, 34, '#F9EFD6');
      c.fillStyle = mix(buioF ? '#FFD777' : '#3C6E86', '#6B5320', n); for (const [x, y] of [[8, 194], [28, 194], [60, 216], [98, 204], [436, 208], [456, 208]]) { c.beginPath(); c.roundRect(x, y, 10, 15, [5, 5, 0, 0]); c.fill(); }
      c.fillStyle = 'rgba(20,18,45,.25)'; c.fillRect(0, 254, W, 8); c.fillStyle = D('#C24E37', '#170F18'); c.fillRect(0, 261, W, 60); c.fillStyle = cl === 'neve' ? D('#F4F8FB', '#2A3040') : D('#DB6B4C', '#1F1420'); c.fillRect(0, 261, W, 9);
      c.fillStyle = D('#A63E2C', '#110B13'); for (let i = 0; i < 7; i++) c.fillRect(i * 76 - 20, 288 + i % 2 * 4, 44, 3);
      if (n > .5) { c.fillStyle = '#C9A85A'; c.globalAlpha = .75; c.beginPath(); c.arc(66, 62, 20, 0, TAU); c.fill(); c.globalAlpha = 1; c.fillStyle = col(0, 1); c.beginPath(); c.arc(75, 56, 18, 0, TAU); c.fill(); }
    }, 1, false); c.restore();
    c.fillStyle = mix(PAL[f][3], PAL.notte[3], n); for (let i = 0; i < 6; i++) c.fillRect(128 + Math.round((i * 97 + S.t * 3) % 232), 188 + i % 3 * 11, 34, 2);
    if (this.n > .5 || S.scena === 'notte') return;
    const ox = Math.round(this.m.sole.x); c.lineCap = 'round';
    if (cl === 'pioggia' || cl === 'temporale') { c.strokeStyle = '#D7EEF0'; c.lineWidth = 2.4; c.beginPath(); for (let i = 0; i < 11; i++) { const u = (S.t * .75 + i * .37) % 1, x = ox + 24 + i * 13 % 116 + (i % 3) * 8 - u * 10, y = 84 + u * 92; c.moveTo(x, y); c.lineTo(x - 2.5, y + 9); } c.stroke(); }
    if (cl === 'neve') { c.fillStyle = '#FFFFFF'; c.beginPath(); for (let i = 0; i < 12; i++) { const u = (S.t * .16 + i * .37) % 1, x = ox + 20 + i * 13 % 122 + Math.sin(S.t + i) * 5, y = 82 + u * 96; c.moveTo(x + 3, y); c.arc(x, y, 2.6, 0, TAU); } c.fill(); }
  }
  /* il tempo, appeso al filo: sole o nuvola, con i gradi scritti sopra */
  appeso(c, S) {
    const y = this.m.nuvola.x; if (y < -180) return; const a = Math.round(Math.sin(S.t * .8) * 2) * .014, cl = S.cieloV, g = S.gradiV;
    c.save(); c.translate(84 + Math.round(this.m.sole.x), Math.round(y) + 50);
    this.pz.usa(c, `appeso ${cl} ${g} ${a}`, 164, 172, c => {
      c.translate(0, -50); c.rotate(a); c.strokeStyle = '#F7F1E3'; c.lineWidth = 1.4; c.beginPath(); c.moveTo(-30, -60); c.lineTo(-30, 40); c.moveTo(34, -60); c.lineTo(34, 40); c.stroke(); c.textAlign = 'center'; const p = new Path2D();
      if (cl === 'sole') { for (let i = 0; i < 24; i++) { const r = i % 2 ? 47 : 60, q = i * TAU / 24; p[i ? 'lineTo' : 'moveTo'](3 + Math.cos(q) * r, 62 + Math.sin(q) * r); } p.closePath(); this.carta(c, p, '#F5A63A', 4); c.fillStyle = '#FFD25E'; c.beginPath(); c.arc(3, 62, 42, 0, TAU); c.fill(); c.fillStyle = '#4A2A14'; c.font = '600 38px Fredoka'; c.fillText(g, 7, 75); return; }
      p.moveTo(-62, 78); p.bezierCurveTo(-78, 48, -46, 32, -34, 42); p.bezierCurveTo(-26, 10, 26, 10, 32, 38); p.bezierCurveTo(62, 30, 76, 62, 58, 78); p.closePath();
      if (cl === 'temporale') { const b = new Path2D(); b.moveTo(26, 70); b.lineTo(2, 100); b.lineTo(18, 99); b.lineTo(8, 122); b.lineTo(42, 90); b.lineTo(26, 91); b.lineTo(38, 70); b.closePath(); this.carta(c, b, '#FFD25E', 2); }
      this.carta(c, p, cl === 'temporale' ? '#6F7D96' : '#FBF7EC', 4); c.fillStyle = cl === 'temporale' ? '#FFFFFF' : '#2A3A5E'; c.font = '600 40px Fredoka'; c.fillText(g, 3, 71);
    }); c.restore();
    if (cl === 'temporale' && S.t % 7 < .12) { c.fillStyle = '#FFF6D8'; c.fillRect(0, 150, W, 28); }      // il lampo: solo una striscia sull'orizzonte
  }
  /* la festa: un oggetto sul muretto, a sinistra */
  festa(c, S) {
    if (!S.festa || S.scena !== 'riposo' || S.quadro) return; c.save(); c.translate(58, 226);
    this.pz.usa(c, 'festa ' + S.festa, 90, 92, c => {
      const P = (...q) => { const p = new Path2D(); q.forEach(([x, y], i) => p[i ? 'lineTo' : 'moveTo'](x, y)); p.closePath(); return p; };
      if (S.festa === 'natale') { this.carta(c, P([-5, 24], [5, 24], [5, 38], [-5, 38]), '#7A4A2B', 2); for (const [y, w] of [[26, 34], [6, 27], [-12, 20]]) this.carta(c, P([-w, y], [w, y], [0, y - 28]), '#2E8060', 2); c.fillStyle = '#FFD25E'; for (const [x, y] of [[-16, 20], [6, 22], [18, 18], [-8, 2], [9, 0], [0, -16]]) { c.beginPath(); c.arc(x, y, 3.2, 0, TAU); c.fill(); } c.beginPath(); c.arc(0, -40, 5, 0, TAU); c.fill(); }
      if (S.festa === 'compleanno') { this.carta(c, P([-27, -6], [27, -6], [27, 36], [-27, 36]), '#3FA7C4'); this.carta(c, P([-31, -16], [31, -16], [31, -3], [-31, -3]), '#4DBAD6', 2); c.fillStyle = '#FFE08A'; c.fillRect(-5, -16, 10, 52); c.strokeStyle = '#FFE08A'; c.lineWidth = 5; c.beginPath(); c.ellipse(-10, -24, 10, 6, .4, 0, TAU); c.ellipse(10, -24, 10, 6, -.4, 0, TAU); c.stroke(); }
      if (S.festa === 'halloween') { for (const [x, w] of [[-14, 18], [14, 18], [0, 17]]) { const p = new Path2D(); p.ellipse(x, 12, w, 25, 0, 0, TAU); this.carta(c, p, x ? '#E07B26' : '#F08A32', 1); } c.fillStyle = '#4B7A3A'; c.fillRect(-3, -24, 7, 13); c.fillStyle = '#4A1E10'; c.fill(P([-17, 6], [-7, 6], [-12, -4])); c.fill(P([7, 6], [17, 6], [12, -4])); c.beginPath(); c.arc(0, 15, 14, .15, Math.PI - .15); c.fill(); }
    }); c.restore();
  }
  cifre(c, S) {
    const m = this.m, fs = m.fs.x, T = this.fsT, r = fs / T, n = this.n, ora = S.testoOra; let x = m.cx.x - (this.misura(ora, T) * r + m.gap.x * 2) / 2;
    [...ora].forEach((ch, i) => {
      const w = this.misura(ch, T) * r; if (ch === ':') x += m.gap.x; c.save(); c.translate(Math.round(x + w / 2), Math.round(m.cy.x)); if (Math.abs(r - 1) > .01) c.scale(r, r);
      const q = i % 2, w0 = Math.ceil(this.misura(ch, T) / 2) * 2 + 16;
      this.pz.usa(c, `cifra ${ch} ${q} ${T} ${n}`, w0, T * 2, c => { c.rotate(q ? .012 : -.014); c.font = `700 ${T}px Fredoka`; c.textAlign = 'center'; c.fillStyle = 'rgba(20,18,45,.32)'; c.fillText(ch, T * .032, T * .04); c.fillStyle = mix(q ? '#FFE3A6' : '#FFF4DA', '#7A6238', n); c.fillText(ch, 0, 0); });
      c.restore(); x += w + (ch === ':' ? m.gap.x : 0);
    });
  }
  /* un foglio appeso, sempre uguale: ci si scrive sopra */
  carta_appesa(c, y, h = FOGLIO.h) {
    c.save(); c.translate(FOGLIO.x, Math.round(y) + 14 + h / 2); this.pz.usa(c, 'foglio ' + h, FOGLIO.w + 16, h + 60, c => { const w = FOGLIO.w / 2, k = h / 2; c.strokeStyle = '#F7F1E3'; c.lineWidth = 2; c.beginPath(); for (const x of [-130, 134]) { c.moveTo(x, -k - 30); c.lineTo(x, -k + 10); } c.stroke(); const p = new Path2D(); p.moveTo(-w, -k + 4); p.lineTo(w, -k); p.lineTo(w - 4, k - 4); p.lineTo(-w + 5, k); p.closePath(); this.carta(c, p, '#FFF6E0', 5); c.fillStyle = ROSSO; for (const x of [-130, 134]) { c.beginPath(); c.arc(x, -k + 13, 4.5, 0, TAU); c.fill(); } }); c.restore();
  }
  foglio(c, S) {
    const y = this.m.foglio.x + (S.scena === 'parla' ? S.tira : 0); if (y < -260) return; this.carta_appesa(c, y); if (S.scena === 'parla' && S.tira > 40) { const k = (S.tira - 40) / 70; c.strokeStyle = '#8A7748'; c.lineWidth = 3; c.lineJoin = 'round'; c.beginPath(); c.moveTo(316, y + 16); for (let i = 1; i <= Math.ceil(k * 8); i++) c.lineTo(316 + (i % 2 ? 8 : -6), y + 16 + i * 27); c.stroke(); } c.save(); c.translate(0, Math.round(y)); c.textBaseline = 'alphabetic'; c.fillStyle = INK; const s = S.scena;
    if (s === 'ascolta' || s === 'pensa') {
      c.textAlign = 'center'; c.font = '600 42px Fredoka'; c.fillText(s === 'ascolta' ? 'Ti ascolto' : 'Ci penso', 316, 92);
      for (let i = 0; i < (s === 'ascolta' ? 7 : 3); i++) { c.beginPath(); if (s === 'ascolta') { const h = 14 + Math.round(Math.abs(Math.sin(S.t * 5 + i * 1.7) * Math.sin(S.t * 2.3 + i)) * 52); c.fillStyle = ROSSO; c.roundRect(238 + i * 23, 158 - h / 2, 14, h, 7); } else { const u = Math.max(0, Math.sin(S.t * 5 - i * .8)); c.fillStyle = mix('#E3D3AE', ROSSO, u); c.arc(276 + i * 40, 156 - u * 12, 11, 0, TAU); } c.fill(); }
    } else if (S.pagine.length) {
      c.textAlign = 'left'; c.font = '600 32px Fredoka'; let n = Math.floor(S.lettere()); S.pagine[S.pag].forEach((r, i) => { if (n > 0) c.fillText(r.slice(0, n), 180, 72 + i * 37); n -= r.length + 1; });
      if (S.pagine.length > 1) S.pagine.forEach((_, i) => { c.fillStyle = i === S.pag ? ROSSO : '#E3D3AE'; c.beginPath(); c.arc(316 + (i - (S.pagine.length - 1) / 2) * 16, 249, 5, 0, TAU); c.fill(); });
    }
    if (s === 'parla' && S.voce && !S.locale) { c.translate(446, 214); c.fillStyle = c.strokeStyle = ROSSO; c.beginPath(); c.moveTo(-10, -4); c.lineTo(-5, -4); c.lineTo(1, -10); c.lineTo(1, 10); c.lineTo(-5, 4); c.lineTo(-10, 4); c.fill(); c.lineWidth = 2.6; c.lineCap = 'round'; for (let i = 0; i < 2; i++) if (S.parla ? Math.sin(S.t * 9 - i) > -.3 : !i) { c.beginPath(); c.arc(1, 0, 6 + i * 6, -.8, .8); c.stroke(); } }
    c.restore();
  }
  panni(c, S) {
    const y0 = this.m.panni.x; if (y0 < -180) return; const f = x => 26 + 14 * Math.sin(x / W * Math.PI);
    c.save(); c.translate(W / 2, Math.round(y0) + 34); this.pz.usa(c, 'filo', W, 40, c => { c.translate(-W / 2, -34); c.strokeStyle = '#FBF7EC'; c.lineWidth = 2.4; c.beginPath(); for (let x = 0; x <= W; x += 20) x ? c.lineTo(x, f(x)) : c.moveTo(x, f(x)); c.stroke(); }); c.restore();
    const giorni = giorniDa(S.meteo.dal); if (!S.meteo.settimana[giorni]) { c.save(); c.translate(W / 2, Math.round(y0) + 74); this.pz.usa(c, 'indietro', 400, 70, c => { const p = new Path2D(); p.roundRect(-194, -28, 384, 54, 6); this.carta(c, p, '#FFF6E0', 4); c.fillStyle = INK; c.textAlign = 'center'; c.font = '600 27px Fredoka'; c.fillText('Il meteo è rimasto indietro', -2, 9); }); c.restore(); }
    S.meteo.settimana.slice(giorni, 7).forEach(([mx, mn, ic], i) => {
      const x = 36 + i * 68, v = Math.round(Math.sin(S.t * 1.3 + i * .8) * 2) * .018; c.save(); c.translate(x, Math.round(y0 + f(x)) + 52);
      this.pz.usa(c, `panno ${giorno(i)} ${mx} ${mn} ${ic} ${v}`, 82, 130, c => {
        c.translate(0, -52); c.rotate(v); const p = new Path2D(); p.moveTo(-15, 0); p.quadraticCurveTo(0, 9, 15, 0); p.lineTo(33, 15); p.lineTo(26, 32); p.lineTo(22, 30); p.lineTo(23, 108); p.lineTo(-23, 108); p.lineTo(-22, 30); p.lineTo(-26, 32); p.lineTo(-33, 15); p.closePath();
        const u = clamp((mx - 3) / 18, 0, 1), col = u > .5 ? mix('#FFE9B8', '#F59B3A', (u - .5) * 2) : mix('#9CC8E6', '#FFE9B8', u * 2); this.carta(c, p, col, 4);
        c.fillStyle = ROSSO; c.fillRect(-13, -6, 4, 12); c.fillRect(9, -6, 4, 12); c.textAlign = 'center'; c.fillStyle = INK; c.font = '600 17px Fredoka'; c.fillText(giorno(i), 0, 25); icona(c, ic, 0, 44, 14, ic === 'sole' ? ROSSO : ic === 'neve' ? '#FFFFFF' : '#2C6FA8', '#5B6B8C'); c.fillStyle = INK; c.font = `700 ${String(mx).length > 2 ? 24 : 28}px Fredoka`; c.fillText(mx + '°', 2, 82); c.font = '500 19px Fredoka'; c.fillText(mn + '°', 2, 102);
      }); c.restore();
    });
  }
  /* la casa: sei finestre, accese dove c'e' la luce */
  casa(c, S) {
    const y = this.m.casa.x; if (y < -260) return; c.save(); c.translate(FOGLIO.x, Math.round(y) + 126);
    this.pz.usa(c, 'casa ' + JSON.stringify([S.stanze, S.persone, S.vecchio, Object.keys(S.attese)]), 328, 252, c => {
      c.translate(-FOGLIO.x, -126); const p = new Path2D(); p.rect(160, 14, 312, 234); this.carta(c, p, '#E88F72', 4); c.fillStyle = '#C76B50'; c.fillRect(156, 8, 320, 10);
      S.stanze.slice(0, 6).forEach(([nome, g, luce], i) => { if (S.vecchio) luce = false; const x = 170 + i % 2 * 150, yy = 26 + (i / 2 | 0) * 62; const att = S.attese[nome]; c.fillStyle = att ? '#9A9277' : luce ? '#FFD977' : '#3B5277'; c.beginPath(); c.roundRect(x, yy, 142, 56, [16, 16, 4, 4]); c.fill(); c.fillStyle = luce ? '#3A2A18' : '#FFFFFF'; c.textAlign = 'left'; let q = 20; do c.font = `600 ${q--}px Fredoka`; while (c.measureText(nome).width > 74 && q > 11); c.fillText(nome, x + 9, yy + 36); c.textAlign = 'right'; c.font = '700 27px Fredoka'; c.fillText(S.vecchio ? '?' : Math.round(g) + '°', x + 137, yy + 38); });
      c.textAlign = 'center'; c.fillStyle = '#FFF6E0'; let q = 24; const t = S.vecchio ? 'Non so chi c\'è' : S.persone.length ? 'In casa: ' + S.persone.join(', ') : 'Fuori tutti'; do c.font = `600 ${q--}px Fredoka`; while (c.measureText(t).width > 296 && q > 13); c.fillText(t, 316, 236);
    }); c.restore();
  }
  tasto(c, [x, y, w, h], testo, col, giu) { c.save(); c.translate(x + w / 2, y + h / 2 + (giu ? 3 : 0)); this.pz.usa(c, `tasto ${testo} ${giu}`, w + 12, h + 12, c => { const p = new Path2D(); p.roundRect(-w / 2, -h / 2, w, h, 16); this.carta(c, p, giu ? mix(col, '#26315A', .25) : col, giu ? 1 : 4); c.fillStyle = '#FFFFFF'; if (testo === 'fatto') { c.strokeStyle = '#FFFFFF'; c.lineWidth = 7; c.lineCap = c.lineJoin = 'round'; c.beginPath(); c.moveTo(-14, 1); c.lineTo(-4, 11); c.lineTo(15, -11); c.stroke(); } else if (testo === 'gomma') { c.strokeStyle = '#FFFFFF'; c.lineWidth = 6; c.lineCap = 'round'; c.beginPath(); c.moveTo(-11, -11); c.lineTo(11, 11); c.moveTo(11, -11); c.lineTo(-11, 11); c.stroke(); } else if (testo === 'pausa') { c.fillRect(-12, -14, 8, 28); c.fillRect(4, -14, 8, 28); } else if (testo === 'suona' || testo === 'avanti') { const o = testo === 'avanti' ? -5 : 2; c.beginPath(); c.moveTo(o - 10, -15); c.lineTo(o + 14, 0); c.lineTo(o - 10, 15); c.fill(); if (testo === 'avanti') c.fillRect(10, -14, 6, 28); } else { c.font = `700 ${testo.length > 6 ? 30 : testo.length > 4 ? 33 : 38}px Fredoka`; c.textAlign = 'center'; c.fillText(testo, 0, 13); } }); c.restore(); }
  domanda(c, S) {
    const y = Math.round(this.m.domanda.x); if (y < -260 || !S.domanda) return; this.carta_appesa(c, y, 152); c.save(); c.translate(0, y); c.fillStyle = INK; c.font = '600 28px Fredoka'; c.textAlign = 'left'; c.textBaseline = 'alphabetic';
    S.righeD.forEach((r, i) => c.fillText(r, 178, 64 + i * 33)); this.tasto(c, TASTI.si, 'Sì', '#2E8B6A', S.premuto === 'si'); this.tasto(c, TASTI.no, 'No', ROSSO, S.premuto === 'no'); c.restore();
  }
  musica(c, S) {
    const y = Math.round(this.m.musica.x); if (y < -260) return; const M = S.musica; this.carta_appesa(c, y, 236); c.save(); c.translate(0, y); const cop = this.rete.r.pronti.get(M.copertina) || this.ultima('copertina');
    c.save(); c.translate(318, 88); this.pz.usa(c, 'disco', 124, 124, c => { c.fillStyle = '#26222E'; c.beginPath(); c.arc(0, 0, 60, 0, TAU); c.fill(); c.strokeStyle = '#3B3645'; c.lineWidth = 1.5; for (const r of [28, 36, 44, 52]) { c.beginPath(); c.arc(0, 0, r, 0, TAU); c.stroke(); } c.fillStyle = ROSSO; c.beginPath(); c.arc(0, 0, 19, 0, TAU); c.fill(); c.fillStyle = '#FFF6E0'; c.beginPath(); c.arc(0, 0, 4, 0, TAU); c.fill(); });
    c.strokeStyle = '#8A8398'; c.lineWidth = 3; c.lineCap = 'round'; for (const a of [0, Math.PI]) { c.beginPath(); c.arc(0, 0, 48, S.giro + a, S.giro + a + .5); c.stroke(); } c.restore();
    c.fillStyle = 'rgba(20,18,45,.28)'; c.fillRect(179, 27, 128, 128); if (cop) c.drawImage(cop.cv, 175, 22, 128, 128); else { c.fillStyle = '#5B6B8C'; c.fillRect(175, 22, 128, 128); }
    this.tasto(c, TASTI.pausa, M.suona ? 'pausa' : 'suona', '#2C7E93', S.premuto === 'pausa'); this.tasto(c, TASTI.avanti, 'avanti', '#2C7E93', S.premuto === 'avanti');
    c.fillStyle = INK; c.textAlign = 'left'; c.textBaseline = 'alphabetic'; const T = (t, f, q, yy) => { do c.font = `${f} ${q--}px Fredoka`; while (c.measureText(t).width > 282 && q > 14); c.fillText(t, 176, yy); };
    T(M.titolo, 700, 31, 188); T(M.artista, 500, 24, 215); c.fillStyle = '#E3D3AE'; c.beginPath(); c.roundRect(176, 226, 282, 8, 4); c.fill(); c.fillStyle = ROSSO; c.beginPath(); c.roundRect(176, 226, Math.max(8, Math.round(282 * clamp(S.brano / M.durata, 0, 1))), 8, 4); c.fill(); c.restore();
  }
  ultima(uso) { let u = null; for (const p of this.rete.r.pronti.values()) if (p.uso === uso) u = p; return u; }
  foto(c, S) {
    const y = Math.round(this.m.foto.x); if (y < -260) return; const vera = this.rete.r.pronti.get(S.foto), f = vera || this.ultima('foto');
    if (!f) { this.carta_appesa(c, y); c.fillStyle = INK; c.textAlign = 'center'; c.font = '600 30px Fredoka'; c.fillText('La foto sta', 316, y + 112); c.fillText('arrivando', 316, y + 150); return; }
    c.save(); c.translate(FOGLIO.x, y + 130); this.pz.usa(c, 'foto ' + (vera ? S.foto : 'vecchia'), 328, 244, c => { const p = new Path2D(); p.rect(-156, -116, 312, 230); this.carta(c, p, '#FFFDF6', 4); c.drawImage(f.cv, -150, -108); c.fillStyle = '#EBD9A8'; c.fillRect(-34, -122, 68, 18); }, 1); c.restore();
  }
  aereo(c, S) {
    if (!S.aereo) return; const u = (S.t - S.aereo.t) / 9; if (u > 1) { S.aereo = null; return; } if (S.scena !== 'riposo') return;
    const t = `${S.aereo.da} → ${S.aereo.a}`, x = Math.round(lerp(-60, W + 330, u)), y = Math.round(34 + Math.sin(S.t * 1.6) * 4); S.aereo.x = x; S.aereo.y = y; c.save(); c.translate(x - 110, y);
    this.pz.usa(c, 'aereo ' + t, 360, 56, c => { c.translate(110, 0); const P = (col, ...q) => { const p = new Path2D(); q.forEach(([a, b], i) => p[i ? 'lineTo' : 'moveTo'](a, b)); p.closePath(); this.carta(c, p, col, 2); }; c.font = '600 25px Fredoka'; const w = c.measureText(t).width + 26; c.strokeStyle = '#FFFFFF'; c.lineWidth = 2; c.beginPath(); c.moveTo(-26, 3); c.lineTo(-52, 3); c.stroke(); P('#FFF6E0', [-50, -15], [-50, 20], [-50 - w, 20], [-40 - w, 3], [-50 - w, -15]); c.fillStyle = ROSSO; c.textAlign = 'right'; c.fillText(t, -60, 11); P('#FFFFFF', [36, 4], [-30, -20], [-18, 3]); P('#D5DEE8', [36, 4], [-18, 3], [-22, 20]); }); c.restore();
  }
  disegna(c, S) {
    this.sfondo(c, S); this.appeso(c, S); this.festa(c, S); this.sotto(c, S); this.aereo(c, S); this.panni(c, S); this.cifre(c, S);
    this.casa(c, S); this.foto(c, S); this.musica(c, S); this.domanda(c, S); this.foglio(c, S); this.extra(c, S); this.disegno(c, S); this.al.disegna(c, S); this.sopra(c, S);
    if (S.scena === 'notte' && this.n > .3) { const x = this.al.m.x2.x - 40, y = this.al.m.y2.x - 92; c.fillStyle = '#8E84B0'; c.textAlign = 'center'; for (let i = 0; i < 3; i++) { const u = (S.t * .22 + i / 3) % 1; c.globalAlpha = Math.sin(u * Math.PI) * .8; c.font = `600 ${14 + Math.round(u * 4) * 4}px Fredoka`; c.fillText('z', Math.round(x - u * 34), Math.round(y - u * 62)); } c.globalAlpha = 1; }
    if (S.t - S.sfoglia < 2.5 && PAGINE.includes(S.scena)) PAGINE.forEach((p, i) => { c.fillStyle = p === S.scena ? '#FFF4DA' : '#8A3324'; c.beginPath(); c.arc(24 + i * 16, 304, 5, 0, TAU); c.fill(); });
    if (S.staccata) { c.save(); c.translate(150, 298); const a = 1 - .55 * this.n; c.globalAlpha = a; c.strokeStyle = '#FFF4DA'; c.lineWidth = 2.6; c.lineCap = 'round'; for (const r of [6, 12]) { c.beginPath(); c.arc(0, 6, r, -2.3, -.84); c.stroke(); } c.fillStyle = '#FFF4DA'; c.beginPath(); c.arc(0, 6, 2.2, 0, TAU); c.fill(); c.beginPath(); c.moveTo(-10, -8); c.lineTo(10, 10); c.stroke(); c.restore(); }
  }
}
