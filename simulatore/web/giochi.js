/* Quello che si vede quando si usa il dito: timer, foglio strappato, disegni, bottiglia, bolle. Si aggiunge a Scena. */
const EXTRA = ['carica', 'suona', 'bottiglia', 'spedire', 'avviso', 'altro', 'tempi', 'impostazioni', 'wifi', 'radio'];
const durata = ms => { const s = Math.max(0, Math.ceil(ms / 1000)), h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60; return (h ? h + ':' + String(m).padStart(2, '0') : m) + ':' + String(s % 60).padStart(2, '0'); };
function tratti(c, t, spesso = 5) { c.lineCap = c.lineJoin = 'round'; c.lineWidth = spesso; for (const r of t) { c.strokeStyle = COLORI[r[0]]; c.beginPath(); c.moveTo(r[1], r[2]); if (r.length === 3) c.lineTo(r[1] + .1, r[2]); for (let i = 3; i < r.length; i += 2) c.lineTo(r[i], r[i + 1]); c.stroke(); } }
const Giochi = {
  /* un cartellino con una scritta: x, y del centro */
  pillola(c, testo, x, y, px = 26, col = '#FFF6E0', ink = INK, min = 0) {
    c.font = `600 ${px}px Fredoka`; const w = Math.max(min, Math.ceil(c.measureText(testo).width / 2) * 2 + 28), h = px + 16; x = Math.round(clamp(x, w / 2 + 6, W - w / 2 - 8)); c.save(); c.translate(x, Math.round(y));
    c.fillStyle = 'rgba(20,18,45,.28)'; c.beginPath(); c.roundRect(-w / 2 + 3, -h / 2 + 4, w, h, 9); c.fill(); c.fillStyle = col; c.beginPath(); c.roundRect(-w / 2, -h / 2, w, h, 9); c.fill(); c.fillStyle = ink; c.textAlign = 'center'; c.fillText(testo, 0, px * .36); c.restore();
  },
  passoGiochi(S) { const su = EXTRA.includes(S.scena); if (su) this.ultimoE = S.scena; this.mo('extra', su ? 0 : -270, 60, 11); this.mo('disegno', S.scena === 'disegno' ? 0 : -270, 60, 11); this.mo('sole', S.ant ? S.ant.ore * PASSO_ORA : 0, 200, 24); },
  /* dietro ad Alessio */
  sotto(c, S) {
    if (S.scena === 'riposo' && S.quadro) { c.save(); c.translate(64, 224); this.pz.usa(c, 'quadro ' + (this.nq = S.quadro === this.vq ? this.nq : (this.nq || 0) + 1), 112, 88, c => { const p = new Path2D(); p.rect(-49, -36, 98, 72); this.carta(c, p, '#FFFDF6', 3); c.save(); c.translate(-45, -32); c.scale(.288, .288); tratti(c, S.quadro, 9); c.restore(); c.fillStyle = ROSSO; c.beginPath(); c.arc(0, -36, 5, 0, TAU); c.fill(); }); this.vq = S.quadro; c.restore(); }
    if (S.scena === 'ore') this.pillola(c, S.fraOre ? S.fraOre === 1 ? 'Fra un\'ora' : `Fra ${S.fraOre} ore` : 'Adesso', 312, 294, 26);
    if (S.scena === 'riposo' && S.bottiglia) this.bottiglia(c, 184, 290 + Math.round(Math.sin(S.t * 2) * 2), .16, 1);
    const l = S.t - S.lancio; if (l < 2.2 && S.scena === 'riposo') { const u = l / 2.2; if (u < .6) { const v = u / .6; this.bottiglia(c, lerp(300, 150, v), lerp(120, 232, v) - Math.sin(v * Math.PI) * 60, -v * 6, lerp(1, .5, v)); } else this.bottiglia(c, 150 - (u - .6) * 40, 234 + Math.sin(l * 7) * 2, .3, .5 * (1.6 - u)); }
    if (S.timer && S.scena !== 'notte' && (!EXTRA.includes(S.scena) || BARRA.includes(S.scena)) && !['parla', 'disegno'].includes(S.scena)) this.pillola(c, durata(S.timer.fine - this.adesso()), S.scena === 'riposo' ? 76 : BARRA.includes(S.scena) ? 62 : 434, BARRA.includes(S.scena) ? 298 : 296, S.scena === 'riposo' ? 28 : BARRA.includes(S.scena) ? 20 : 23, ROSSO, '#FFFFFF', 74);
  },
  bottiglia(c, x, y, rot, k) { c.save(); c.translate(x, y); c.rotate(rot); c.scale(k, k); const p = new Path2D(); p.roundRect(-34, -15, 52, 30, 12); p.roundRect(14, -7, 22, 14, 3); this.carta(c, p, '#8FD0B4', 3); c.fillStyle = '#FFF6E0'; c.beginPath(); c.roundRect(-24, -8, 32, 16, 4); c.fill(); c.fillStyle = ROSSO; c.fillRect(-10, -8, 4, 16); c.fillStyle = '#A9713F'; c.beginPath(); c.roundRect(33, -6, 9, 12, 2); c.fill(); c.strokeStyle = '#D8F3E6'; c.lineWidth = 3; c.lineCap = 'round'; c.beginPath(); c.moveTo(-24, -11); c.lineTo(2, -11); c.stroke(); c.restore(); },
  extra(c, S) {
    const y = Math.round(this.m.extra.x), s = this.ultimoE; if (y < -260 || !s) return; const alto = s === 'carica' || s === 'spedire' || s === 'avviso'; this.carta_appesa(c, y, alto ? 152 : 222); c.save(); c.translate(0, y); c.fillStyle = INK; c.textAlign = 'center'; c.textBaseline = 'alphabetic';
    if (s === 'carica' && S.carica) {
      const corre = S.carica.corre && S.timer, t = corre ? durata(S.timer.fine - this.adesso()) : String(MINUTI[S.carica.i]); c.font = '700 88px Fredoka'; c.fillText(t, corre ? 316 : 292, 114); if (!corre) { const w = c.measureText(t).width; c.font = '600 32px Fredoka'; c.textAlign = 'left'; c.fillText('min', 292 + w / 2 + 8, 112); c.fillStyle = ROSSO; for (const [d, yy] of [[-1, 58], [1, 122]]) { c.beginPath(); c.moveTo(192, yy + d * 13); c.lineTo(178, yy - d * 4); c.lineTo(206, yy - d * 4); c.fill(); } }
      this.tasto(c, TASTI.via, corre ? 'Ok' : 'Via', '#2E8B6A', ['via', 'tieni'].includes(S.premuto)); this.tasto(c, TASTI.lascia, corre ? 'Ferma' : 'Lascia', ROSSO, ['lascia', 'ferma'].includes(S.premuto));
    }
    if (s === 'avviso' && S.avviso) {
      const una = S.righeA.length < 2; c.fillStyle = ROSSO; c.beginPath(); c.roundRect(168, 26, 296, 134, 8); c.fill(); c.fillStyle = '#FFFFFF'; const T = (t, f, q, yy) => { do c.font = `${f} ${q--}px Fredoka`; while (c.measureText(t).width > 276 && q > 13); c.fillText(t, 316, yy); };
      if (una) T(S.righeA[0] || '', 700, 48, 86); else { c.font = `600 ${S.pxA}px Fredoka`; S.righeA.forEach((r, i) => c.fillText(r, 316, 66 + i * 38)); } T(S.avviso.dove, 600, 30, una ? 134 : 144); this.tasto(c, TASTI.visto, 'Ho visto', INK, S.premuto === 'visto');
    }
    if (s === 'altro') for (const [k, t] of [...(S.sola ? [['disegno_', 'Disegno']] : [['foto', 'Foto'], ['disegno', 'Disegno']]), ...(S.radio && S.musica.suona ? [['timer_', 'Timer'], ['musica', 'Musica']] : [['timer', 'Timer']]), ['impostazioni', 'Impostazioni'], ['wifi', 'Wi-Fi']]) this.tasto(c, TASTI[k], t, '#2C7E93', S.premuto === k, ['impostazioni', 'wifi'].includes(k) ? 29 : 32);
    if (s === 'wifi') this.paginaRete(c, S);
    if (s === 'tempi') { for (const n of [5, 10, 15, 30]) this.tasto(c, TASTI['min' + n], n + ' min', '#2C7E93', S.premuto === 'min' + n); this.tasto(c, TASTI.minuti, 'Altro tempo', '#2E8B6A', S.premuto === 'minuti'); }
    if (s === 'radio' && S.radio) {                     // il nome, che cosa sta facendo (o il volume mentre si regola), meno, play e piu'
      const vol = S.t - S.volVt < 1.2, va = ['collego', 'suona'].includes(S.rs); const su = S.radios.length > 1 ? 302 : 316, logo = this.rete.r.pronti.get(S.radio.logo); let q = 62; if (logo) c.drawImage(logo.cv, Math.round(su - logo.cv.width / 2), Math.round(62 - logo.cv.height / 2)); else { do c.font = `700 ${q--}px Fredoka`; while (c.measureText(S.radio.nome).width > (S.radios.length > 1 ? 250 : 282) && q > 13); c.fillText(S.radio.nome, su, 84); } if (S.radios.length > 1) { c.fillStyle = ROSSO; c.beginPath(); c.moveTo(442, 48); c.lineTo(460, 64); c.lineTo(442, 80); c.fill(); }
      c.font = '600 30px Fredoka'; c.fillStyle = !vol && S.rs === 'errore' ? ROSSO : '#2C7E93'; c.fillText(vol ? 'Volume ' + S.volV : S.rs === 'suona' && S.muto ? 'Muto' : { ferma: 'Spenta', collego: 'Mi collego…', suona: 'In diretta', errore: 'Non risponde' }[S.rs], logo ? su : 316, logo ? 133 : 124);
      for (const [k, t] of [['r-', '−'], ['r+', '+']]) this.tasto(c, TASTI[k], t, '#2C7E93', S.premuto === k, 50); this.tasto(c, TASTI.rvai, va ? 'pausa' : 'suona', '#2E8B6A', S.premuto === 'rvai', 0, 1.5);
    }
    if (s === 'impostazioni') {
      [['volV', 'voce'], ['luceG', 'sole'], ['luceN', 'luna']].forEach(([k, segno], i) => {
        for (const [q, t] of [['-', '−'], ['+', '+']]) this.tasto(c, TASTI[k + q], t, '#2C7E93', S.premuto === k + q, 50);
        const y = 40 + i * 43; c.fillStyle = INK; c.save(); c.translate(244, y - 18); c.scale(1.5, 1.5); c.fill(new Path2D(SEGNI[segno])); c.restore(); c.font = '700 48px Fredoka'; c.fillText(S[k], 337, y + 17);
      });
      const parla = S.voce && S.voluta !== false; this.tasto(c, TASTI.eta, S.eta === 'bimbo' ? 'Bambino' : 'Ragazzino', '#2C7E93', S.premuto === 'eta', 27); this.tasto(c, TASTI.voce, parla ? 'Voce sì' : 'Voce no', parla ? '#2E8B6A' : '#8A93A6', S.premuto === 'voce', 27); this.tasto(c, TASTI.pulsante, S.pulsante ? 'Pulsantone sì' : 'Pulsantone no', S.pulsante ? '#2E8B6A' : '#8A93A6', S.premuto === 'pulsante', 27);
    }
    if (s === 'suona') { c.font = '700 50px Fredoka'; c.fillText('Tempo', 316, 88); c.fillText('scaduto!', 316, 138); c.font = '500 25px Fredoka'; c.fillText('Tocca per fermarmi', 316, 196); }
    if (s === 'bottiglia' && S.bottiglia) { c.save(); c.translate(206, 26); c.scale(.7, .7); tratti(c, S.bottiglia.tratti, 6); c.restore(); let q = 27; const t = `${S.bottiglia.da}: ${S.bottiglia.testo}`; do c.font = `600 ${q--}px Fredoka`; while (c.measureText(t).width > 284 && q > 14); c.fillText(t, 316, 216); }
    if (s === 'spedire') { c.save(); c.translate(219, 28); c.scale(.6, .6); tratti(c, S.dis.tratti, 7); c.restore(); this.tasto(c, TASTI.appendi, 'Appendi', '#2E8B6A', S.premuto === 'appendi'); this.tasto(c, TASTI.spedisci, 'Spedisci', '#2C7E93', S.premuto === 'spedisci'); }
    c.restore();
  },
  /* il Wi-Fi: com'e' messo, oppure il codice da inquadrare. Qui il codice e' finto: quello vero lo fa la scheda */
  paginaRete(c, S) {
    const T = (t, f, q, largo, x, y, col) => { do c.font = `${f} ${q--}px Fredoka`; while (c.measureText(t).width > largo && q > 13); c.fillStyle = col; c.fillText(t, x, y); }, p = S.portale;
    if (p === 'aperto' || p === 'fallito' || p === 'telefono') {
      const te = p === 'telefono', u = te ? 6 : 5, n = te ? 25 : 29;
      const occhio = (x, y) => { for (const [X, Y] of [[0, 0], [n - 7, 0], [0, n - 7]]) { const a = x - X, b = y - Y; if (a >= -1 && a < 8 && b >= -1 && b < 8) { const d = Math.max(Math.abs(a - 3), Math.abs(b - 3)); return d !== 2 && d !== 4; } } return null; };
      c.fillStyle = '#FFFFFF'; c.fillRect(168, 12, n * u + 20, n * u + 20); c.fillStyle = '#000000'; for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) if (occhio(x, y) ?? (x * 7 + y * 13 + x * y) % 5 < 2) c.fillRect(178 + x * u, 22 + y * u, u, u);
      const no = p === 'fallito'; (te ? ['Inquadra', 'ancora', 'col telefono'] : no ? ['Non va.', 'Password', 'giusta?'] : ['Inquadra', 'il codice', 'col telefono']).forEach((t, i) => T(t, 700, 27, 124, 400, 58 + i * 36, no ? ROSSO : INK)); if (te) { T('e scegli il tuo Wi-Fi', 600, 32, 290, 316, 199, INK); T('oppure apri 192.168.4.1', 600, 26, 290, 316, 229, INK); return; } T('Rete Alessio-0000', 600, 26, 290, 316, 199, INK); T('Password 12345678', 600, 26, 290, 316, 227, INK); return;
    }
    if (p) return T(p === 'cerco' ? 'Cerco le reti…' : 'Mi collego…', 700, 40, 282, 316, 128, INK); const q = this.rete.wifi === false ? 0 : 3;
    T('Casa', 700, 50, 282, 316, 80, INK); T(q ? 'Segnale buono' : 'Non collegato', 600, 32, 282, 316, 132, q ? '#2E8B6A' : ROSSO); this.tasto(c, TASTI.cambia, 'Cambia rete', '#2C7E93', S.premuto === 'cambia', 32);
  },
  disegno(c, S) {
    const y = Math.round(this.m.disegno.x); if (y < -260) return; this.carta_appesa(c, y); c.save(); c.translate(0, y);
    if (!S.dis.n) { c.fillStyle = '#B9A878'; c.textAlign = 'center'; c.font = '600 32px Fredoka'; c.fillText('Disegna qui', 316, 136); }
    // il disegno sta in un foglio suo: si aggiunge solo l'ultimo pezzo di linea
    const D = this.fd || (this.fd = document.createElement('canvas').getContext('2d')); if (this.vd !== S.dis.tratti || !S.dis.n) { D.canvas.width = DISEGNO.w; D.canvas.height = DISEGNO.h; this.vd = S.dis.tratti; this.fatti = [0, 1]; }
    for (let [i, k] = this.fatti; i < S.dis.tratti.length; i++, k = 1) { const t = S.dis.tratti[i]; if (k < t.length) { tratti(D, [[t[0], ...t.slice(Math.max(1, k - 2))]]); } this.fatti = [i, t.length]; }
    c.drawImage(D.canvas, DISEGNO.x, DISEGNO.y); c.restore(); if (S.scena !== 'disegno') return;
    for (const k of ['col0', 'col1', 'col2']) { const [x, yy] = TASTI[k], i = +k[3], su = S.dis.col === i; c.fillStyle = 'rgba(20,18,45,.28)'; c.beginPath(); c.arc(x + 31, yy + 32, su ? 26 : 19, 0, TAU); c.fill(); if (su) { c.fillStyle = '#FFF6E0'; c.beginPath(); c.arc(x + 29, yy + 29, 26, 0, TAU); c.fill(); } c.fillStyle = COLORI[i]; c.beginPath(); c.arc(x + 29, yy + 29, 19, 0, TAU); c.fill(); }
    this.tasto(c, TASTI.gomma, 'gomma', '#6B7690', S.premuto === 'gomma'); this.tasto(c, TASTI.fatto, 'fatto', '#2E8B6A', S.premuto === 'fatto');
  },
  segnoA(S) { return !!S.avviso && S.avviso.visto && !S.vecchio && ['riposo', 'notte'].includes(S.scena); },
  /* davanti a tutto */
  sopra(c, S) {
    if (this.segnoA(S)) { const [x, y] = SEGNO_A; for (const [r, col] of [[25, '#FFF6E0'], [21, ROSSO]]) { c.fillStyle = col; c.beginPath(); c.arc(x, y, r, 0, TAU); c.fill(); } c.fillStyle = '#FFFFFF'; c.textAlign = 'center'; c.font = '700 34px Fredoka'; c.fillText('!', x, y + 12); }
    if (S.scena === 'parla' && !S.locale && !S.sola) { const su = S.puntata === S.frase?.id; if (su) this.spillo(c, 316, 26, 1.1); else this.spillo(c, 440, 284, 1.15); }
    if (S.ciuccio) this.al.ciuccio(c, S.ciuccio.x, S.ciuccio.y - 4, 1.35);
    c.lineWidth = 2; for (const b of S.bolle) { c.strokeStyle = '#EAF8FF'; c.beginPath(); c.arc(Math.round(b.x), Math.round(b.y), b.r, 0, TAU); c.stroke(); c.fillStyle = '#FFFFFF'; c.beginPath(); c.arc(Math.round(b.x - b.r * .4), Math.round(b.y - b.r * .4), b.r * .2, 0, TAU); c.fill(); }
    c.strokeStyle = '#FFFFFF'; c.lineWidth = 2.6; c.lineCap = 'round'; for (const b of S.scoppi) { const u = (S.t - b.t) / .22; c.beginPath(); for (let i = 0; i < 8; i++) { const a = i * TAU / 8; c.moveTo(b.x + Math.cos(a) * b.r * (.8 + u * .5), b.y + Math.sin(a) * b.r * (.8 + u * .5)); c.lineTo(b.x + Math.cos(a) * b.r * (1 + u), b.y + Math.sin(a) * b.r * (1 + u)); } c.stroke(); }
    const v = S.volo ? S.t - S.volo.t : 9; if (v < 1.2) { const u = v / 1.2, x = lerp(316, 540, u * u), y = lerp(100, 40, u) + Math.sin(u * 5) * 16; c.save(); c.translate(x, y); c.rotate(-.35 + u * .3); c.scale(1.5, 1.5); const P = (col, ...q) => { const p = new Path2D(); q.forEach(([a, b], i) => p[i ? 'lineTo' : 'moveTo'](a, b)); p.closePath(); this.carta(c, p, col, 2); }; P('#FFF6E0', [36, 4], [-30, -20], [-18, 3]); P('#E3D3AE', [36, 4], [-18, 3], [-22, 20]); c.restore(); }
    const r = S.strappo ? S.t - S.strappo.t : 9; if (r < 1) for (const k of [-1, 1]) { c.save(); c.translate(316 + k * (6 + r * 40), 126 + S.strappo.y + r * 60 + r * r * 420); c.rotate(k * r * .7); const p = new Path2D(); p.moveTo(0, -111); for (let i = 1; i <= 8; i++) p.lineTo(i % 2 ? 7 : -5, -111 + i * 27.7); p.lineTo(k * 154, 109); p.lineTo(k * 154, -109); p.closePath(); this.carta(c, p, '#FFF6E0', 4); c.clip(p); c.fillStyle = INK; c.textAlign = 'left'; c.font = '600 32px Fredoka'; (S.strappo.righe || []).forEach((t, i) => c.fillText(t, -136, -54 + i * 37)); c.restore(); }
    if (S.vol && S.scena === 'musica') { c.save(); c.translate(239, 86 + Math.round(this.m.musica.x)); c.fillStyle = 'rgba(38,49,90,.86)'; c.fillRect(-64, -64, 128, 128); c.fillStyle = '#FFD25E'; const h = Math.round(1.28 * S.vol.v); c.fillRect(-64, 64 - h, 14, h); c.fillStyle = '#FFFFFF'; c.textAlign = 'center'; c.font = '700 50px Fredoka'; c.fillText(S.vol.v, 7, 12); c.font = '600 21px Fredoka'; c.fillText('volume', 7, 42); c.restore(); }
    if (S.dritta && S.t - S.dritta.t < 2.2) this.pillola(c, S.dritta.testo, S.dritta.x, S.dritta.y, 26, '#FFD25E', '#3A2A18');
  },
  spillo(c, x, y, k) { c.save(); c.translate(x, y); c.scale(k, k); c.strokeStyle = '#DDE3EA'; c.lineWidth = 4; c.lineCap = 'round'; c.beginPath(); c.moveTo(0, 6); c.lineTo(-7, 24); c.stroke(); let p = new Path2D(); p.ellipse(1, 5, 16, 7, .25, 0, TAU); this.carta(c, p, '#A82424', 2); p = new Path2D(); p.roundRect(-7, -17, 17, 22, 5); this.carta(c, p, ROSSO, 1); p = new Path2D(); p.ellipse(3, -17, 14, 7, .2, 0, TAU); this.carta(c, p, '#F0705E', 1); c.restore(); },
};
Object.assign(Scena.prototype, Giochi);
