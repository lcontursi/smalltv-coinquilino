/* Prova di tutti i gesti. Non si carica da sola: dalla console della pagina
     (await import('/prove.js')).tutte()
   Usa una scheda a parte, con tempo e orologio a passi fissi e una rete finta che annota i messaggi. */
const DT = 1 / 25, pad = n => String(n).padStart(2, '0');
function nuova(eta, extra = {}) {
  const oggi = new Date(), dal = `${oggi.getFullYear()}-${pad(oggi.getMonth() + 1)}-${pad(oggi.getDate())}`;
  const x = { ms: Date.now(), fuori: [], flash: null }, mem = { leggi: () => x.flash, scrivi: t => { x.flash = t; } };
  const accendi = () => { const b = new Scheda('', '', mem, () => x.ms); b.rete.passo = () => {}; b.rete.collegata = true; b.rete.manda = m => b.rete.collegata && (x.fuori.push(m), true); x.b = b; x.S = b.S; };
  x.stato = { t: 'stato', ora: 998, eta, umore: 'allegro', festa: '', voce: false, notte: [1380, 420], persone: ['Mario'], foto: 0, domanda: null, frase: null, bottiglia: null, pensa: false,
    meteo: { dal, cielo: 'sole', gradi: 12, ore: { gradi: Array.from({ length: 48 }, (_, i) => i), cielo: 'sssspppp'.repeat(6) }, settimana: Array(7).fill([12, 8, 'sole']) },
    stanze: [['Cucina', 20.4, true], ['Salotto', 19.8, false]], musica: { suona: true, titolo: 'Onda lunga', artista: 'I Fanali', durata: 214, volume: 40, copertina: 0 }, ...extra };
  const c = Object.assign(document.createElement('canvas'), { width: W, height: H }).getContext('2d');
  x.vai = s => { for (let i = 0; i < Math.round(s / DT); i++) { x.ms += DT * 1000; x.b.passo(DT); x.b.scena.disegna(c, x.S); } };
  x.su = d => { Object.assign(x.stato, d); x.b.su(structuredClone(x.stato)); };
  x.accendi = () => { accendi(); }; accendi(); x.su({}); x.vai(3);
  x.tap = (a, b) => { x.b.giu(a, b); x.vai(.08); x.b.alza(); x.vai(.04); };
  x.tira = (a, b, c2, d, s = .4, su = true) => { x.b.giu(a, b); const n = Math.round(s / DT); for (let i = 1; i <= n; i++) { x.b.muovi(a + (c2 - a) * i / n, b + (d - b) * i / n); x.vai(DT); } if (su) { x.b.alza(); x.vai(.04); } };
  x.ale = () => { const m = x.b.scena.al.m; return [m.x2.x, m.y2.x - m.s2.x * 78]; };
  x.ultimo = t => x.fuori.filter(m => m.t === t).pop(); return x;
}
const PROVE = {
  sole(v, eta) { const x = nuova(eta), S = x.S; x.tira(84, 60, 84 + 29 * 4, 62, .5, false); v(S.scena === 'ore' && S.fraOre === 4, 'quattro ore dopo'); v(S.gradiV === '20°' && S.testoOra === '20:00', `gradi e ora ${S.gradiV} ${S.testoOra}`); x.b.alza(); x.vai(4); v(!S.ant && S.scena === 'riposo' && S.gradiV === '12°', 'torna ad adesso'); },
  soleMezzanotte(v, eta) { const x = nuova(eta, { ora: 1370 }), S = x.S; x.tira(84, 60, 84 + 29 * 5, 60, .5, false); v(S.testoOra === '3:00' && S.gradiV === '27°', `oltre mezzanotte ${S.testoOra} ${S.gradiV}`); },
  soleSenzaOre(v, eta) { const x = nuova(eta); delete x.stato.meteo.ore; x.su({}); x.tira(84, 60, 200, 60); v(!x.S.ant && x.S.scena !== 'ore', 'senza previsioni non inventa'); },
  mano(v, eta) { const x = nuova(eta), S = x.S, p = x.ale(); x.tira(...p, 210, 120, .6, false); v(!!S.preso && S.faccia === 'sorpreso', 'preso'); x.vai(.6); v(Math.abs(x.b.scena.al.m.x2.x - 210) < 25, 'segue il dito'); x.b.alza(); x.vai(3); v(!S.preso && Math.abs(x.ale()[0] - p[0]) < 4, 'torna al posto'); v(S.pagina === 'riposo', 'non cambia pagina'); },
  carezza(v, eta) { const x = nuova(eta), S = x.S, [a, b] = x.ale(); x.b.giu(a, b); for (let i = 0; i < 40; i++) { x.b.muovi(a + Math.sin(i * .3) * 22, b); x.vai(DT); } v(S.carezza > S.t && !S.preso, 'piano: carezza'); x.b.alza(); },
  solletico(v, eta) { const x = nuova(eta), S = x.S, [a, b] = x.ale(); x.b.giu(a, b); for (let i = 0; i < 25; i++) { x.b.muovi(a + (i % 2 ? 24 : -24), b); x.vai(DT); } v(S.solletico > S.t && x.b.scena.al.m.ride.x > .5, 'in fretta: ride'); v(S.scena === 'riposo', 'non si mette ad ascoltare'); x.b.alza(); },
  tocco(v, eta) { const x = nuova(eta), m = x.b.bocca(); x.tap(...x.ale()); v(!!x.ultimo('tocco'), 'il tocco semplice arriva ancora'); x.b.giu(m.x, m.y); x.vai(.9); v(x.S.scena === 'ascolta', 'tenuto premuto ascolta'); x.b.alza(); },
  ciuccio(v, eta) { const x = nuova(eta), S = x.S, m = x.b.bocca(); if (eta !== 'bimbo') { x.tap(m.x, m.y); return v(!S.ciuccio, 'il ragazzo non ce l\'ha'); } x.tira(m.x, m.y, 200, 120); x.vai(1.5); v(!!S.ciuccio && S.faccia === 'triste', 'tolto: protesta'); const b = x.b.bocca(); x.tira(S.ciuccio.x, S.ciuccio.y, b.x, b.y); v(!S.ciuccio && S.faccia === 'felice', 'ridato: contento'); x.tira(b.x, b.y, 200, 120); x.vai(21); v(!S.ciuccio, 'dopo un po\' se lo riprende'); },
  foglio(v, eta) {
    const f = id => ({ frase: { id, testo: 'Domani piove, prendi l\'ombrello.', tema: 'meteo' } }); let x = nuova(eta); x.su(f(5)); x.vai(1.5); v(x.S.scena === 'parla', 'parla');
    x.tap(440, 286); v(x.ultimo('foglio')?.gesto === 'ricorda', 'puntina'); x.tap(440, 286); v(x.fuori.filter(m => m.t === 'foglio').length === 1, 'una volta sola');
    x.tira(316, 180, 316, 90); v(!!x.S.volo && x.ultimo('vista')?.id === 5, 'in su: letta'); x.su(f(6)); x.vai(1.5); x.tira(316, 60, 316, 160); v(!!x.S.strappo && x.ultimo('foglio')?.gesto === 'basta' && x.ultimo('foglio').id === 6, 'in giù: basta');
    x.su(f(7)); x.vai(1.5); x.tira(316, 100, 316, 130); v(!!x.S.frase, 'uno spostamento piccolo non fa niente');
  },
  foglioSenzaRete(v, eta) { const x = nuova(eta); x.su({ frase: { id: 5, testo: 'Domani piove.', tema: 'meteo' } }); x.vai(1.5); x.b.rete.collegata = false; x.tap(440, 286); v(!x.ultimo('foglio'), 'senza rete aspetta'); x.b.rete.collegata = true; x.su({}); v(x.ultimo('foglio')?.gesto === 'ricorda', 'e lo dice quando torna'); },
  timer(v, eta) {
    const x = nuova(eta), S = x.S; x.tira(225, 210, 225, 262); v(S.scena === 'carica', 'si apre tirando le cifre'); x.vai(1); const i = S.carica.i; x.tira(316, 60, 316, 60 + 14 + 24, .4); v(S.carica.i > i, 'trascinando cambiano i minuti'); S.carica.i = 0; x.vai(.2);
    x.b.rete.collegata = false; const q = TASTI.via; x.tap(q[0] + 20, q[1] + 20); v(!!S.timer && S.timer.min === 1, 'parte'); x.vai(30); x.accendi(); v(!!x.S.timer, 'resta dopo lo spegnimento'); x.vai(31.5); v(x.S.scena === 'suona' && !x.S.timer, 'suona anche senza rete'); x.tap(316, 120); x.vai(.2); v(x.S.scena !== 'suona', 'un tocco lo ferma');
  },
  timerFerma(v, eta) { const x = nuova(eta), S = x.S; S.carica = { i: 4, t: S.t }; x.b.via(); x.vai(.5); x.tap(76, 296); v(S.scena === 'carica' && S.carica.corre, 'toccandolo si riapre'); const q = TASTI.ferma; x.tap(q[0] + 20, q[1] + 20); v(!S.timer, 'si ferma'); },
  casa(v, eta) { const x = nuova(eta), S = x.S; x.b.apri('casa'); x.vai(1.5); x.tap(390, 50); v(x.ultimo('luce')?.stanza === 'Salotto' && x.ultimo('luce').accesa === true, 'chiede la luce'); v(S.stanze[1][2] === false && !!S.attese.Salotto, 'aspetta la conferma'); x.su({ stanze: [['Cucina', 20.4, true], ['Salotto', 19.8, true]] }); v(!S.attese.Salotto, 'confermata'); x.tap(230, 50); x.vai(4.3); v(!S.attese.Cucina && S.stanze[0][2] && /non risponde/.test(S.dritta?.testo), 'senza risposta lo dice'); const n = x.fuori.length; x.tap(390, 120); v(x.fuori.length === n, 'una finestra vuota non comanda niente'); },
  musica(v, eta) { const x = nuova(eta), S = x.S; x.b.apri('musica'); x.vai(1.5); const prima = S.brano; x.b.giu(360, 88); for (let i = 1; i <= 20; i++) { x.b.muovi(318 + 42 * Math.cos(i * .1), 88 + 42 * Math.sin(i * .1)); x.vai(DT); } x.b.alza(); v(S.brano > prima + 4 && Math.abs(x.ultimo('musica_va')?.secondi - S.brano) < 1.5, 'il disco sposta il brano'); x.tira(239, 120, 239, 78); v(x.ultimo('volume')?.valore === 70, `volume ${x.ultimo('volume')?.valore}`); v(S.pagina === 'musica', 'resta sulla musica'); },
  disegno(v, eta) {
    const x = nuova(eta), S = x.S; x.b.apri('disegno'); x.vai(1.5); x.tira(200, 60, 400, 200); x.tap(TASTI.col1[0] + 20, TASTI.col1[1] + 20); x.tira(400, 60, 200, 200); v(S.dis.tratti.length === 2 && S.dis.tratti[1][0] === 1 && S.pagina === 'disegno', 'due tratti, due colori');
    x.su({ frase: { id: 8, testo: 'Ehi!', tema: null } }); x.vai(.3); v(S.scena === 'disegno', 'mentre disegni non ti interrompe'); x.su({ frase: null }); x.tap(TASTI.fatto[0] + 20, TASTI.fatto[1] + 20); x.vai(1); v(S.scena === 'spedire', 'chiede dove'); x.tap(TASTI.appendi[0] + 20, TASTI.appendi[1] + 20); const d = x.ultimo('disegno'); v(d?.dove === 'terrazza' && d.tratti.flat().every(Number.isInteger) && !!S.quadro, 'appeso'); x.accendi(); v(!!x.S.quadro, 'resta dopo lo spegnimento');
    x.b.apri('disegno'); x.vai(1); x.tira(200, 60, 400, 200); x.tap(TASTI.fatto[0] + 20, TASTI.fatto[1] + 20); x.vai(1); x.b.rete.collegata = false; const n = x.fuori.length; x.tap(TASTI.spedisci[0] + 20, TASTI.spedisci[1] + 20); v(x.fuori.length === n && x.S.dis.tratti.length === 1, 'senza rete non perde il disegno'); x.b.rete.collegata = true; x.vai(3); if (x.S.scena !== 'spedire') { x.S.frase = null; x.b.apri('disegno'); x.S.sped = true; x.vai(1); } x.tap(TASTI.spedisci[0] + 20, TASTI.spedisci[1] + 20); v(x.ultimo('disegno').dove === 'amico', 'spedito');
  },
  disegnoLimiti(v, eta) { const x = nuova(eta), S = x.S; x.b.apri('disegno'); x.vai(1); x.b.giu(300, 100); for (let i = 0; i < 4000; i++) x.b.muovi(200 + i * 37 % 250, 30 + i * 53 % 190); x.b.alza(); v(S.dis.n <= 1500 && S.dis.tratti.reduce((a, t) => a + (t.length - 1) / 2, 0) === S.dis.n, `al massimo 1500 punti (${S.dis.n})`); },
  bottiglia(v, eta) { const x = nuova(eta), S = x.S; x.su({ bottiglia: { id: 30, da: 'Anna', testo: 'Ciao!', tratti: [[1, 10, 10, 90, 90]] } }); x.vai(1); v(S.scena === 'riposo', 'arriva senza interrompere'); x.tap(404, 290); x.vai(1); v(S.scena === 'bottiglia', 'si apre'); x.tap(316, 120); x.vai(.3); v(x.ultimo('vista')?.id === 30 && S.scena === 'riposo', 'si chiude'); x.su({}); v(!S.bottiglia, 'non ricompare'); },
  bolle(v, eta) { const x = nuova(eta), S = x.S; x.tap(200, 30); x.vai(.8); v(S.bolle.length > 2, `bolle ${S.bolle.length}`); const n = S.bolle.length, b = S.bolle[0]; x.b.giu(b.x, b.y); v(S.bolle.length === n - 1 && S.scoppi.length === 1, 'scoppia'); x.b.alza(); x.vai(25); v(S.bolle.length === 0, 'volano via'); },
  cucu(v, eta) { const x = nuova(eta), S = x.S, p = x.ale(); x.tap(...p); x.tap(...p); if (eta === 'ragazzo') return v(!S.coperto, 'il ragazzo non lo fa'); v(S.coperto, 'si copre'); x.vai(1.4); v(!S.coperto && S.dritta?.testo === 'Cucù!', 'cucù'); },
  pagine(v, eta) { const x = nuova(eta), S = x.S; for (const p of ['settimana', 'casa', 'musica', 'foto', 'disegno']) { x.tira(300, 300, 180, 300); v(S.pagina === p, `verso ${p}: ${S.pagina}`); x.vai(1); } x.tira(60, 40, 200, 40); v(S.pagina === 'foto', 'si torna indietro'); },
  notte(v, eta) { const x = nuova(eta, { ora: 1430 }), S = x.S; x.vai(1); v(S.scena === 'notte', 'dorme'); x.tap(...x.ale()); v(S.luceFino > S.t && !S.preso, 'il tocco schiarisce'); x.tira(...x.ale(), 330, 90); v(!S.preso, 'di notte non si solleva'); },
};
export function tutte() {
  const male = []; let n = 0;
  for (const eta of ['ragazzo', 'bimbo']) for (const [nome, f] of Object.entries(PROVE)) try { f((ok, cosa) => { n++; if (!ok) male.push(`${eta} ${nome}: ${cosa}`); }, eta); } catch (e) { male.push(`${eta} ${nome}: ${e.stack.split('\n').slice(0, 3).join(' | ')}`); }
  return { controlli: n, male };
}
/* Un mosaico da guardare: ogni gesto a meta' strada. guarda('bimbo') lo mette in cima alla pagina. */
export function guarda(eta = 'ragazzo', quali) {
  const M = { sole: x => x.tira(84, 60, 84 + 29 * 4, 62, .5, false), mano: x => { x.tira(...x.ale(), 210, 130, .6, false); x.vai(.3); }, carezza: x => { x.S.carezza = 1e9; x.vai(.5); }, ciuccio: x => { const m = x.b.bocca(); if (eta === 'bimbo') x.tira(m.x, m.y, 200, 120); else x.S.solletico = 1e9; x.vai(1); },
    puntina: x => { x.su({ frase: { id: 5, testo: 'Domani piove, prendi l\'ombrello.', tema: 'meteo' } }); x.vai(4); x.tap(440, 286); x.vai(.4); }, strappo: x => { x.su({ frase: { id: 5, testo: 'Domani piove, prendi l\'ombrello.', tema: 'meteo' } }); x.vai(3); x.tira(316, 60, 316, 160); x.vai(.25); }, aeroplanino: x => { x.su({ frase: { id: 5, testo: 'Domani piove.', tema: null } }); x.vai(3); x.tira(316, 180, 316, 90); x.vai(.45); },
    timer: x => { x.tira(225, 210, 225, 262); x.vai(1.2); }, timerCorre: x => { x.S.carica = { i: 13, t: x.S.t }; x.b.via(); x.vai(1.5); }, suona: x => { x.S.scade = 1e9; x.vai(1.5); }, casa: x => { x.b.apri('casa'); x.vai(1.5); x.tap(390, 50); x.vai(.3); }, volume: x => { x.b.apri('musica'); x.vai(1.5); x.tira(239, 120, 239, 78); x.vai(.3); },
    disegno: x => { x.b.apri('disegno'); x.vai(1.5); x.tira(200, 60, 400, 200); x.tira(400, 60, 200, 200); }, spedire: x => { x.b.apri('disegno'); x.vai(1.5); x.tira(200, 60, 400, 200); x.tap(TASTI.fatto[0] + 20, TASTI.fatto[1] + 20); x.vai(1.5); }, quadro: x => { x.S.quadro = [[1, 60, 60, 250, 170], [0, 250, 60, 60, 170]]; x.vai(.5); },
    bottiglia: x => { x.su({ bottiglia: { id: 30, da: 'Anna', testo: 'Ciao!', tratti: [[1, 60, 60, 250, 170]] } }); x.vai(1); }, lettera: x => { x.su({ bottiglia: { id: 30, da: 'Anna', testo: 'Ciao!', tratti: [[1, 60, 60, 250, 170]] } }); x.vai(1); x.tap(404, 290); x.vai(1.2); }, bolle: x => { x.tap(200, 30); x.vai(1.6); }, cucu: x => { x.S.cucu = x.S.t; x.vai(.6); }, dritta: x => { x.tap(60, 60); x.vai(.3); } };
  document.querySelector('#mosaico')?.remove(); const d = Object.assign(document.createElement('div'), { id: 'mosaico', style: 'position:fixed;inset:0;z-index:9;background:#222;display:grid;grid-template-columns:repeat(4,1fr);gap:4px;overflow:auto;color:#fff;font:12px sans-serif' });
  for (const k of quali || Object.keys(M)) { const x = nuova(eta), e = document.createElement('div'); M[k](x); const c = Object.assign(document.createElement('canvas'), { width: W, height: H, style: 'width:100%;display:block' }); x.b.scena.disegna(c.getContext('2d'), x.S); e.append(k, c); d.append(e); } document.body.append(d);
}
