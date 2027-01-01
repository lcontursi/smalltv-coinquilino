"""Una casa finta con centinaia di oggetti, e come ridurla a qualcosa che sta in una frase.

Tre livelli. In Home Assistant li darebbero le etichette e "esponi agli assistenti":
  vista      entra nel riassunto e sulla scheda
  richiesta  si legge solo se serve a rispondere, per stanza o per tipo
  mai        diagnostica: non si legge e non si manda a nessuno
Tutto inventato: niente Home Assistant, niente Claude.
"""
import random
import re
from dataclasses import dataclass, field

PIANI = {
    "Piano terra": ["Cucina", "Salotto", "Pranzo", "Ingresso", "Studio", "Bagno ospiti", "Lavanderia", "Dispensa"],
    "Primo piano": ["Camera grande", "Cameretta", "Camera ospiti", "Bagno grande", "Corridoio", "Guardaroba"],
    "Mansarda": ["Palestra", "Sala giochi", "Bagno piccolo", "Soffitta"],
    "Fuori": ["Giardino", "Garage"],
}
STANZE = [s for piano in PIANI.values() for s in piano]
SENZA_LUCI = {"Soffitta"}
SENZA_TERMOMETRO = {"Dispensa", "Guardaroba", "Garage"}
SENZA_FINESTRE = {"Dispensa", "Guardaroba", "Corridoio", "Giardino"}
LUCI = ("Lampadario", "Faretti", "Lampada", "Striscia led", "Specchio")
LIMITE = 6000                                            # caratteri di una lettura, come nella app di oggi
RIEMPITIVO = (                                           # nome, dominio, da, a, classe, unita'
    ("Presa", "switch", 0, 0, "", ""), ("Consumo presa", "sensor", 0, 900, "power", "W"),
    ("Segnale Wi-Fi", "sensor", -85, -40, "signal_strength", "dBm"), ("Batteria", "sensor", 40, 100, "battery", "%"),
    ("Aggiornamento", "update", 0, 0, "firmware", ""))
NOMI = {"light": "luci", "cover": "tapparelle", "window": "finestre", "temperature": "temperature",
        "battery": "batterie", "switch": "prese"}
TIPI = {                                                 # parole di chi chiede -> (dominio, classe)
    r"\bluc[ei]\b|lampad": ("light", None), r"tapparell|serrand": ("cover", None),
    r"finestr|port[ae]\b": ("binary_sensor", "window"), r"temperatur|gradi|caldo|freddo": ("sensor", "temperature"),
    r"batteri": ("sensor", "battery"), r"pres[ae]\b": ("switch", None),
}


@dataclass
class Oggetto:
    nome: str
    dominio: str
    stato: str
    stanza: str | None = None
    classe: str = ""
    unita: str = ""
    livello: str = "mai"
    sistema: str = ""                                    # da quale impianto arriva
    altro: dict = field(default_factory=dict)            # altoparlanti: gruppo, volume, titolo
    prima: str = ""                                      # lo stato prima di un guasto

    def riga(self):
        """Come lo scrive Home Assistant quando si legge la casa."""
        r = f"- names: {self.nome}\n  domain: {self.dominio}\n  state: '{self.stato}'\n"
        r += f"  areas: {self.stanza}\n" if self.stanza else ""
        a = [f"    {k}: {v}\n" for k, v in (("unit_of_measurement", self.unita), ("device_class", self.classe)) if v]
        return r + ("  attributes:\n" + "".join(a) if a else "")


