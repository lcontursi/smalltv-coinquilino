r"""Il pacco delle frasi gia' dette, per una scheda che ha solo internet: voce e testo stanno dentro il firmware.

    python pacco.py POCKET-TTS MODELLO CARTELLA --nome "zio Mario" \
        [--logo virgin.png --logo radio24.png] [--whisper MODELLO]

In CARTELLA restano le frasi una per una (`clip/`), cosi' si possono riascoltare e rifare: chi c'e' gia' non si rifa'.
Con --whisper (serve faster-whisper) ogni frase viene riascoltata e, se non si capisce, ridetta fino a sei volte.
Ne esce CARTELLA/pacco.bin: lo legge firmware/freenove/src/alessio/sola.cpp, che sceglie le frasi per nome.
"""
import argparse
import difflib
import pathlib
import re
import struct
import sys
import wave

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from parole import a_parole  # noqa: E402

HZ = 16000
PASSI = [7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97,
         107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796,
         876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428,
         4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350,
         22385, 24623, 27086, 29794, 32767]
SALTI = [-1, -1, -1, -1, 2, 4, 6, 8]


def frasi(nome):
    """{nome del pezzo: testo}. I nomi li usa il firmware: se cambiano qui, cambiano anche la'."""
    a = f", {nome}" if nome else ""
    f = {"ciao": f"Ciao{a}!", "giorno": f"Buongiorno{a}!", "sera": f"Buonasera{a}!",
         "natale": f"Buon Natale{a}!", "anno": f"Buon anno{a}!",
         "oggi_s": "Oggi c'è il sole.", "oggi_n": "Oggi è nuvoloso.", "oggi_p": "Oggi piove, prendi l'ombrello.",
         "oggi_t": "Oggi sono previsti temporali, prendi l'ombrello.", "oggi_g": "Oggi è prevista neve.",
         "domani_s": "Domani c'è il sole.", "domani_n": "Domani è nuvoloso.",
         "domani_p": "Domani piove, prendi l'ombrello.",
         "domani_t": "Domani sono previsti temporali, prendi l'ombrello.", "domani_g": "Domani è prevista neve.",
         "vento_oggi": "Oggi c'è vento forte.", "vento_domani": "Domani è previsto vento forte.",
         "gelo": "Stanotte può gelare.", "caldo": "Domani fa molto più caldo di oggi.",
         "freddo": "Domani fa molto più freddo di oggi."}
    for n in range(-12, 44):
        q = "c'è un grado" if n == 1 else f"ci sono {n} gradi"
        f[f"ora_{n}"] = f"Adesso {q}."
        f[f"max_{n}"] = f"La massima è di {n} grad{'o' if n == 1 else 'i'}."
    return f


def a_voce(testo):
    """Come si legge: sul foglio resta la cifra, che occupa meno."""
    return a_parole(testo).replace("di uno grado", "di un grado")


def comprimi(x):
    """IMA ADPCM, 4 bit a campione, il primo nei bit bassi: un quarto dello spazio e quasi niente da calcolare."""
    p, i, out = 0, 0, []
    for v in np.asarray(x, int):
        s, d = PASSI[i], int(v) - p
        c = 8 if d < 0 else 0
        d, e = abs(d), s >> 3
        for bit, q in ((4, s), (2, s >> 1), (1, s >> 2)):
            if d >= q:
                c, d, e = c | bit, d - q, e + q
        p = max(-32768, min(32767, p - e if c & 8 else p + e))
        i = max(0, min(88, i + SALTI[c & 7]))
        out.append(c)
    out += [0] * (len(out) % 2)
    o = np.array(out, np.uint8)
    return (o[::2] | o[1::2] << 4).tobytes()


