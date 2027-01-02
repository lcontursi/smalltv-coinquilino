"""Il Claude Code di chi abita qui, prestato ad Alessio: una porta sul PC di casa che fa le indagini.

Alessio (AppDaemon) manda la domanda; qui Claude Code ragiona; ogni volta che vuole leggere qualcosa della casa la
richiesta torna ad Alessio, che la esegue, toglie nomi e segreti e rimanda solo il testo. Da questo PC non esce e non
si legge nient'altro: ne' file, ne' comandi. Serve il gettone, e risponde a una domanda alla volta.

    python indagini.py --indirizzo 0.0.0.0 --gettone FILE
"""
import argparse
import hmac
import json
import os
import queue
import shutil
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(QUI, "..", "..", "apps", "coinquilino"))

from claude_code import IndagineClaudeCode  # noqa: E402
from indagine import ELENCO, NonRiuscita  # noqa: E402

GIRO = 20                                                # secondi: poi si dice «aspetta» e Alessio richiede
LETTURA = 40                                             # quanto si aspetta una lettura da Alessio
MASSIMO = 200_000
NOMI = {x["name"] for x in ELENCO}


class Ponte:
    """Gli strumenti dell'indagine visti da qui: ogni lettura la fa Alessio, a casa sua, e arriva gia' ripulita."""

    def __init__(self, numero):
        self.numero, self.da_dire, self.letti, self.lasciata = numero, queue.Queue(), queue.Queue(), False
        self.n = 0

    def ripulito(self, t):
        return t

    def svela(self, t, slug=False):
        return t

    def usa(self, nome, dati):
        if self.lasciata:
            return "Alessio non risponde piu'. Concludi.", True
        if nome not in NOMI:
            return f"Lo strumento {nome} non esiste.", True
        self.n += 1
        self.da_dire.put({"leggi": {"n": self.n, "nome": nome, "dati": dati}})
        try:
            while True:
                n, testo, errore = self.letti.get(timeout=LETTURA)
                if n == self.n:                          # una risposta arrivata tardi non vale per la lettura dopo
                    return testo, errore
        except queue.Empty:
            self.lasciata = True
            return "Alessio non risponde piu'. Concludi.", True


class Servizio(ThreadingHTTPServer):
    daemon_threads, allow_reuse_address = True, False

    def __init__(self, dove, gettone, comando=("claude",)):
        if len(gettone) < 16:
            raise SystemExit("il gettone deve avere almeno 16 caratteri")
        super().__init__(dove, _Porta)
        self.gettone, self.comando, self.ora, self.conta = gettone, comando, None, 0
        self.lucchetto = threading.Lock()

    def comincia(self, domanda):
        with self.lucchetto:
            if self.ora:
                return None
            self.conta += 1
            p = self.ora = Ponte(self.conta)
        threading.Thread(target=self._lavora, args=(p, domanda), daemon=True).start()
        return p

    def _lavora(self, p, domanda):
        try:
            fine = {"esito": IndagineClaudeCode(None, self.comando, strumenti=p).chiedi(domanda)}
        except NonRiuscita as e:
            fine = {"guasto": str(e)}
        except Exception as e:                           # nel registro il tipo e basta: mai la domanda
            fine = {"guasto": f"errore del servizio: {type(e).__name__}"}
        with self.lucchetto:
            self.ora = None
            self.ultimo = p                              # l'esito si puo' ancora ritirare
        print("fatta" if "esito" in fine else f"non riuscita: {fine['guasto']}", flush=True)
        p.da_dire.put(fine)

    ultimo = None

    def trova(self, numero):
        with self.lucchetto:
            return next((p for p in (self.ora, self.ultimo) if p and p.numero == numero), None)


class _Porta(BaseHTTPRequestHandler):
    timeout = 60

    def log_message(self, *a):
        pass

    def _fine(self, codice, dati=None):
        corpo = json.dumps(dati or {}).encode()
        self.send_response(codice)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        self._fine(405)

    def do_POST(self):
        s = self.server
        try:
            lungo = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            lungo = -1
        if not 0 < lungo <= MASSIMO:
            self.close_connection = True
            return self._fine(413)
        corpo = self.rfile.read(lungo)
        if not hmac.compare_digest(self.headers.get("Authorization", "").encode(), f"Bearer {s.gettone}".encode()):
            return self._fine(401)
        try:
            m = json.loads(corpo)
            if self.path == "/domanda":
                p = s.comincia(str(m["domanda"]))
                if not p:
                    return self._fine(409)
            elif self.path == "/avanti":
                p = s.trova(m["numero"])
                if not p:
                    return self._fine(404)
                if m.get("letto"):
                    x = m["letto"]
                    p.letti.put((x["n"], str(x["testo"]), bool(x["errore"])))
            else:
                return self._fine(404)
        except (ValueError, KeyError, TypeError, AttributeError):
            return self._fine(400)
        try:
            dico = p.da_dire.get(timeout=GIRO)
        except queue.Empty:
            dico = {"aspetta": True}
        self._fine(200, {"numero": p.numero, **dico})


def main():
    a = argparse.ArgumentParser(description="Le indagini di Alessio, fatte dal Claude Code di questo PC")
    a.add_argument("--gettone", required=True, help="file con il gettone: lo stesso di claude_code_token")
    a.add_argument("--indirizzo", default="127.0.0.1", help="0.0.0.0 se Home Assistant sta su un'altra macchina")
    a.add_argument("--porta", type=int, default=10230)
    a.add_argument("--claude", default="claude", help="il programma, se non e' nel PATH")
    o = a.parse_args()
    with open(o.gettone, encoding="utf-8-sig") as f:
        gettone = f.read().strip()
    programma = shutil.which(o.claude)
    if not programma:
        raise SystemExit("Claude Code non c'e' su questo PC: va installato, e serve l'accesso di chi abita qui")
    with Servizio((o.indirizzo, o.porta), gettone, (programma,)) as s:
        print(f"Indagini pronte su {o.indirizzo}:{o.porta}", flush=True)
        try:
            s.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
