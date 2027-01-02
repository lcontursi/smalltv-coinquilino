"""Le domande sulla casa nella app vera: chi legge, chi ragiona, e che cosa Alessio si ricorda della casa.

Legge questa app, dalla cartella di Home Assistant e senza scriverci (casa_file.py). Ragiona il Claude Code di chi abita
qui, sul suo PC (servizi/indagini), e se non risponde l'API con la chiave di casa. Da soli bastano tutti e due.
"""
import os
import re
import threading
import time

import requests
from appunti import Appunti
from casa_file import CasaDaFile
from claude_code import ATTESA, ConRiserva
from indagine import Indagine, NonRiuscita, Strumenti, chiama

RIPRENDE = 600                                           # secondi: una domanda dopo continua lo stesso discorso
DA_INDAGARE = re.compile(r"\bperch[eéè]'?(?!\w)|\bcome mai\b|\bcontroll[ai]|\bindag|\bil log\b"
                         r"|\banalizz|\b(?:ci sono|qualche|c'è (?:un|qualche)) problem|\bnon funziona", re.I)
DI_CASA = re.compile(r"\bcasa\b|\bhome assistant\b|\blog\b|\bautomazion|\bluc[ei]\b|\blampad|\bpres[ae]\b|\bsensor"
                     r"|\bbatteri|\btermostat|\briscaldament|\bcaldaia|\bclima|\btemperatur|\bumidit|\bconsum|\bcancell"
                     r"|\bport[ae]\b|\baccend|\bacces[oaie]\b|\bspegn|\bspent[oaie]\b|\bfunziona", re.I)
ORDINE = re.compile(r"^\W*(?:alessio\W+)?(?:per favore\W+)?(?:mi )?"
                    r"(?:accend|spegn|apr|chiud|alz|abbass|mett|riavvi)", re.I)
LUNGO = 3500                                             # caratteri: un messaggio di Telegram ne tiene 4096
STRUMENTO = {
    "name": "indaga_casa",
    "description": (
        "Legge la casa in Home Assistant (stati, storia, automazioni, registro), senza cambiare niente, per rispondere "
        "a una domanda che i dati qui non bastano a chiarire: perche' una cosa e' successa o non va, da quando, che "
        "cosa e' acceso, se ci sono problemi, consumi, batterie. Non per accendere o spegnere, ne' per domande che "
        "non riguardano la casa."),
    "input_schema": {"type": "object", "properties": {
        "domanda": {"type": "string", "description": "la domanda completa, comprensibile da sola"}},
        "required": ["domanda"]}}


def da_mandare(breve, resoconto):
    """Il messaggio per il telefono: un trattino basso spaiato farebbe rifiutare tutto a Telegram."""
    if not resoconto or resoconto == breve:
        return breve
    t = re.sub(r"[*`\[\]]", "", f"{breve}\n\n{resoconto}").replace("_", " ")
    return t if len(t) <= LUNGO else t[:LUNGO].rsplit(" ", 1)[0] + "…"


class CasaViva:
    """Le letture della casa. Si apre alla prima e si chiude a fine domanda: niente resta aperto sul suo archivio."""

    def __init__(self, cartella, altri_nomi=(), nascosta=""):
        self.cartella, self.altri, self.nascosta, self._s = cartella, altri_nomi, nascosta, None

    def _aperta(self):
        if not self._s:
            try:
                self._s = Strumenti(CasaDaFile(self.cartella, self.altri, self.nascosta))
            except Exception as e:
                raise NonRiuscita(f"non riesco a leggere la cartella di Home Assistant ({type(e).__name__})") from e
        return self._s

    def usa(self, nome, dati):
        s = self._aperta()
        try:
            return s.usa(nome, dati)
        except Exception as e:                           # una lettura storta non ferma l'indagine
            return f"Lettura non riuscita: {type(e).__name__}", True

    def ripulito(self, t):
        return self._aperta().ripulito(t)

    def svela(self, t, slug=False):
        return self._aperta().svela(t, slug)

    def chiudi(self):
        s, self._s = self._s, None
        if s:
            s.fonte.chiudi()


class ClaudeLontano:
    """Claude Code sul PC (servizi/indagini): lui ragiona, le letture si fanno qui e partono gia' ripulite."""

    def __init__(self, url, gettone, strumenti, appunti=None, attesa=ATTESA + 30):
        self.url, self.gettone = url.rstrip("/"), gettone
        self.strumenti, self.appunti, self.attesa, self.prima = strumenti, appunti, attesa, ""

    def _manda(self, via, **m):
        try:
            r = requests.post(self.url + via, json=m, timeout=(4, 30), allow_redirects=False,
                              headers={"Authorization": f"Bearer {self.gettone}"})
        except requests.RequestException as e:
            raise NonRiuscita(f"il PC con Claude Code non risponde ({type(e).__name__})") from None
        if r.status_code != 200:
            perche = {401: "il gettone non e' quello giusto", 409: "sta gia' rispondendo a un'altra domanda"}
            raise NonRiuscita("Claude Code sul PC: " + perche.get(r.status_code, f"risposta {r.status_code}"))
        try:
            return dict(r.json())
        except (ValueError, TypeError):
            raise NonRiuscita("il PC ha risposto qualcosa che non capisco") from None

    def chiedi(self, domanda):
        s, inizio = self.strumenti, time.monotonic()
        intera = self.prima + domanda
        if self.appunti:
            intera = self.appunti.davanti(intera)
        m = self._manda("/domanda", domanda=s.ripulito(intera))
        while "esito" not in m:
            if "guasto" in m:
                raise NonRiuscita(str(m["guasto"])[:200])
            if time.monotonic() - inizio > self.attesa:
                raise NonRiuscita("Claude Code ci ha messo troppo")
            letto = None
            if x := m.get("leggi"):
                testo, errore = s.usa(x.get("nome"), x.get("dati"))      # decide Strumenti che cosa esiste
                letto = {"n": x.get("n"), "testo": testo, "errore": errore}
            m = self._manda("/avanti", numero=m.get("numero"), letto=letto)
        e = m["esito"]
        if not isinstance(e, dict) or not e.get("breve"):
            raise NonRiuscita("risposta vuota")
        breve, resoconto = str(e["breve"]), str(e.get("resoconto") or e["breve"])
        # quello che ci si ricorda e' la versione senza nomi: la prossima volta riparte da qui
        self.prima = (f"Poco fa ti hanno chiesto: {domanda}\nHai risposto: {breve}\n{resoconto}\n\n"
                      "Adesso ti chiedono: ")
        return {**e, "breve": s.svela(s.ripulito(breve)), "resoconto": s.svela(s.ripulito(resoconto)), "costo": 0.,
                "secondi": time.monotonic() - inizio, "chi": "Claude Code"}


