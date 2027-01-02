"""Le stesse indagini fatte da Claude Code sul PC di casa, con l'abbonamento di chi ci abita. L'API resta di riserva.

Ogni casa usa il proprio Claude Code, con il proprio accesso: qui non si legge, non si chiede e non si conserva nessuna
credenziale. Si lancia `claude -p` senza nessuno dei suoi strumenti (niente comandi, niente file, niente rete) e gli si
danno solo le letture di indagine.Strumenti, con un piccolo server MCP che vive su 127.0.0.1 quanto la domanda.
Se all'avvio dichiara anche un solo strumento in piu', si ferma tutto prima di usare la risposta.
"""
import hmac
import json
import os
import secrets
import shutil
import subprocess
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from indagine import BASTA, ELENCO, MODELLO, REGOLE, Indagine, NonRiuscita, Strumenti

ATTESA = 150                                             # secondi, poi tocca alla riserva
LETTURE = 24
RIPROVA = 600                                            # dopo un guasto, per un po' si va dritti alla riserva
NOSTRI = {f"mcp__casa__{x['name']}" for x in ELENCO}
# di questo ambiente passa solo quello che dice dov'e' l'accesso di Claude Code. Una chiave API no: pagherebbe lei
TENUTE = ("CLAUDE_CONFIG_DIR", "CLAUDE_CODE_OAUTH_TOKEN")


class _Letture(ThreadingHTTPServer):
    """Il server MCP: tre metodi, un gettone nuovo ogni volta, solo da questo PC."""
    daemon_threads = True

    def __init__(self, strumenti):
        super().__init__(("127.0.0.1", 0), _Porta)
        self.strumenti, self.fatte, self.gettone = strumenti, [], secrets.token_urlsafe(32)
        self.lucchetto = threading.Lock()

    def rispondi(self, m):
        metodo, p = m.get("method"), m.get("params") or {}
        if metodo == "initialize":
            return {"protocolVersion": p.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}},
                    "serverInfo": {"name": "casa", "version": "1"}}
        if metodo == "ping":
            return {}
        if metodo == "tools/list":
            return {"tools": [{"name": x["name"], "description": x["description"], "inputSchema": x["input_schema"],
                               "annotations": {"readOnlyHint": True}} for x in ELENCO]}
        if metodo == "tools/call":
            with self.lucchetto:                         # una lettura alla volta: la casa ha una connessione sola
                nome, dati = p.get("name"), p.get("arguments") or {}
                testo, errore = self.strumenti.usa(nome, dati) if len(self.fatte) < LETTURE else (BASTA, True)
                self.fatte.append({"strumento": nome, "dati": dati, "caratteri": len(testo), "errore": errore})
            return {"content": [{"type": "text", "text": testo}], "isError": errore}
        return None


class _Porta(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _fine(self, codice, dati=b""):
        self.send_response(codice)
        if dati:
            self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(dati)))
        self.end_headers()
        self.wfile.write(dati)

    def do_GET(self):
        self._fine(405)

    do_DELETE = do_GET

    def do_POST(self):
        corpo = self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 1_000_000))
        if not hmac.compare_digest(self.headers.get("Authorization", "").encode(),
                                   f"Bearer {self.server.gettone}".encode()):
            return self._fine(401)
        try:
            m = json.loads(corpo)
            if "id" not in m:                            # un avviso: non vuole risposta
                return self._fine(202)
            r = self.server.rispondi(m)
        except Exception as e:                           # lo sa il modello, non si appende niente
            r = {"content": [{"type": "text", "text": f"Lettura non riuscita: {type(e).__name__}"}], "isError": True}
        esito = {"result": r} if r is not None else {"error": {"code": -32601, "message": "metodo sconosciuto"}}
        self._fine(200, json.dumps({"jsonrpc": "2.0", "id": m.get("id") if isinstance(m, dict) else None, **esito})
                   .encode())


