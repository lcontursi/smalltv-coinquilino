"""Il cervello finto: fa la parte della app. Niente Home Assistant, Telegram, cubo o Claude.

Tiene lo stato completo (uno solo, sempre rimandabile da capo) e decide cosa dire. Dati inventati.
"""
import colorsys
import math
import threading
import time
from datetime import date

from PIL import Image, ImageDraw, ImageFilter
from protocollo import Pezzo

SCELTE = {
    "eta": ("ragazzo", "bimbo"),
    "umore": ("allegro", "felice", "stanco", "triste", "sorpreso"),
    "cielo": ("sole", "nuvole", "pioggia", "temporale", "neve"),
    "festa": ("", "natale", "compleanno", "halloween"),
}
SI_NO = ("voce", "suona", "notte_auto")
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
        "breve": "Oggi piove! Plic, plic!",
        "lunga": "Domani c'è il sole! Andiamo fuori? Io porto la palla. Tu porti la merenda.",
        "domanda": "La luce è accesa. Spegniamo?",
        "si": "Click! Buio!", "no": "Ancora luce!",
        "risposta": "Domani sole! Tanto sole!",
        "accendi": "Faccio finta! Click!",
        "tema": "Basta meteo?", "meno": "Va bene! Basta.", "ancora": "Ancora! Ancora!",
        "disegno": "Bello bello! Lo appendo!", "spedito": "Ciao ciao bottiglia!",
    },
}
# un sole e una casa, disegnati col dito da qualcun altro
SALUTO = [[1, 250, 40, 262, 46, 266, 58, 260, 70, 248, 74, 236, 70, 230, 58, 236, 46, 250, 40],
          [1, 250, 18, 250, 28], [1, 285, 58, 275, 58], [1, 210, 58, 221, 58], [1, 250, 98, 250, 86],
          [0, 60, 190, 60, 110, 170, 110, 170, 190, 60, 190], [1, 48, 114, 115, 60, 182, 114],
          [0, 100, 190, 100, 146, 128, 146, 128, 190], [2, 10, 192, 60, 186, 140, 194, 220, 187, 300, 192]]
# le ore: una lettera per il cielo, cosi' lo stato resta piccolo
LETTERE = {"sole": "s", "nuvole": "n", "pioggia": "p", "temporale": "t", "neve": "g"}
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


class Cervello:
    """manda(messaggio) e manda_pezzo(pezzo) li mette il server: arrivano a tutte le schede collegate."""

    def __init__(self, manda=lambda m: None, manda_pezzo=lambda p: None, ritardo=1.6):
        self.manda, self.manda_pezzo, self.ritardo = manda, manda_pezzo, ritardo
        self.lucchetto = threading.RLock()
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
        self.ricordi, self.meno, self.fatti = [], {}, set()
        self.s = {"eta": "ragazzo", "umore": "allegro", "cielo": "pioggia", "festa": "", "voce": False,
                  "suona": False, "notte_auto": True, "ora": None}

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
                          "settimana": [[t, t - 4, s["cielo"]], [15, 7, "sole"], [13, 9, "pioggia"], [10, 6, "pioggia"],
                                        [9, 4, "nuvole"], [11, 3, "sole"], [12, 5, "nuvole"]]},
                "persone": ["Mario", "Anna"],
                "stanze": [list(x) for x in self.stanze],
                "musica": {"suona": s["suona"], "titolo": ("Onda lunga", "Via del Mare")[self._brano % 2],
                           "artista": "I Fanali", "durata": 214, "volume": self.volume,
                           "copertina": self.pezzi["copertina"].id},
                "foto": self.pezzi["foto"].id,
                "bottiglia": self.bottiglia, "domanda": self.attesa, "frase": self.frase, "pensa": self.pensa,
            }

    def aggiorna(self):
        self.manda(self.stato())

    def _nuovo(self):
        self._id += 1
        return self._id

    def di(self, testo, tema=None):
        testo = " ".join(str(testo).split())[:300]
        if not testo:
            return
        with self.lucchetto:
            self.frase, self.pensa = {"id": self._nuovo(), "testo": testo, "tema": tema}, False
        self.aggiorna()

    # ---------------------------------------------------------------- i comandi della pagina
    def comando(self, nome, valore=None):
        """Quello che nella casa vera arriverebbe da solo: meteo, umore, frasi. False = non valido."""
        F = FRASI[self.s["eta"]]
        with self.lucchetto:
            if nome in SCELTE and valore in SCELTE[nome]:
                self.s[nome] = valore
                if nome == "eta":
                    self.frase = self.attesa = None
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
        self.aggiorna()
        return True

    def _luce(self, stanza, accesa):
        with self.lucchetto:
            for x in self.stanze:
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

    # ---------------------------------------------------------------- quello che dice la scheda
    def evento(self, m):
        with self.lucchetto:
            F, t = FRASI[self.s["eta"]], m["t"]
            if t != "vivo":
                self.registro = (self.registro + [{k: v for k, v in m.items() if k not in ("token", "tratti")}])[-12:]
            if t == "vista":
                if self.frase and self.frase["id"] == m["id"]:
                    self.frase = None
                if self.bottiglia and self.bottiglia["id"] == m["id"]:
                    self.bottiglia = None
            elif t == "foglio":
                self._foglio(m, F)
            elif t == "luce":                                         # finta: nessuna luce vera
                k = threading.Timer(self.ritardo / 4, self._luce, [m["stanza"], m["accesa"]])
                k.daemon = True
                k.start()
            elif t == "volume":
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
                if m["testo"].strip():
                    self.pensa = True
                    self.aggiorna()
                    comando = any(p in m["testo"].lower() for p in ("accendi", "spegni"))
                    k = threading.Timer(self.ritardo, self.di, [F["accendi" if comando else "risposta"]])
                    k.daemon = True
                    k.start()
            elif t == "tocco" and m["cosa"] == "musica":              # finto: non comanda nessun lettore
                nuovo = None
                if m["gesto"] == "pausa":
                    self.s["suona"] = not self.s["suona"]
                elif m["gesto"] == "avanti":
                    self._brano += 1
                    tinta = (.95, .5)[self._brano % 2]
                    nuovo = self.pezzi["copertina"] = Pezzo(copertina_finta(tinta=tinta), "copertina")
                self.aggiorna()
                if nuovo:
                    self.manda_pezzo(nuovo)
