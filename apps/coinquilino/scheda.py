"""
Alessio sulla scheda da 3,5 pollici col dito (display: board).

La scheda si collega da sola alla porta di AppDaemon (http://...:5050/app/alessio, WebSocket) con il
suo token: nessun'altra porta da aprire. Qui la casa diventa lo `stato` del protocollo (protocollo.py)
e quello che fa il dito diventa un comando. Il cervello resta coinquilino.py.

Regole: si comandano solo le luci delle stanze (piu' la musica mostrata e l'interruttore della voce
di Alessio); si parla solo con l'interruttore della voce esattamente "on" e mai di notte.

Due mondi: le funzioni async girano nel loop di AppDaemon e non chiamano mai Home Assistant; tutto il
resto sta in thread propri, e al loop arriva con call_soon_threadsafe.
"""
import asyncio
import hmac
import io
import json
import queue
import struct
import threading
import time
from datetime import date

import avvisi
import casa
import foto
import meteo
import protocollo
import requests
from PIL import Image

FOTO = (300, 214)                               # le misure che la scheda mostra senza rimpicciolire
COPERTINA = (132, 132)
UMORI = {"welcome": "felice", "tired": "stanco"}
FESTE = ("natale", "compleanno", "halloween")
LETTERE = {"sole": "s", "nuvole": "n", "nebbia": "n", "pioggia": "p", "temporale": "t", "neve": "g"}
SPENTI = (None, "unavailable", "unknown")
VITA_FRASE, VITA_DOMANDA = 600, 180              # secondi: chi si collega dopo non trova cose vecchie
ATTESA_METEO = 20
NON_CAPITO = "Non ho capito le parole. Me lo ripeti?"
# etichetta di Home Assistant -> entita' con stanza e piano, e i piani nell'ordine del registro
STANZE_TPL = ("{%% set n = namespace(r=[]) %%}{%% for e in label_entities(%s) %%}"
              "{%% set n.r = n.r + [[e, area_name(e) or '', floor_name(e) or '']] %%}{%% endfor %%}"
              "{{ {'piani': floors() | map('floor_name') | list, 'cose': n.r} | to_json }}")
WIKI = "https://upload.wikimedia.org/wikipedia/"
RADIO = {"radio24": {"nome": "Radio24", "url": "http://shoutcast.radio24.it:8000/;", "logo":
                     WIKI + "it/thumb/b/b2/Radio_24_-_Logo_2019.svg/500px-Radio_24_-_Logo_2019.svg.png"},
         "virgin": {"nome": "Virgin Radio", "url": "http://icy.unitedradio.it/Virgin.mp3", "logo":
                    WIKI + "commons/thumb/c/ce/Virgin_Radio_Italy_logo.svg/500px-Virgin_Radio_Italy_logo.svg.png"}}


