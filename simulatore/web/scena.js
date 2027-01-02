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
const TASTI = { si: [162, 178, 148, 68], no: [322, 178, 148, 68], pausa: [396, 24, 66, 66], avanti: [396, 98, 66, 66], visto: [162, 178, 308, 68] };
for (const [k, q] of [['via', 'si'], ['tieni', 'si'], ['appendi', 'si'], ['lascia', 'no'], ['ferma', 'no'], ['spedisci', 'no']]) TASTI[k] = TASTI[q];
['col0', 'col1', 'col2', 'gomma', 'fatto'].forEach((k, i) => { TASTI[k] = [164 + i * 62, 256, 58, 58]; });
Object.assign(TASTI, { foto: [170, 24, 142, 62], disegno: [320, 24, 142, 62], disegno_: [170, 24, 292, 62], timer: [170, 94, 292, 62], timer_: [170, 94, 142, 62], musica: [320, 94, 142, 62], 'r-': [170, 142, 70, 84], 'r+': [392, 142, 70, 84], rvai: [248, 142, 136, 84], impostazioni: [170, 164, 194, 62], wifi: [372, 164, 90, 62], cambia: [170, 164, 292, 62], min5: [170, 24, 142, 62], min10: [320, 24, 142, 62], min15: [170, 94, 142, 62], min30: [320, 94, 142, 62], minuti: [170, 164, 292, 62] });
['volV', 'luceG', 'luceN'].forEach((k, i) => { TASTI[k + '-'] = [170, 20 + i * 43, 68, 39]; TASTI[k + '+'] = [394, 20 + i * 43, 68, 39]; });
Object.assign(TASTI, { eta: [170, 149, 142, 38], voce: [320, 149, 142, 38], pulsante: [170, 192, 292, 38] });
/* i segni della barra, in un quadrato di 24 (Material Design Icons, Apache 2.0) */
const SEGNI = { sole: 'M12,6A6,6 0 0,1 18,12A6,6 0 0,1 12,18A6,6 0 0,1 6,12A6,6 0 0,1 12,6M11,1H13V4H11V1M11,20H13V23H11V20M1,11H4V13H1V11M20,11H23V13H20V11M4.9,3.5L7,5.6L5.6,7L3.5,4.9L4.9,3.5M18.4,17L20.5,19.1L19.1,20.5L17,18.4L18.4,17M3.5,19.1L5.6,17L7,18.4L4.9,20.5L3.5,19.1M17,5.6L19.1,3.5L20.5,4.9L18.4,7L17,5.6Z',
  luna: 'M20.5,15A9.5,9.5 0 1,1 9,3.5A7.5,7.5 0 0,0 20.5,15Z',
  settimana: 'M19.35,10.04C18.67,6.59 15.64,4 12,4C9.11,4 6.6,5.64 5.35,8.04C2.34,8.36 0,10.91 0,14A6,6 0 0,0 6,20H19A5,5 0 0,0 24,15C24,12.36 21.95,10.22 19.35,10.04Z', casa: 'M10,20V14H14V20H19V12H22L12,3L2,12H5V20H10Z',
  musica: 'M21,3V15.5A3.5,3.5 0 0,1 17.5,19A3.5,3.5 0 0,1 14,15.5A3.5,3.5 0 0,1 17.5,12C18.04,12 18.55,12.12 19,12.34V6.47L9,8.6V17.5A3.5,3.5 0 0,1 5.5,21A3.5,3.5 0 0,1 2,17.5A3.5,3.5 0 0,1 5.5,14C6.04,14 6.55,14.12 7,14.34V6L21,3Z',
  parlagli: 'M12,2A3,3 0 0,1 15,5V11A3,3 0 0,1 12,14A3,3 0 0,1 9,11V5A3,3 0 0,1 12,2M19,11C19,14.53 16.39,17.44 13,17.93V21H11V17.93C7.61,17.44 5,14.53 5,11H7A5,5 0 0,0 12,16A5,5 0 0,0 17,11H19Z',
  radio: 'M20,6A2,2 0 0,1 22,8V20A2,2 0 0,1 20,22H4A2,2 0 0,1 2,20V8C2,7.15 2.53,6.42 3.28,6.13L15.71,1L16.47,2.83L8.83,6H20M20,8H4V12H16V10H18V12H20V8M7,14A3,3 0 0,0 4,17A3,3 0 0,0 7,20A3,3 0 0,0 10,17A3,3 0 0,0 7,14Z',
  altro: 'M16,12A2,2 0 0,1 18,10A2,2 0 0,1 20,12A2,2 0 0,1 18,14A2,2 0 0,1 16,12M10,12A2,2 0 0,1 12,10A2,2 0 0,1 14,12A2,2 0 0,1 12,14A2,2 0 0,1 10,12M4,12A2,2 0 0,1 6,10A2,2 0 0,1 8,12A2,2 0 0,1 6,14A2,2 0 0,1 4,12Z',
  voce: 'M14,3.23V5.29C16.89,6.15 19,8.83 19,12C19,15.17 16.89,17.84 14,18.7V20.77C18,19.86 21,16.28 21,12C21,7.72 18,4.14 14,3.23M16.5,12C16.5,10.23 15.5,8.71 14,7.97V16C15.5,15.29 16.5,13.76 16.5,12M3,9V15H7L12,20V4L7,9H3Z',
  muta: 'M3,9H7L12,4V20L7,15H3V9M16.59,12L14,9.41L15.41,8L18,10.59L20.59,8L22,9.41L19.41,12L22,14.59L20.59,16L18,13.41L15.41,16L14,14.59L16.59,12Z' };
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
    this.mo('barra', BARRA.includes(s) || s === 'riposo' && S.t < S.barraFino ? 0 : 64, 90, 16);
    this.mo('piano', S.piano, 110, 17);
    this.mo('nuvola', s === 'riposo' || s === 'ore' ? 0 : -190, 60, 12); this.passoGiochi(S);
    const O = { riposo: [126, 0, 265], notte: [126, W / 2, 265], settimana: S.righeG.length ? [34, 190, 306] : [104, 312, 250], ore: [104, 312, 262], disegno: [48, 78, 50] }[s] || (BARRA.includes(s) ? [34, 190, 306] : [60, 316, 312]);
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
    c.restore();
  }
  /* le icone sul pavimento: quella della pagina aperta e' piena, con una lineetta; l'altoparlante c'e' sempre */
  barra(c, S) {
    const s = S.scena, n = this.n, y = Math.round(this.m.barra.x), col = mix('#FFF6E0', '#7A6238', n), una = (k, x, dy, su) => { c.save(); c.translate(x, 294 + dy); this.pz.usa(c, `icona ${k} ${su} ${n}`, 46, 52, c => { c.globalAlpha = su ? 1 : .62; c.save(); c.scale(1.25, 1.25); c.translate(-12, -12); c.fillStyle = col; c.fill(new Path2D(SEGNI[k])); c.restore(); if (su) { c.fillStyle = col; c.beginPath(); c.roundRect(-9, 19, 18, 4, 2); c.fill(); } }); c.restore(); };
    if (y < 62 && s !== 'notte') ICONE.slice(0, 4).forEach((k, i) => { if (S.sola && i < 2) { if (!i) return; k = 'settimana'; } if (i === 2 && S.radio) k = 'radio'; una(k, ICONA_X(i), y, BARRA.includes(s) && attiva(s, S) === k); });
    if (!SENZA_CASSA.includes(s)) una(!S.muto && S.volV > 0 ? 'voce' : 'muta', cassaX(s), 0, false);
  }
  /* il pulsantone: la barra in alto, sullo schermo. Solo a riposo, se lo si vuole */
  pulsantone(c, S) {
    if (!S.pulsante || S.scena !== 'riposo') return; const [x, y, r] = PULSANTE, giu = S.pulsGiu; c.save(); c.translate(x, y + (giu ? 3 : 0));
    this.pz.usa(c, `pulsantone ${giu} ${S.sola}`, r * 2 + 12, r * 2 + 12, c => { const p = new Path2D(); p.arc(0, 0, r, 0, TAU); this.carta(c, p, giu ? mix(ROSSO, INK, .25) : ROSSO, giu ? 1 : 4); c.scale(2.3, 2.3); c.translate(-12, -12); c.fillStyle = '#FFFFFF'; c.fill(new Path2D(SEGNI[S.sola ? 'voce' : 'parlagli'])); }); c.restore();
  }
  /* il volume mentre lo regoli, dove Alessio non c'e' */
  cartelloVoce(c, S) {
    if (S.t - S.volVt > 1.2 || ['impostazioni', 'radio'].includes(S.scena)) return; const x = S.scena === 'riposo' ? 89 : 393, y = S.scena === 'riposo' ? 130 : 40, p = new Path2D(); p.roundRect(x - 68, y, 136, 122, 14); this.carta(c, p, '#FFF6E0', 4); c.fillStyle = INK; c.textAlign = 'center'; c.font = '700 72px Fredoka'; c.fillText(S.volV, x, y + 70); c.fillStyle = '#E3D3AE'; c.fillRect(x - 52, y + 90, 104, 12); c.fillStyle = ROSSO; c.fillRect(x - 52, y + 90, 1.04 * S.volV, 12);
  }
  panni(c, S) {
    const y0 = this.m.panni.x; if (y0 < -262) return; const f = x => 26 + 14 * Math.sin(x / W * Math.PI);
    c.save(); c.translate(W / 2, Math.round(y0) + 34); this.pz.usa(c, 'filo', W, 40, c => { c.translate(-W / 2, -34); c.strokeStyle = '#FBF7EC'; c.lineWidth = 2.4; c.beginPath(); for (let x = 0; x <= W; x += 20) x ? c.lineTo(x, f(x)) : c.moveTo(x, f(x)); c.stroke(); }); c.restore();
    const giorni = giorniDa(S.meteo.dal); if (!S.meteo.settimana[giorni]) { c.save(); c.translate(W / 2, Math.round(y0) + 74); this.pz.usa(c, 'indietro', 400, 70, c => { const p = new Path2D(); p.roundRect(-194, -28, 384, 54, 6); this.carta(c, p, '#FFF6E0', 4); c.fillStyle = INK; c.textAlign = 'center'; c.font = '600 27px Fredoka'; c.fillText('Il meteo è rimasto indietro', -2, 9); }); c.restore(); }
    if (S.righeG.length) {
      c.save(); c.translate(316, Math.round(y0) + 208); this.pz.usa(c, 'giorno ' + S.righeG.join('|'), 324, 116, c => {
        const p = new Path2D(); p.rect(-156, -52, 312, 102); this.carta(c, p, '#FFF6E0', 4); c.fillStyle = INK; c.textAlign = 'left';
        S.righeG.forEach((t, i) => { let q = i ? 25 : 28; do c.font = `${i ? 600 : 700} ${q--}px Fredoka`; while (c.measureText(t).width > 286 && q > 13); c.fillText(t, -143, -20 + i * 32); });
      }); c.restore();
    }
    S.meteo.settimana.slice(giorni, 7).forEach(([mx, mn, ic], i) => {
      const scelto = S.righeG.length > 0 && i === S.giorno;
      const x = 36 + i * 68, v = Math.round(Math.sin(S.t * 1.3 + i * .8) * 2) * .018; c.save(); c.translate(x, Math.round(y0 + f(x)) + 52);
      this.pz.usa(c, `panno ${giorno(i)} ${mx} ${mn} ${ic} ${v} ${scelto}`, 82, 130, c => {
        c.translate(0, -52); c.rotate(v); const p = new Path2D(); p.moveTo(-15, 0); p.quadraticCurveTo(0, 9, 15, 0); p.lineTo(33, 15); p.lineTo(26, 32); p.lineTo(22, 30); p.lineTo(23, 108); p.lineTo(-23, 108); p.lineTo(-22, 30); p.lineTo(-26, 32); p.lineTo(-33, 15); p.closePath();
        const u = clamp((mx - 3) / 18, 0, 1), col = u > .5 ? mix('#FFE9B8', '#F59B3A', (u - .5) * 2) : mix('#9CC8E6', '#FFE9B8', u * 2); this.carta(c, p, col, 4);
        c.fillStyle = ROSSO; c.fillRect(-13, -6, 4, 12); c.fillRect(9, -6, 4, 12); c.textAlign = 'center'; c.fillStyle = INK; c.font = '600 17px Fredoka'; if (scelto) { c.fillStyle = ROSSO; c.beginPath(); c.roundRect(-22, 10, 44, 20, 7); c.fill(); c.fillStyle = '#FFFFFF'; } c.fillText(giorno(i), 0, 25); icona(c, ic, 0, 44, 14, ic === 'sole' ? ROSSO : ic === 'neve' ? '#FFFFFF' : '#2C6FA8', '#5B6B8C'); c.fillStyle = INK; c.font = `700 ${String(mx).length > 2 ? 24 : 28}px Fredoka`; c.fillText(mx + '°', 2, 82); c.font = '500 19px Fredoka'; c.fillText(mn + '°', 2, 102);
      }); c.restore();
    });
  }
  /* la casa: la facciata sta ferma, le pagine (riassunto e piani) scorrono in verticale dentro */
  casa(c, S) {
    const y = this.m.casa.x; if (y < -260) return; const yy = Math.round(y), P = S.casaP, v = clamp(this.m.piano.x + S.tiraP, -.3, P.length - .7), una = P.length < 2; c.save(); c.translate(FOGLIO.x, yy + 126);
    this.pz.usa(c, 'facciata', 328, 252, c => { c.translate(-FOGLIO.x, -126); const p = new Path2D(); p.rect(160, 14, 312, 234); this.carta(c, p, '#E88F72', 4); c.fillStyle = '#C76B50'; c.fillRect(156, 8, 320, 10); }); c.restore();
    c.save(); c.beginPath(); c.rect(160, yy + 18, 312, 194); c.clip(); for (let k = Math.max(0, Math.floor(v)); k <= Math.min(P.length - 1, Math.ceil(v)); k++) { c.save(); c.translate(FOGLIO.x, yy + 116 + Math.round((v - k) * 194)); this.pz.usa(c, 'piano ' + JSON.stringify([P[k], k ? 0 : [S.guasti, S.fuori], S.vecchio, k ? 0 : S.persone, k || una ? 0 : S.stanze, Object.keys(S.attese)]), 312, 196, c => { c.translate(-FOGLIO.x, -116); if (P[k].stanze) this.finestre(c, S, P[k].stanze); else this.riassunto(c, S); }); c.restore(); } c.restore();
    c.save(); c.translate(FOGLIO.x, yy + 230); const t = !una ? P[S.piano].nome : S.vecchio ? 'Non so chi c\'è' : S.persone.length ? 'In casa: ' + S.persone.join(', ') : 'Fuori tutti';
    this.pz.usa(c, `sotto ${t} ${una} ${S.piano > 0} ${S.piano < P.length - 1}`, 312, 36, c => { c.fillStyle = '#FFF6E0'; c.textAlign = 'center'; let q = 24; do c.font = `600 ${q--}px Fredoka`; while (c.measureText(t).width > (una ? 296 : 190) && q > 13); c.fillText(t, 0, 6); if (una) return; for (const [x, d, su] of [[-126, 1, S.piano > 0], [126, -1, S.piano < P.length - 1]]) { c.globalAlpha = su ? 1 : .3; c.beginPath(); c.moveTo(x - 15, -2 - d * 9); c.lineTo(x + 15, -2 - d * 9); c.lineTo(x, -2 + d * 10); c.fill(); } }); c.restore();
  }
  finestre(c, S, stanze) {
    const piani = S.casaP.length > 1, alta = piani && stanze.length < 5; let Q = alta ? 23 : 21; if (piani) do c.font = `600 ${Q}px Fredoka`; while (Math.max(...stanze.map(x => c.measureText(x[0]).width)) > 126 && Q-- > 12);      // coi piani: nome sopra, gradi sotto, stessa misura per tutte
    stanze.forEach(([nome, g, luce, avviso], i) => {
      const buia = luce === null; if (S.vecchio) { luce = false; avviso = ''; } const [x, yy, w, h] = finestra(i, piani ? stanze.length : 6), att = S.attese[nome], G = S.vecchio ? '?' : g === null ? '' : Math.round(g) + '°';
      c.fillStyle = att ? '#9A9277' : buia ? '#A85F4A' : luce === 'muta' ? '#6B7690' : luce ? '#FFD977' : '#3B5277'; c.beginPath(); c.roundRect(x, yy, w, h, [16, 16, 4, 4]); c.fill(); c.fillStyle = luce === true ? '#3A2A18' : '#FFFFFF'; c.textAlign = 'left';
      if (piani) c.font = `600 ${Q}px Fredoka`; else { let q = 20; do c.font = `600 ${q--}px Fredoka`; while (c.measureText(nome).width > 74 && q > 11); } c.fillText(nome, x + 9, yy + (alta ? 30 : piani ? 23 : 36));
      c.textAlign = 'right'; c.font = `700 ${alta ? 38 : 27}px Fredoka`; c.fillText(G, x + 137, yy + (alta ? 74 : piani ? 50 : 38));
      if (avviso) { const ax = x + 22, ay = yy + (alta ? 61 : piani ? 41 : 10), r = alta ? 14 : 11; c.fillStyle = '#FFF6E0'; c.beginPath(); c.arc(ax, ay, r, 0, TAU); c.fill(); c.fillStyle = ROSSO; c.beginPath(); c.arc(ax, ay, r - 2, 0, TAU); c.fill(); c.fillStyle = '#FFFFFF'; c.textAlign = 'center'; c.font = `700 ${r + 6}px Fredoka`; c.fillText('!', ax, ay + r * .55); }
    });
  }
  /* la prima pagina: chi c'e', quante luci, e solo le cose fuori posto */
  riassunto(c, S) {
    const fuori = [...S.fuori, ...S.guasti.map(g => `${g} non risponde`), ...S.stanze.filter(x => x[3]).map(x => `${x[0]}: ${x[3]}`)], su = S.stanze.filter(x => x[2] === true).length, mute = S.stanze.filter(x => x[2] === 'muta').length, T = (t, yy, px, col, x = 176, largo = 282) => { c.fillStyle = col; c.textAlign = 'left'; let q = px; do c.font = `600 ${q--}px Fredoka`; while (c.measureText(t).width > largo && q > 13); c.fillText(t, x, yy); };
    if (S.vecchio) { T('Non so com\'è la casa', 100, 27, '#FFFFFF'); T('Aspetto che torni la rete', 136, 23, '#FFF6E0'); return; }
    T(S.persone.length ? 'In casa: ' + S.persone.join(', ') : 'Fuori tutti', 50, 26, '#FFFFFF'); T(mute && mute === S.stanze.length ? 'Le luci non rispondono' : mute ? `Luci: non so in ${mute} stanze` : su ? su === 1 ? 'Luci accese in una stanza' : `Luci accese in ${su} stanze` : 'Luci tutte spente', 80, 23, '#FFF6E0');
    const n = fuori.length > 3 ? 2 : fuori.length; c.fillStyle = '#FFF6E0'; c.beginPath(); c.roundRect(170, 94, 292, fuori.length ? 14 + Math.min(3, fuori.length) * 33 : 48, 8); c.fill(); if (!fuori.length) return T('Tutto a posto', 126, 26, '#2E8B6A', 184);
    fuori.slice(0, n).forEach((t, i) => { c.fillStyle = ROSSO; c.beginPath(); c.arc(187, 118 + i * 33, 6, 0, TAU); c.fill(); T(t, 126 + i * 33, 23, INK, 201, 252); }); if (fuori.length > 3) T(`e altre ${fuori.length - 2} cose`, 126 + 66, 23, INK, 201, 252);
  }
  tasto(c, [x, y, w, h], testo, col, giu, px = testo.length > 6 ? 30 : testo.length > 4 ? 33 : 38, k = 1) { c.save(); c.translate(x + w / 2, y + h / 2 + (giu ? 3 : 0)); this.pz.usa(c, `tasto ${testo} ${giu} ${col} ${w} ${h}`, w + 12, h + 12, c => { const p = new Path2D(); p.roundRect(-w / 2, -h / 2, w, h, 16); this.carta(c, p, giu ? mix(col, '#26315A', .25) : col, giu ? 1 : 4); c.scale(k, k); c.fillStyle = '#FFFFFF'; if (testo === 'fatto') { c.strokeStyle = '#FFFFFF'; c.lineWidth = 7; c.lineCap = c.lineJoin = 'round'; c.beginPath(); c.moveTo(-14, 1); c.lineTo(-4, 11); c.lineTo(15, -11); c.stroke(); } else if (testo === 'gomma') { c.strokeStyle = '#FFFFFF'; c.lineWidth = 6; c.lineCap = 'round'; c.beginPath(); c.moveTo(-11, -11); c.lineTo(11, 11); c.moveTo(11, -11); c.lineTo(-11, 11); c.stroke(); } else if (testo === 'pausa') { c.fillRect(-12, -14, 8, 28); c.fillRect(4, -14, 8, 28); } else if (testo === 'suona' || testo === 'avanti') { const o = testo === 'avanti' ? -5 : 2; c.beginPath(); c.moveTo(o - 10, -15); c.lineTo(o + 14, 0); c.lineTo(o - 10, 15); c.fill(); if (testo === 'avanti') c.fillRect(10, -14, 6, 28); } else { c.font = `700 ${px}px Fredoka`; c.textAlign = 'center'; c.fillText(testo, 0, 13); } }); c.restore(); }
  domanda(c, S) {
    const y = Math.round(this.m.domanda.x); if (y < -260 || !S.domanda) return; this.carta_appesa(c, y, 152); c.save(); c.translate(0, y); c.fillStyle = INK; c.font = '600 28px Fredoka'; c.textAlign = 'left'; c.textBaseline = 'alphabetic';
    S.righeD.forEach((r, i) => c.fillText(r, 178, 64 + i * 33)); this.tasto(c, TASTI.si, 'Sì', '#2E8B6A', S.premuto === 'si'); this.tasto(c, TASTI.no, 'No', ROSSO, S.premuto === 'no'); c.restore();
  }
  musica(c, S) {
    const y = Math.round(this.m.musica.x); if (y < -260) return; const M = S.musica; this.carta_appesa(c, y, 236); c.save(); c.translate(0, y); const cop = this.rete.r.pronti.get(M.copertina) || (M.copertina ? this.ultima('copertina') : null);
    c.save(); c.translate(318, 88); this.pz.usa(c, 'disco', 124, 124, c => { c.fillStyle = '#26222E'; c.beginPath(); c.arc(0, 0, 60, 0, TAU); c.fill(); c.strokeStyle = '#3B3645'; c.lineWidth = 1.5; for (const r of [28, 36, 44, 52]) { c.beginPath(); c.arc(0, 0, r, 0, TAU); c.stroke(); } c.fillStyle = ROSSO; c.beginPath(); c.arc(0, 0, 19, 0, TAU); c.fill(); c.fillStyle = '#FFF6E0'; c.beginPath(); c.arc(0, 0, 4, 0, TAU); c.fill(); });
    c.strokeStyle = '#8A8398'; c.lineWidth = 3; c.lineCap = 'round'; for (const a of [0, Math.PI]) { c.beginPath(); c.arc(0, 0, 48, S.giro + a, S.giro + a + .5); c.stroke(); } c.restore();
    c.fillStyle = 'rgba(20,18,45,.28)'; c.fillRect(179, 27, 128, 128); if (cop) c.drawImage(cop.cv, 175, 22, 128, 128); else { c.fillStyle = '#5B6B8C'; c.fillRect(175, 22, 128, 128); }
    this.tasto(c, TASTI.pausa, M.suona ? 'pausa' : 'suona', '#2C7E93', S.premuto === 'pausa'); this.tasto(c, TASTI.avanti, 'avanti', '#2C7E93', S.premuto === 'avanti');
    c.fillStyle = INK; c.textAlign = 'left'; c.textBaseline = 'alphabetic'; const T = (t, f, q, yy) => { do c.font = `${f} ${q--}px Fredoka`; while (c.measureText(t).width > 282 && q > 14); c.fillText(t, 176, yy); };
    const bar = M.dove ? 232 : 226; if (M.dove) { T(M.titolo, 700, 28, 179); T(M.artista, 500, 21, 201); c.fillStyle = '#2C7E93'; let q = 22; do c.font = `600 ${q--}px Fredoka`; while (c.measureText(M.dove).width > (M.altre ? 250 : 282) && q > 13); c.fillText(M.dove, 176, 224); if (M.altre) { c.beginPath(); c.moveTo(442, 207); c.lineTo(458, 216); c.lineTo(442, 225); c.fill(); } }
    else { T(M.titolo, 700, 31, 188); T(M.artista, 500, 24, 215); } c.fillStyle = '#E3D3AE'; c.beginPath(); c.roundRect(176, bar, 282, 8, 4); c.fill(); c.fillStyle = ROSSO; c.beginPath(); c.roundRect(176, bar, Math.max(8, Math.round(282 * clamp(S.brano / M.durata, 0, 1))), 8, 4); c.fill(); c.restore();
  }
  ultima(uso) { let u = null; for (const p of this.rete.r.pronti.values()) if (p.uso === uso) u = p; return u; }
  foto(c, S) {
    const y = Math.round(this.m.foto.x); if (y < -260) return; const vera = this.rete.r.pronti.get(S.foto), f = vera || this.ultima('foto');
    if (!f) { this.carta_appesa(c, y); c.fillStyle = INK; c.textAlign = 'center'; c.font = '600 30px Fredoka'; c.fillText(S.staccata ? 'Senza rete' : S.foto ? 'La foto sta' : 'L\'album', 316, y + 112); c.fillText(S.staccata ? 'niente foto' : S.foto ? 'arrivando' : 'è vuoto', 316, y + 150); return; }
    c.save(); c.translate(FOGLIO.x, y + 130); this.pz.usa(c, 'foto ' + (vera ? S.foto : 'vecchia'), 328, 244, c => { const p = new Path2D(); p.rect(-156, -116, 312, 230); this.carta(c, p, '#FFFDF6', 4); c.drawImage(f.cv, -150, -108); c.fillStyle = '#EBD9A8'; c.fillRect(-34, -122, 68, 18); }, 1); c.restore();
  }
  /* un aereo con lo striscione: da dove viene e dove va. La freccia e' disegnata: il carattere non ce l'ha */
  aereo(c, S) {
    const A = S.aereo; if (!A) return; if (!A.w) { A.px = 25; const m = t => { c.font = `600 ${A.px}px Fredoka`; return c.measureText(t).width; }; do { A.lda = m(A.da); A.la = m(A.a); } while (A.lda + A.la > 640 && --A.px > 13); A.w = A.lda + A.la + 62; }
    const w = A.w, x = Math.round(-60 + (S.t - A.t) * 97), y = Math.round(34 + Math.sin(S.t * 1.6) * 4), largo = w + 100, mezzo = 44 - largo / 2; if (x >= W + w + 60) { S.aereo = null; return; } if (S.scena !== 'riposo') return;
    A.x = x < W + 40 ? x : undefined; A.y = y; c.save(); c.translate(Math.round(x + mezzo), y);
    this.pz.usa(c, 'aereo ' + A.da + '>' + A.a, Math.ceil(largo), 56, c => { c.translate(-mezzo, 0); const P = (col, ...q) => { const p = new Path2D(); q.forEach(([a, b], i) => p[i ? 'lineTo' : 'moveTo'](a, b)); p.closePath(); this.carta(c, p, col, 2); }; c.strokeStyle = '#FFFFFF'; c.lineWidth = 2; c.beginPath(); c.moveTo(-26, 3); c.lineTo(-52, 3); c.stroke(); P('#FFF6E0', [-50, -15], [-50, 20], [-50 - w, 20], [-40 - w, 3], [-50 - w, -15]);
      const x = -60 - (w - 26), q = x + A.lda + 8; c.fillStyle = ROSSO; c.textAlign = 'left'; c.font = `600 ${A.px}px Fredoka`; c.fillText(A.da, x, 11); c.fillText(A.a, x + A.lda + 36, 11); c.fillRect(q, 1, 14, 4); c.beginPath(); c.moveTo(q + 11, -5); c.lineTo(q + 20, 3); c.lineTo(q + 11, 11); c.fill();
      P('#FFFFFF', [36, 4], [-30, -20], [-18, 3]); P('#D5DEE8', [36, 4], [-18, 3], [-22, 20]); }); c.restore();
  }
  disegna(c, S) {
    this.sfondo(c, S); this.appeso(c, S); this.barra(c, S); this.pulsantone(c, S); this.festa(c, S); this.sotto(c, S); this.aereo(c, S); this.panni(c, S); this.cifre(c, S);
    this.casa(c, S); this.foto(c, S); this.musica(c, S); this.domanda(c, S); this.foglio(c, S); this.extra(c, S); this.disegno(c, S); this.al.disegna(c, S); this.sopra(c, S); this.cartelloVoce(c, S);
    if (S.scena === 'notte' && this.n > .3) { const x = this.al.m.x2.x - 40, y = this.al.m.y2.x - 92; c.fillStyle = '#8E84B0'; c.textAlign = 'center'; for (let i = 0; i < 3; i++) { const u = (S.t * .22 + i / 3) % 1; c.globalAlpha = Math.sin(u * Math.PI) * .8; c.font = `600 ${14 + Math.round(u * 4) * 4}px Fredoka`; c.fillText('z', Math.round(x - u * 34), Math.round(y - u * 62)); } c.globalAlpha = 1; }
    if (S.staccata) { c.save(); c.translate(BARRA.includes(S.scena) ? 128 : ['riposo', 'notte'].includes(S.scena) ? 236 : 210, 298); const a = 1 - .55 * this.n; c.globalAlpha = a; c.strokeStyle = '#FFF4DA'; c.lineWidth = 2.6; c.lineCap = 'round'; for (const r of [6, 12]) { c.beginPath(); c.arc(0, 6, r, -2.3, -.84); c.stroke(); } c.fillStyle = '#FFF4DA'; c.beginPath(); c.arc(0, 6, 2.2, 0, TAU); c.fill(); c.beginPath(); c.moveTo(-10, -8); c.lineTo(10, 10); c.stroke(); c.restore(); }
  }
}
