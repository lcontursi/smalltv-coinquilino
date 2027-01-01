"""Una casa finta su tre livelli: un impianto Vantage, componenti piu' recenti, sensori ovunque, musica in piu' stanze.

Gli oggetti Vantage sono fatti come li crea davvero l'integrazione (github.com/loopj/home-assistant-vantage, letta il
01/01/2027):
  - i contatti (finestre, porte, movimento) arrivano senza tipo: dal solo oggetto non si sa che cosa sono;
  - i gruppi di luci sono luci in piu': contandoli si conta due volte;
  - termostato e sonda sono due oggetti, e spesso nella stanza c'e' anche un sensore nuovo;
  - tasti e scene non sono oggetti; le variabili ci sono ma nascoste;
  - se cade il collegamento con la centralina, tutti i suoi oggetti diventano muti insieme.
Stanze, quantita' e nomi sono inventati: nessuna casa vera.
"""
import random
import re
from statistics import median

from casona import LIMITE, Casona, Oggetto

MAPPA = {
    "Seminterrato": ["Taverna", "Cantina", "Lavanderia", "Palestra", "Sala cinema", "Garage", "Locale tecnico"],
    "Piano terra": ["Ingresso", "Soggiorno", "Sala da pranzo", "Cucina", "Studio", "Bagno ospiti", "Portico"],
    "Primo piano": ["Camera grande", "Guardaroba", "Bagno grande", "Cameretta", "Camera ospiti", "Bagno piccolo",
                    "Corridoio"],
    "Fuori": ["Giardino", "Piscina", "Vialetto"],
}
FUORI = set(MAPPA["Fuori"]) | {"Portico"}
SENZA_CLIMA = FUORI | {"Cantina", "Garage", "Locale tecnico", "Guardaroba", "Corridoio"}
ALTOPARLANTI = ("Soggiorno", "Cucina", "Sala da pranzo", "Studio", "Taverna", "Palestra", "Camera grande",
                "Bagno grande", "Portico", "Piscina")
RIEMPITIVO = (("Consumo", "sensor", "W"), ("Presa", "switch", ""), ("Aggiornamento", "update", ""))
LUCI = ("Lampadario", "Faretti", "Applique", "Segnapasso")
SEGUE = (("Acqua alta", "I Fanali", .6), ("Ultimo treno", "Le Rincorse", .12))      # i brani dopo, per il tasto avanti
QUI = "Soggiorno"                                        # dove sta la scheda: conta la musica che si sente qui
# capo, altre stanze, titolo, artista, tinta della copertina; il primo e' l'ultimo partito
ZONE = {
    "una": [("Studio", (), "Onda lunga", "I Fanali", .95)],
    "gruppo": [("Cucina", ("Soggiorno", "Sala da pranzo"), "Via del Mare", "I Fanali", .5)],
    "due": [("Taverna", ("Palestra",), "Passo svelto", "Le Rincorse", .08),
            ("Cucina", ("Soggiorno",), "Via del Mare", "I Fanali", .5)],
    "tutta": [("Soggiorno", tuple(s for s in ALTOPARLANTI if s != "Soggiorno"), "Casa piena", "Gli Ospiti", .7)],
}


