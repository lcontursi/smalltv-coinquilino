/* Le misure del confronto (CONFRONTO.md). Non si carica da sola: dalla console della pagina
     const m = await import('/misure.js'); await m.tutte()
   Usa una scheda a parte, senza rete e con il tempo a passi fissi: i numeri si ripetono. */
const STATO = {
  t: 'stato', ora: 998, eta: 'ragazzo', umore: 'allegro', festa: '', voce: false, notte: [1380, 420],
  meteo: { cielo: 'pioggia', gradi: 12, settimana: [[12, 8, 'pioggia'], [15, 7, 'sole'], [13, 9, 'pioggia'], [10, 6, 'pioggia'], [9, 4, 'nuvole'], [11, 3, 'sole'], [12, 5, 'nuvole']] },
  persone: ['Mario', 'Anna'], stanze: [['Cucina', 20.4, true], ['Salotto', 19.8, true], ['Studio', 21.1, false], ['Camera', 18.2, false], ['Bagno', 20, false], ['Ingresso', 17.6, true]],
  musica: { suona: true, titolo: 'Onda lunga', artista: 'I Fanali', durata: 214, copertina: 2 }, foto: 1, domanda: null, frase: null, pensa: false,
};
const FRASE = { id: 9, testo: 'Ho guardato le previsioni. Se vuoi fare un giro in bici, fallo domani: c\'è il sole fino a sera. Poi torna la pioggia, e fa anche freddo.' };
const SCENE = ['riposo', 'settimana', 'casa', 'musica', 'foto', 'parla', 'notte'], DT = 1 / 25;
const sgonfia = async b => (await new Response(new Blob([b]).stream().pipeThrough(new CompressionStream('deflate'))).arrayBuffer()).byteLength;
const respira = () => new Promise(r => setTimeout(r));

function nuova() {
  const x = new Scheda('', ''); x.rete.passo = () => {}; x.rete.manda = () => true; x.rete.collegata = true; x.pz.tetto = Infinity; x.pixel = 0;
  const usa = x.pz.usa.bind(x.pz); x.pz.usa = (c, k, w, h, ...r) => { x.pixel += w * h * (/^(busto|testa|capelli)/.test(k) ? x.scena.al.sc ** 2 : 1); usa(c, k, w, h, ...r); };
  for (const [id, uso, w, h] of [[1, 'foto', 300, 214], [2, 'copertina', 132, 132]]) { const cv = Object.assign(document.createElement('canvas'), { width: w, height: h }), g = cv.getContext('2d'); g.fillStyle = '#4A8AA0'; g.fillRect(0, 0, w, h); x.rete.r.pronti.set(id, { cv, uso, byte: w * h * 2 }); }
  const cv = Object.assign(document.createElement('canvas'), { width: W, height: H }); x.c = cv.getContext('2d', { willReadFrequently: true }); x.vai = (n, f) => { for (let i = 0; i < n; i++) { x.passo(DT); x.S.usata = x.S.t; x.disegna(x.c); if (f) f(i); } };
  return x;
}
function metti(x, s, eta) { x.S.pagina = SCENE.indexOf(s) < 5 ? s : 'riposo'; x.su({ ...STATO, eta, ora: s === 'notte' ? 1430 : 998, frase: s === 'parla' ? FRASE : null }); x.vista = 0; if (s === 'musica') x.S.pagina = s; }

/* cosa cambia fra due fotogrammi: a righe, a colonne, a quadretti 16x16 */
function differenza(a, b) {
  const R = new Set(), C = new Set(), Q = new Set(); for (let y = 0; y < H; y++) for (let x = 0, i = y * W; x < W; x++, i++) if (a[i] !== b[i]) { R.add(y >> 2); C.add(x >> 2); Q.add((y >> 4) * 30 + (x >> 4)); }
  return { righe: R.size / 80, colonne: C.size / 120, q: Q };
}
const in565 = p => (p & 0xF8) << 8 | (p >> 5 & 0x7E0) | (p >> 19 & 31);
function quadretti(d, Q) { const o = new Uint16Array(Q.size * 256); let k = 0; for (const q of Q) for (let y = 0; y < 16; y++) for (let x = 0; x < 16; x++) o[k++] = in565(d[((q / 30 | 0) * 16 + y) * W + q % 30 * 16 + x]); return o; }
const leggi = x => new Uint32Array(x.c.getImageData(0, 0, W, H).data.buffer.slice(0));

