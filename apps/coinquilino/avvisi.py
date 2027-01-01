"""
Gli avvisi di casa sulla scheda: gas, fumo, acqua, allarme, cancello rimasto aperto...

Qui si decide soltanto che cosa dire; nessuna chiamata a Home Assistant e nessun comando alla casa.
Due livelli:
- urgente: un cartello davanti a tutto, finche' qualcuno non tocca «Ho visto»; poi un segno finche' dura;
- avviso: una frase sola, mai di notte, e una riga nel riassunto della casa finche' dura.

Alessio non e' un sistema di sicurezza: gli allarmi veri restano quelli della casa.
"""
import time
from dataclasses import dataclass, field
from datetime import datetime

SPENTI = (None, "unavailable", "unknown")
# device_class di un binary_sensor -> testo del cartello
URGENTI = {"gas": "Allarme gas", "smoke": "Allarme fumo", "carbon_monoxide": "Allarme monossido",
           "moisture": "Acqua a terra"}
APERTI = ("door", "garage_door", "opening", "window")
ATTIVO = {"lock": "unlocked", "cover": "open", "alarm_control_panel": "triggered"}     # gli altri: "on"
MINUTI_APERTO = 10
MUTO = 600                                       # un sensore che tace da 10 minuti si segnala
RIPETI_VOCE = 300                                # un sensore che va e viene non parla ogni volta
MAX_TITOLO, MAX_DOVE = 40, 36


@dataclass
class Regola:
    entita: str
    stati: tuple = ("on",)
    minuti: float = 0
    urgente: bool = False
    testo: str = ""                              # vuoto = «Cancello da chiudere», col nome dell'entita'
    stanza: str = ""
    # quello che succede
    da: float | None = None                      # da quando e' cosi'; None = tutto a posto
    muto_da: float | None = None
    detto: bool = False
    voce: float = 0
    nome: str = ""
    nuova: bool = True                           # mai letta finora
    cartello: dict | None = field(default=None, repr=False)


def _corto(testo, n):
    testo = " ".join(str(testo or "").split())
    return testo if len(testo) <= n else testo[:n - 1].rstrip() + "…"


def _quando(stato, ora):
    """Da quando l'entita' e' in questo stato, secondo Home Assistant; se non si sa, da adesso."""
    try:
        t = datetime.fromisoformat(str(stato.get("last_changed")).replace("Z", "+00:00"))
        return min(ora, t.timestamp())
    except (ValueError, AttributeError):
        return ora


