"""Il simulatore: un server solo su 127.0.0.1. Avvio: python simulatore/servi.py, poi aprire l'indirizzo.

Con --scheda INDIRIZZO apre anche una porta sulla rete di casa, solo per la scheda vera: niente pagina, niente comandi.
"""
import argparse
import base64
import hashlib
import importlib.util
import io
import json
import os
import secrets
import socket
import struct
import sys
import threading
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [QUI, os.path.join(os.path.dirname(QUI), "apps", "coinquilino")]     # il protocollo e' della app
from bocca import Bocca  # noqa: E402
from cervello import Cervello, leggi_loghi  # noqa: E402
from appunti import Appunti  # noqa: E402
from indaga import leggi_chiave  # noqa: E402
from indagine import chiama  # noqa: E402
from orecchio import Orecchio  # noqa: E402
from protocollo import MAX_SUONO, TIPO_SUONO, VERSIONE, Ascolto, Sbagliato, blocchi, leggi  # noqa: E402
from voce import parla  # noqa: E402

WEB = os.path.join(QUI, "web")
TIPI = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8", ".ttf": "font/ttf", ".txt": "text/plain; charset=utf-8"}
MAX_RICEVUTO = 64 * 1024
VIVO = 5                                                 # ogni quanti secondi la app dice "ci sono"


def in_wav(pcm):
    f = io.BytesIO()
    with wave.open(f, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(pcm)
    return f.getvalue()


class Scheda:
    """Una scheda collegata (WebSocket, RFC 6455)."""

    def __init__(self, sock, leggi_da):
        self.sock, self.da, self.scrive, self.pronta, self.ha = sock, leggi_da, threading.Lock(), False, set()
        self.suona = False                               # ha un altoparlante: lo dice nel ciao
        self.ascolto, self.sentito = None, lambda pcm: None      # quello che arriva dal microfono, e a chi darlo

    def _manda(self, tipo, dati):
        n = len(dati)
        testa = bytes([0x80 | tipo]) + (bytes([n]) if n < 126 else b"\x7e" + struct.pack(">H", n)
                                        if n < 65536 else b"\x7f" + struct.pack(">Q", n))
        with self.scrive:
            self.sock.sendall(testa + dati)

    def json(self, m):
        self._manda(1, json.dumps(m, ensure_ascii=False, separators=(",", ":")).encode())

    def pezzo(self, p):
        if p.id in self.ha:
            return
        self.json(p.annuncio())
        for b in p.blocchi():
            self._manda(2, b)
        self.ha.add(p.id)

    def suono(self, frase, pcm, vale):
        """La voce di una frase. vale() falso = spenta o gia' letta: si smette a meta'."""
        if not self.suona:
            return
        self.json({"t": "suono", "frase": frase, "byte": len(pcm)})
        for b in blocchi(TIPO_SUONO, frase, pcm):
            if not vale():
                return
            self._manda(2, b)

    def ricevi(self):
        """Il prossimo messaggio di testo, o None se la scheda ha chiuso."""
        while True:
            b = self.da.read(2)
            if len(b) < 2:
                return None
            op, n = b[0] & 15, b[1] & 127
            if not b[0] & 0x80 or not b[1] & 0x80:
                return None                              # messaggi spezzati o senza maschera: non servono
            if n == 126:
                n = struct.unpack(">H", self.da.read(2))[0]
            elif n == 127:
                return None
            if n > MAX_RICEVUTO:
                return None
            chiave = self.da.read(4)
            dati = bytes(c ^ chiave[i % 4] for i, c in enumerate(self.da.read(n)))
            if op == 8:
                return None
            if op == 9:
                self._manda(10, dati)
            elif op == 1:
                return dati.decode("utf-8", "replace")
            elif op == 2 and self.ascolto:
                finito = self.ascolto.blocco(dati)
                if finito is not False:
                    a, self.ascolto = self.ascolto, None
                    if finito:
                        self.sentito(bytes(a.dati))


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, porta=8766, token=None, parla=None):
        super().__init__(("127.0.0.1", porta), Pagina)
        self.token = token or secrets.token_urlsafe(16)   # nuovo a ogni avvio, mai scritto su disco
        self.schede, self.lucchetto = set(), threading.Lock()
        self.cervello = Cervello(self.a_tutte, self.pezzo_a_tutte, parla=parla, manda_suono=self.suono_a_tutte)
        self.fermo = threading.Event()
        threading.Thread(target=self._vivo, daemon=True).start()

    def _tutte(self, fai):
        with self.lucchetto:
            schede = [s for s in self.schede if s.pronta]
        for s in schede:
            try:
                fai(s)
            except OSError:                              # caduta: si toglie da sola quando la lettura finisce
                with self.lucchetto:
                    self.schede.discard(s)

    def a_tutte(self, m):
        self._tutte(lambda s: s.json(m))

    def pezzo_a_tutte(self, p):
        self._tutte(lambda s: s.pezzo(p))

    def suono_a_tutte(self, frase, pcm, vale):
        if len(pcm) <= MAX_SUONO:                        # troppo lunga: resta scritta
            self._tutte(lambda s: s.suono(frase, pcm, vale))

    def _vivo(self):
        while not self.fermo.wait(VIVO):
            self.a_tutte({"t": "vivo"})

    def server_close(self):
        self.fermo.set()
        super().server_close()

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], OSError):
            super().handle_error(request, client_address)


