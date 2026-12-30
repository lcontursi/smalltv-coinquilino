"""Il simulatore: un server solo su 127.0.0.1. Avvio: python simulatore/servi.py, poi aprire l'indirizzo."""
import argparse
import base64
import hashlib
import json
import os
import secrets
import socket
import struct
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
from cervello import Cervello  # noqa: E402
from protocollo import VERSIONE, Sbagliato, leggi  # noqa: E402

WEB = os.path.join(QUI, "web")
TIPI = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8", ".ttf": "font/ttf", ".txt": "text/plain; charset=utf-8"}
MAX_RICEVUTO = 64 * 1024
VIVO = 5                                                 # ogni quanti secondi la app dice "ci sono"


class Scheda:
    """Una scheda collegata (WebSocket, RFC 6455)."""

    def __init__(self, sock, leggi_da):
        self.sock, self.da, self.scrive, self.pronta, self.ha = sock, leggi_da, threading.Lock(), False, set()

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


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, porta=8766, token=None):
        super().__init__(("127.0.0.1", porta), Pagina)
        self.token = token or secrets.token_urlsafe(16)   # nuovo a ogni avvio, mai scritto su disco
        self.schede, self.lucchetto = set(), threading.Lock()
        self.cervello = Cervello(self.a_tutte, self.pezzo_a_tutte)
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
        if not self._di_casa() or not secrets.compare_digest(self.headers.get("X-Token", ""), self.server.token):
            return self._rispondi(403)
        if urlparse(self.path).path != "/comando" or not n.isdigit() or int(n) > MAX_RICEVUTO:
            return self._rispondi(400)
        try:
            m = json.loads(self.rfile.read(int(n)))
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
                    s.ha = {p for p in m["pezzi"] if type(p) is int}
                    s.json({"t": "benvenuto", "v": VERSIONE})
                    s.json(srv.cervello.stato())         # prima la scena, poi le immagini che le mancano
                    s.pronta = True
                    with srv.lucchetto:
                        srv.schede.add(s)
                    for p in list(srv.cervello.pezzi.values()):
                        s.pezzo(p)
                elif s.pronta:
                    srv.cervello.evento(m)
                else:
                    return
        except OSError:
            pass
        finally:
            with srv.lucchetto:
                srv.schede.discard(s)


def main():
    p = argparse.ArgumentParser(description="Simulatore di Alessio sulla scheda da 3,5 pollici")
    p.add_argument("--porta", type=int, default=8766)
    srv = Server(p.parse_args().porta)
    print(f"Simulatore pronto: http://127.0.0.1:{srv.server_address[1]}/  (Ctrl+C per fermare)", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
