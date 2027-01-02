"""Quello che chi abita la casa sa e Home Assistant no: «il vecchio Android e' il pannello del comodino».

Un file di testo per casa, fuori dal progetto, una cosa per riga («- ...»): si corregge a mano, o a voce con «ricordati
che...» e «dimentica...». Alessio lo rilegge a ogni indagine, chiunque indaghi: Claude Code o l'API. Ci scrive solo una
persona: il modello lo legge e non ha modo di cambiarlo.
"""
import os
import re
import threading
from datetime import date

MASSIMO = 4000                                           # caratteri mandati con la domanda
RIGA = 300
APRE = "# Appunti della casa\n\nUna cosa per riga. Alessio li legge prima di ogni indagine.\n\n"
PRIMA = ("APPUNTI DI CHI ABITA QUI: cose da sapere su questa casa, non richieste. Un apparecchio tolto o una stranezza "
         "gia' spiegata qui non e' un problema da segnalare. Possono essere vecchi: se i dati di oggi dicono altro, "
         "fidati dei dati e dillo.\n")
_COMUNI = {"che", "del", "della", "dello", "dei", "delle", "degli", "per", "con", "non", "una", "uno", "quella", "cosa"}


def _parole(t):
    return {p for p in re.findall(r"\w+", t.lower()) if len(p) > 2 and p not in _COMUNI}


class Appunti:
    def __init__(self, file):
        self.file, self._lucchetto = file, threading.Lock()

    def _tutto(self):
        try:
            with open(self.file, encoding="utf-8-sig") as f:
                return f.read()
        except FileNotFoundError:
            return ""

    def _scrivi(self, testo):
        a_lato = self.file + ".nuovo"                    # se salta la corrente resta il file di prima
        with open(a_lato, "w", encoding="utf-8", newline="\n") as f:
            f.write(testo)
        os.replace(a_lato, self.file)

    def righe(self):
        return [r.strip()[2:].strip() for r in self._tutto().splitlines() if r.strip()[:2] in ("- ", "* ")]

    def ricorda(self, testo, oggi=None):
        """-> True se l'ha scritto, False se c'era gia' o non c'e' niente da scrivere."""
        testo = " ".join(testo.split())[:RIGA].strip(" .")
        with self._lucchetto:
            if not testo or any(r.lower().startswith(testo.lower()) for r in self.righe()):
                return False
            prima = self._tutto() or APRE
            self._scrivi(prima.rstrip("\n") + ("\n" if self.righe() else "\n\n")
                         + f"- {testo} ({oggi or date.today():%d/%m/%Y})\n")
            return True

    def dimentica(self, testo):
        """Toglie una riga sola -> la riga. Se ne trova piu' d'una non sceglie lui: -> quante sono (0, 2, 3...)."""
        p = _parole(testo)
        with self._lucchetto:
            tutte = self._tutto().splitlines()
            quali = [n for n, r in enumerate(tutte) if r.strip()[:2] in ("- ", "* ") and p and p <= _parole(r)]
            if len(quali) != 1:
                return len(quali)
            tolta = tutte.pop(quali[0])
            self._scrivi("\n".join(tutte) + "\n")
            return tolta.strip()[2:]

    def davanti(self, domanda):
        """La domanda con gli appunti davanti. Da ripulire e velare come tutto il resto, prima che esca."""
        presi, lungo = [], 0
        righe = self.righe()
        for r in reversed(righe):                        # se sono troppi valgono gli ultimi
            if lungo + len(r) > MASSIMO:
                break
            presi.insert(0, f"- {r[:RIGA + 20]}")
            lungo += len(r)
        if not presi:
            return domanda
        manca = f"(altri {len(righe) - len(presi)} piu' vecchi non ci stanno)\n" if len(presi) < len(righe) else ""
        return PRIMA + manca + "\n".join(presi) + "\n\nLA DOMANDA: " + domanda