class CasaVantage(Casona):
    mappa = MAPPA

    def __init__(self, quanti=720, seme=11):
        caso = random.Random(seme)
        self.oggetti, self.giu, self.mostra = [], set(), None
        n = 0
        for i, s in enumerate(self.nomi()):
            def v(nome, dominio, stato, classe="", unita="", livello="mai", s=s):
                self.oggetti.append(Oggetto(nome, dominio, stato, s, classe, unita, livello, "Vantage"))

            def nuovo(nome, dominio, stato, classe="", unita="", livello="mai", sistema="Zigbee", s=s):
                self.oggetti.append(Oggetto(nome, dominio, stato, s, classe, unita, livello, sistema))
            su = "on" if i % 5 == 0 else "off"
            for luce in LUCI[:caso.randint(2, 4)]:
                v(f"{luce} {s}", "light", su, livello="vista")
            v(f"Tutte le luci {s}", "light", su, livello="doppione")          # il gruppo della centralina
            if s not in FUORI and s != "Garage":
                v(f"Tenda {s}", "cover", "open", "blind", livello="richiesta")
            for cosa in ("Contatto", "Contatto soffitto"):         # finestra o movimento? non lo dice
                n += 1
                v(f"{cosa} {n} {s}", "binary_sensor", caso.choice(("on", "off")), livello="ignoto")
            gradi = caso.uniform(18.6, 21.4) if s not in FUORI else 8.2
            if s not in SENZA_CLIMA:
                v(f"Termostato {s}", "climate", "heat", livello="richiesta")
                v(f"Sonda {s}", "sensor", f"{gradi + .4:.1f}", "temperature", "°C", "vista")
            for k in range(caso.randint(2, 4)):
                v(f"Variabile {i}{k} {s}", "number", str(caso.randint(0, 9)))
            nuovo(f"Temperatura {s}", "sensor", f"{gradi:.1f}", "temperature", "°C", "vista")
            nuovo(f"Umidità {s}", "sensor", str(caso.randint(40, 64)), "humidity", "%", "richiesta")
            nuovo(f"Presenza {s}", "binary_sensor", "on" if s in ("Cucina", "Studio") else "off", "occupancy",
                  livello="richiesta")
            nuovo(f"Batteria sensore {s}", "sensor", "7" if s == "Camera ospiti" else str(caso.randint(40, 100)),
                  "battery", "%", "vista")
            nuovo(f"Segnale sensore {s}", "sensor", str(caso.randint(30, 200)), "", "lqi")
            if s not in FUORI and s not in ("Corridoio", "Guardaroba", "Locale tecnico"):
                nuovo(f"Finestra {s}", "binary_sensor", "on" if s == "Bagno grande" else "off", "window",
                      livello="vista")
        for cosa, classe, dove in (
                ("Acqua", "moisture", ("Lavanderia", "Cucina", "Bagno grande", "Bagno ospiti", "Bagno piccolo",
                                       "Locale tecnico")),
                ("Fumo", "smoke", ("Cucina", "Garage", "Locale tecnico"))):
            for s in dove:
                self.oggetti.append(Oggetto(f"{cosa} {s}", "binary_sensor", "off", s, classe, livello="vista",
                                            sistema="Zigbee"))
        for s in ("Soggiorno", "Camera grande", "Cameretta"):
            self.oggetti.append(Oggetto(f"Lampada {s}", "light", "off", s, livello="vista", sistema="Lampade Wi-Fi"))
        for s in ("Ingresso", "Vialetto", "Garage"):                # mai: chi entra e chi esce resta in casa
            self.oggetti.append(Oggetto(f"Telecamera {s}", "camera", "idle", s, sistema="Sicurezza"))
            self.oggetti.append(Oggetto(f"Serratura {s}", "lock", "locked", s, sistema="Sicurezza"))
        for s in ALTOPARLANTI:
            x = Oggetto(f"Altoparlante {s}", "media_player", "idle", s, livello="richiesta", sistema="Musica")
            x.altro = {"volume": 30 + len(s), "membri": [s]}
            self.oggetti.append(x)
        k = 0
        while len(self.oggetti) < quanti:
            k += 1
            s = caso.choice(self.nomi()) if caso.random() < .75 else None
            nome, dominio, unita = caso.choice(RIEMPITIVO)
            self.oggetti.append(Oggetto(f"{nome} {k} {s or 'da sistemare'}", dominio,
                                        str(caso.randint(0, 900)) if unita else "off", s, unita=unita, sistema="Wi-Fi",
                                        livello="richiesta" if dominio == "switch" else "mai"))
        self.zone("gruppo")
        self.suona(False)

    # ---------------------------------------------------------------- guasti
    def stacca(self, sistema, staccato=True):
        """Un sistema intero che non risponde, o che torna."""
        if staccato == (sistema in self.giu):
            return
        (self.giu.add if staccato else self.giu.discard)(sistema)
        for x in self.oggetti:
            if x.sistema == sistema:
                if staccato:
                    x.prima, x.stato = x.stato, "unavailable"
                else:
                    x.stato = x.prima

    def gradi(self, s):
        """Piu' termometri nella stessa stanza: quello di mezzo fra quelli che rispondono."""
        t = [float(x.stato) for x in self._in(s, "sensor", "temperature") if x.stato != "unavailable"]
        return round(median(t), 1) if t else None

    # ---------------------------------------------------------------- la musica
    def zone(self, quale):
        """Chi suona che cosa. In Home Assistant ogni altoparlante dice il suo gruppo, e il primo e' il capo."""
        for x in self._altoparlanti():
            x.stato, x.altro = "idle", {"volume": x.altro["volume"], "membri": [x.stanza]}
        for ordine, (capo, altri, titolo, artista, tinta) in enumerate(ZONE[quale]):
            for s in (capo, *altri):
                x = self._suono(s)
                x.stato = "playing"
                x.altro.update(membri=[capo, *altri], titolo=titolo, artista=artista, tinta=tinta, da=-ordine)
        self.mostra = None

    def _altoparlanti(self):
        return [x for x in self.oggetti if x.dominio == "media_player"]

    def _suono(self, s):
        return next(x for x in self._altoparlanti() if x.stanza == s)

    def gruppi(self):
        """Un gruppo = una musica sola, anche se la dicono in dieci: si tiene il capo."""
        capi = [x for x in self._altoparlanti() if x.altro["membri"][0] == x.stanza and "titolo" in x.altro]
        return sorted(capi, key=lambda x: (x.stato != "playing", QUI not in x.altro["membri"], -x.altro["da"]))

    def scelto(self):
        g = self.gruppi()
        return next((x for x in g if x.stanza == self.mostra), g[0] if g else None)

    def altra(self):
        """Il dito chiede l'altra musica: si passa al gruppo dopo fra quelli che suonano."""
        g = [x.stanza for x in self.gruppi() if x.stato == "playing"]
        x = self.scelto()
        if g:                                                             # se questa e' in pausa, la prima che suona
            self.mostra = g[(g.index(x.stanza) + 1) % len(g)] if x.stanza in g else g[0]

    def suona(self, si):
        x = self.scelto()
        for s in x.altro["membri"] if x else []:
            self._suono(s).stato = "playing" if si else "paused"
        if x:
            self.mostra = x.stanza

    def avanti(self):
        x = self.scelto()
        titoli = [y[0] for y in SEGUE]
        i = titoli.index(x.altro["titolo"]) + 1 if x.altro["titolo"] in titoli else 0
        titolo, artista, tinta = SEGUE[i % len(SEGUE)]
        for s in x.altro["membri"]:
            self._suono(s).altro.update(titolo=titolo, artista=artista, tinta=tinta)

    def volume(self, v):
        """Il volume del gruppo: si spostano tutti insieme, cosi' la differenza fra le stanze resta."""
        x = self.scelto()
        membri = [self._suono(s) for s in x.altro["membri"]]
        passo = v - self._medio(x)
        for m in membri:
            m.altro["volume"] = 0 if v == 0 else min(100, max(0, m.altro["volume"] + passo))

    def _medio(self, x):
        m = x.altro["membri"]
        return round(sum(self._suono(s).altro["volume"] for s in m) / len(m))

    @staticmethod
    def dove(membri):
        if len(membri) == len(ALTOPARLANTI):
            return "Tutta la casa"
        m = [QUI] * (QUI in membri) + [s for s in membri if s != QUI]
        return m[0] if len(m) == 1 else " e ".join(m) if len(m) == 2 else f"{m[0]} e altre {len(m) - 1} stanze"

    def musica(self):
        x = self.scelto()
        suonano = sum(g.stato == "playing" for g in self.gruppi())
        return {"suona": x.stato == "playing", "titolo": x.altro["titolo"], "artista": x.altro["artista"],
                "durata": 214, "volume": self._medio(x), "dove": self.dove(x.altro["membri"]),
                "altre": suonano - (x.stato == "playing")}

    # ---------------------------------------------------------------- domande
    def numeri(self):
        return {**super().numeri(), "senza_tipo": sum(x.livello == "ignoto" for x in self.oggetti),
                "doppioni": sum(x.livello == "doppione" for x in self.oggetti)}

    def rispondi(self, domanda):
        d = domanda.lower()
        if re.search(r"music|suona|canzon|altoparlant", d):
            g = [x for x in self.gruppi() if x.stato == "playing"]
            frase = "; ".join(f"{self.dove(x.altro['membri'])}: {x.altro['titolo']}, {x.altro['artista']}" for x in g)
            return (frase + "." if g else "Non suona niente."), self._nota("musica", "media_player")
        if re.search(r"moviment|presenz|c'è qualcuno", d):
            su = [x.stanza for x in self.oggetti if x.classe == "occupancy" and x.stato == "on"]
            return ("C'è qualcuno in: " + ", ".join(su) + "." if su else "Nessun movimento."), \
                self._nota("presenza", "binary_sensor", "occupancy")
        if re.search(r"vantage|impiant|funziona", d):
            return (f"{', '.join(sorted(self.giu))} non risponde." if self.giu else "Rispondono tutti."), None
        r = super().rispondi(domanda)
        if r and re.search(r"finestr|port[ae]\b", d) and not any(s.lower() in d for s in self.nomi()):
            return r[0] + f" Ci sono {self.numeri()['senza_tipo']} contatti che non dicono che cosa sono.", r[1]
        return r

    def _nota(self, cosa, dominio, classe=None):
        testo, visti, trovati = self.leggi(None, dominio, classe, LIMITE)
        return {"cosa": cosa, "visti": visti, "trovati": trovati, "caratteri": len(testo), "testo": testo}