def da_wav(b):
    """I campioni di un WAV a 16 kHz, 16 bit, mono; None se e' altro. Home Assistant lo manda mentre
    lo crea, quindi le lunghezze scritte nella testa possono essere finte: si legge fino in fondo."""
    if len(b) < 12 or b[:4] != b"RIFF" or b[8:12] != b"WAVE":
        return None
    pos, buono = 12, False
    while pos + 8 <= len(b):
        nome, n = b[pos:pos + 4], struct.unpack("<I", b[pos + 4:pos + 8])[0]
        pos += 8
        if nome == b"fmt " and pos + 16 <= len(b):
            tipo, canali, hz, _, _, bit = struct.unpack("<HHIIHH", b[pos:pos + 16])
            buono = tipo in (1, 0xFFFE) and (canali, hz, bit) == (1, 16000, 16)
        elif nome == b"data":
            pcm = b[pos:pos + n]
            return pcm[:len(pcm) // 2 * 2] if buono and len(pcm) > 1 else None
        pos += n + n % 2
    return None


def scegli_radio(v):
    """board_radio: un nome noto, {name, url, logo}, o un elenco. Solo http, senza cifratura: MP3 o AAC."""
    if isinstance(v, list):
        return [r for x in v for r in scegli_radio(x)][:4]
    if not v:
        return []
    r = RADIO.get(str(v).lower().replace(" ", "")) if not isinstance(v, dict) else {
        "nome": str(v.get("name") or "").strip()[:24], "url": str(v.get("url") or "").strip(),
        "logo": str(v.get("logo") or "").strip()}
    return [r] if r and r["nome"] and r["url"].startswith("http://") and len(r["url"]) <= 190 else []


def raggruppa(righe, ordine, states):
    """[[entita', stanza, piano], ...] -> le stanze, piano per piano nell'ordine dato."""
    stanze = {}
    for e, nome, piano in righe:
        if not nome:
            continue
        s = stanze.setdefault(nome, {"nome": nome, "piano": piano, "gradi": None, "luci": []})
        at = (states.get(e) or {}).get("attributes") or {}
        if e.startswith("light."):
            s["luci"].append(e)
        elif e.startswith("sensor.") and at.get("device_class") == "temperature":
            s["gradi"] = e                                    # un termometro vero vince sul termostato
        elif e.startswith("climate.") and not s["gradi"]:
            s["gradi"] = e
    posto = {p: i for i, p in enumerate(ordine)}
    return sorted(stanze.values(), key=lambda s: (posto.get(s["piano"], 99), s["piano"], s["nome"].lower()))


class Collegata:
    """Una scheda collegata. Vive tutta nel loop di AppDaemon."""

    def __init__(self, ws, da):
        self.ws, self.da, self.coda, self.in_coda = ws, da, asyncio.Queue(), False
        self.ha, self.suona, self.pronta, self.ascolto = set(), False, False, None

    def stato(self):
        if not self.in_coda:                                  # basta l'ultimo: non se ne accumulano
            self.in_coda = True
            self.coda.put_nowait(("stato",))

    async def _json(self, m):
        await self.ws.send_str(json.dumps(m, ensure_ascii=False, separators=(",", ":")))

    async def _manda(self, cosa, *dati):
        if cosa == "stato":
            self.in_coda = False
            await self._json(self.da.ultimo)
        elif cosa == "json":
            await self._json(dati[0])
        elif cosa == "pezzo" and dati[0].id not in self.ha:
            await self._json(dati[0].annuncio())
            for b in dati[0].blocchi():
                await self.ws.send_bytes(b)
            self.ha.add(dati[0].id)
        elif cosa == "suono" and self.suona:
            frase, pcm, vale = dati
            await self._json({"t": "suono", "frase": frase, "byte": len(pcm)})
            for b in protocollo.blocchi(protocollo.TIPO_SUONO, frase, pcm):
                if not vale():
                    return
                await self.ws.send_bytes(b)

    async def scrivi(self):
        while True:
            try:
                x = await asyncio.wait_for(self.coda.get(), 5)
            except TimeoutError:
                x = ("json", {"t": "vivo"})
            try:
                await asyncio.wait_for(self._manda(*x), 30)
            except (TimeoutError, ConnectionError, RuntimeError):
                return await self.ws.close()


class Scheda:
    def __init__(self, app, a):
        self.app, self.a = app, a
        self.token = str(a.get("board_token") or "").strip()
        self.rotta = str(a.get("board_route") or "alessio").strip("/")
        self.stanze_cfg = a.get("board_rooms")
        self.etichetta = str(a.get("board_label") or "Alessio")
        self.ordine = [str(x) for x in a.get("board_floors") or []]
        self.eta = a.get("board_look") or ("bimbo" if (app.age or 10) < 7 else "ragazzo")
        self.stt = a.get("stt_entity")
        self.radio = scegli_radio(a.get("board_radio"))
        if a.get("board_radio") and not self.radio:
            app.log(f"scheda: board_radio non valida: {' o '.join(RADIO)}, oppure name e url (http://...)",
                    level="WARNING")
        self.ha_token = a.get("ha_token") or a.get("ha_mcp_token")
        self.stanze, self.loop, self.schede = [], None, set()
        self.lucchetto, self.fermo, self.sveglia = threading.RLock(), threading.Event(), threading.Event()
        self.fatti, self.pezzi, self.turno = queue.Queue(), {}, 0
        self.ultimo = self.calcolato = None                   # quello del loop, e l'ultimo fatto dai thread
        self.numero = int(time.time())                        # gli id non si ripetono dopo un riavvio
        self.frase = self.domanda = self.sento = None
        self.pensa = False
        self._musica_ora, self._altra, self._cover = None, 0, None
        self._ascoltati, self._avvisi, self._lingua, self._aereo = set(), {}, None, None
        self._giu = {}                                        # voce -> fino a quando non si prova
        self.avvisi = avvisi.Avvisi(self._nuovo)               # gas, acqua, cancello aperto...

    # ================================================================== avvio e chiusura
    def avvia(self):
        if len(self.token) < 16:
            self.app.log("scheda: manca board_token (almeno 16 caratteri, lo stesso dato alla scheda): "
                         "non si puo' collegare", level="ERROR")
            return
        self.leggi_stanze()
        for f in (self._giro, self._lavora, self._loghi):
            threading.Thread(target=f, daemon=True).start()
        self.sveglia.set()

    def ferma(self):
        self.fermo.set()
        self.sveglia.set()
        self.fatti.put(None)
        self._nel_loop(self._chiudi)

    def _chiudi(self):
        for s in list(self.schede):
            asyncio.ensure_future(s.ws.close())

    def _nel_loop(self, fai, *dati):
        if self.loop and not self.loop.is_closed():
            self.loop.call_soon_threadsafe(fai, *dati)

    def _avviso(self, chiave, testo, ogni=1800):
        """Nel log una volta ogni mezz'ora, non a ogni tentativo."""
        if time.time() - self._avvisi.get(chiave, 0) > ogni:
            self._avvisi[chiave] = time.time()
            self.app.log(f"scheda: {testo}", level="WARNING")

    # ================================================================== il collegamento (loop)
    async def _collega(self, request, kwargs):
        from aiohttp import WSMsgType, web                    # c'e' sempre dove gira AppDaemon
        # un browser dichiara sempre da dove viene: la scheda no
        if request.headers.get("Origin") or request.headers.get("Upgrade", "").lower() != "websocket":
            return web.Response(status=404)
        ws = web.WebSocketResponse(max_msg_size=64 * 1024, compress=False)
        await ws.prepare(request)
        self.loop = asyncio.get_running_loop()
        s, penna = Collegata(ws, self), None
        try:
            while True:
                m = await asyncio.wait_for(ws.receive(), 30 if s.pronta else 10)
                if m.type == WSMsgType.TEXT:
                    if not await self._arriva(s, m.data):
                        break
                    if s.pronta and penna is None:
                        penna = asyncio.ensure_future(s.scrivi())
                elif m.type == WSMsgType.BINARY and s.ascolto:
                    finito = s.ascolto.blocco(m.data)
                    if finito is not False:
                        a, s.ascolto = s.ascolto, None
                        if finito:
                            self.fatti.put({"t": "voce_sentita", "pcm": bytes(a.dati)})
                elif m.type not in (WSMsgType.BINARY, WSMsgType.PING, WSMsgType.PONG):
                    break
        except (TimeoutError, ConnectionError, RuntimeError):
            pass
        finally:
            self.schede.discard(s)
            if penna:
                penna.cancel()
                self.app.log("scheda: scollegata")
            await ws.close()
        return ws

    async def _arriva(self, s, riga):
        """Un messaggio della scheda. False = chiudere."""
        try:
            m = protocollo.leggi(riga)
        except protocollo.Sbagliato as e:
            await s._json({"t": "errore", "perche": str(e)})
            return s.pronta
        if not s.pronta:
            buono = m["t"] == "ciao" and hmac.compare_digest(m["token"].encode(), self.token.encode())
            if not buono or m["v"] != protocollo.VERSIONE:
                self._avviso("ciao", "rifiutata: token o versione sbagliati")
                await s._json({"t": "errore", "perche": "versione" if buono else "token"})
                return False
            s.suona = m.get("suono") is True
            s.ha = {p for p in m["pezzi"] if type(p) is int}
            if self.ultimo is None:                           # appena accesi: si fa adesso
                stato = await asyncio.get_running_loop().run_in_executor(None, self.stato)
                self.ultimo = self.ultimo or stato
            await s._json({"t": "benvenuto", "v": protocollo.VERSIONE})
            # da qui in poi niente attese: lo stato e l'iscrizione stanno nello stesso giro del loop
            s.pronta = True
            self.schede.add(s)
            s.stato()
            for p in list(self.pezzi.values()):
                s.coda.put_nowait(("pezzo", p))
            self.app.log("scheda: collegata")
        elif m["t"] == "parlato":
            s.ascolto = protocollo.Ascolto(m["byte"])
        elif m["t"] not in ("vivo", "ciao"):
            self.fatti.put(m)
        return True

    def _a_tutte(self, *x):
        for s in self.schede:
            s.coda.put_nowait(x)

    def _nuovo_stato(self, stato):
        self.ultimo = stato
        for s in self.schede:
            s.stato()

    # ================================================================== lo stato (thread)
    def sporca(self, *a, **k):
        """Qualcosa e' cambiato: fra un attimo si rifanno i conti."""
        self.sveglia.set()

    def _giro(self):
        lette = inizio = time.time()
        # la porta si apre col meteo gia' pronto: uno stato senza cancellerebbe quello che la scheda ha
        while "meteo" in self.app.sources and not self.app.forecast and time.time() - inizio < ATTESA_METEO:
            if self.fermo.wait(.2):
                return
        self._guarda()
        self.ricalcola()
        self.app.register_route(self._collega, self.rotta)
        while not self.fermo.is_set():
            self.sveglia.wait(30)
            if time.time() - lette > (600 if self.stanze else 60):        # un'etichetta messa dopo, una stanza nuova
                lette = time.time()
                self.leggi_stanze()
            self.sveglia.clear()
            if self.fermo.wait(.15):                          # i cambiamenti arrivano a grappoli
                return
            try:
                self._guarda()
                self.ricalcola()
            except Exception as e:
                self._avviso("stato", f"stato non aggiornato ({type(e).__name__}: {e})")

    def ricalcola(self):
        with self.lucchetto:                                  # uno stato vecchio non arriva dopo uno nuovo
            nuovo = self.stato()
            if nuovo == self.calcolato:
                return
            self.calcolato = nuovo
            if self.loop:
                self._nel_loop(self._nuovo_stato, nuovo)
            else:
                self.ultimo = nuovo

    def stato(self):
        p, ora = self.app, time.time()
        with self.lucchetto:
            if self.frase and ora - self.frase["nata"] > VITA_FRASE:
                self.frase = None
            if self.domanda and ora - self.domanda["nata"] > VITA_DOMANDA:
                self.domanda = None
            mostra = lambda x, *campi: x and {c: x[c] for c in campi}  # noqa: E731
            festa = p._festa()[0]
            stanze, piani = self._stanze()
            fuori = self._segna_stanze(stanze)
            return {
                "t": "stato", "ora": None, "eta": self.eta, "umore": UMORI.get(p._state()[0], "allegro"),
                "festa": festa if festa in FESTE else "", "voce": self.voce_accesa(),
                "notte": [p.night_start * 60, p.night_end * 60], "meteo": self._meteo(),
                "persone": [p._name(e) for e, s in (p.get_state("person") or {}).items()
                            if (s or {}).get("state") == "home"],
                "stanze": stanze, "piani": piani, "guasti": self.avvisi.muti()[:8], "fuori": fuori[:8],
                "avviso": self.avvisi.mostra(), "musica": self._musica(), "radio": self._radio(),
                "foto": self.pezzi["foto"].id if "foto" in self.pezzi else None, "bottiglia": None,
                "domanda": mostra(self.domanda, "id", "testo"),
                "frase": mostra(self.frase, "id", "testo", "tema"), "pensa": self.pensa}

    def voce_accesa(self):
        """Solo "on": spento, mancante o non disponibile vuol dire zitto."""
        return bool(self.app.voice_switch) and self.app.get_state(self.app.voice_switch) == "on"

    def _meteo(self):
        p = self.app
        cond, temp = p._weather_now()
        gg, i = p._giorni() if p.forecast else ([], 0)
        semplice = lambda c: "nuvole" if c == "nebbia" else c  # noqa: E731
        minuti = lambda d: d.hour * 60 + d.minute if d else None  # noqa: E731
        intero = lambda x: None if x is None else round(x)  # noqa: E731
        giorni = [g for g in gg[i:i + 7] if g["tmax"] is not None and g["tmin"] is not None]
        ore = ((p.forecast or {}).get("hourly")) or {}
        oggi = date.today().isoformat()
        da = next((k for k, t in enumerate(ore.get("time") or []) if str(t).startswith(oggi)), None)
        cielo = semplice(meteo.cielo(giorni[0])) if giorni else "nuvole"
        if cond:
            cielo = ("neve" if cond in ("snowy", "snowy-rainy") else
                     "temporale" if cond in ("lightning", "lightning-rainy") else
                     "pioggia" if cond in ("rainy", "pouring", "hail") else
                     "sole" if cond in ("sunny", "clear-night", "partlycloudy", "windy") else "nuvole")
        out = {"dal": oggi, "cielo": cielo, "gradi": intero(temp),
               "settimana": [[round(g["tmax"]), round(g["tmin"]), semplice(meteo.cielo(g)), intero(g["pioggia"]),
                              intero(g["raffiche"]), minuti(g["alba"]), minuti(g["tramonto"])] for g in giorni]}
        gradi = (ore.get("temperature_2m") or [])[da:da + 48] if da is not None else []
        codici = (ore.get("weather_code") or [])[da:da + 48] if da is not None else []
        if gradi and len(codici) == len(gradi) and None not in gradi:
            out["ore"] = {"gradi": [round(x) for x in gradi],
                          "cielo": "".join(LETTERE[meteo.cielo({"codice": c})] for c in codici)}
        return out

    # ------------------------------------------------------------------ le stanze
    def leggi_stanze(self):
        """Le stanze: da board_rooms, o dall'etichetta messa alle entita' in Home Assistant."""
        p = self.app
        regole = []
        if isinstance(self.stanze_cfg, list):
            nuove = []
            for r in self.stanze_cfg:
                luci = r.get("lights") or []
                luci = [luci] if isinstance(luci, str) else [str(x) for x in luci]
                for e in [x for x in luci if not x.startswith("light.")]:
                    self._avviso(e, f"{e} non e' una luce: non la comando")
                nuove.append({"nome": str(r.get("name") or ""), "piano": str(r.get("floor") or ""),
                              "gradi": r.get("temperature"), "luci": [x for x in luci if x.startswith("light.")]})
            nuove = [s for s in nuove if s["nome"]]
        else:
            try:
                r = p.render_template(STANZE_TPL % json.dumps(self.etichetta))
                r = json.loads(r) if isinstance(r, str) else r
                righe = [x for x in r["cose"] if not x[0].startswith("light.") or p._luci({x[0]: {}})]
                st = self._stati(x[0] for x in righe)
                regole = [q for e, s, _ in righe if (q := avvisi.da_classe(e, st.get(e), s))]
                di_avvisi = {q.entita for q in regole}          # un sensore del gas da solo non fa una stanza
                nuove = raggruppa([x for x in righe if x[0] not in di_avvisi], self.ordine or r["piani"], st)
            except Exception as e:
                if not self.avvisi.regole:
                    self._metti_avvisi([])                    # quelli scritti a mano valgono lo stesso
                return self._avviso("stanze", f"stanze non lette da Home Assistant ({type(e).__name__}: {e})")
            if not nuove:
                self._avviso("vuote", f"nessuna entita' con una stanza e l'etichetta «{self.etichetta}»", 86400)
        self.stanze = nuove
        self._metti_avvisi(regole)
        p.control = sorted({e for s in nuove for e in s["luci"]})       # la lista bianca: queste luci e basta
        attese = {*p.control, *(s["gradi"] for s in nuove if s["gradi"]), *p.media_players, *p.listeners,
                  *([p.voice_switch] if p.voice_switch else []), *self.avvisi.regole}
        for e in attese - self._ascoltati:
            p.listen_state(self.sporca, e, **({"attribute": "all"} if e in p.media_players else {}))
        self._ascoltati |= attese
        self.sporca()

    # ------------------------------------------------------------------ gli avvisi di casa
    def _metti_avvisi(self, regole):
        """Quelli scritti in board_alerts vincono su quelli trovati con l'etichetta."""
        voci = self.a.get("board_alerts")
        es = [v if isinstance(v, str) else str((v or {}).get("entity") or "") for v in voci or []
              if isinstance(v, str | dict)]
        scritte, errori = avvisi.da_opzioni(voci, self._stati(e for e in es if "." in e))
        for e in errori:
            self._avviso(e, e, 86400)
        with self.lucchetto:
            self.avvisi.metti([*regole, *scritte])

    def _guarda(self):
        """Che cosa c'e' di nuovo in casa da dire."""
        p = self.app
        with self.lucchetto:
            dire = self.avvisi.giro(self._stati(self.avvisi.regole), notte=p._is_night())
        for testo, urgente in dire:
            if urgente:
                p._L("SAY", "free", "event", "say", f"urgente: {testo}")
                self._voce_avviso(testo)
            else:
                p.add_fact("action", text=testo, key=testo)

    def _voce_avviso(self, testo):
        """Il cartello si vede subito; la voce, se l'interruttore e' acceso, arriva appena pronta."""
        c = self.avvisi.mostra()
        if not c or not self._puo_parlare(None):
            return
        n = c["id"]

        def prepara():
            pcm = self._audio(testo)
            if pcm and self._puo_parlare(None):
                self.muto = False
                vale = lambda: not self.muto and (self.avvisi.mostra() or {}).get("id") == n  # noqa: E731
                self._nel_loop(self._a_tutte, "suono", n, pcm, vale)
        threading.Thread(target=prepara, daemon=True).start()

    def urgente(self, titolo, testo):
        """Un avviso urgente mandato da un'automazione di Home Assistant (coinquilino_say con urgent)."""
        with self.lucchetto:
            # un testo lungo non si taglia: arriva intero col foglio, dopo «Ho visto»
            self.avvisi.urgente(titolo or testo, testo if titolo and len(testo) <= avvisi.MAX_DOVE else "")
        self._voce_avviso(testo)
        self.ricalcola()

    def _segna_stanze(self, righe):
        """Mette ogni cosa fuori posto nella sua stanza; quelle senza una stanza mostrata, una riga a parte."""
        posto, fuori = {r[0]: r for r in righe}, []
        for stanza, testo in self.avvisi.in_corso():
            r = posto.get(stanza)
            if r and not r[3]:
                r[3] = testo[:1].lower() + testo[1:]
            else:
                fuori.append(f"{stanza}: {testo}" if stanza else testo)
        return fuori

    def _stati(self, entita):
        """Gli stati di poche entita', un dominio alla volta: una lettura sola invece di cento."""
        out = {}
        for d in {e.split(".")[0] for e in entita}:
            out.update(self.app.get_state(d) or {})
        return out

    def _stanze(self):
        st = self._stati([e for s in self.stanze for e in s["luci"] + [s["gradi"]] if e])
        righe, piani = [], []
        for s in self.stanze:
            g = st.get(s["gradi"]) or {}
            v = (g.get("attributes") or {}).get("current_temperature") if (s["gradi"] or "").startswith("climate.") \
                else g.get("state")
            v = casa._num(v)
            vive = [x for x in ((st.get(e) or {}).get("state") for e in s["luci"]) if x not in SPENTI]
            luce = None if not s["luci"] else "muta" if not vive else "on" in vive
            righe.append([s["nome"], round(v, 1) if v is not None and -30 < v < 60 else None, luce, ""])
            if not piani or piani[-1][0] != s["piano"]:
                piani.append([s["piano"], 0])
            piani[-1][1] += 1
        return righe, piani if any(x[0] for x in piani) else None

    def racconta(self):
        """Le stanze in parole, per Claude: una riga a stanza, non una a oggetto."""
        righe, _ = self._stanze()
        out = []
        for s, (nome, gradi, luce, _) in zip(self.stanze, righe, strict=True):
            pezzi = [f"{gradi:.1f}°".replace(".", ",")] if gradi is not None else []
            pezzi += {None: [], "muta": ["le luci non rispondono"], True: ["luce accesa"], False: ["luci spente"]}[luce]
            if pezzi:
                out.append(f"{nome}{' (' + s['piano'] + ')' if s['piano'] else ''}: {', '.join(pezzi)}")
        cose = [f"{s}: {t}" if s else t for s, t in self.avvisi.in_corso()]
        cose += [f"{n} non risponde" for n in self.avvisi.muti()]
        return out + (["Fuori posto adesso: " + "; ".join(cose)] if cose else [])

    # ------------------------------------------------------------------ la musica
    def _lettori(self):
        """[(entita', attributi, suona)]: prima chi suona, poi chi e' in pausa; un gruppo conta per uno."""
        p = self.app
        tutti = p.get_state("media_player") or {}
        out, visti = [], set()
        for stato in ("playing", "paused"):
            for e in p.media_players or sorted(tutti):
                s = tutti.get(e) or {}
                at = s.get("attributes") or {}
                gruppo = tuple(at.get("group_members") or [e])
                if s.get("state") == stato and at.get("media_title") and gruppo not in visti and e not in visti:
                    visti |= {gruppo, *gruppo}
                    capo = gruppo[0] if gruppo[0] in tutti else e          # a un gruppo si comanda dal primo
                    out.append((capo, at, stato == "playing"))
        return out

    def _musica(self):
        ll = self._lettori()
        if not ll:
            self._musica_ora = None
            return {"suona": False, "titolo": "", "artista": "", "durata": 0, "volume": 0, "copertina": None}
        e, at, suona = ll[self._altra % len(ll)]
        self._musica_ora = e
        pic = at.get("entity_picture")
        if pic != self._cover:
            self._cover = pic
            self.pezzi.pop("copertina", None)
            if pic:
                threading.Thread(target=self._copertina, args=(pic,), daemon=True).start()
        nomi = [self.app.get_state(x, attribute="friendly_name") or "" for x in at.get("group_members") or [e]]
        nomi = [n for n in nomi if n]
        return {"suona": suona, "titolo": str(at["media_title"]), "artista": str(at.get("media_artist") or ""),
                "durata": int(casa._num(at.get("media_duration")) or 0),
                "volume": round(100 * (casa._num(at.get("volume_level")) or 0)),
                "dove": nomi[0] if len(nomi) == 1 else f"{len(nomi)} stanze" if nomi else "",
                "altre": sum(1 for x in ll if x[2] and x[0] != e),
                "copertina": self.pezzi["copertina"].id if "copertina" in self.pezzi else None}

    def _copertina(self, pic):
        url = pic if pic.startswith("http") else (self.app.ha_url or "") + pic
        try:
            r = requests.get(url, timeout=(3, 8))
            r.raise_for_status()
            img = Image.open(io.BytesIO(r.content)).convert("RGB")
        except Exception as e:
            return self._avviso("copertina", f"copertina non scaricata ({type(e).__name__})")
        if pic == self._cover:                                # intanto il brano puo' essere cambiato
            self._immagine("copertina", foto.quadro(img, *COPERTINA))

    def _radio(self):
        """Le radio per la scheda: del logo basta l'id, l'immagine va a parte."""
        return [{"nome": r["nome"], "url": r["url"], "logo": p.id if (p := self.pezzi.get(f"logo{i}")) else None}
                for i, r in enumerate(self.radio)]

    def _loghi(self):
        """I loghi delle radio, da un indirizzo o da un file. Finche' mancano la scheda scrive il nome."""
        mancano = {i: r["logo"] for i, r in enumerate(self.radio) if r["logo"]}
        while mancano and not self.fermo.is_set():
            for i, dove in list(mancano.items()):
                try:
                    if dove.startswith(("http://", "https://")):
                        r = requests.get(dove, timeout=(3, 8), headers={"User-Agent": "logo-radio/1.0"})
                        r.raise_for_status()
                        dove = io.BytesIO(r.content)
                    with Image.open(dove) as img:
                        self._immagine(f"logo{i}", protocollo.logo_radio(img))
                    del mancano[i]
                except Exception as e:
                    self._avviso("logo", f"logo di {self.radio[i]['nome']} non caricato ({type(e).__name__})")
            self.fermo.wait(600)

    def _immagine(self, uso, img):
        p = self.pezzi[uso] = protocollo.Pezzo(img, uso)
        self.ricalcola()                                      # prima lo stato, che e' piccolo, poi l'immagine
        self._nel_loop(self._a_tutte, "pezzo", p)

    def foto(self, img):
        self._immagine("foto", img if img.size == FOTO else foto.quadro(img, *FOTO))

    def aereo(self, a):
        da, verso = a.get("route") or (None, None)
        if da and verso and a.get("hex") != self._aereo:
            self._aereo = a.get("hex")
            self._nel_loop(self._a_tutte, "json", {"t": "aereo", "da": da[:24], "a": verso[:24]})

    # ================================================================== Alessio parla
    def _nuovo(self):
        self.numero += 1
        return self.numero

    def di(self, testo, kind, voce=True):
        """La frase sulla scheda. Se deve anche parlare prima si prepara l'audio: partono insieme."""
        with self.lucchetto:
            self.turno += 1
            turno = self.turno
        if voce and self._puo_parlare(kind):
            threading.Thread(target=lambda: self._mostra(testo, kind, turno, self._audio(testo)), daemon=True).start()
        else:
            self._mostra(testo, kind, turno)

    def _mostra(self, testo, kind, turno, pcm=None):
        with self.lucchetto:
            if turno != self.turno:                           # intanto ne e' arrivata un'altra
                return
            n = self._nuovo()
            tema = None if kind in ("chat", "say", "reminder") else kind
            self.frase = {"id": n, "testo": testo, "tema": tema, "kind": kind, "nata": time.time()}
            self.pensa = False
            self.ricalcola()
        if pcm and self._puo_parlare(kind):                   # nel frattempo puo' averlo spento
            vale = lambda: not self.muto and bool(self.frase) and self.frase["id"] == n  # noqa: E731
            self.muto = False
            self._nel_loop(self._a_tutte, "suono", n, pcm, vale)

    muto = False                                              # la voce spenta a meta' di una frase

    def _puo_parlare(self, kind):
        """kind None = un avviso urgente: finche' non e' stato visto, parla solo lui."""
        p = self.app
        tocca = kind is None or kind in p.voice_kinds and not self.avvisi.da_vedere()
        return (tocca and self.voce_accesa() and not p._is_night()
                and time.time() >= p.quiet_until and p._listening())

    def _ha(self, metodo, via, **k):
        if not (self.app.ha_url and self.ha_token):
            raise ValueError("mancano ha_url e ha_token")
        k.setdefault("headers", {})["Authorization"] = f"Bearer {self.ha_token}"
        r = getattr(requests, metodo)(self.app.ha_url + via, **k)
        if r.status_code != 200:
            raise ValueError(f"Home Assistant risponde {r.status_code}")
        return r

    def _audio(self, testo):
        """La frase in PCM, fatta dalla sintesi vocale di Home Assistant e convertita da lui; None = resta scritta."""
        p = self.app
        voci, lenta = list(dict.fromkeys([p._voice_choice()[1], *p.voice_fallback])), False
        for nome in voci:
            ultima = nome == voci[-1]
            if not ultima and (lenta or time.time() < self._giu.get(nome, 0)):
                continue                                      # senza rete si va dritti all'ultima, che e' in casa
            motore, lingua, opzioni = p._voice_motore(nome)
            body = {"engine_id": motore, "message": testo, "cache": True,
                    "options": {**opzioni, "preferred_format": "wav", "preferred_sample_rate": 16000,
                                "preferred_sample_channels": 1, "preferred_sample_bytes": 2}}
            if lingua:
                body["language"] = lingua
            pcm = None
            try:
                via = self._ha("post", "/api/tts_get_url", json=body, timeout=15 if ultima else 5).json()["path"]
                pcm = da_wav(self._ha("get", via, timeout=25 if ultima else 12).content)
                if pcm and len(pcm) <= protocollo.MAX_SUONO:
                    return pcm
                raise ValueError("frase troppo lunga" if pcm else "audio non valido")
            except (requests.RequestException, ValueError, KeyError) as e:
                lenta = isinstance(e, requests.Timeout)
                if pcm is None or len(pcm) <= protocollo.MAX_SUONO:
                    self._giu[nome] = time.time() + 600       # per 10 minuti non la si aspetta piu'
                self._avviso(f"voce {nome}", f"voce {nome}: {type(e).__name__} {e if type(e) is ValueError else ''}")
        return None

    def chiedi(self, testo, fai):
        """Una domanda con Si' e No sulla scheda. fai(si) in un thread, una volta sola."""
        with self.lucchetto:
            self.turno += 1                                   # una voce in preparazione non serve piu'
            self.frase, self.pensa = None, False
            self.domanda = {"id": self._nuovo(), "testo": testo, "fai": fai, "nata": time.time()}
            self.ricalcola()

    # ================================================================== quello che fa il dito
    def _lavora(self):
        while (m := self.fatti.get()) is not None and not self.fermo.is_set():
            try:
                self.evento(m)
            except Exception as e:
                self._avviso("evento", f"{m['t']}: {type(e).__name__} {e}")

    def _a_parte(self, fai, *dati):
        def prova():
            try:
                fai(*dati)
            except Exception as e:
                self._avviso(fai.__name__, f"{fai.__name__}: {type(e).__name__} {e}")
        threading.Thread(target=prova, daemon=True).start()

    def evento(self, m):
        p, t = self.app, m["t"]
        if t == "vista":
            with self.lucchetto:
                if self.frase and self.frase["id"] == m["id"]:
                    self.frase = None
                    self.sporca()
                elif self.avvisi.visto(m["id"]):
                    self.sporca()
        elif t == "foglio":
            self._foglio(m)
        elif t == "risposta":
            with self.lucchetto:
                d = self.domanda
                if not d or d["id"] != m["id"]:               # una risposta vecchia non fa niente
                    return
                self.domanda = None
            self.sporca()
            self._a_parte(d["fai"], m["si"])
        elif t == "luce":
            self._a_parte(self.luce, m["stanza"], m["accesa"])
        elif t == "voce":
            self.voce(m["accesa"])
        elif t in ("volume", "musica_va") or t == "tocco" and m["cosa"] == "musica":
            self._tocca_musica(m)
        elif t == "testo" and m["testo"].strip():
            self._a_parte(self.domanda_di, m["testo"])
        elif t == "voce_sentita":
            self._a_parte(self.ascolta, m["pcm"])
        elif t == "disegno" and m["dove"] == "amico":
            p._say_now("Il disegno non può partire: il collegamento con l'altra casa non c'è ancora.", "say")

    def _foglio(self, m):
        """Puntina = mi interessa; strappo = parlane di meno, ma prima si chiede."""
        with self.lucchetto:
            f = self.frase
            if not f or f["id"] != m["id"] or m["gesto"] in f.setdefault("gesti", set()):
                return
            f["gesti"].add(m["gesto"])
        if m["gesto"] == "ricorda":
            self.app._feedback_on(f["kind"], f["testo"], "su")
        elif f["tema"]:
            def fai(si):
                if si:
                    self.app._feedback_on(f["kind"], f["testo"], "giu")
                self.app._say_now("Va bene, ne parlo di meno." if si else "Va bene, continuo.", "chat")
            self.chiedi("Di questo argomento parlo di meno?", fai)

    def luce(self, nome, accesa):
        """Una finestra = tutte le luci della stanza. La scheda cambia solo quando lo dice lo stato vero."""
        p = self.app
        s = next((x for x in self.stanze if x["nome"] == nome), None)
        luci = [e for e in (s or {}).get("luci", []) if e in p.control]
        if not luci or not p._control_on():
            return p._L("SKIP", "free", "chat", "home.action", f"dalla scheda: {nome} non si comanda")
        vive = {e for e, x in self._stati(luci).items() if e in luci and (x or {}).get("state") not in SPENTI}
        if not vive:
            return self._avviso(f"luce {nome}", f"le luci di {nome} non rispondono")
        voluto, fine = "on" if accesa else "off", time.time() + 8
        p.call_service(f"light/turn_{voluto}", entity_id=sorted(vive))
        while True:
            fatte = {e for e in vive if p.get_state(e) == voluto}
            if fatte == vive or time.time() >= fine:
                break
            time.sleep(.2)
        self.ricalcola()
        p._L("ACT" if fatte == vive else "SKIP", "free", "chat", "home.action",
             f"dalla scheda: {nome} {voluto}, {len(fatte)} luci su {len(vive)}")

    def voce(self, accesa):
        """L'altoparlante disegnato: muove l'interruttore della voce di Alessio e niente altro."""
        sw = self.app.voice_switch or ""
        self.muto = not accesa
        if not sw.startswith("input_boolean."):
            return self._avviso("interruttore", "voice_switch manca o non e' un input_boolean: la voce resta spenta")
        self.app.call_service(f"input_boolean/turn_{'on' if accesa else 'off'}", entity_id=sw)
        self.sporca()

    def _tocca_musica(self, m):
        e, p = self._musica_ora, self.app
        if m.get("gesto") == "altra":
            self._altra += 1
        elif not e:
            return
        elif m["t"] == "volume":
            p.call_service("media_player/volume_set", entity_id=e, volume_level=m["valore"] / 100)
        elif m["t"] == "musica_va":
            p.call_service("media_player/media_seek", entity_id=e, seek_position=m["secondi"])
        elif m["gesto"] in ("pausa", "avanti"):
            p.call_service("media_player/" + ("media_play_pause" if m["gesto"] == "pausa" else "media_next_track"),
                           entity_id=e)
        self.sporca()

    # ------------------------------------------------------------------ le domande
    def _pensa(self, si):
        with self.lucchetto:
            self.pensa = si
            self.ricalcola()

    def domanda_di(self, testo):
        """Quello che ha detto la persona, gia' in parole: risponde la stessa chat di sempre."""
        p = self.app
        self._pensa(True)

        def conferma(risposta, ask):
            if ask:
                self.chiedi(risposta, lambda si: p._chat_reply("sì" if si else "no", remote=False))
        try:
            p._chat_reply(testo, remote=False, reply=conferma)
        except Exception:
            self._pensa(False)
            raise

    def _rispondi(self, testo):
        self.app._say_now(testo, "chat")

    def ascolta(self, pcm):
        self._pensa(True)
        if not self.stt:
            return self._rispondi("Ti ho sentito, ma qui non c'è ancora chi capisce le parole.")
        try:
            testo = self.parole(pcm)
        except (requests.RequestException, ValueError, KeyError) as e:
            self._avviso("orecchio", f"{self.stt}: {type(e).__name__} {e if type(e) is ValueError else ''}")
            return self._rispondi("Adesso non riesco a capire le parole: il riconoscimento vocale non risponde.")
        if not testo:
            return self._rispondi(NON_CAPITO)
        self.domanda_di(testo)

    def parole(self, pcm):
        """Le parole, dal riconoscimento vocale di Home Assistant (Whisper o altro). "" = niente."""
        via = f"/api/stt/{self.stt}"
        if not self._lingua:                                  # ognuno scrive l'italiano a modo suo
            lingue = self._ha("get", via, timeout=5).json().get("languages") or []
            self._lingua = next((x for x in lingue if x.lower() in ("it", "it-it", "it_it")), None)
            if not self._lingua:
                raise ValueError("non conosce l'italiano")
        r = self._ha("post", via, data=pcm, timeout=18, headers={
            "X-Speech-Content": f"format=wav; codec=pcm; sample_rate=16000; bit_rate=16; channel=1; "
                                f"language={self._lingua}"}).json()
        return " ".join(str(r.get("text") or "").split())[:300] if r.get("result") == "success" else ""

