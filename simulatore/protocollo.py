"""Il protocollo fra la app (il cervello) e la scheda: vedi PROTOCOLLO.md.

Testo = messaggi JSON con il campo "t". Binario = pezzi d'immagine, a blocchi numerati.
"""
import json
import struct
import zlib

VERSIONE = 1
BLOCCO = 4096                                  # byte d'immagine per blocco
TESTA = struct.Struct("<2sBBIII")              # "AL", versione, tipo, id (= crc), posizione, totale
TIPO_PEZZO = 1

# Cosa puo' mandare la scheda: campo -> tipo. Tutto il resto si scarta.
DALLA_SCHEDA = {
    "ciao": {"v": int, "token": str, "pezzi": list},
    "tocco": {"cosa": str, "gesto": str},
    "risposta": {"id": int, "si": bool},
    "testo": {"testo": str},
    "vista": {"id": int},                      # la frase e' stata letta o chiusa
    "vivo": {},
}
MAX_TESTO = 300


class Sbagliato(ValueError):
    """Un messaggio che non rispetta il protocollo."""


def leggi(riga):
    """Un messaggio della scheda, controllato campo per campo."""
    try:
        m = json.loads(riga)
    except (ValueError, RecursionError) as e:
        raise Sbagliato("non e' JSON") from e
    if not isinstance(m, dict) or not isinstance(m.get("t"), str) or m["t"] not in DALLA_SCHEDA:
        raise Sbagliato("tipo sconosciuto")
    for campo, tipo in DALLA_SCHEDA[m["t"]].items():
        v = m.get(campo)
        if not isinstance(v, tipo) or (tipo is int and isinstance(v, bool)):
            raise Sbagliato(f"{m['t']}: campo {campo} mancante o sbagliato")
        if tipo is str and len(v) > MAX_TESTO:
            raise Sbagliato(f"{m['t']}: {campo} troppo lungo")
    return m


def rgb565(img):
    """Un'immagine Pillow nei byte che lo schermo mangia: RGB565, byte alto per primo."""
    px = img.convert("RGB").tobytes()
    out = bytearray(len(px) // 3 * 2)
    for i, j in zip(range(0, len(px), 3), range(0, len(out), 2), strict=True):
        v = (px[i] >> 3) << 11 | (px[i + 1] >> 2) << 5 | px[i + 2] >> 3
        out[j], out[j + 1] = v >> 8, v & 255
    return bytes(out)


class Pezzo:
    """Un'immagine pronta da mandare. L'id e' il crc dei byte: stesso id, stessa immagine."""

    def __init__(self, img, uso):
        self.uso, (self.largo, self.alto) = uso, img.size
        self.dati = rgb565(img)
        self.id = zlib.crc32(self.dati)

    def annuncio(self):
        return {"t": "pezzo", "id": self.id, "uso": self.uso, "largo": self.largo, "alto": self.alto,
                "formato": "rgb565", "byte": len(self.dati)}

    def blocchi(self):
        tot = len(self.dati)
        for pos in range(0, tot, BLOCCO):
            yield TESTA.pack(b"AL", VERSIONE, TIPO_PEZZO, self.id, pos, tot) + self.dati[pos:pos + BLOCCO]
