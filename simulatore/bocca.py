"""La voce di Piper, in un programma a parte e senza rete: servi.py --bocca CARTELLA.

CARTELLA contiene `venv` (con piper-tts) e `voci` (un file .onnx col suo .json). Senza --bocca parla la voce di Windows.
"""
import base64
import glob
import json
import os
import struct
import sys

from orecchio import Orecchio


class Bocca(Orecchio):
    """bocca(testo, eta) -> PCM 16 bit mono a 16 kHz, o None. Come l'orecchio: resta acceso e se cade riparte."""

    def __init__(self, cartella, comando=None):
        voce = next(iter(sorted(glob.glob(os.path.join(cartella, "voci", "*.onnx")))), "")
        python = os.path.join(cartella, "venv", "Scripts", "python.exe")
        super().__init__(cartella, comando or [python, os.path.abspath(__file__), voce])

    def __call__(self, testo, eta=None):                      # Piper non cambia tono: bimbo e ragazzo parlano uguale
        return base64.b64decode(super().__call__(testo.encode()) or "") or None


def a_16k(x, hz):
    """Ricampiona la frase intera togliendo prima le frequenze che a 16 kHz non ci stanno."""
    import numpy as np
    n = round(len(x) * 16000 / hz)
    return np.fft.irfft(np.fft.rfft(x)[:n // 2 + 1], n) * n / len(x)


def lavora(voce):                                             # gira nell'altro Python, quello con piper
    import numpy as np
    from piper import PiperVoice
    v, da, a = PiperVoice.load(voce), sys.stdin.buffer, sys.stdout
    while len(n := da.read(4)) == 4:
        testo = da.read(struct.unpack("<I", n)[0]).decode()
        x = np.concatenate([c.audio_float_array for c in v.synthesize(testo)] or [np.zeros(0)])
        if len(x):
            x = a_16k(x, v.config.sample_rate)
        pcm = (np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()
        a.write(json.dumps({"testo": base64.b64encode(pcm).decode()}) + "\n")
        a.flush()


if __name__ == "__main__":
    lavora(sys.argv[1])
