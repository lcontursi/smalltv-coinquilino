"""La voce di riserva di Alessio, senza internet: Riccardo di Piper reso ragazzino, offerto a Home Assistant.

Parla il protocollo Wyoming, come Piper e Whisper: in Home Assistant si aggiunge con l'integrazione
"Wyoming Protocol" (indirizzo e porta) e compare come un'entita' tts. Vedi LEGGIMI.md qui accanto.
"""
import argparse
import json
import socketserver
import threading

NOTA, TIMBRO, VIVO = 275, 1.25, 1.4                           # altezza in Hz, gola piu' corta, intonazione piu' mossa
RITMO, HZ, PEZZO, MAX_TESTO = 1.12, 16000, 8192, 1000
FONTE = {"name": "rhasspy/piper-voices", "url": "https://huggingface.co/rhasspy/piper-voices"}
INFO = {"tts": [{"name": "Riccardo ragazzino", "description": "Voce di Alessio senza internet", "attribution": FONTE,
                 "installed": True, "version": "1", "voices": [
                     {"name": "riccardo-ragazzino", "description": "Riccardo ragazzino", "attribution": FONTE,
                      "installed": True, "version": "1", "languages": ["it-IT"]}]}]}


def giovane(x, nota=NOTA, timbro=TIMBRO, vivo=VIVO, hz=HZ):
    """Cambia separatamente l'altezza, il timbro e quanto sale e scende la voce."""
    import numpy as np
    import pyworld as w
    x = np.asarray(x, dtype=np.float64)
    f, t = w.harvest(x, hz, f0_floor=70, f0_ceil=400)
    f = w.stonemask(x, f, t, hz)
    suona = f > 0
    if not suona.any():                                       # solo silenzio o fruscio: niente da ringiovanire
        return x
    spettro, fiato = w.cheaptrick(x, f, t, hz), w.d4c(x, f, t, hz)
    k = np.arange(spettro.shape[1])
    spettro = np.exp(np.array([np.interp(k / timbro, k, r) for r in np.log(spettro)]))
    fiato = np.clip(np.array([np.interp(k / timbro, k, r) for r in fiato]), 0, 1)
    media, g = np.exp(np.log(f[suona]).mean()), np.zeros_like(f)
    g[suona] = np.clip(nota * (f[suona] / media) ** vivo, nota * .6, nota * 1.9)
    y = w.synthesize(g, np.ascontiguousarray(spettro), np.ascontiguousarray(fiato), hz)
    return y * .85 / max(abs(y).max(), 1e-6)


class Riccardo:
    """riccardo(testo) -> PCM 16 bit mono a 16 kHz. Una frase alla volta: il modello resta in memoria."""

    def __init__(self, modello):
        try:
            from piper_tts import PiperVoice, SynthesisConfig
        except ImportError:
            from piper import PiperVoice, SynthesisConfig
        self.voce, self.lucchetto = PiperVoice.load(modello), threading.Lock()
        if self.voce.config.sample_rate != HZ:
            raise SystemExit(f"serve un modello a {HZ} Hz: questo e' a {self.voce.config.sample_rate}")
        self.modi = SynthesisConfig(length_scale=RITMO, noise_scale=.75, noise_w_scale=.85)

    def __call__(self, testo):
        import numpy as np
        with self.lucchetto:
            pezzi = [c.audio_float_array for c in self.voce.synthesize(testo, self.modi)]
            if not pezzi:
                return b""
            return (np.clip(giovane(np.concatenate(pezzi)), -1, 1) * 32767).astype("<i2").tobytes()


def leggi(f):
    """Un evento Wyoming: una riga JSON, poi i dati e l'audio se ci sono. None = ha chiuso."""
    riga = f.readline(65536)
    if not riga:
        return None
    e = json.loads(riga)
    dati = e.get("data") or {}
    lungo, audio = int(e.get("data_length") or 0), int(e.get("payload_length") or 0)
    if not (0 <= lungo <= 65536 and 0 <= audio <= 65536):
        raise ValueError("evento troppo grande")
    if lungo:
        dati.update(json.loads(f.read(lungo)))
    f.read(audio)
    return e["type"], dati


def scrivi(f, tipo, dati=None, audio=b""):
    d = json.dumps(dati or {}).encode()
    f.write(json.dumps({"type": tipo, "version": "1.0.0", "data_length": len(d), "payload_length": len(audio)}).encode()
            + b"\n" + d + audio)
    f.flush()


class Cliente(socketserver.StreamRequestHandler):
    timeout = 60

    def handle(self):
        try:
            while e := leggi(self.rfile):
                tipo, dati = e
                if tipo == "describe":
                    scrivi(self.wfile, "info", self.server.info)
                elif tipo == "ping":
                    scrivi(self.wfile, "pong", dati)
                elif tipo == "synthesize":
                    self.parla(str(dati.get("text") or "").strip()[:MAX_TESTO])
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass                                              # chi parla male o se ne va: si chiude e basta

    def parla(self, testo):
        try:
            pcm = self.server.voce(testo) if testo else b""
        except Exception as e:                                # Home Assistant deve saperlo, per passare oltre
            print(f"frase non riuscita: {type(e).__name__}", flush=True)
            return scrivi(self.wfile, "error", {"text": "frase non riuscita", "code": type(e).__name__})
        modo = {"rate": self.server.hz, "width": 2, "channels": 1}
        scrivi(self.wfile, "audio-start", modo)
        for i in range(0, len(pcm), PEZZO):
            scrivi(self.wfile, "audio-chunk", modo, pcm[i:i + PEZZO])
        scrivi(self.wfile, "audio-stop")


class Servizio(socketserver.ThreadingTCPServer):
    daemon_threads, allow_reuse_address = True, False

    def __init__(self, dove, voce, info=INFO, hz=HZ):
        self.voce, self.info, self.hz = voce, info, hz
        super().__init__(dove, Cliente)


def main():
    p = argparse.ArgumentParser(description="La voce di Alessio senza internet, per Home Assistant (Wyoming)")
    p.add_argument("modello", help="it_IT-riccardo-x_low.onnx, con il suo .onnx.json accanto")
    p.add_argument("--indirizzo", default="127.0.0.1", help="0.0.0.0 solo se Home Assistant sta su un'altra macchina")
    p.add_argument("--porta", type=int, default=10210)
    a = p.parse_args()
    with Servizio((a.indirizzo, a.porta), Riccardo(a.modello)) as s:
        print(f"Riccardo pronto su {a.indirizzo}:{a.porta}", flush=True)
        try:
            s.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