def stringi(x, hz):
    """Toglie il silenzio ai bordi, porta a 16 kHz e allo stesso volume."""
    p = hz // 100
    e = np.array([np.sqrt((x[i:i + p] ** 2).mean()) for i in range(0, len(x) - p, p)])
    forti = np.flatnonzero(e > e.max() * .03)
    x = x[max(0, forti[0] - 4) * p:(forti[-1] + 12) * p]
    n = round(len(x) * HZ / hz)
    y = np.fft.irfft(np.fft.rfft(x)[:n // 2 + 1], n) * n / len(x)
    forza = np.sqrt((y[abs(y) > abs(y).max() * .05] ** 2).mean())
    y = y * min(.16 / forza, .95 / abs(y).max())
    y[-400:] *= np.linspace(1, 0, 400)
    return (y * 32767).astype("<i2")


def scrivi_pacco(voci, loghi):
    """"ALP1", quanti, poi per ognuno nome (16), tipo, byte del testo, campioni, posizione; in fondo testi e dati."""
    tutto = [(k, 1, t.encode(), len(x), comprimi(x)) for k, (t, x) in voci.items()]
    tutto += [(f"logo{i}", 2, b"", w << 16 | h, d) for i, (w, h, d) in enumerate(loghi)]
    dove, testa, corpo = 8 + 32 * len(tutto), b"ALP1" + struct.pack("<I", len(tutto)), b""
    for nome, tipo, testo, misura, dati in tutto:
        if len(nome) > 15:
            raise ValueError(nome)
        testa += struct.pack("<16sHHIII", nome.encode(), tipo, len(testo), misura, dove + len(corpo), len(dati))
        corpo += testo + dati
    return testa + corpo


def parole(t):
    return re.findall(r"[a-zàèéìòù]+", a_parole(t.lower()))


def somiglia(a, b):
    return difflib.SequenceMatcher(None, " ".join(parole(a)), " ".join(parole(b))).ratio()


def main():
    p = argparse.ArgumentParser(description="Registra le frasi per una scheda con solo internet")
    p.add_argument("programma")
    p.add_argument("modello")
    p.add_argument("cartella", type=pathlib.Path)
    p.add_argument("--nome", default="", help="come Alessio chiama chi lo ha in casa")
    p.add_argument("--logo", action="append", default=[], help="loghi delle radio, nello stesso ordine di sola.cpp")
    p.add_argument("--contrario", action="store_true", help="parte dal fondo: due insieme fanno prima")
    p.add_argument("--whisper", help="cartella del modello per riascoltarsi")
    a = p.parse_args()
    clip = a.cartella / "clip"
    clip.mkdir(parents=True, exist_ok=True)
    from cosette import HZ as SUO
    from cosette import Alessio, Pocket
    dille, orecchio, voci, dubbie = None, None, {}, []
    tutte = frasi(a.nome)
    for k, t in reversed(tutte.items()) if a.contrario else tutte.items():
        detta = a_voce(t)
        f, scritto = clip / f"{k}.wav", clip / f"{k}.txt"
        if not f.exists() or not scritto.exists() or scritto.read_text(encoding="utf-8") != detta:
            dille = dille or Alessio(Pocket(a.programma, a.modello, leggero=False))
            if a.whisper and not orecchio:
                from faster_whisper import WhisperModel
                orecchio = WhisperModel(a.whisper, device="cpu", compute_type="int8")
            meglio, voto, capito = None, -1, ""
            for _ in range(6 if orecchio else 1):
                x = stringi(np.frombuffer(dille(detta), "<i2") / 32768, SUO)
                if not orecchio:
                    meglio, voto = x, 1
                    break
                s = " ".join(q.text for q in orecchio.transcribe((x / 32768).astype("float32"), language="it")[0])
                v = somiglia(detta, s)
                if v > voto:
                    meglio, voto, capito = x, v, s.strip()
                if v > .985:
                    break
            with wave.open(str(f), "wb") as w:
                w.setparams((1, 2, HZ, 0, "NONE", ""))
                w.writeframes(meglio.tobytes())
            scritto.write_text(detta, encoding="utf-8")
            dubbio = "" if voto > .985 else f"  DA SENTIRE: {t} -> {capito}"
            print(f"{k}: {len(meglio) / HZ:.1f} s{dubbio}", flush=True)
            if voto <= .985:
                dubbie.append(k)
        with wave.open(str(f)) as w:
            voci[k] = t, np.frombuffer(w.readframes(-1), "<i2")
    loghi = []
    if a.logo:
        from PIL import Image
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "apps" / "coinquilino"))
        import protocollo
        for f in a.logo:
            g = protocollo.logo_radio(Image.open(f))
            loghi.append((*g.size, protocollo.rgb565(g)))
    b = scrivi_pacco({k: voci[k] for k in tutte}, loghi)
    (a.cartella / "pacco.bin").write_bytes(b)
    durata = sum(len(x) for _, x in voci.values()) / HZ
    print(f"{len(voci)} frasi, {durata / 60:.1f} minuti, {len(b) / 1e6:.2f} MB; "
          f"da sentire: {', '.join(dubbie) or 'nessuna'}")


if __name__ == "__main__":
    main()