class _ApiContata:
    """L'API dentro i conti della app: una domanda vale una chiamata, e quanto e' costata finisce nella spesa."""

    def __init__(self, app, indagine):
        self.app, self.indagine = app, indagine

    @property
    def costo(self):
        return self.indagine.costo

    def chiedi(self, domanda):
        self.app._budget("indagine")
        prima = self.indagine.costo
        try:
            return self.indagine.chiedi(domanda)
        finally:                                         # anche una domanda finita male si e' pagata
            self.app._spend(None, "indagine", costo=self.indagine.costo - prima)


class Domande:
    def __init__(self, app, a, accanto):
        """accanto: la cartella del file personale, da dove partono i percorsi relativi."""
        self.app, self.cartella = app, str(a.get("house_config") or "")
        file = str(a.get("house_notes") or "")
        self.appunti = Appunti(os.path.join(accanto, file)) if file else None
        self.nomi = [str(x) for x in a.get("private_names") or []]
        self.nascosta = str(a.get("house_hide_label", "Alessio no") or "")
        self.url, self.gettone = str(a.get("claude_code_url") or ""), str(a.get("claude_code_token") or "").strip()
        self._lucchetto, self._chi, self._viva, self._finita = threading.Lock(), None, None, 0.
        if self.url and len(self.gettone) < 16:
            app.log("indagini: manca claude_code_token (almeno 16 caratteri): Claude Code sul PC resta fuori",
                    level="WARNING")
            self.url = ""
        if self.cartella and not os.path.isfile(os.path.join(self.cartella, "home-assistant_v2.db")):
            app.log(f"indagini: in {self.cartella} non c'e' l'archivio di Home Assistant (home-assistant_v2.db): "
                    "restano spente", level="WARNING")
            self.cartella = ""
        self.accese = bool(self.cartella and (self.url or app.api_key))

    def come(self):
        """Per la riga di avvio."""
        if not self.accese:
            return ""
        chi = ["Claude Code sul PC"] * bool(self.url) + ["API"] * bool(self.app.api_key)
        return ", indagini con " + " e poi ".join(chi)

    def tocca(self, testo):
        """Da indagare senza chiederlo a nessuno. Senza chiave non c'e' chi chiacchiera: tocca tutto a Claude Code."""
        if not self.accese or ORDINE.search(testo):      # un ordine non e' una domanda: qui si legge soltanto
            return False
        return not self.app.api_key or bool(DA_INDAGARE.search(testo) and DI_CASA.search(testo))

    manda = staticmethod(da_mandare)

    def _nuova(self):
        self._viva = viva = CasaViva(self.cartella, self.nomi, self.nascosta)
        api = _ApiContata(self.app, Indagine(None, chiama(self.app.api_key), appunti=self.appunti, strumenti=viva)) \
            if self.app.api_key else None
        return ConRiserva(ClaudeLontano(self.url, self.gettone, viva, self.appunti), api) if self.url else api

    def chiedi(self, domanda):
        """-> (la frase, il resoconto intero o None). Dura anche mezzo minuto: mai nel loop di AppDaemon."""
        if not self._lucchetto.acquire(blocking=False):
            return "Sto ancora guardando un'altra cosa: finisco e poi ci penso.", None
        try:
            if not self._chi or time.monotonic() - self._finita > RIPRENDE:
                self._chi = self._nuova()
            e = self._chi.chiedi(domanda)
            dati = f"{len(e['letture'])} letture, {e['secondi']:.0f} s, {e['costo']:.4f} $"
            self.app._L("CLAUDE", "paid" if e["costo"] else "free", "chat", "home.read",
                        f"indagine: {e.get('chi', 'API')}, {dati}" + (f" ({e['perche']})" if e.get("perche") else ""))
            return e["breve"], e["resoconto"]
        except NonRiuscita as e:
            self._chi = None
            self.app.log(f"indagine non riuscita: {e}", level="WARNING")
            return "Ho provato a guardare, ma non ci sono riuscito.", None
        except Exception:
            self._chi = None
            raise
        finally:
            if self._viva:
                self._viva.chiudi()
            self._finita = time.monotonic()
            self._lucchetto.release()

    # ------------------------------------------------------------------ la memoria della casa
    def ricorda(self, testo):
        self._chi = None                                 # la prossima domanda parte dagli appunti nuovi
        return self.appunti.ricorda(testo)

    def dimentica(self, testo):
        self._chi = None
        return self.appunti.dimentica(testo)
