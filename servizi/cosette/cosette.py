"""La voce di Alessio, in casa e senza account: Cosette di Pocket TTS resa ragazzino, offerta a Home Assistant.

Tiene acceso il programma pocket-tts (solo su questo computer), gli da' il testo con i numeri a parole, ritocca la
voce e la offre col protocollo Wyoming, lo stesso di Riccardo. Vedi LEGGIMI.md qui accanto.
"""
import argparse
import atexit
import os
import pathlib
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import numpy as np

QUI = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(QUI), str(QUI.parent / "riccardo")]
from giovane import giovane, senza_rincorsa  # noqa: E402
from parole import a_parole  # noqa: E402
from riccardo import Servizio  # noqa: E402

NOTA, TIMBRO, HZ = 245, 1.08, 24000
RINCORSA = "Allora. "                                         # inciampa sulle prime parole: questa poi si taglia
FONTE = {"name": "Kyutai Pocket TTS (CC BY 4.0)",
         "url": "https://huggingface.co/kyutai/pocket-tts-without-voice-cloning"}
INFO = {"tts": [{"name": "Alessio", "description": "La voce di Alessio, in casa", "attribution": FONTE,
                 "installed": True, "version": "1", "voices": [
                     {"name": "alessio", "description": "Alessio", "attribution": FONTE,
                      "installed": True, "version": "1", "languages": ["it-IT"]}]}]}


class Pocket:
    """Il programma pocket-tts, acceso una volta sola; se cade riparte alla frase dopo."""

    def __init__(self, programma, modello, leggero=True):
        modello = pathlib.Path(modello).resolve()
        voce = modello / "embeddings" / "cosette.safetensors"
        for f in (pathlib.Path(programma), modello / "model.safetensors", modello / "tokenizer.json", voce):
            if not f.is_file():
                raise SystemExit(f"manca {f}")
        testo = (QUI / "italian_24l.yaml").read_text(encoding="utf-8").replace("{MODELLO}", modello.as_posix())
        fd, self.config = tempfile.mkstemp(suffix=".yaml")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(testo)
        self.comando = [str(programma), "serve", "--host", "127.0.0.1", "--config", self.config,
                        "--default-voice", str(voce), *(["--quantize"] if leggero else [])]
        self.p = self.porta = None
        atexit.register(self.spegni)

    def accendi(self, attesa=60):
        if self.p and self.p.poll() is None:
            return
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.porta = s.getsockname()[1]
        self.p = subprocess.Popen([*self.comando, "--port", str(self.porta)], stdin=subprocess.DEVNULL,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                  env={**os.environ, "HF_HUB_OFFLINE": "1"})
        fine = time.time() + attesa
        while time.time() < fine and self.p.poll() is None:
            try:
                socket.create_connection(("127.0.0.1", self.porta), 1).close()
                return
            except OSError:
                time.sleep(.2)
        self.p.kill()
        raise RuntimeError("pocket-tts non si accende")

    def spegni(self):
        if self.p and self.p.poll() is None:
            self.p.kill()
            self.p.wait()
        pathlib.Path(self.config).unlink(missing_ok=True)

    def __call__(self, testo):
        self.accendi()
        dati = urllib.parse.urlencode({"text": testo}).encode()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.porta}/tts", dati, 60) as r:
                b = r.read()[44:]                             # la testata dice una lunghezza finta: si salta
        except (urllib.error.URLError, OSError):
            self.p.kill()                                     # bloccato o caduto: alla prossima si riaccende
            raise
        return np.frombuffer(b[:len(b) // 2 * 2], "<i2") / 32768


class Alessio:
    """alessio(testo) -> PCM 16 bit mono a 24 kHz. Una frase alla volta."""

    def __init__(self, pocket):
        self.pocket, self.lucchetto = pocket, threading.Lock()

    def __call__(self, testo):
        testo = a_parole(testo)
        if not any(c.isalpha() for c in testo):
            return b""
        with self.lucchetto:
            x = senza_rincorsa(self.pocket(RINCORSA + testo), HZ)
            if x is None:                                     # non si capisce dove tagliare: meglio un inizio incerto
                x = self.pocket(testo)                        # che una parola persa
        if not len(x):
            return b""
        y = giovane(x, HZ, NOTA, TIMBRO)
        return (np.clip(y * .85 / max(abs(y).max(), 1e-3), -1, 1) * 32767).astype("<i2").tobytes()


def main():
    p = argparse.ArgumentParser(description="La voce di Alessio in casa, per Home Assistant (Wyoming)")
    p.add_argument("programma", help="il file pocket-tts (pocket-tts.exe su Windows)")
    p.add_argument("modello", help="cartella con model.safetensors, tokenizer.json, embeddings/cosette.safetensors")
    p.add_argument("--indirizzo", default="127.0.0.1", help="0.0.0.0 solo se Home Assistant sta su un'altra macchina")
    p.add_argument("--porta", type=int, default=10211)
    p.add_argument("--pieno", action="store_true", help="calcoli a 32 bit: 1,6 GB di memoria, piu' lento")
    a = p.parse_args()
    pocket = Pocket(a.programma, a.modello, not a.pieno)
    pocket.accendi()
    with Servizio((a.indirizzo, a.porta), Alessio(pocket), INFO, HZ) as s:
        print(f"la voce di Alessio e' pronta su {a.indirizzo}:{a.porta}", flush=True)
        try:
            s.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
