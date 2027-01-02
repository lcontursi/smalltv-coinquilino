/* La logica che girera' sulla scheda: quale scena mostrare, il dito, le pagine, la bocca. Senza rete va avanti da sola. */
const PAGINE = ['riposo', 'settimana', 'casa', 'musica', 'altro', 'foto', 'disegno', 'tempi', 'impostazioni', 'wifi', 'radio'];      // in fila, scorrendo; le ultime quattro no: vedi fila()
const RIT = 19, ATTESA = .75, LUNGA = .65, TORNA = 30;      // lettere al secondo, pausa iniziale, pressione lunga, ritorno a riposo
const VECCHIO = 3 * 3600e3, SALVA = 600e3;                 // dopo 3 ore i dati non valgono piu'; nella memoria fissa si scrive al massimo ogni 10 minuti
class Scheda {
  /* flash = la memoria fissa: leggi() e scrivi(testo). L'orologio e' quello della scheda (NTP). */
  constructor(url, token, flash = null, adesso = Date.now) {
    this.flash = flash; this.adesso = adesso; this.visto = 0; this.scritto = 0;
    this.rete = new Rete(url, token, m => this.su(m)); this.pz = new Pezzi(); this.scena = new Scena(this.pz, this.rete, adesso);
    const S = this.S = {
      t: 0, ts: 0, scena: 'riposo', pagina: 'riposo', giorno: 0, righeG: [], eta: 'ragazzo', umore: 'allegro', festa: '', voce: false, meteo: { cielo: 'nuvole', gradi: '–', settimana: [] }, persone: [], guasti: [], fuori: [], avviso: null, righeA: [], pxA: 0, apriA: false, stanze: [],
      musica: { suona: false, titolo: '', artista: '', durata: 1, copertina: 0 }, foto: 0, radio: null, radios: [], canale: 0, muto: false, rs: 'ferma', portale: '', portaleDa: 0, rsDa: 0, notte: null, domanda: null, righeD: [], pensa: false, frase: null, pagine: [], pag: 0, tp: 0, locale: false,
      tap: null, vede: 0, dito: { x: 0, y: 0, giu: false }, premuto: '', bocca: 0, parla: 0, chiusi: 0, blink: -9, nb: 2, retro: 1, luce: 0, luceFino: -1, ascoltaFino: -1, barraFino: -1, usata: 0, giro: 0, brano: 0, aereo: null, staccata: true, vecchio: true, minuti: 720, testoOra: '12:00', oraBase: null,
      ant: null, preso: null, caduta: -9, carezza: -1, solletico: -1, contento: -1, ciuccio: null, tira: 0, puntata: 0, volo: null, strappo: null, carica: null, timer: null, scade: -1, attese: {}, vol: null, dritta: null,
      dis: { tratti: [], n: 0, col: 0 }, sped: false, quadro: null, lancio: -9, volV: 40, volVt: -9, luceG: 100, luceN: 50, provaN: -9, aspetto: null, etaA: 'ragazzo', pulsante: false, pulsGiu: false, voluta: null, chiesta: -9, bottiglia: null, apriB: false, bolle: [], scoppi: [], soffia: -1, nbolla: 0, semina: 7, cucu: -9, piano: 0, tiraP: 0, casaP: [], scoperto: true, coperto: false, faccia: 'allegro',
    };
    S.lettere = () => Math.max(0, (S.t - S.tp - (S.pag ? .15 : ATTESA)) * RIT);
    S.guarda = (cx, cy) => { const v = S.vede ? S.dito : S.aereo && S.aereo.x !== undefined && S.scena === 'riposo' ? S.aereo : null; if (v) { const dx = v.x - cx, dy = v.y - cy, l = Math.hypot(dx, dy) || 1, m = Math.min(1, l / 70); return [dx / l * m, dy / l * m]; } const k = Math.floor(S.t / 2.6), r = n => { const s = Math.sin(n * 127.1) * 43758.5; return s - Math.floor(s); }; return r(k) < .45 ? [0, 0] : [(r(k + 7) - .5) * 1.5, (r(k + 13) - .5) * .8]; };
    this.coda = []; this.vistaB = 0; this.mem = null; this.vista = 0; this.rispostaA = 0; this.saluto = -99; this.ricevuto = false;
    this.mis = document.createElement('canvas').getContext('2d'); this.ricorda();
  }
  misura(px) { return t => { this.mis.font = `600 ${px}px Fredoka`; return this.mis.measureText(t).width; }; }
  /* accesa senza rete: si riparte dall'ultimo stato salvato, senza frasi, domande o musica di allora */
  ricorda() {
    let d; try { d = JSON.parse(this.flash && this.flash.leggi()); } catch { return; }
    if (!d || d.v !== VERSIONE) return; this.mem = d; if (d.timer && d.timer.fine > this.adesso()) this.S.timer = d.timer; if (Array.isArray(d.quadro)) this.S.quadro = d.quadro; if (typeof d.volV === 'number') this.S.volV = clamp(d.volV, 0, 100); for (const k of ['luceG', 'luceN']) if (typeof d[k] === 'number') this.S[k] = clamp(d[k], LUCE_MIN[k], 100); if (ETA.includes(d.aspetto)) this.S.eta = this.S.aspetto = d.aspetto; if (d.spenta === true) this.S.voluta = false; this.S.muto = d.muto === true; this.S.pulsante = d.pulsante === true; if (Number.isInteger(d.canale)) this.S.canale = d.canale;
    if (!d.m || !d.m.meteo) return; const t = this.S.t;
    this.su({ ...d.m, frase: null, domanda: null, avviso: null, bottiglia: null, pensa: false, ora: null, musica: { ...d.m.musica, suona: false } }); this.ricevuto = false; this.visto = d.visto; this.S.usata = t; this.firma = this.firmaDi(d.m); this.scritto = d.visto;
  }
  firmaDi(m) { return JSON.stringify([m.eta, m.voce, m.notte, m.radio]); }
  salva(m) {      // subito se cambia un'impostazione, altrimenti di rado: la flash si consuma
    if (!this.flash) return; const f = this.firmaDi(m), ora = this.adesso(); if (f === this.firma && ora - this.scritto < SALVA) return;
    this.firma = f; this.scritto = ora; this.mem = { ...this.mem, v: VERSIONE, visto: ora, m: { ...m, frase: null, domanda: null, avviso: null, bottiglia: null } }; this.tieni();
  }
  tieni() { if (this.flash) this.flash.scrivi(JSON.stringify({ ...this.mem, v: VERSIONE, timer: this.S.timer, quadro: this.S.quadro, volV: this.S.volV, luceG: this.S.luceG, luceN: this.S.luceN, aspetto: this.S.aspetto, spenta: this.S.voluta === false, muto: this.S.muto, pulsante: this.S.pulsante, canale: this.S.canale })); }
  /* ------------------------------------------------ dalla app */
  su(m) {
    const S = this.S;
    if (m.t === 'aereo') { if (m.da && m.a) S.aereo = { t: S.t, da: String(m.da).slice(0, 24), a: String(m.a).slice(0, 24) }; return; }
    if (m.t === 'errore') { this.errore = m.perche; return; }
    if (m.t !== 'stato') return;
    if (m.ora !== this.oraMandata) { this.oraMandata = m.ora; S.oraBase = m.ora === null ? null : { m: m.ora, t: S.t }; }
    if (m.musica.titolo !== S.musica.titolo) S.brano = 0;
    if (m.musica.suona && !S.musica.suona && this.ricevuto && S.pagina === 'riposo') this.apri('musica');
    S.etaA = m.eta; S.eta = S.aspetto || m.eta;                  // quella scelta sulla scheda vince su quella della app
    for (const k of ['umore', 'meteo', 'persone', 'stanze', 'musica', 'foto', 'notte', 'pensa']) S[k] = m[k];
    { const q = (Array.isArray(m.radio) ? m.radio : []).filter(r => r.nome && /^http:\/\//.test(r.url)); const quali = l => l.map(r => r.nome + ' ' + r.url).join(); if (quali(q) !== quali(S.radios)) S.rs = 'ferma'; S.radios = q; if (S.canale >= q.length) S.canale = 0; const r = S.radio = q[S.canale] || null; if (!r && S.pagina === 'radio') S.pagina = 'riposo'; }
    S.sola = m.sola === true; S.guasti = m.guasti || []; S.fuori = m.fuori || []; this.avvisoDa(m.avviso); S.festaA = S.festa = m.festa || ''; S.casaP = pagineCasa(m); S.piano = Math.min(S.piano, S.casaP.length - 1);
    S.voce = m.voce === true;                                  // manca o non si sa = zitto
    if (S.voluta === S.voce) { S.voluta = null; if (!S.voce) this.tieni(); } else if (S.voluta === false && S.t - S.chiesta > 2) { S.chiesta = S.t; this.rete.manda({ t: 'voce', accesa: false }); }
    if (m.domanda && m.domanda.id === this.rispostaA) this.rete.manda({ t: 'risposta', id: this.rispostaA, si: this.rispostaSi });
    else if (!m.domanda || !S.domanda || m.domanda.id !== S.domanda.id) { S.domanda = m.domanda; if (m.domanda) S.righeD = impagina(m.domanda.testo, 278, 3, this.misura(28))[0]; }
    if (!m.frase) { if (S.frase && !S.locale) S.frase = null; }
    else if (m.frase.id === this.vista) this.rete.manda({ t: 'vista', id: this.vista });     // letta mentre la rete era giu': lo si ridice
    else if (!S.frase || S.locale || m.frase.id !== S.frase.id) this.di(m.frase.id, m.frase.testo);
    for (const x of S.stanze) if (S.attese[x[0]] && S.attese[x[0]].v === x[2]) delete S.attese[x[0]];
    if (m.bottiglia && m.bottiglia.id === this.vistaB) this.dici({ t: 'vista', id: this.vistaB }); else S.bottiglia = m.bottiglia || null; if (!S.bottiglia) S.apriB = false;
    if (this.rete.collegata && this.coda.length) { const q = this.coda; this.coda = []; q.forEach(x => this.dici(x)); }
    this.ricevuto = true; this.visto = this.adesso(); if (this.rete.collegata) this.salva(m);
  }
  /* un avviso urgente: davanti a tutto finche' non si tocca «Ho visto», poi un segno finche' dura */
  avvisoDa(a) {
    const S = this.S, prima = S.avviso; if (!a) { S.avviso = null; S.apriA = false; return; } S.avviso = { ...a }; if (!prima || prima.id !== a.id) S.apriA = false;
    if (a.id === this.vistoA && !a.visto) { S.avviso.visto = true; this.dici({ t: 'vista', id: a.id }); }      // visto mentre la rete era giu': lo si ridice
    let px = 36, p; do p = impagina(a.titolo, 272, 2, this.misura(px)); while (p.length > 1 && (px -= 4) > 16); S.righeA = p[0] || []; S.pxA = px;
  }
  hoVisto() { const S = this.S, a = S.avviso; S.apriA = false; this.usa(); if (!a || a.visto) return; a.visto = true; this.vistoA = a.id; this.dici({ t: 'vista', id: a.id }); }
  di(id, testo, locale = false) { const S = this.S; S.frase = { id, testo }; S.locale = locale; S.pagine = impagina(testo, 272, 5, this.misura(32)); S.pag = 0; S.tp = S.t; S.ascoltaFino = -1; }
  letta() { const S = this.S; if (!S.frase) return; if (!S.locale) { this.vista = S.frase.id; this.rete.manda({ t: 'vista', id: this.vista }); } S.frase = null; S.locale = false; this.usa(); }
  avantiPagina() { const S = this.S; if (S.pag < S.pagine.length - 1) { S.pag++; S.tp = S.t; } else this.letta(); }
  usa() { this.S.usata = this.S.t; }
  apri(p) { this.S.pagina = p; this.S.giorno = 0; this.S.barraFino = -1; this.usa(); }
  /* ------------------------------------------------ il dito (uno solo) */
  suAlessio(p) { const a = this.scena.al.m; return a.x2 && Math.abs(p.x - a.x2.x) < 66 && p.y < a.y2.x + 40 && p.y > a.y2.x - 175; }
  tasti() { const s = this.S.scena; return s === 'avviso' ? ['visto'] : s === 'domanda' ? ['si', 'no'] : s === 'musica' ? ['pausa', 'avanti'] : s === 'radio' ? ['r-', 'r+', 'rvai'] : s === 'altro' ? this.S.sola ? ['disegno_', 'timer', 'impostazioni', 'wifi'] : this.S.radio && this.S.musica.suona ? ['foto', 'disegno', 'timer_', 'musica', 'impostazioni', 'wifi'] : ['foto', 'disegno', 'timer', 'impostazioni', 'wifi'] : s === 'wifi' ? this.S.portale ? [] : ['cambia'] : s === 'impostazioni' ? ['volV-', 'volV+', 'luceG-', 'luceG+', 'luceN-', 'luceN+', 'eta', 'voce', 'pulsante'] : s === 'tempi' ? ['min5', 'min10', 'min15', 'min30', 'minuti'] : s === 'carica' ? this.S.carica && this.S.carica.corre ? ['tieni', 'ferma'] : ['via', 'lascia'] : s === 'spedire' ? ['appendi', 'spedisci'] : s === 'disegno' ? ['col0', 'col1', 'col2', 'gomma', 'fatto'] : []; }
  tasto(k) {
    const S = this.S; if (k === 'visto') return this.hoVisto(); if (/^(volV|luce.)[-+]$/.test(k)) return this.regola(k.slice(0, -1), k.endsWith('+') ? 1 : -1); if (k === 'eta') return this.aspetto(ETA[1 - ETA.indexOf(S.eta)]); if (k === 'voce') return this.cambiaVoce(); if (k === 'pulsante') { S.pulsante = !S.pulsante; return this.tieni(); } if (k === 'disegno_') return this.apri('disegno'); if (k === 'foto' || k === 'disegno' || k === 'impostazioni' || k === 'wifi') return this.apri(k); if (k === 'cambia') { S.rs = 'ferma'; S.portale = 'cerco'; S.portaleDa = S.t; return; } if (k === 'musica') return this.apri(k); if (k === 'r-' || k === 'r+') { S.volVt = S.t; return this.regola('volV', k === 'r+' ? 1 : -1); } if (k === 'rvai') return this.suonaRadio(); if (k === 'timer' || k === 'timer_') { if (S.timer) S.carica = { i: 4, t: S.t, corre: true }; else this.apri('tempi'); return; }
    if (k === 'minuti') { S.carica = { i: 4, t: S.t }; return; } if (k.startsWith('min')) { S.carica = { i: MINUTI.indexOf(+k.slice(3)), t: S.t }; return this.via(); } if (k === 'via') return this.via(); if (k === 'lascia' || k === 'tieni') { S.carica = null; return; } if (k === 'ferma') { S.timer = S.carica = null; this.tieni(); return; }
    if (k.startsWith('col')) { S.dis.col = +k[3]; return; } if (k === 'gomma') { S.dis = { tratti: [], n: 0, col: S.dis.col }; return; } if (k === 'fatto' && S.sola && S.dis.n > 1) return this.spedisci('terrazza'); if (k === 'fatto') { if (S.dis.n > 1) S.sped = true; else this.dritta('Prima disegna!', 316, 130); return; }
    if (k === 'appendi' || k === 'spedisci') return this.spedisci(k === 'appendi' ? 'terrazza' : 'amico'); if (k === 'pausa' || k === 'avanti') { if (!this.rete.manda({ t: 'tocco', cosa: 'musica', gesto: k })) this.scusa(); return; }
    if (!S.domanda) return; const id = S.domanda.id; if (!this.rete.manda({ t: 'risposta', id, si: k === 'si' })) return this.scusa();
    this.rispostaA = id; this.rispostaSi = k === 'si'; S.domanda = null;
  }
  scusa() { this.di(0, this.S.sola ? 'Non sono collegato a internet. Riprovo da solo.' : this.S.eta === 'bimbo' ? 'Non sento la casa! Riprovo.' : 'Adesso non sono collegato. Riprovo da solo.', true); }
  ascolta() { const S = this.S; if (!this.rete.collegata || !this.rete.wifi) return this.scusa(); if (S.frase) this.letta(); S.frase = null; S.ascoltaFino = S.t + 15; this.rete.manda({ t: 'tocco', cosa: 'alessio', gesto: 'lungo' }); }
  /* quello che il microfono avrebbe capito */
  sentito(testo) { const S = this.S; S.ascoltaFino = -1; if (!this.rete.manda({ t: 'testo', testo: testo.slice(0, 300) })) return this.scusa(); this.interpellato = S.t + 60; }
  /* ------------------------------------------------ un passo di vita */
  passo(dt) {
    const S = this.S; S.t += dt; this.rete.passo(dt); S.staccata = !this.rete.collegata || !this.rete.wifi; if (!S.staccata) this.visto = this.adesso(); S.vecchio = this.adesso() - this.visto > VECCHIO; S.festa = S.vecchio ? '' : S.festaA || '';      // una festa vecchia non vale piu'

    if (S.staccata) S.pensa = false;                           // senza rete la risposta non arriva: non si resta a pensare
    if (S.oraBase) S.minuti = Math.floor(S.oraBase.m + (S.t - S.oraBase.t) / 60) % 1440; else { const d = new Date(); S.minuti = d.getHours() * 60 + d.getMinutes(); }
    S.testoOra = Math.floor(S.minuti / 60) + ':' + String(S.minuti % 60).padStart(2, '0');
    this.tastoBordo(!!S.bootGiu || S.pulsGiu);
    const g = this.gesto; if (g && !g.fatto && g.su && !S.sola && !g.modo && S.t - g.t > LUNGA && Math.hypot(S.dito.x - g.x, S.dito.y - g.y) < 24 && ['riposo', 'notte', 'parla', ...PAGINE].includes(S.scena)) { g.fatto = true; this.ascolta(); }
    if (g && !g.fatto && !g.modo && g.cosa.startsWith('finestra') && S.t - g.t > LUNGA) { g.fatto = true; const x = this.finestre()[+g.cosa.slice(8)]; if (x) this.di(0, dettaglio(x, S.vecchio), true); }
    const N = S.notte, buio = !!N && (N[0] > N[1] ? S.minuti >= N[0] || S.minuti < N[1] : S.minuti >= N[0] && S.minuti < N[1]), sveglio = !buio || S.t < (this.interpellato || -1) || S.locale;
    const bassa = S.t < S.provaN || buio && !(S.scena === 'notte' && S.t < S.luceFino + 2);      // di notte, se gli parli, resta bassa; un tocco la alza per qualche secondo
    S.retro += ((S.scena === 'avviso' ? 1 : (bassa ? S.luceN : S.luceG) / 100) - S.retro) * Math.min(1, dt * 5);
    if (S.portale) { if (S.pagina !== 'wifi') S.portale = ''; else { this.usa(); if (S.portale === 'cerco' && S.t - S.portaleDa > 2) S.portale = 'aperto'; if (S.portale.startsWith('provo') && S.t - S.portaleDa > 2) S.portale = S.portale === 'provo' ? '' : 'fallito'; } }      // qui e' finto: la rete la cambia solo la scheda vera
    if (S.t - S.usata > (S.pagina === 'disegno' ? 90 : TORNA) && !S.dito.giu) S.pagina = 'riposo';
    this.passoGesti(dt); const disegna = S.pagina === 'disegno' && (S.dito.giu || S.t - S.usata < 20) && !S.locale && !(S.t < (this.interpellato || -1));      // mentre disegni non ti interrompe
    const s = S.avviso && (!S.avviso.visto || S.apriA) ? 'avviso' : S.t < S.scade ? 'suona' : S.t < S.ascoltaFino ? 'ascolta' : S.carica ? 'carica' : S.apriB && S.bottiglia ? 'bottiglia' : S.ant && S.pagina === 'riposo' && !buio ? 'ore' : S.pensa ? 'pensa' : disegna ? S.sped ? 'spedire' : 'disegno' : S.frase && sveglio ? 'parla' : S.domanda && !buio ? 'domanda' : buio && S.pagina !== 'radio' && S.pagina !== 'wifi' ? 'notte' : S.pagina === 'disegno' && S.sped ? 'spedire' : S.pagina;
    if (s === 'avviso') S.ascoltaFino = -1;      // il microfono non resta acceso dietro al cartello
    if (s !== S.scena) { S.scena = s; S.ts = S.t; if (s === 'parla') { S.tp = S.t; S.pag = 0; } if (PAGINE.includes(s)) this.usa(); }
    S.luce += ((S.t < S.luceFino ? 1 : 0) - S.luce) * Math.min(1, dt * 6); if (S.luce < .01) S.luce = 0;
    S.vede = S.dito.giu && s !== 'notte' ? 1 : 0;
    if (S.t > S.nb) { S.blink = S.t; S.nb = S.t + 2.2 + Math.abs(Math.sin(S.t * 91)) * 3.5; } const b = (S.t - S.blink) / .16; S.chiusi = b < 1 ? Math.sin(b * Math.PI) : 0;
    S.parla = 0; if (s === 'parla' && S.pagine.length) { const tot = S.pagine[S.pag].join(' ').length, n = S.lettere(); S.parla = n > 0 && n < tot ? 1 : 0; if (n > tot + RIT * (S.pag < S.pagine.length - 1 ? 2.2 : 4)) this.avantiPagina(); }
    const v = S.parla ? .25 + .75 * Math.abs(Math.sin(S.t * 11) * Math.sin(S.t * 6.3 + 1)) : S.faccia === 'triste' && S.ciuccio ? .4 + .4 * Math.abs(Math.sin(S.t * 5)) : 0; S.bocca += (v - S.bocca) * Math.min(1, dt * 22);
    if (S.rs === 'collego' && S.t - S.rsDa > 1.5) S.rs = this.rete.wifi === false ? 'errore' : 'suona';      // qui e' finta: la prende e la suona solo la scheda vera
    S.suona = s === 'radio' ? S.rs === 'suona' : S.musica.suona; if (S.musica.suona) { S.giro = (S.giro + dt * 3.4) % TAU; S.brano = (S.brano + dt) % S.musica.durata; }
    const q = S.ant ? Math.round(S.ant.ore) : 0, dopo = s === 'ore' ? this.fra(q) : null; S.fraOre = q;      // cosa si vede: adesso, o le ore dopo
    { const i = giorniDa(S.meteo.dal) + S.giorno; if (!S.meteo.settimana[i]) S.giorno = 0; S.righeG = dettaglioGiorno(S.meteo.settimana[giorniDa(S.meteo.dal) + S.giorno], S.giorno); }
    S.minutiV = dopo ? (Math.floor(S.minuti / 60) + q) % 24 * 60 : S.minuti; S.cieloV = dopo ? dopo.cielo : S.vecchio ? 'nuvole' : S.meteo.cielo; S.gradiV = dopo ? dopo.gradi + '°' : S.vecchio ? '?' : S.meteo.gradi + '°'; if (dopo) S.testoOra = S.minutiV / 60 + ':00';
    this.scena.passo(S, dt);
  }
  disegna(c) { c.setTransform(1, 0, 0, 1, 0, 0); c.globalAlpha = 1; c.textBaseline = 'alphabetic'; this.scena.disegna(c, this.S); }
  get memoria() { return { schermo: W * H * 2 * 2, disegni: this.pz.byte, immagini: this.rete.r.byte }; }
}
Object.assign(Scheda.prototype, Gesti);
