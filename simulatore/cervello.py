"""Il cervello finto: fa la parte della app. Niente Home Assistant, Telegram o cubo.

Claude c'e' solo per le indagini, e solo se servi.py riceve una chiave: senza, non esce niente.

Tiene lo stato completo (uno solo, sempre rimandabile da capo) e decide cosa dire. Dati inventati.
"""
import colorsys
import json
import math
import os
import re
import threading
import time
from datetime import date

from casa_vantage import ZONE, CasaVantage
from casona import Casona
from claude_code import ConRiserva, IndagineClaudeCode
from guasti import CASI, CasaGuasta
from indagine import Indagine, NonRiuscita
from mente import comando
from PIL import Image, ImageDraw, ImageFilter
from protocollo import Pezzo, logo_radio

SCELTE = {
    "eta": ("ragazzo", "bimbo"),
    "umore": ("allegro", "felice", "stanco", "triste", "sorpreso"),
    "cielo": ("sole", "nuvole", "pioggia", "temporale", "neve"),
    "festa": ("", "natale", "compleanno", "halloween"),
    "casa": ("piccola", "400", "800", "vantage"),
}
# una scheda con solo internet: niente casa dietro (firmware/freenove/src/alessio/sola.cpp)
SOLA = {"sola": True, "persone": [], "stanze": [], "piani": None, "guasti": [], "fuori": [], "foto": None,
        "musica": {"suona": False, "titolo": "", "artista": "", "durata": 1, "volume": 0}}
SI_NO = ("voce", "suona", "notte_auto", "sola")
FRASI = {
    "ragazzo": {
        "breve": "Oggi prendi l'ombrello: alle quattro piove.",
        "lunga": "Ho guardato le previsioni. Se vuoi fare un giro in bici, fallo domani: c'è il sole fino a sera. "
                 "Poi torna la pioggia, e fa anche freddo. Io la bici la preparerei stasera.",
        "domanda": "In salotto non c'è nessuno. Spengo la luce?",
        "si": "Fatto: luce del salotto spenta.", "no": "Va bene, la lascio accesa.",
        "risposta": "Ci ho pensato: domani è la giornata migliore, 15 gradi e sole.",
        "accendi": "Per finta sì: qui non comando niente di vero.",
        "tema": "Il meteo: ne parlo di meno?", "meno": "Va bene, ne parlo di meno.", "ancora": "Allora continuo.",
        "disegno": "Bello! Lo appendo in terrazza.", "spedito": "La bottiglia è partita!",
    },
    "bimbo": {
        "breve": "Oggi piove. Serve l'ombrello.",
        "lunga": "Domani c'è il sole. Si può andare fuori. Poi torna la pioggia, e fa anche freddo.",
        "domanda": "La luce è accesa. Spegniamo?",
        "si": "Fatto. Luce spenta.", "no": "Va bene, resta accesa.",
        "risposta": "Domani c'è il sole.",
        "accendi": "Qui è tutto per finta.",
        "tema": "Meno meteo?", "meno": "Va bene, di meno.", "ancora": "Allora continuo.",
        "disegno": "Bello. Lo appendo.", "spedito": "La bottiglia è partita.",
    },
}
# un sole e una casa, disegnati col dito da qualcun altro
SALUTO = [[1, 250, 40, 262, 46, 266, 58, 260, 70, 248, 74, 236, 70, 230, 58, 236, 46, 250, 40],
          [1, 250, 18, 250, 28], [1, 285, 58, 275, 58], [1, 210, 58, 221, 58], [1, 250, 98, 250, 86],
          [0, 60, 190, 60, 110, 170, 110, 170, 190, 60, 190], [1, 48, 114, 115, 60, 182, 114],
          [0, 100, 190, 100, 146, 128, 146, 128, 190], [2, 10, 192, 60, 186, 140, 194, 220, 187, 300, 192]]
# le ore: una lettera per il cielo, cosi' lo stato resta piccolo
LETTERE = {"sole": "s", "nuvole": "n", "pioggia": "p", "temporale": "t", "neve": "g"}
ACQUA = {"sole": 5, "nuvole": 25, "pioggia": 80, "temporale": 90, "neve": 75}
TEMPERATURE = {"sole": 19, "nuvole": 14, "pioggia": 12, "temporale": 11, "neve": 0}


