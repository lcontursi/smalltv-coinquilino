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
    "vista": {"id": int},                      # la frase (o la bottiglia) e' stata letta o chiusa
    "foglio": {"id": int, "gesto": str},       # ricorda, basta
    "luce": {"stanza": str, "accesa": bool},
    "volume": {"valore": int},
    "musica_va": {"secondi": int},
    "disegno": {"dove": str, "tratti": list},  # terrazza, amico
    "vivo": {},
}
MAX_TESTO = 300
FOGLIO = (312, 222)                            # misure del foglio da disegno
MAX_TRATTI, MAX_PUNTI, COLORI = 200, 1500, 3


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
    if m["t"] in VALORI and not VALORI[m["t"]](m):
        raise Sbagliato(f"{m['t']}: valore non ammesso")
    return m


def tratti_buoni(tratti):
    """Un disegno: [[colore, x, y, x, y, ...], ...], tutto in numeri interi dentro il foglio."""
    if not 0 < len(tratti) <= MAX_TRATTI:
        return False
    punti = 0
    for t in tratti:
        if not isinstance(t, list) or len(t) < 3 or len(t) % 2 == 0 or any(type(n) is not int for n in t):
            return False
        punti += len(t) // 2
        if not 0 <= t[0] < COLORI or punti > MAX_PUNTI:
            return False
        if any(not 0 <= x <= FOGLIO[0] for x in t[1::2]) or any(not 0 <= y <= FOGLIO[1] for y in t[2::2]):
            return False
    return True


VALORI = {
    "foglio": lambda m: m["gesto"] in ("ricorda", "basta"),
    "volume": lambda m: 0 <= m["valore"] <= 100,
    "musica_va": lambda m: 0 <= m["secondi"] < 86400,
    "disegno": lambda m: m["dove"] in ("terrazza", "amico") and tratti_buoni(m["tratti"]),
}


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