/* A regime (5 s) e nel cambio di scena (1,4 s): la strada A dovrebbe mandare i quadretti cambiati */
export async function movimento(eta = 'ragazzo') {
  const righe = [];
  for (const s of SCENE) {
    const x = nuova(); metti(x, s === 'riposo' ? 'settimana' : 'riposo', eta); x.vai(75); let p = leggi(x), cambio = 0; const pz = []; metti(x, s, eta);
    x.vai(35, () => { const d = leggi(x), k = differenza(p, d); if (k.q.size) pz.push(quadretti(d, k.q)); p = d; }); for (const b of pz) cambio += await sgonfia(b);
    x.vai(50); await respira(); p = leggi(x); x.pixel = 0; let r = 0, c = 0, q = 0, z = 0, nz = 0; const camp = [], N = 125;
    x.vai(N, i => { const d = leggi(x), k = differenza(p, d); r += k.righe; c += k.colonne; q += k.q.size; if (i % 5 === 0) camp.push(k.q.size ? quadretti(d, k.q) : new Uint16Array(0)); p = d; });
    for (const b of camp) { z += b.length ? await sgonfia(b) : 0; nz++; } await respira();
    righe.push({ scena: s, visto: x.S.scena, righe: Math.round(r / N * 100), colonne: Math.round(c / N * 100), quadretti: Math.round(q / N / 6), A_KBs_grezzo: Math.round(q / N * 512 * 25 / 1024), A_KBs_compresso: Math.round(z / nz * 25 / 1024), cambio_KB: Math.round(cambio / 1024), copiati: +(x.pixel / N / (W * H)).toFixed(2) });
  }
  return righe;
}
/* Tutti i pezzi che servono in un giro completo: quanti, quanto pesano, quanto pesano compressi */
export async function pezzi(eta = 'ragazzo') {
  const x = nuova(); for (const s of SCENE) { metti(x, s, eta); x.vai(s === 'riposo' ? 750 : 250); await respira(); if (s === 'riposo') for (let i = 0; i < 12; i++) { x.S.dito = { x: i % 2 * W, y: 100, giu: true }; x.vai(20); x.S.dito.giu = false; } }
  metti(x, 'riposo', eta); x.vai(100); for (const cielo of ['sole', 'nuvole', 'temporale', 'neve']) { x.su({ ...STATO, eta, musica: { ...STATO.musica, suona: false }, meteo: { ...STATO.meteo, cielo } }); x.S.pagina = 'riposo'; x.vai(100); } for (const ora of [435, 1130, 1259]) { x.su({ ...STATO, eta, ora }); x.S.pagina = 'riposo'; x.vai(60); }
  const G = {}; for (const [k, { cv }] of x.pz.m) {
    const n = k.split(' ')[0], d = cv.getContext('2d').getImageData(0, 0, cv.width, cv.height).data, opaco = n === 'sfondo', px = d.length / 4, b = new Uint8Array(px * (opaco ? 2 : 3));
    for (let i = 0; i < px; i++) { const v = (d[i * 4] >> 3) << 11 | (d[i * 4 + 1] >> 2) << 5 | d[i * 4 + 2] >> 3; b[i * 2] = v >> 8; b[i * 2 + 1] = v; if (!opaco) b[px * 2 + i] = d[i * 4 + 3]; }
    const g = G[n] || (G[n] = { n: 0, KB: 0, compressi: 0 }); g.n++; g.KB += b.length / 1024; g.compressi += await sgonfia(b) / 1024;
  }
  const T = { n: 0, KB: 0, compressi: 0 }; for (const g of Object.values(G)) for (const k in T) { T[k] += g[k]; g[k] = Math.round(g[k]); } for (const k in T) T[k] = Math.round(T[k]); return { ...G, totale: T };
}
export async function tutte() { return { stato_byte: new Blob([JSON.stringify(STATO)]).size, ragazzo: await movimento('ragazzo'), bimbo: await movimento('bimbo'), pezzi_ragazzo: await pezzi('ragazzo'), pezzi_bimbo: await pezzi('bimbo') }; }