class Casona:
    mappa = PIANI
    giu = frozenset()                                    # i sistemi che non rispondono

    def nomi(self):
        return [s for stanze in self.mappa.values() for s in stanze]

    def __init__(self, quanti=400, seme=7):
        caso = random.Random(seme)
        self.oggetti = o = []
        for i, s in enumerate(STANZE):
            if s not in SENZA_LUCI:
                for luce in LUCI[:caso.randint(1, 5)]:
                    o.append(Oggetto(f"{luce} {s}", "light", "on" if i % 4 == 0 else "off", s, livello="vista"))
            if s not in SENZA_TERMOMETRO:
                gradi = f"{caso.uniform(17.5, 21.8):.1f}" if s != "Giardino" else "9.4"
                o.append(Oggetto(f"Temperatura {s}", "sensor", gradi, s, "temperature", "°C", "vista"))
                o.append(Oggetto(f"Umidità {s}", "sensor", str(caso.randint(42, 63)), s, "humidity", "%", "richiesta"))
            if s not in SENZA_FINESTRE:
                o.append(Oggetto(f"Finestra {s}", "binary_sensor", "on" if s in ("Bagno grande", "Studio") else "off",
                                 s, "window", livello="vista"))
                o.append(Oggetto(f"Tapparella {s}", "cover", "open", s, "shutter", livello="richiesta"))
        self._trova("Lampadario Cucina").stato = "on"
        o.append(Oggetto("Perdita Lavanderia", "binary_sensor", "off", "Lavanderia", "moisture", livello="vista"))
        o.append(Oggetto("Batteria finestra Cameretta", "sensor", "6", "Cameretta", "battery", "%", "vista"))
        self._trova("Temperatura Palestra").stato = "unavailable"
        # il resto e' quello che riempie le case vere: prese e diagnostica, spesso senza una stanza
        n = 0
        while len(o) < quanti:
            n += 1
            s = caso.choice(STANZE) if caso.random() < .7 else None
            nome, dominio, da, a, classe, unita = caso.choice(RIEMPITIVO)
            stato = str(caso.randint(da, a)) if unita else "on" if dominio == "switch" else "off"
            o.append(Oggetto(f"{nome} {n} {s or 'da sistemare'}", dominio, stato, s, classe, unita,
                             "richiesta" if dominio == "switch" else "mai"))

    def _trova(self, nome):
        return next(x for x in self.oggetti if x.nome == nome)

    def _in(self, stanza, dominio, classe=None):
        return [x for x in self.oggetti if x.stanza == stanza and x.livello == "vista" and x.dominio == dominio
                and (classe is None or x.classe == classe)]

    # ---------------------------------------------------------------- una stanza
    def avviso(self, s):
        """La cosa fuori posto piu' importante, in due o tre parole. "" = tutto bene."""
        qui = [x for x in self.oggetti if x.stanza == s and x.livello == "vista"
               and x.sistema not in self.giu]                     # un sistema muto si dice una volta sola
        if any(x.classe == "smoke" and x.stato == "on" for x in qui):
            return "fumo"
        if any(x.classe == "moisture" and x.stato == "on" for x in qui):
            return "perdita d'acqua"
        if any(x.classe == "window" and x.stato == "on" for x in qui):
            return "finestra aperta"
        if any(x.stato == "unavailable" for x in qui):
            return "sensore muto"
        if any(x.classe == "battery" and x.stato != "unavailable" and float(x.stato) < 15 for x in qui):
            return "batteria scarica"
        return ""

    def gradi(self, s):
        for x in self._in(s, "sensor", "temperature"):
            if x.stato != "unavailable":
                return float(x.stato)
        return None

    def luci(self, s):
        """(accese, tutte)"""
        t = self._in(s, "light")
        return sum(x.stato == "on" for x in t), len(t)

    def luce(self, s):
        """True / False, None = niente luci, "muta" = ci sono ma non rispondono."""
        t = self._in(s, "light")
        vive = [x for x in t if x.stato != "unavailable"]
        if any(x.stato == "on" for x in vive):
            return True
        return None if not t else "muta" if not vive or any(x.sistema in self.giu for x in t) else False

    def accendi(self, s, accesa):
        """Una finestra della scheda = tutte le luci della stanza."""
        for x in self._in(s, "light"):
            if x.stato != "unavailable":
                x.stato = "on" if accesa else "off"

    def descrivi(self, s):
        g, (su, tutte), a = self.gradi(s), self.luci(s), self.avviso(s)
        pezzi = [f"{g:.1f}°".replace(".", ",")] if g is not None else []
        if su:
            pezzi.append(f"{su} luci accese su {tutte}" if tutte > 1 else "luce accesa")
        if self.luce(s) == "muta":
            pezzi.append("luci che non rispondono")
        return f"{s}: " + ", ".join(pezzi + ([a] if a else []) or ["niente da dire"])

    # ---------------------------------------------------------------- per la scheda e per Claude
    def stanze(self):
        """[nome, gradi o null, luce (vedi sopra), avviso]"""
        return [[s, self.gradi(s), self.luce(s), self.avviso(s)] for s in self.nomi()]

    def piani(self):
        return [[p, len(s)] for p, s in self.mappa.items()]

    def riassunto(self):
        """Quello che Claude avrebbe sempre davanti: cresce con le stanze, non con gli oggetti."""
        righe = [f"{p}\n" + "\n".join("  " + self.descrivi(s) for s in stanze) for p, stanze in self.mappa.items()]
        fuori = [f"{s} ({a})" for s in self.nomi() if (a := self.avviso(s))]
        return "\n".join(righe) + "\nFuori posto: " + (", ".join(fuori) if fuori else "niente") + "." + (
            f"\nNon risponde: {', '.join(sorted(self.giu))}. Di quegli oggetti non si sa niente." if self.giu else "")

    def leggi(self, stanza=None, dominio=None, classe=None, limite=LIMITE):
        """Una lettura mirata -> (testo, mostrati, trovati). Mai a meta': se non ci sta tutto lo dice."""
        trovati = [x for x in self.oggetti if x.livello in ("vista", "richiesta") and stanza in (None, x.stanza)
                   and dominio in (None, x.dominio) and classe in (None, x.classe)]
        trovati.sort(key=lambda x: x.nome)
        righe, lungo = [], 0
        for x in trovati:
            r = x.riga()
            if lungo + len(r) > limite - 120:                     # il posto per l'avviso
                break
            righe.append(r)
            lungo += len(r)
        testa = "" if len(righe) == len(trovati) else (
            f"ATTENZIONE: mostrati {len(righe)} oggetti su {len(trovati)}. Chiedi per stanza o per tipo.\n")
        return testa + "".join(righe), len(righe), len(trovati)

    def come_oggi(self):
        """La lettura della app di oggi: gli oggetti esposti in ordine di nome, tagliati a 6000 senza dirlo."""
        esposti = sorted((x for x in self.oggetti if x.livello in ("vista", "richiesta")), key=lambda x: x.nome)
        t = "".join(x.riga() for x in esposti)
        return {"caratteri": len(t), "visti": t[:LIMITE].count("- names:"), "esposti": len(esposti)}

    def numeri(self):
        liv = {k: sum(x.livello == k for x in self.oggetti) for k in ("vista", "richiesta", "mai")}
        return {**liv, "tutti": len(self.oggetti), "senza_stanza": sum(x.stanza is None for x in self.oggetti)}

    def rispondi(self, domanda):
        """Al posto di Claude: capisce solo stanza e tipo. -> (frase, lettura) oppure None."""
        d = domanda.lower()
        s = next((x for x in sorted(self.nomi(), key=len, reverse=True) if x.lower() in d), None)
        tipo = next((t for rx, t in TIPI.items() if re.search(rx, d)), None)
        if not s and not tipo:
            if not re.search(r"\bcasa\b|a posto|tutto bene", d):
                return None
            fuori = [f"{x} {a}" for x in self.nomi() if (a := self.avviso(x))]
            coda = (f" e altro in {len(fuori) - 3} stanze." if fuori[4:] else " e altro." if fuori[3:] else ".")
            # basta il riassunto: nessuna lettura
            return ("Da guardare: " + ", ".join(fuori[:3]) + coda if fuori else "Tutto a posto."), None
        testo, visti, trovati = self.leggi(s, *(tipo or (None, None)))
        nota = {"cosa": " · ".join(filter(None, (s, tipo and NOMI[tipo[1] or tipo[0]]))), "visti": visti,
                "trovati": trovati, "caratteri": len(testo), "testo": testo}
        if s:
            return self.descrivi(s) + ".", nota
        if tipo[0] == "light":
            su = [x for x in self.nomi() if self.luci(x)[0]]
            mute = sum(self.luce(x) == "muta" for x in self.nomi())
            coda = f" In {mute} stanze non rispondono." if mute else ""
            return ("Luci accese: " + ", ".join(su) + "." if su else "Non vedo luci accese." if mute
                    else "Luci tutte spente.") + coda, nota
        if tipo[1] == "window":
            su = [x.stanza for x in self.oggetti if x.classe == "window" and x.stato == "on"]
            return ("Finestre aperte: " + ", ".join(su) + "." if su else "Finestre tutte chiuse."), nota
        return f"Ho guardato {visti} oggetti su {trovati}.", nota