class IndagineClaudeCode:
    """Come Indagine: chiedi() la comincia, un altro chiedi() la continua."""

    def __init__(self, fonte, comando=("claude",), modello=MODELLO, attesa=ATTESA, strumenti=None, appunti=None):
        self.strumenti, self.appunti = strumenti or Strumenti(fonte), appunti
        self.comando, self.modello, self.attesa = list(comando), modello, attesa
        self.prima, self.costo = "", 0.                  # quello che ci si e' gia' detti; non si paga a domanda

    def chiedi(self, domanda):
        inizio, s = time.monotonic(), self.strumenti
        srv = _Letture(s)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": .05}, daemon=True).start()
        vuota = tempfile.mkdtemp(prefix="alessio-")      # vuota: niente CLAUDE.md, niente progetto
        try:
            intera = self.prima + domanda
            if self.appunti:
                intera = self.appunti.davanti(intera)
            testo, giri = self._lancia(srv, vuota, s.ripulito(intera))
        finally:
            srv.shutdown()
            srv.server_close()
            shutil.rmtree(vuota, ignore_errors=True)
        breve, resoconto = Indagine._leggi(testo)
        self.prima = (f"Poco fa ti hanno chiesto: {domanda}\nHai risposto: {breve}\n{resoconto}\n\n"
                      "Adesso ti chiedono: ")
        breve, resoconto = (s.svela(s.ripulito(t)) for t in (breve, resoconto))
        return {"breve": breve, "resoconto": resoconto, "letture": srv.fatte, "giri": giri, "costo": 0.,
                "secondi": time.monotonic() - inizio, "chi": "Claude Code"}

    def _lancia(self, srv, vuota, domanda):
        conf = os.path.join(vuota, "mcp.json")
        with open(conf, "w", encoding="utf-8") as f:
            json.dump({"mcpServers": {"casa": {"type": "http", "url": f"http://127.0.0.1:{srv.server_address[1]}/mcp",
                                               "headers": {"Authorization": f"Bearer {srv.gettone}"}}}}, f)
        riga = [*self.comando, "-p", "--model", self.modello, "--effort", "medium", "--system-prompt", REGOLE,
                "--tools", "", "--restricted", "--strict-mcp-config", "--mcp-config", conf,
                "--allowedTools", ",".join(sorted(NOSTRI)), "--permission-prompts", "none", "--disable-slash-commands",
                "--no-chrome", "--no-session-persistence", "--max-turns", str(LETTURE * 2),
                "--output-format", "stream-json", "--verbose"]
        ambiente = {k: v for k, v in os.environ.items()
                    if k in TENUTE or not k.upper().startswith(("CLAUDE", "ANTHROPIC"))}
        try:
            p = subprocess.Popen(riga, cwd=vuota, env=ambiente, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace",
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except OSError as e:
            raise NonRiuscita("Claude Code non c'e' su questo PC") from e
        sveglia = threading.Timer(self.attesa, p.kill)
        sveglia.start()
        try:
            return self._ascolta(p, domanda)
        finally:
            scaduto = not sveglia.is_alive()
            sveglia.cancel()
            if p.poll() is None:
                p.kill()
            p.wait()
            p.stdout.close()
            if scaduto:
                raise NonRiuscita("Claude Code ci ha messo troppo")

    @staticmethod
    def _ascolta(p, domanda):
        try:
            p.stdin.write(domanda)
            p.stdin.close()
        except OSError:
            pass                                         # e' gia' uscito: lo dice la lettura qui sotto
        chiuso = False
        for riga in p.stdout:
            try:
                m = json.loads(riga)
            except ValueError:
                continue
            if m.get("type") == "system" and m.get("subtype") == "init":
                troppi = set(m.get("tools") or ()) - NOSTRI
                if troppi:
                    raise NonRiuscita("Claude Code aveva strumenti che non doveva avere: " + ", ".join(sorted(troppi)))
                chiuso = True
            elif m.get("type") == "result":
                if m.get("is_error") or m.get("subtype") != "success":
                    raise NonRiuscita(f"Claude Code: {str(m.get('result') or m.get('subtype'))[:200]}")
                if not chiuso:
                    raise NonRiuscita("Claude Code non ha detto quali strumenti aveva")
                return m.get("result") or "", m.get("num_turns") or 0
        raise NonRiuscita("Claude Code si e' fermato senza rispondere")


class ConRiserva:
    """Prima Claude Code; se non ce la fa, l'API. Chi ha risposto e' scritto in "chi"."""
    _fermo_fino = 0.                                     # vale per tutte: se l'accesso e' scaduto, lo e' per tutte

    def __init__(self, prima, riserva=None):
        self.prima, self.riserva = prima, riserva

    @property
    def costo(self):
        return self.riserva.costo if self.riserva else 0.

    def chiedi(self, domanda):
        perche = "Claude Code non rispondeva poco fa"
        if not self.riserva or time.monotonic() >= ConRiserva._fermo_fino:
            try:
                return self.prima.chiedi(domanda)
            except NonRiuscita as e:
                if not self.riserva:
                    raise
                perche, ConRiserva._fermo_fino = str(e), time.monotonic() + RIPROVA
        return {**self.riserva.chiedi(domanda), "chi": "API", "perche": perche}
