/* La pagina intorno alla scheda: comandi, contatori, misure. Niente di questo andra' sulla scheda. */
const $ = q => document.querySelector(q), token = $('meta[name=token]').content, tela = $('#tela'), cx = tela.getContext('2d', { willReadFrequently: true });
const flash = { leggi: () => { try { return localStorage.getItem('flash'); } catch { return null; } }, scrivi: t => { try { localStorage.setItem('flash', t); } catch { /* pazienza */ } } };
const X = new Scheda(`ws://${location.host}/scheda`, token, flash), S = X.S, R = X.rete; let FPS = 25;
const el = (t, p = {}, ...f) => { const e = Object.assign(document.createElement(t), p); e.append(...f); return e; };
async function comando(nome, valore = null) { try { const r = await fetch('/comando', { method: 'POST', headers: { 'X-Token': token, 'Content-Type': 'application/json' }, body: JSON.stringify({ nome, valore }) }); return r.ok; } catch { return false; } }
/* ---- comandi */
const gruppo = (titolo, ...f) => { const r = el('div', { className: 'riga' }, ...f); $('#comandi').append(el('fieldset', {}, el('legend', { textContent: titolo }), r)); return r; };
const accesi = []; const b = (testo, fai, acceso) => { const e = el('button', { type: 'button', textContent: testo, onclick: fai }); if (acceso) accesi.push([e, acceso]); return e; };
const scelta = (nome, voci, leggi) => voci.map(([v, t]) => b(t, () => comando(nome, v), () => leggi() === v));
gruppo('Età', ...[['ragazzo', 'Ragazzino'], ['bimbo', 'Bambino']].map(([v, t]) => b(t, () => { X.aspetto(null); comando('eta', v); }, () => S.eta === v)));
gruppo('Pagine', ...[['riposo', 'Riposo'], ['settimana', 'Settimana'], ['casa', 'Casa'], ['musica', 'Musica'], ['altro', 'Altro'], ['foto', 'Foto'], ['disegno', 'Disegno'], ['impostazioni', 'Impostazioni']].map(([v, t]) => b(t, () => { if (S.frase) X.letta(); S.carica = null; S.sped = false; X.apri(v); }, () => S.scena === v)));
const casaV = scelta('casa', [['piccola', '6 stanze'], ['400', '400 oggetti'], ['800', '800 oggetti'], ['vantage', 'Tre livelli, Vantage']], () => letto.casa); let letto = { casa: 'piccola' }; gruppo('Casa', ...casaV);
const zona = (v, t) => b(t, () => comando('zone', v).then(ok => ok && X.apri('musica'))); gruppo('Solo con i tre livelli', b('Vantage non risponde', () => comando('guasto', !S.guasti.length), () => S.guasti.length > 0), zona('una', 'Musica in una stanza'), zona('gruppo', 'In tre stanze'), zona('due', 'Due musiche diverse'), zona('tutta', 'In tutta la casa'));
gruppo('Succede qualcosa', b('Frase breve', () => comando('di', 'breve')), b('Frase lunga', () => comando('di', 'lunga')), b('Domanda', () => comando('domanda')), b('Passa un aereo', () => comando('aereo')), b('Foto nuova', () => comando('foto')), b('Arriva una bottiglia', () => comando('bottiglia')), b('Timer fra 5 secondi', () => { S.timer = { fine: Date.now() + 5000, min: 0 }; X.apri('riposo'); }), b('Musica', () => comando('suona', !S.musica.suona), () => S.musica.suona));
gruppo('Avvisi di casa', b('Allarme gas', () => comando('avviso', 'gas'), () => !!S.avviso && !S.avviso.visto), b('Il gas è finito', () => comando('avviso', 'fine')), b('Cancello aperto', () => comando('avviso', 'cancello'), () => S.fuori.length > 0));
gruppo('Voce ad alta voce', b('Interruttore', () => comando('voce', !S.voce), () => S.voce));
gruppo('Umore', ...scelta('umore', [['allegro', 'Allegro'], ['felice', 'Felice'], ['stanco', 'Stanco'], ['triste', 'Triste'], ['sorpreso', 'Sorpreso']], () => S.umore));
gruppo('Tempo', ...scelta('cielo', [['sole', 'Sole'], ['nuvole', 'Nuvole'], ['pioggia', 'Pioggia'], ['temporale', 'Temporale'], ['neve', 'Neve']], () => S.meteo.cielo));
gruppo('Festa', ...scelta('festa', [['', 'Nessuna'], ['natale', 'Natale'], ['compleanno', 'Compleanno'], ['halloween', 'Halloween']], () => S.festa));
gruppo('Ora', ...[[null, 'Vera'], [435, '7:15'], [998, '16:38'], [1130, '18:50'], [1259, '20:59'], [1430, '23:50']].map(([v, t]) => b(t, () => comando('ora', v), () => X.oraMandata === v)));
const fr = el('input', { id: 'frase', type: 'text', maxLength: 300, placeholder: 'Fagli dire una frase' }); fr.setAttribute('aria-label', 'Frase libera'); const ff = el('form', { className: 'riga' }, fr, el('button', { textContent: 'Dilla' })); ff.style.flex = '1'; ff.style.marginTop = 0; ff.onsubmit = e => { e.preventDefault(); if (fr.value.trim()) comando('frase', fr.value); fr.value = ''; }; gruppo('Frase libera', ff);
gruppo('Rete', b('Stacca il Wi-Fi', () => R.wifi ? R.stacca() : R.attacca(), () => !R.wifi), b('Taglia la prossima immagine', () => { R.taglia = !R.taglia; if (R.taglia) comando('foto'); }, () => R.taglia), ...[[400, 'Veloce'], [40, 'Lenta'], [8, 'Lentissima']].map(([v, t]) => b(t, () => { R.vel = v; R.rit = v > 100 ? 20 : v > 20 ? 150 : 600; }, () => R.vel === v)));
gruppo('Fotogrammi al secondo', ...[12, 25, 40].map(v => b(String(v), () => { FPS = v; }, () => FPS === v)));
/* ---- il mouse fa da dito */
const punto = e => { const r = tela.getBoundingClientRect(); return [(e.clientX - r.left) * W / r.width, (e.clientY - r.top) * H / r.height]; };
tela.onpointerdown = e => { try { tela.setPointerCapture(e.pointerId); } catch { /* evento finto */ } X.giu(...punto(e)); }; tela.onpointermove = e => { if (S.dito.giu) X.muovi(...punto(e)); }; tela.onpointerup = e => { if (S.dito.giu) { X.muovi(...punto(e)); X.alza(); } }; tela.onpointercancel = () => X.annulla();
$('#voce').onsubmit = e => { e.preventDefault(); const t = $('#detto').value.trim(); if (t) X.sentito(t); $('#detto').value = ''; };
$('#riascolta').onclick = async e => { const q = e.target, t = 'Riascolta il microfono', r = await fetch('/ascolto.wav', { headers: { 'X-Token': token } }).catch(() => null); if (!r || !r.ok) { q.textContent = 'Ancora niente: parla alla scheda'; setTimeout(() => { q.textContent = t; }, 2500); return; } const u = URL.createObjectURL(await r.blob()), a = new Audio(u); a.onended = () => URL.revokeObjectURL(u); a.play(); };
$('#png').onclick = () => el('a', { href: tela.toDataURL('image/png'), download: `alessio-${S.scena}-${S.eta}.png` }).click();
/* ---- misure */
let pxmm = 96 / 25.4, zoom = '1.6'; try { pxmm = +localStorage.getItem('pxmm') || pxmm; } catch { /* niente memoria: si riparte dal valore normale */ }
function misura(z) { zoom = z; tela.style.width = z === 'vera' ? 74 * pxmm + 'px' : W * z + 'px'; $('#taratura').hidden = z !== 'vera'; $('#barra').style.width = 85.6 * pxmm + 'px'; $('#mm').value = pxmm; for (const e of document.querySelectorAll('[data-z]')) e.setAttribute('aria-pressed', e.dataset.z === z); }
$('#misure').onclick = e => { if (e.target.dataset.z) misura(e.target.dataset.z); }; $('#mm').oninput = e => { pxmm = +e.target.value; try { localStorage.setItem('pxmm', pxmm); } catch { /* idem */ } misura('vera'); }; misura(zoom);
/* ---- contatori */
const N = {}; for (const [k, t] of [['fps', 'Fotogrammi al secondo'], ['righe', 'Righe di schermo che cambiano'], ['bus', 'Per fotogramma, sul filo dello schermo'], ['mem', 'Memoria usata, stima'], ['giu', 'Ricevuti dalla app'], ['su', 'Mandati alla app'], ['scarti', 'Immagini scartate, cadute di rete'], ['voceS', 'Altoparlante']]) { N[k] = el('b'); $('#numeri').append(el('div', {}, el('span', { textContent: t }), N[k])); }
const kb = n => n < 1024 ? n + ' byte' : n < 1048576 ? (n / 1024).toFixed(1).replace('.', ',') + ' KB' : (n / 1048576).toFixed(2).replace('.', ',') + ' MB';
let prima = null; const cambi = []; function confronta() { const d = new Uint32Array(cx.getImageData(0, 0, W, H).data.buffer); if (prima) { let r = 0; for (let y = 0; y < H; y += 4) { let c = false; for (let i = y * W, e = Math.min(H, y + 4) * W; i < e; i++) if (d[i] !== prima[i]) { c = true; break; } if (c) r += 4; } cambi.push(r); if (cambi.length > 40) cambi.shift(); } prima = d; }
let fatti = 0, tF = performance.now(), fpsV = 0; function scrivi() {
  const ora = performance.now(); fpsV = fatti * 1000 / (ora - tF); fatti = 0; tF = ora; const r = cambi.reduce((a, v) => a + v, 0) / (cambi.length || 1), m = X.memoria, by = r * W * 2;
  N.fps.textContent = Math.round(fpsV); N.righe.textContent = Math.round(r / H * 100) + '%'; N.bus.textContent = `${kb(Math.round(by))}, ${(by / 20000).toFixed(1).replace('.', ',')} ms teorici`; N.mem.textContent = `${kb(m.schermo + m.disegni + m.immagini)} di 8 MB`; N.mem.title = `Schermo ${kb(m.schermo)}, disegni ${kb(m.disegni)}, immagini ${kb(m.immagini)}`;
  N.giu.textContent = kb(R.byteGiu); N.su.textContent = kb(R.byteSu); N.scarti.textContent = `${R.r.scartati}, ${R.cadute}`; N.voceS.textContent = !S.voce || S.voluta === false || !S.volV ? 'Muto' : S.scena === 'parla' && S.parla && !S.locale ? 'Sta parlando' : 'Pronto';
  const g = $('#rete'); g.textContent = X.errore === 'token' ? 'Il simulatore è ripartito: ricarica la pagina' : S.staccata ? 'Scollegato: Alessio va avanti da solo' : 'Collegato'; g.className = S.staccata ? 'giu' : '';
  for (const [e, f] of accesi) e.setAttribute('aria-pressed', !!f());
}
/* ---- il giro: si va avanti a passi regolari, come fara' la scheda */
let ult = performance.now(), resto = 0; function giro(ora) { requestAnimationFrame(giro); resto = Math.min(resto + (ora - ult) / 1000, .25); ult = ora; const p = 1 / FPS; let n = 0; while (resto >= p) { X.passo(p); resto -= p; n++; } if (n) { X.disegna(cx); const l = `brightness(${S.retro.toFixed(2)})`; if (tela.style.filter !== l) tela.style.filter = l; fatti++; if (FPS <= 25 || fatti % 2) confronta(); } }
document.fonts.load('600 32px Fredoka').then(() => document.fonts.load('700 32px Fredoka')).then(() => { setInterval(scrivi, 500); requestAnimationFrame(t => { ult = t; giro(t); }); });
/* ---- cosa riceve Claude: solo con la casa grande. Alla scheda non arriva niente di questo. */
const quanti = n => n.toLocaleString('it-IT'), tok = n => 'circa ' + quanti(Math.round(n / 3.5 / 10) * 10) + ' token';
async function leggiClaude() {
  try { letto = await (await fetch('/letto')).json(); } catch { return; } $('#capito').textContent = letto.capito ? `Dal microfono ha capito: «${letto.capito}»` : ''; const q = $('#claude'), n = letto.numeri; q.hidden = !n; if (!n) return; const l = letto.lettura, o = letto.oggi;
  $('#livelli').textContent = `${quanti(n.tutti)} oggetti: ${n.vista} in vista, ${n.richiesta} a richiesta, ${n.mai} mai letti. ${n.senza_stanza} non hanno una stanza.${n.senza_tipo ? ` ${n.senza_tipo} contatti non dicono che cosa sono, ${n.doppioni} luci sono doppioni.` : ''} Alla scheda arrivano ${quanti(letto.stato)} byte.`;
  $('#riassuntoT').textContent = `Sempre: il riassunto (${quanti(letto.riassunto.length)} caratteri, ${tok(letto.riassunto.length)})`; if ($('#riassunto').textContent !== letto.riassunto) $('#riassunto').textContent = letto.riassunto;
  $('#letturaT').textContent = l ? `Solo per l'ultima domanda: ${l.cosa} (${l.visti} oggetti su ${l.trovati}, ${tok(l.caratteri)})` : 'Solo se serve: nessuna lettura per l\'ultima domanda'; const t = l ? l.testo : 'Prova a chiedere: «com\'è la cucina?», «quali finestre sono aperte?», «le prese?», «è tutto a posto in casa?»'; if ($('#lettura').textContent !== t) $('#lettura').textContent = t;
  $('#oggi').textContent = `La app di oggi leggerebbe i ${o.esposti} oggetti esposti in ordine di nome e si fermerebbe a 6.000 caratteri: ne vedrebbe ${o.visti}, senza saperlo.`;
}
setInterval(leggiClaude, 1500); leggiClaude();
