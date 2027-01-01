"""Dalla voce alle parole con Whisper, in un programma a parte e senza rete: servi.py --orecchio CARTELLA.

CARTELLA contiene `venv` (con faster-whisper) e `small` (il modello). Nella casa vera e' ancora da scegliere chi lo fa.
"""
import json
import os
import struct
import subprocess
import sys
import threading

TEMPO = 30                                     # secondi: oltre si rinuncia, e si riparte da capo


class Orecchio:
    """orecchio(pcm) -> le parole, o None. Il modello resta caricato; una voce per volta."""

    def __init__(self, cartella, comando=None):
        python = os.path.join(cartella, "venv", "Scripts", "python.exe")
        self.comando = comando or [python, "-I", os.path.abspath(__file__), os.path.join(cartella, "small")]
        self.turno, self.p = threading.Lock(), None
        self._accendi()

    def _accendi(self):
        ambiente = {**os.environ, "HF_HUB_OFFLINE": "1", "PYTHONIOENCODING": "utf-8"}
        try:
            self.p = subprocess.Popen(self.comando, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.DEVNULL, env=ambiente)
        except OSError:
            self.p = None

    def __call__(self, pcm):
        with self.turno:
            if not self.p or self.p.poll() is not None:
                self._accendi()
            if not self.p:
                return None
            guardia = threading.Timer(TEMPO, self.p.kill)
            guardia.start()
            try:
                self.p.stdin.write(struct.pack("<I", len(pcm)) + pcm)
                self.p.stdin.flush()
                return json.loads(self.p.stdout.readline())["testo"] or None
            except (OSError, ValueError, KeyError, TypeError):
                self.p.kill()                  # caduto o confuso: la prossima volta si riparte
                self.p.wait()
                return None
            finally:
                guardia.cancel()

    def chiudi(self):
        if self.p:
            self.p.kill()


def lavora(modello):                           # gira nell'altro Python, quello con faster-whisper
    import numpy as np
    from faster_whisper import WhisperModel
    w = WhisperModel(modello, device="cpu", compute_type="int8", cpu_threads=6, local_files_only=True)
    da, a = sys.stdin.buffer, sys.stdout
    while len(n := da.read(4)) == 4:
        pcm = np.frombuffer(da.read(struct.unpack("<I", n)[0]), "<i2").astype("float32") / 32768
        pcm = (pcm - pcm.mean()) * min(30, .5 / max(1e-4, float(np.abs(pcm).max())))      # la voce lontana arriva piano
        pezzi, _ = w.transcribe(pcm, language="it", beam_size=5, vad_filter=True, condition_on_previous_text=False)
        # dove non c'e' una voce Whisper inventa frasi intere: meglio non aver capito
        buoni = [p.text.strip() for p in pezzi if p.no_speech_prob < .6 and p.avg_logprob > -1]
        a.write(json.dumps({"testo": " ".join(buoni)}) + "\n")
        a.flush()


if __name__ == "__main__":
    lavora(sys.argv[1])