class Pagina(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _di_casa(self):
        """Solo questa pagina: niente altri siti (Origin) e niente nomi che puntano qui (Host)."""
        porta = self.server.server_address[1]
        buoni = {f"127.0.0.1:{porta}", f"localhost:{porta}"}
        origine = self.headers.get("Origin")
        return self.headers.get("Host") in buoni and (not origine or urlparse(origine).netloc in buoni)

    def _rispondi(self, codice, tipo="text/plain; charset=utf-8", dati=b""):
        self.send_response(codice)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(dati)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(dati)

    def do_GET(self):
        if not self._di_casa():
            return self._rispondi(403)
        via = urlparse(self.path).path
        if via == "/scheda":
            return self._scheda()
        if via == "/registro":
            return self._rispondi(200, TIPI[".js"], json.dumps(self.server.cervello.registro).encode())
        if via == "/ascolto.wav":                        # e' una voce vera: serve il token, come per i comandi
            if not secrets.compare_digest(self.headers.get("X-Token", ""), self.server.token):
                return self._rispondi(403)
            pcm = self.server.cervello.ascolto
            return self._rispondi(200, "audio/wav", in_wav(pcm)) if pcm else self._rispondi(404)
        if via == "/letto":
            return self._rispondi(200, TIPI[".js"], json.dumps(self.server.cervello.letto()).encode())
        f = os.path.realpath(os.path.join(WEB, via.lstrip("/") or "index.html"))
        tipo = TIPI.get(os.path.splitext(f)[1])
        if not f.startswith(os.path.realpath(WEB) + os.sep) or not tipo or not os.path.isfile(f):
            return self._rispondi(404)
        with open(f, "rb") as h:
            dati = h.read()
        if f.endswith("index.html"):
            dati = dati.replace(b"%TOKEN%", self.server.token.encode())
        self._rispondi(200, tipo, dati)

    def do_POST(self):
        n = self.headers.get("Content-Length", "")
        # si legge sempre, anche per dire di no: chiudere con dei byte in arrivo tronca la risposta
        corpo = self.rfile.read(int(n)) if n.isdigit() and int(n) <= MAX_RICEVUTO else None
        if not self._di_casa() or not secrets.compare_digest(self.headers.get("X-Token", ""), self.server.token):
            return self._rispondi(403)
        if urlparse(self.path).path != "/comando" or corpo is None:
            return self._rispondi(400)
        try:
            m = json.loads(corpo)
            buono = self.server.cervello.comando(m["nome"], m.get("valore"))
        except (ValueError, KeyError, TypeError, AttributeError):
            buono = False
        self._rispondi(200 if buono else 400)

    def _scheda(self):
        chiave = self.headers.get("Sec-WebSocket-Key")
        if not chiave:
            return self._rispondi(400)
        ok = base64.b64encode(hashlib.sha1((chiave + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest())
        self.wfile.write(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                         b"Sec-WebSocket-Accept: " + ok + b"\r\n\r\n")
        self.close_connection = True
        self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.connection.settimeout(30)                   # mai aspettare per sempre: ne' leggendo ne' scrivendo
        s, srv = Scheda(self.connection, self.rfile), self.server
        s.sentito = srv.cervello.ascoltato
        try:
            while (riga := s.ricevi()) is not None:
                try:
                    m = leggi(riga)
                except Sbagliato as e:
                    s.json({"t": "errore", "perche": str(e)})
                    if not s.pronta:
                        return
                    continue
                if m["t"] == "ciao":
                    if m["v"] != VERSIONE or not secrets.compare_digest(m["token"].encode(), srv.token.encode()):
                        s.json({"t": "errore", "perche": "versione" if m["v"] != VERSIONE else "token"})
                        return
                    s.suona = m.get("suono") is True
                    s.ha = {p for p in m["pezzi"] if type(p) is int}
                    s.json({"t": "benvenuto", "v": VERSIONE})
                    # insieme, senza che la casa cambi in mezzo: altrimenti quella novita' si perde
                    with srv.cervello.lucchetto:
                        s.json(srv.cervello.stato())     # prima la scena, poi le immagini che le mancano
                        s.pronta = True
                        with srv.lucchetto:
                            srv.schede.add(s)
                    for p in list(srv.cervello.pezzi.values()):
                        s.pezzo(p)
                elif s.pronta and m["t"] == "parlato":
                    s.ascolto = Ascolto(m["byte"])       # uno nuovo prende il posto di uno a meta'
                elif s.pronta:
                    srv.cervello.evento(m)
                else:
                    return
        except OSError:
            pass
        finally:
            with srv.lucchetto:
                srv.schede.discard(s)


class Porta(ThreadingHTTPServer):
    """La porta per la scheda vera, sulla rete di casa: solo /scheda, col suo token. La casa resta quella finta."""
    daemon_threads = True

    def __init__(self, srv, indirizzo, porta, token):
        if len(token) < 16:
            raise ValueError("token troppo corto")
        super().__init__((indirizzo, porta), SoloScheda)
        self.token, self.cervello, self.schede, self.lucchetto = token, srv.cervello, srv.schede, srv.lucchetto

    handle_error = Server.handle_error


class SoloScheda(Pagina):
    timeout = 10                                         # chi apre e tace non tiene occupato niente

    def do_GET(self):
        # un browser dichiara sempre da dove viene: la scheda no
        if self.path != "/scheda" or self.headers.get("Origin"):
            return self._rispondi(404)
        self._scheda()

    def do_POST(self):
        lungo = self.headers.get("Content-Length") or "0"
        if lungo.isdecimal():                            # non letto, Windows taglia la risposta a meta'
            self.rfile.read(min(int(lungo), 4096))
        self._rispondi(404)


def main():
    p = argparse.ArgumentParser(description="Simulatore di Alessio sulla scheda da 3,5 pollici")
    p.add_argument("--porta", type=int, default=8766)
    p.add_argument("--scheda", metavar="INDIRIZZO", help="indirizzo di questo PC in rete, per la scheda vera")
    p.add_argument("--porta-scheda", type=int, default=8767)
    p.add_argument("--token", help="file col token della scheda, scritto da firmware/freenove/collega.py")
    p.add_argument("--orecchio", metavar="CARTELLA", help="Whisper, per capire le parole: vedi orecchio.py")
    p.add_argument("--loghi", metavar="CARTELLA", help="i loghi delle radio: virginradio.png, radio24.png")
    p.add_argument("--bocca", metavar="CARTELLA", help="Piper, per la voce: vedi bocca.py")
    p.add_argument("--chiave", metavar="FILE", help="la chiave di Claude per le indagini, in un file fuori dal "
                   "progetto: la domanda e la casa finta vanno a Claude, a pagamento")
    p.add_argument("--claude-code", action="store_true", help="le indagini le fa Claude Code su questo PC, con il tuo "
                   "accesso; --chiave resta di riserva")
    p.add_argument("--appunti", metavar="FILE", help="le cose da sapere sulla casa: vedi examples/appunti-casa.md")
    p.add_argument("--casa-vera", metavar="FILE", help="un programma tuo, fuori dal progetto, con una funzione "
                   "strumenti() che legge la tua casa: la pagina resta solo su questo PC")
    p.add_argument("--ricorda", metavar="FILE", help="dove segnare voce, eta' e casa scelte: senza, a ogni avvio la "
                   "voce riparte spenta")
    a = p.parse_args()
    if a.scheda and not a.token:
        p.error("con --scheda serve anche --token")
    bocca = Bocca(a.bocca) if a.bocca else None
    srv, vera = Server(a.porta, parla=bocca or parla), None
    if a.loghi:
        srv.cervello.pezzi.update(leggi_loghi(srv.cervello.radio, a.loghi))
    if chiave := leggi_chiave(a.chiave) if a.chiave else "":
        srv.cervello.chiedi = chiama(chiave)
    srv.cervello.claude_code = a.claude_code
    if a.casa_vera:
        spec = importlib.util.spec_from_file_location("casa_vera", a.casa_vera)
        spec.loader.exec_module(modulo := importlib.util.module_from_spec(spec))
        srv.cervello.vera = modulo.strumenti()
    if a.appunti:
        srv.cervello.appunti = Appunti(a.appunti)
    if a.ricorda:
        srv.cervello.riprendi(a.ricorda)
    if a.orecchio:
        srv.cervello.capisci = Orecchio(a.orecchio)
    if a.scheda:
        with open(a.token, encoding="ascii") as f:
            vera = Porta(srv, a.scheda, a.porta_scheda, f.read().strip())
        threading.Thread(target=vera.serve_forever, daemon=True).start()
        print(f"Porta per la scheda: {a.scheda}:{a.porta_scheda}", flush=True)
    print(f"Simulatore pronto: http://127.0.0.1:{srv.server_address[1]}/  (Ctrl+C per fermare)", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if vera:
            vera.server_close()
        srv.server_close()
        if bocca:
            bocca.chiudi()
        if srv.cervello.capisci:
            srv.cervello.capisci.chiudi()


if __name__ == "__main__":
    main()