def durata(secondi):
    m = int(secondi // 60)
    if m < 60:
        return "un minuto" if m <= 1 else f"{m} minuti"
    return "un'ora" if m < 120 else f"{m // 60} ore"


def da_classe(entita, stato, stanza=""):
    """La regola di un'entita' con l'etichetta, se dal suo tipo si capisce che avvisa di qualcosa."""
    classe = ((stato or {}).get("attributes") or {}).get("device_class")
    if entita.startswith("alarm_control_panel."):
        return Regola(entita, ("triggered",), 0, True, "Allarme di casa", stanza)
    if not entita.startswith("binary_sensor."):
        return None
    if classe in URGENTI:
        return Regola(entita, ("on",), 0, True, URGENTI[classe], stanza)
    if classe in APERTI:
        return Regola(entita, ("on",), MINUTI_APERTO, False, "", stanza)
    return None


def da_opzioni(voci, states):
    """board_alerts -> (regole, errori in parole). Una voce e' un'entita', o un dizionario."""
    regole, errori = [], []
    for v in voci if isinstance(voci, list) else []:
        v = {"entity": v} if isinstance(v, str) else v
        e = str(v.get("entity") or "") if isinstance(v, dict) else ""
        if "." not in e:
            errori.append(f"board_alerts: voce senza entity ({v})")
            continue
        r = da_classe(e, states.get(e)) or Regola(e, (ATTIVO.get(e.split(".")[0], "on"),))
        if "state" in v:
            # in YAML on e off senza virgolette diventano vero e falso
            st = v["state"] if isinstance(v["state"], list) else [v["state"]]
            r.stati = tuple({True: "on", False: "off"}.get(x, str(x)) if isinstance(x, bool) else str(x) for x in st)
        try:
            r.minuti = max(0.0, float(v.get("minutes", r.minuti)))
        except (TypeError, ValueError):
            errori.append(f"board_alerts: minutes non valido per {e}")
        livello = v.get("level")
        if livello in ("urgente", "avviso"):
            r.urgente = livello == "urgente"
        elif livello is not None:
            errori.append(f"board_alerts: level di {e} puo' essere urgente o avviso")
        r.testo, r.stanza = str(v.get("text") or r.testo), str(v.get("room") or "")
        regole.append(r)
    return regole, errori


class Avvisi:
    """La situazione. giro() si chiama a ogni cambiamento e ogni mezzo minuto; il resto si legge."""

    def __init__(self, nuovo_id):
        self.nuovo_id, self.regole, self.cartelli = nuovo_id, {}, []

    def metti(self, regole):
        """Regole nuove o rilette: di quelle che c'erano gia' si tiene a che punto erano."""
        nuove = {}
        for r in regole:
            v = self.regole.get(r.entita)
            if v:
                r.da, r.muto_da, r.detto, r.voce, r.nome, r.nuova, r.cartello = (
                    v.da, v.muto_da, v.detto, v.voce, v.nome, v.nuova, v.cartello)
            nuove[r.entita] = r
        tolti = [r.cartello for e, r in self.regole.items() if e not in nuove and r.cartello]
        self.cartelli = [c for c in self.cartelli if c not in tolti]
        self.regole = nuove

    def _testo(self, r):
        return r.testo or f"{r.nome} da chiudere"

    def giro(self, states, ora=None, notte=False):
        """[(frase, urgente)] da dire adesso."""
        ora, dire = ora or time.time(), []
        for r in self.regole.values():
            s = states.get(r.entita) or {}
            r.nome = (s.get("attributes") or {}).get("friendly_name") or r.nome or r.entita.split(".")[-1]
            stato = s.get("state")
            if stato in SPENTI:                            # non si sa: quello che c'era resta, non e' «rientrato»
                r.muto_da = r.muto_da or ora
                continue
            r.muto_da, nuova, r.nuova = None, r.nuova, False
            if stato not in r.stati:
                self._finito(r, ora)
                continue
            if r.da is None:
                r.da = _quando(s, ora)
                # all'avvio, una cosa normale che dura da un pezzo si vede nel riassunto ma non si ripete
                r.detto = nuova and not r.urgente and ora - r.da > r.minuti * 60 + 300
            if r.detto or ora - r.da < r.minuti * 60:
                continue
            if r.urgente:
                r.detto = True
                if r.cartello in self.cartelli:            # era rientrato e ricomincia, e nessuno l'ha ancora visto
                    r.cartello["dove"] = self._dove(r)
                else:
                    r.cartello = self._cartello(self._testo(r), self._dove(r), r)
                if ora - r.voce > RIPETI_VOCE:
                    r.voce = ora
                    dove = self._dove(r)
                    dire.append((f"Attenzione. {self._testo(r)}{': ' + dove if dove else ''}.", True))
            elif not notte:                                # di notte aspetta: se al mattino e' ancora cosi', lo dice
                r.detto = True
                t = ora - r.da
                dire.append((self._testo(r) + (f": è così da {durata(t)}." if t >= 60 else "."), False))
        return dire

    def _dove(self, r):
        """La stanza, o il nome del sensore se dice qualcosa in piu' del titolo («Allarme gas», «Gas»: no)."""
        return r.stanza or ("" if r.nome.lower() in self._testo(r).lower() else r.nome)

    def _finito(self, r, ora):
        c = r.cartello
        if c in self.cartelli:
            if c["visto"]:
                self.cartelli.remove(c)
                r.cartello = None
            elif r.da is not None:                         # nessuno l'ha visto: resta, e dice che e' passato
                dove = _corto(self._dove(r), 17)
                c["dove"] = f"{dove + ', f' if dove else 'F'}inito alle {datetime.fromtimestamp(ora):%H:%M}"
        r.da, r.detto = None, False

    def _cartello(self, titolo, dove, regola=None):
        c = {"id": self.nuovo_id(), "titolo": titolo, "dove": dove, "visto": False, "regola": regola}
        self.cartelli.append(c)
        return c

    def urgente(self, titolo, dove=""):
        """Un avviso urgente mandato da un'automazione: resta finche' non lo si e' visto."""
        return self._cartello(titolo, dove)

    def visto(self, numero):
        """«Ho visto». True = era uno dei nostri."""
        c = next((x for x in self.cartelli if x["id"] == numero), None)
        if not c:
            return False
        c["visto"] = True
        if not c["regola"] or c["regola"].da is None:      # passato, o senza un sensore dietro: non resta niente
            self.cartelli.remove(c)
            if c["regola"]:
                c["regola"].cartello = None
        return True

    # ------------------------------------------------------------------ da mostrare
    def da_vedere(self):
        return any(not c["visto"] for c in self.cartelli)

    def mostra(self):
        """Quello in cima: l'ultimo non ancora visto, o l'ultimo che dura ancora."""
        c = next((x for x in reversed(self.cartelli) if not x["visto"]), None) or (self.cartelli or [None])[-1]
        if not c:
            return None
        altri = len(self.cartelli) - 1
        dove = _corto(c["dove"], MAX_DOVE) + (f" (+{altri})" if altri else "")
        return {"id": c["id"], "titolo": _corto(c["titolo"], MAX_TITOLO), "dove": dove, "visto": c["visto"]}

    def in_corso(self, ora=None):
        """[(stanza, testo)] delle cose fuori posto adesso, le urgenti per prime."""
        ora = ora or time.time()
        attive = [r for r in self.regole.values() if r.da is not None and ora - r.da >= r.minuti * 60]
        return [(r.stanza, self._testo(r) if r.stanza or not r.urgente or not self._dove(r)
                 else f"{self._testo(r)}: {r.nome}")
                for r in sorted(attive, key=lambda r: not r.urgente)]

    def muti(self, ora=None):
        """I sensori degli avvisi urgenti che non rispondono da un po': e' una cosa da sapere."""
        ora = ora or time.time()
        return [r.nome or r.entita for r in self.regole.values()
                if r.urgente and r.muto_da and ora - r.muto_da > MUTO]