def foto_finta(largo=300, alto=214, tinta=.55):
    """Un paesaggio inventato, al posto della foto di famiglia."""
    img = Image.new("RGB", (largo, alto))
    d = ImageDraw.Draw(img)
    col = lambda h, s, v: tuple(int(c * 255) for c in colorsys.hsv_to_rgb(h % 1, s, v))  # noqa: E731
    for y in range(alto):
        d.line([0, y, largo, y], fill=col(tinta + .06 * y / alto, .55 - .4 * y / alto, .98))
    d.ellipse([largo * .68, alto * .12, largo * .82, alto * .12 + largo * .14], fill=(255, 236, 170))
    for i, (h, v) in enumerate(((.38, .78), (.34, .62), (.3, .46))):
        y = alto * (.52 + i * .14)
        d.polygon([(0, alto), (0, y)] + [(x, y - 18 * ((x // 50 + i) % 2) - 9 * i) for x in range(0, largo + 50, 50)]
                  + [(largo, alto)], fill=col(h, .5, v))
    return img.filter(ImageFilter.GaussianBlur(.8))


def leggi_loghi(radio, cartella):
    """I loghi veri non stanno nel progetto: si leggono da una cartella, col nome della radio (virginradio.png)."""
    fuori = {}
    for i, r in enumerate(radio):
        f = os.path.join(cartella, r["nome"].lower().replace(" ", "") + ".png")
        if os.path.exists(f):
            with Image.open(f) as img:
                fuori[f"logo{i}"] = Pezzo(logo_radio(img), f"logo{i}")
    return fuori


def copertina_finta(lato=132, tinta=.95):
    img = Image.new("RGB", (lato, lato), tuple(int(c * 255) for c in colorsys.hsv_to_rgb(tinta, .7, .45)))
    d = ImageDraw.Draw(img)
    for i in range(6):
        r = lato * (.48 - i * .075)
        c = tuple(int(q * 255) for q in colorsys.hsv_to_rgb((tinta + i * .07) % 1, .65, .55 + i * .08))
        d.ellipse([lato / 2 - r, lato / 2 - r, lato / 2 + r, lato / 2 + r], fill=c)
    return img


def ore_finte(cielo, gradi):
    """48 ore dalla mezzanotte di oggi: temperatura a onda, e il tempo che cambia ogni 4 ore."""
    giro = [cielo, cielo, "nuvole", "sole", "sole", "nuvole"]
    return {"gradi": [round(gradi - 3 * math.cos((h - 3) / 24 * 2 * math.pi)) for h in range(48)],
            "cielo": "".join(LETTERE[giro[h // 4 % 6]] for h in range(48))}


NON_CAPITO = "Non ho capito le parole. Me lo ripeti?"
# "perche' la luce non si accende", "controlla il log": qui non basta leggere uno stato
DA_INDAGARE = re.compile(r"\bperch[eéè]'?(?!\w)|\bcome mai\b|\bcontroll[ai]|\bindag|\bil log\b"
                         r"|\banalizz|\b(?:ci sono|qualche|c'è (?:un|qualche)) problem|\bnon funziona", re.I)
ORDINE = re.compile(r"^\W*(?:alessio\W+)?(?:per favore\W+)?(?:mi )?"
                    r"(?:accend|spegn|apr|chiud|alz|abbass|mett|riavvi)", re.I)
NIENTE_CHIAVE = "Per indagare mi serve la chiave di Claude, e qui non c'è."
RIPRENDE = 600                                           # secondi: una domanda dopo continua la stessa indagine
SENTITO = "Ti ho sentito bene, ma nel simulatore non so ancora capire le parole."


class Cervello:
    """manda(messaggio) e manda_pezzo(pezzo) li mette il server: arrivano a tutte le schede collegate.

    parla(testo, eta) da' la frase in PCM, o None; manda_suono(id, pcm, vale) la manda a chi ha l'altoparlante.
    """

    def __init__(self, manda=lambda m: None, manda_pezzo=lambda p: None, ritardo=1.6, parla=None,
                 manda_suono=lambda n, pcm, vale: None, capisci=None):
        # capisci(pcm) da' le parole, o None; poi l'ultima voce sentita, e che cosa se n'e' capito
        self.capisci, self.ascolto, self.capito = capisci, None, None
        self.parla, self.manda_suono, self._turno = parla, manda_suono, 0
        self.manda, self.manda_pezzo, self.ritardo = manda, manda_pezzo, ritardo
        self.lucchetto = threading.RLock()
        self.radio = [{"nome": "Virgin Radio", "url": "http://icy.unitedradio.it/Virgin.mp3"},
                      {"nome": "Radio24", "url": "http://shoutcast.radio24.it:8000/;"}]
        self.registro = []                               # cosa ha fatto la scheda: si vede nella pagina
        self._foto = 0
        self._brano = 0
        self._tinte = (.55, .05, .78)
        self.pezzi = {"foto": Pezzo(foto_finta(tinta=self._tinte[0]), "foto"),
                      "copertina": Pezzo(copertina_finta(), "copertina")}
        self._id = int(time.time())                      # dopo un riavvio gli id non devono ripetersi
        self.attesa = None                               # la domanda aperta: {"id", "testo"}
        self.frase = None                                # l'ultima frase non ancora letta
        self.pensa = False
        self.bottiglia = None                            # il disegno arrivato dall'altra casa
        self.volume = 40
        self.stanze = [["Cucina", 20.4, True], ["Salotto", 19.8, True], ["Studio", 21.1, False],
                       ["Camera", 18.2, False], ["Bagno", 20.0, False], ["Ingresso", 17.6, True]]
        self.casona = None                               # la casa grande: {"casa": "400"} o "800" oggetti
        self.lettura = None                              # l'ultima lettura mirata, per il riquadro della pagina
        # chiedi(richiesta) porta una domanda a Claude: lo mette servi.py se c'e' una chiave
        self.chiedi, self.caso, self.indagine, self.esito = None, None, None, None
        self.claude_code = False                         # servi.py --claude-code: prima lui, chiedi e' la riserva
        self.appunti = None                              # servi.py --appunti: quello che chi abita qui gli ha detto
        self.file = None                                 # servi.py --ricorda
        self.vera, self.usa_vera = None, False           # servi.py --casa-vera: le sue letture, e se usarle
        self._indaga_ora, self._finita = False, 0.
        self.ricordi, self.meno, self.fatti = [], {}, set()
        self.avviso, self.aperto = None, False           # il cartello urgente; il cancello rimasto aperto
        self.s = {"eta": "ragazzo", "umore": "allegro", "cielo": "pioggia", "festa": "", "voce": False,
                  "suona": False, "sola": False, "notte_auto": True, "ora": None, "casa": "piccola"}

    # ---------------------------------------------------------------- le scelte, da un riavvio all'altro
    def riprendi(self, file):
        """Rimette voce, eta' e casa com'erano, e da qui in poi le segna: come l'interruttore in Home Assistant."""
        try:
            with open(file, encoding="utf-8") as f:
                prima = dict(json.load(f))
        except (OSError, ValueError, TypeError):
            prima = {}
        for nome in ("eta", "casa", "voce", "vera"):     # la casa prima di vera: cambiarla la spegne
            if nome in prima:
                self.comando(nome, prima[nome])
        self.file = file

    def _segna(self):
        if self.file:
            s = self.s
            try:
                with open(self.file, "w", encoding="utf-8") as f:
                    json.dump({"eta": s["eta"], "casa": s["casa"], "voce": s["voce"], "vera": self.usa_vera}, f)
            except OSError:
                pass                                     # si perde solo il ricordo: la scheda va avanti

    # ---------------------------------------------------------------- lo stato completo
    def stato(self):
        with self.lucchetto:
            s, t = self.s, TEMPERATURE[self.s["cielo"]]
            return {
                "t": "stato", "ora": s["ora"], "eta": s["eta"], "umore": s["umore"], "festa": s["festa"],
                "voce": s["voce"] is True,                # solo se l'interruttore e' acceso davvero
                # le ore, non un si'/no: cosi' la scheda si addormenta anche senza rete
                "notte": [23 * 60, 7 * 60] if s["notte_auto"] else None,
                "meteo": {"dal": date.today().isoformat(), "cielo": s["cielo"], "gradi": t,
                          "ore": ore_finte(s["cielo"], t),
                          "settimana": [[t, t - 4, s["cielo"], ACQUA[s["cielo"]], 22, 437, 995],
                                        [15, 7, "sole", 5, 12, 437, 996],
                                        [13, 9, "pioggia", 85, 34, 437, 997], [10, 6, "pioggia", 70, 48, 437, 998],
                                        [9, 4, "nuvole", 25, 18, 437, 999], [11, 3, "sole", 0, 9, 437, 1000],
                                        [12, 5, "nuvole", 30, 15, 437, 1001]]},
                "persone": ["Mario", "Anna"],
                "stanze": self.casona.stanze() if self.casona else [list(x) for x in self.stanze],
                "piani": self.casona.piani() if self.casona else None,
                "guasti": sorted(self.casona.giu) if self.casona else [],
                "fuori": ["Cancello da chiudere"] if self.aperto else [], "avviso": self.avviso,
                "musica": {**self._musica(), "copertina": self.pezzi["copertina"].id},
                "foto": self.pezzi["foto"].id,
                "radio": [{**r, "logo": p.id if (p := self.pezzi.get(f"logo{i}")) else None}
                          for i, r in enumerate(self.radio)],
                "bottiglia": self.bottiglia, "domanda": self.attesa, "frase": self.frase, "pensa": self.pensa,
                **(SOLA if s["sola"] else {}),
            }

    def aggiorna(self):
        with self.lucchetto:                             # uno stato vecchio non deve arrivare dopo uno nuovo
            self.manda(self.stato())

    def _nuovo(self):
        self._id += 1
        return self._id

    def di(self, testo, tema=None):
        testo = " ".join(str(testo).split())[:300]
        if not testo:
            return
        with self.lucchetto:
            self._turno += 1
            dopo = (testo, tema, self._turno)
            voce, eta = self.parla and self.s["voce"] is True, self.s["eta"]
        if voce:                                         # prima si prepara la voce, poi foglio e voce insieme
            threading.Thread(target=lambda: self._mostra(*dopo, self.parla(testo, eta)), daemon=True).start()
        else:
            self._mostra(*dopo)

    def _mostra(self, testo, tema, turno, pcm=None):
        with self.lucchetto:
            if turno != self._turno:                     # intanto ne e' arrivata un'altra
                return
            n = self._nuovo()
            self.frase, self.pensa = {"id": n, "testo": testo, "tema": tema}, False
            self.aggiorna()
        if pcm:
            self.manda_suono(n, pcm, lambda: self.s["voce"] is True and bool(self.frase) and self.frase["id"] == n)

    # ---------------------------------------------------------------- i comandi della pagina
    def comando(self, nome, valore=None):
        """Quello che nella casa vera arriverebbe da solo: meteo, umore, frasi. False = non valido."""
        F = FRASI[self.s["eta"]]
        with self.lucchetto:
            if nome == "vera":
                if not self.vera or not isinstance(valore, bool):
                    return False
                self.usa_vera, self.indagine, self.esito = valore, None, None
            elif nome in SCELTE and valore in SCELTE[nome]:
                self.s[nome] = valore
                if nome == "eta":
                    self.frase = self.attesa = None
                elif nome == "casa":
                    self.casona = (None if valore == "piccola" else CasaVantage() if valore == "vantage"
                                   else Casona(int(valore)))
                    self.lettura = self.caso = self.indagine = self.esito = None
                    self.usa_vera = False
            elif nome == "caso" and (valore is None or valore in CASI):       # un guasto messo apposta
                if not isinstance(self.casona, CasaVantage):
                    return False
                self.casona, self.caso = CasaVantage(), valore
                self.fonte = CasaGuasta(valore, self.casona)
                self.indagine = self.esito = self.lettura = None
                self.usa_vera = False
            elif nome in ("guasto", "zone") or nome == "suona" and isinstance(self.casona, CasaVantage):
                if not isinstance(self.casona, CasaVantage):
                    return False                                      # solo la casa a tre livelli
                if nome == "zone":
                    return valore in ZONE and self._suono_di_casa(lambda c: c.zone(valore))
                if not isinstance(valore, bool):
                    return False
                if nome == "suona":
                    return self._suono_di_casa(lambda c: c.suona(valore))
                self.casona.stacca("Vantage", valore)
            elif nome in SI_NO and isinstance(valore, bool):
                self.s[nome] = valore
            elif nome == "ora" and (valore is None or type(valore) is int and 0 <= valore < 1440):
                self.s["ora"] = valore
            elif nome == "di" and valore in ("breve", "lunga"):
                self.di(F[valore], "meteo")
                return True
            elif nome == "frase" and isinstance(valore, str) and valore.strip():
                self.di(valore)
                return True
            elif nome == "domanda":
                self.attesa = {"id": self._nuovo(), "testo": F["domanda"]}
            elif nome == "avviso" and valore in ("gas", "fine", "cancello"):
                self._avvisa(valore)
                return True
            elif nome == "bottiglia":
                self.bottiglia = {"id": self._nuovo(), "da": "Anna", "testo": "Ciao!", "tratti": SALUTO}
            elif nome == "aereo":
                self.manda({"t": "aereo", "da": "Atene", "a": "Roma"})
                return True
            elif nome == "foto":
                self._foto += 1
                self.pezzi["foto"] = Pezzo(foto_finta(tinta=self._tinte[self._foto % 3]), "foto")
                self.aggiorna()                          # prima lo stato, che e' piccolo, poi l'immagine
                self.manda_pezzo(self.pezzi["foto"])
                return True
            else:
                return False
            self._segna()
        self.aggiorna()
        return True

    def _avvisa(self, cosa):
        """gas = il cartello davanti a tutto, fine = e' passato, cancello = una frase e una riga nel riassunto."""
        a = self.avviso
        if cosa == "cancello":
            self.aperto = not self.aperto
            return self.di("Cancello da chiudere: è così da 10 minuti.", "casa") if self.aperto else self.aggiorna()
        if cosa == "gas":
            self.avviso = {"id": self._nuovo(), "titolo": "Allarme gas", "dove": "Cucina", "visto": False}
            if self.parla and self.s["voce"] is True:
                threading.Thread(target=self._voce_avviso, args=(self.avviso["id"], self.s["eta"]), daemon=True).start()
        elif a:                                          # non visto: resta, ma dice che e' finito
            self.avviso = None if a["visto"] else {**a, "dove": f"Cucina, finito alle {time.strftime('%H:%M')}"}
        self.aggiorna()

    def _voce_avviso(self, n, eta):
        pcm = self.parla("Attenzione. Allarme gas: cucina.", eta)
        if pcm:
            self.manda_suono(n, pcm, lambda: self.s["voce"] is True and bool(self.avviso) and self.avviso["id"] == n)

    def letto(self):
        """Il riquadro "Cosa riceve Claude" della pagina. Non va alla scheda."""
        with self.lucchetto:
            c = self.casona
            sempre = {"casa": self.s["casa"], "capito": self.capito, "caso": self.caso, "esito": self.esito,
                      "vera": self.usa_vera if self.vera else None}
            return sempre if not c else {
                **sempre,
                "numeri": c.numeri(), "oggi": c.come_oggi(), "riassunto": c.riassunto(),
                "lettura": self.lettura, "stato": len(json.dumps(self.stato(), ensure_ascii=False).encode())}

    def _musica(self):
        if isinstance(self.casona, CasaVantage):
            return self.casona.musica()
        return {"suona": self.s["suona"], "titolo": ("Onda lunga", "Via del Mare")[self._brano % 2],
                "artista": "I Fanali", "durata": 214, "volume": self.volume}

    def _copertina(self, tinta):
        nuova = self.pezzi["copertina"] = Pezzo(copertina_finta(tinta=tinta), "copertina")
        return nuova

    def _suono_di_casa(self, fai):
        """Cambia la musica della casa a piu' stanze; la copertina si manda solo se la musica mostrata e' un'altra."""
        c = self.casona
        prima = c.musica()["titolo"]
        fai(c)
        nuova = self._copertina(c.scelto().altro["tinta"]) if c.musica()["titolo"] != prima else None
        self.aggiorna()
        if nuova:
            self.manda_pezzo(nuova)
        return True

    def _luce(self, stanza, accesa):
        with self.lucchetto:
            if self.casona:
                self.casona.accendi(stanza, accesa)
            for x in [] if self.casona else self.stanze:
                if x[0] == stanza:                                    # solo le stanze che ci sono
                    x[2] = accesa
        self.aggiorna()

    def _foglio(self, m, F):
        """Puntina = ricordalo; strappo = ne parlo di meno, ma prima si chiede. Ripetuto non fa niente."""
        f = self.frase
        if not f or f["id"] != m["id"] or (m["id"], m["gesto"]) in self.fatti:
            return
        self.fatti.add((m["id"], m["gesto"]))
        if m["gesto"] == "ricorda":
            self.ricordi.append(f["testo"])
        elif f["tema"]:
            self.attesa = {"id": self._nuovo(), "testo": F["tema"], "tema": f["tema"]}
            self.aggiorna()

    def _memoria(self, che, testo):
        """«Ricordati che...» e «dimentica...»: lo scrive il programma, con le parole di chi parla."""
        if che == "ricorda":
            self.di("Me lo sono segnato." if self.appunti.ricorda(testo) else "Questo lo sapevo già.")
        else:
            r = self.appunti.dimentica(testo)
            self.di("Va bene, l'ho tolto dagli appunti." if isinstance(r, str) else
                    f"Ne ho {r} che somigliano. Dimmelo più preciso." if r else "Non ce l'ho tra gli appunti.")
        self.indagine = None                             # la prossima domanda parte dagli appunti nuovi

    def _indaga(self, domanda):
        """Una domanda da capire leggendo la casa finta: dura mezzo minuto, e intanto la scheda resta viva."""
        if not self.chiedi and not self.claude_code:
            return self.di(NIENTE_CHIAVE)
        self.pensa = True                                # "Ci penso", finche' non c'e' la risposta
        self.aggiorna()
        if self._indaga_ora:                             # una alla volta: questa si lascia cadere
            return
        if not self.indagine or time.monotonic() - self._finita > RIPRENDE:
            if not self.caso and not self.usa_vera:      # nessun guasto scelto: la casa com'e' adesso
                self.fonte = CasaGuasta(None, self.casona)
            casa, vera = (None, self.vera) if self.usa_vera else (self.fonte, None)
            self.indagine = self.chiedi and Indagine(casa, self.chiedi, appunti=self.appunti, strumenti=vera)
            if self.claude_code:
                prima = IndagineClaudeCode(casa, appunti=self.appunti, strumenti=vera)
                self.indagine = ConRiserva(prima, self.indagine)
        self._indaga_ora, i = True, self.indagine
        da_chiudere = self.vera if self.usa_vera else None

        def lavora():
            try:
                e = i.chiedi(domanda)
            except NonRiuscita as x:
                e = {"breve": "Non sono riuscito a capirlo.", "resoconto": str(x), "letture": [], "giri": 0,
                     "costo": i.costo, "secondi": 0}
            except Exception as x:                       # un errore nostro: si dice, e la scheda non resta appesa
                e = {"breve": "Mi sono inceppato mentre guardavo.", "resoconto": type(x).__name__, "letture": [],
                     "giri": 0, "costo": i.costo, "secondi": 0}
            if da_chiudere:
                da_chiudere.chiudi()                     # si riapre da sola alla prossima domanda
            with self.lucchetto:
                self._indaga_ora, self._finita = False, time.monotonic()
                if i is not self.indagine:               # intanto la casa e' cambiata: non vale piu'
                    return
                self.esito = {"domanda": domanda, **e}
            self.di(e["breve"])
        threading.Thread(target=lavora, daemon=True).start()

    def ascoltato(self, pcm):
        """Il microfono della scheda. La voce resta qui in memoria, l'ultima sola: mai su disco, mai in rete."""
        with self.lucchetto:
            self.ascolto, self.capito, self.pensa = pcm, None, True
            self.registro = (self.registro + [{"t": "parlato", "secondi": round(len(pcm) / 32000, 1)}])[-12:]
            self.aggiorna()

        def capito():
            testo = self.capisci and self.capisci(pcm)
            if self.capisci:
                self.capito = testo or "niente"
            if testo:
                self.evento({"t": "testo", "testo": testo[:300]})
            else:
                self.di(NON_CAPITO if self.capisci else SENTITO)
        k = threading.Timer(0 if self.capisci else self.ritardo, capito)
        k.daemon = True
        k.start()

    # ---------------------------------------------------------------- quello che dice la scheda
    def evento(self, m):
        with self.lucchetto:
            F, t = FRASI[self.s["eta"]], m["t"]
            if t != "vivo":
                self.registro = (self.registro + [{k: v for k, v in m.items() if k not in ("token", "tratti")}])[-12:]
            if t == "vista":
                if self.frase and self.frase["id"] == m["id"]:
                    self.frase = None
                if self.avviso and self.avviso["id"] == m["id"]:
                    passato = "finito" in self.avviso["dove"]
                    self.avviso = None if passato else {**self.avviso, "visto": True}
                    self.aggiorna()
                if self.bottiglia and self.bottiglia["id"] == m["id"]:
                    self.bottiglia = None
            elif t == "foglio":
                self._foglio(m, F)
            elif t == "luce":                                         # finta: nessuna luce vera
                k = threading.Timer(self.ritardo / 4, self._luce, [m["stanza"], m["accesa"]])
                k.daemon = True
                k.start()
            elif t == "voce":                                         # nella casa vera: l'interruttore della voce
                self.s["voce"] = m["accesa"]
                self._segna()
                self.aggiorna()
            elif t == "volume":
                if isinstance(self.casona, CasaVantage):
                    self.casona.volume(m["valore"])
                self.volume = m["valore"]
                self.aggiorna()
            elif t == "disegno":
                self.di(F["spedito" if m["dove"] == "amico" else "disegno"])
            elif t == "risposta":
                if self.attesa and self.attesa["id"] == m["id"]:      # una risposta vecchia non fa niente
                    tema, self.attesa = self.attesa.get("tema"), None
                    if tema and m["si"]:
                        self.meno[tema] = self.meno.get(tema, 0) + 1
                    self.di(F[("meno" if m["si"] else "ancora") if tema else "si" if m["si"] else "no"])
            elif t == "testo":
                if self.appunti and (c := comando(m["testo"])) and c[0] in ("ricorda", "dimentica"):
                    self._memoria(*c)
                elif self.usa_vera and m["testo"].strip():            # mai una risposta finta su una casa vera
                    if ORDINE.search(m["testo"]):
                        self.di("La casa vera posso solo leggerla.")
                    else:
                        self._indaga(m["testo"].strip())
                elif isinstance(self.casona, CasaVantage) and DA_INDAGARE.search(m["testo"]):
                    self._indaga(m["testo"].strip())
                elif m["testo"].strip():
                    self.pensa = True
                    self.aggiorna()
                    ordine = any(p in m["testo"].lower() for p in ("accendi", "spegni"))
                    frase, casa = F["accendi" if ordine else "risposta"], self.casona and not ordine
                    if casa and (r := self.casona.rispondi(m["testo"])):
                        frase, self.lettura = r
                    k = threading.Timer(self.ritardo, self.di, [frase])
                    k.daemon = True
                    k.start()
            elif t == "tocco" and m["cosa"] == "musica" and isinstance(self.casona, CasaVantage):
                g = m["gesto"]
                fai = {"pausa": lambda c: c.suona(not c.musica()["suona"]), "altra": CasaVantage.altra,
                       "avanti": CasaVantage.avanti}.get(g)
                if fai:
                    self._suono_di_casa(fai)
            elif t == "tocco" and m["cosa"] == "musica":              # finto: non comanda nessun lettore
                nuovo = None
                if m["gesto"] == "pausa":
                    self.s["suona"] = not self.s["suona"]
                elif m["gesto"] == "avanti":
                    self._brano += 1
                    nuovo = self._copertina((.95, .5)[self._brano % 2])
                self.aggiorna()
                if nuovo:
                    self.manda_pezzo(nuovo)
