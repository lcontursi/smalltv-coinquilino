/* La rete della scheda. Il collegamento e' vero (WebSocket verso servi.py); qui sopra si simulano
   velocita', ritardo, Wi-Fi che cade e immagini tagliate a meta'. Regole: vedi PROTOCOLLO.md. */
const VERSIONE = 1, MUTO_MAX = 12, PEZZO_MAX = 3;      // secondi di silenzio prima di dare per persa la rete
const CRC = (() => { const t = new Uint32Array(256); for (let i = 0; i < 256; i++) { let c = i; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t[i] = c >>> 0; } return t; })();
function crc32(b) { let c = 0xFFFFFFFF; for (let i = 0; i < b.length; i++) c = CRC[(c ^ b[i]) & 255] ^ (c >>> 8); return (c ^ 0xFFFFFFFF) >>> 0; }

/* Le immagini in arrivo: si mostrano solo se complete e con il crc giusto. */
class Ricevitore {
  constructor() { this.aperti = new Map(); this.pronti = new Map(); this.scartati = 0; }
  annuncio(m) {
    const n = m.largo * m.alto * 2;
    if (m.formato !== 'rgb565' || m.byte !== n || !(n > 0 && n <= W * H * 2)) { this.scartati++; return false; }
    this.aperti.set(m.id, { m, dati: new Uint8Array(n), avanti: 0 }); return true;
  }
  blocco(buf) {
    if (buf.byteLength < 16) return null;
    const v = new DataView(buf); if (v.getUint16(0) !== 0x414C || v.getUint8(2) !== VERSIONE || v.getUint8(3) !== 1) return null;
    const id = v.getUint32(4, true), pos = v.getUint32(8, true), tot = v.getUint32(12, true), a = this.aperti.get(id), d = new Uint8Array(buf, 16);
    if (!a) return null;
    if (tot !== a.dati.length || pos !== a.avanti || pos + d.length > tot) { this.aperti.delete(id); this.scartati++; return null; }
    a.dati.set(d, pos); a.avanti += d.length; if (a.avanti < tot) return null;
    this.aperti.delete(id); if (crc32(a.dati) !== id) { this.scartati++; return null; }
    this._tieni(id, a); return id;
  }
  _tieni(id, { m, dati }) {
    const cv = document.createElement('canvas'); cv.width = m.largo; cv.height = m.alto; const g = cv.getContext('2d'), im = g.createImageData(m.largo, m.alto);
    for (let i = 0, j = 0; i < dati.length; i += 2, j += 4) { const p = dati[i] << 8 | dati[i + 1]; im.data[j] = (p >> 11) * 255 / 31; im.data[j + 1] = (p >> 5 & 63) * 255 / 63; im.data[j + 2] = (p & 31) * 255 / 31; im.data[j + 3] = 255; }
    g.putImageData(im, 0, 0);
    const stessi = [...this.pronti].filter(([, q]) => q.uso === m.uso); if (stessi.length > 1) this.pronti.delete(stessi[0][0]);   // due per uso: quella mostrata e la nuova
    this.pronti.set(id, { cv, uso: m.uso, byte: dati.length });
  }
  molla() { this.scartati += this.aperti.size; this.aperti.clear(); }
  get byte() { let n = 0; for (const p of this.pronti.values()) n += p.byte; for (const a of this.aperti.values()) n += a.dati.length; return n; }
}

class Rete {
  constructor(url, token, su) { this.url = url; this.token = token; this.su = su; this.r = new Ricevitore(); this.t = 0; this.wifi = true; this.vel = 400; this.rit = 20; this.taglia = false; this.coda = []; this.credito = 0; this.collegata = false; this.riprova = 0; this.attesa = .5; this.byteGiu = 0; this.byteSu = 0; this.ultimo = 0; this.cadute = 0; }
  _apri() {
    this.riprova = Infinity; if (!this.wifi) { this._riprovaDopo(); return; }
    const ws = new WebSocket(this.url); ws.binaryType = 'arraybuffer'; this.ws = ws; this.muta = false; this.coda = []; this.credito = 0; this.ultimo = this.t; this.aperta = true;
    ws.onopen = () => { if (ws === this.ws) this.manda({ t: 'ciao', v: VERSIONE, token: this.token, pezzi: [...this.r.pronti.keys()] }); };
    ws.onmessage = e => { if (ws === this.ws && !this.muta) this.coda.push({ d: e.data, n: typeof e.data === 'string' ? new Blob([e.data]).size : e.data.byteLength, t: this.t + this.rit / 1000 }); };
    ws.onclose = () => { if (ws === this.ws && !this.muta) this._chiudi(); };
  }
  _riprovaDopo() { this.riprova = this.t + this.attesa; this.attesa = Math.min(5, this.attesa * 2); }
  _chiudi() { const ws = this.ws; this.ws = null; this.aperta = false; if (ws) ws.close(); this.coda = []; this.r.molla(); if (this.collegata) this.cadute++; this.collegata = false; this._riprovaDopo(); }
  manda(m) { const s = JSON.stringify(m); if (!this.ws || this.ws.readyState !== 1 || this.muta || !this.wifi) return false; this.ws.send(s); this.byteSu += new Blob([s]).size; return true; }
  stacca() { this.wifi = false; }
  attacca() { this.wifi = true; this.attesa = .5; this.riprova = Math.min(this.riprova, this.t + .3); }
  passo(dt) {
    this.t += dt; if (this.aperta && !this.wifi) this._chiudi();        // la scheda si accorge da sola del Wi-Fi perso
    if (!this.aperta) { if (this.t >= this.riprova) this._apri(); return; }
    if (this.collegata && this.t - (this.detto || 0) > 10) { this.detto = this.t; this.manda({ t: 'vivo' }); }
    this.credito = Math.min(this.credito + this.vel * 1024 * dt, Math.max(8192, this.vel * 1024 * .1));
    while (this.coda.length && !this.muta && this.coda[0].t <= this.t && this.credito >= this.coda[0].n) {
      const q = this.coda.shift(); this.credito -= q.n; this.byteGiu += q.n; this.ultimo = this.t;
      if (typeof q.d !== 'string') { const id = this.r.blocco(q.d); if (id !== null) this.su({ t: 'pezzo_pronto', id }); if (this.taglia && [...this.r.aperti.values()].some(a => a.avanti > a.dati.length / 2)) { this.taglia = false; this.muta = true; } continue; }
      let m; try { m = JSON.parse(q.d); } catch { continue; }
      if (m.t === 'benvenuto') { if (m.v !== VERSIONE) { this._chiudi(); return; } this.collegata = true; this.attesa = .5; }
      else if (m.t === 'pezzo') this.r.annuncio(m); else if (m.t !== 'vivo') this.su(m);
    }
    if (this.coda.length && !this.muta) this.ultimo = Math.max(this.ultimo, this.t - 1);   // sta arrivando qualcosa, solo piano
    if (this.t - this.ultimo > (this.r.aperti.size ? PEZZO_MAX : MUTO_MAX)) this._chiudi();
  }
}
