"""Prepara le schermate della prova: dai PNG in dati/ ai .bin da mettere nel firmware.

Ogni schermata e' gia' girata come la vuole il pannello (320x480 verticale) e coi byte scambiati:
il pixel logico (x, y) di 480x320 sta in [x * 320 + 319 - y]. Cosi' la scheda copia e basta.
"""
import struct
import wave
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import Image, ImageDraw, ImageFont

QUI = Path(__file__).parent
DATI = QUI / "dati"
FONT = QUI.parents[1] / "apps" / "coinquilino" / "fonts" / "Fredoka.ttf"
BLU, CREMA, CORALLO, GIALLO = "#1F3A5F", "#FFF6E0", "#E98F72", "#FFD977"


def carattere(n):
    f = ImageFont.truetype(str(FONT), n)
    f.set_variation_by_axes([600, 100])
    return f


def scrivi(img, nome):
    img = img.convert("RGB").transpose(Image.Transpose.ROTATE_270)      # (x, y) -> (319 - y, x)
    fuori = bytearray()
    for r, g, b in zip(*(c.tobytes() for c in img.split()), strict=True):
        fuori += ((r & 0xF8) << 8 | (g & 0xFC) << 3 | b >> 3).to_bytes(2, "big")
    (DATI / f"{nome}.bin").write_bytes(fuori)


def tasto(d, box, testo, fondo=GIALLO, colore=BLU):
    d.rounded_rectangle(box, 16, fill=fondo)
    d.text(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), testo, colore, carattere(30), "mm")


def colori():
    img = Image.new("RGB", (480, 320), "black")
    d = ImageDraw.Draw(img)
    for i, (c, n, t) in enumerate((("#FF0000", "ROSSO", "white"), ("#00FF00", "VERDE", "black"),
                                   ("#0000FF", "BLU", "white"), ("#FFFFFF", "BIANCO", "black"))):
        d.rectangle((i * 120, 0, i * 120 + 119, 169), fill=c)
        d.text((i * 120 + 60, 85), n, t, carattere(27), "mm")
    for x in range(480):
        v = x * 255 // 479
        d.line((x, 170, x, 219), fill=(v, v, v))
    d.rectangle((0, 0, 479, 319), outline="#FFD977", width=2)
    d.text((24, 268), "Tutto giusto?", CREMA, carattere(32), "lm")
    tasto(d, (310, 234, 464, 304), "Avanti")
    scrivi(img, "colori")


def tocco():
    img = Image.new("RGB", (480, 320), BLU)
    d = ImageDraw.Draw(img)
    for x, y in ((40, 40), (440, 40), (40, 280), (440, 280), (240, 160)):
        d.ellipse((x - 20, y - 20, x + 20, y + 20), outline=CREMA, width=3)
        d.line((x - 10, y, x + 10, y), CREMA, 3)
        d.line((x, y - 10, x, y + 10), CREMA, 3)
    d.text((240, 76), "Tocca le 5 croci, poi disegna", CREMA, carattere(25), "mm")
    tasto(d, (163, 234, 317, 304), "Avanti")
    scrivi(img, "tocco")


def suono():
    img = Image.new("RGB", (480, 320), CORALLO)
    d = ImageDraw.Draw(img)
    d.text((24, 44), "Volume", CREMA, carattere(40), "lm")
    d.rounded_rectangle((24, 120, 456, 170), 25, fill=BLU)
    tasto(d, (16, 234, 160, 304), "Suono")
    tasto(d, (168, 234, 312, 304), "Voce")
    tasto(d, (320, 234, 464, 304), "Avanti")
    scrivi(img, "suono")


def cifre():
    """Dieci cifre da 40x56, un byte di trasparenza per pixel."""
    fuori = bytearray()
    for n in "0123456789":
        c = Image.new("L", (40, 56))
        ImageDraw.Draw(c).text((20, 28), n, 255, carattere(56), "mm")
        fuori += c.tobytes()
    (DATI / "cifre.bin").write_bytes(fuori)


def fredoka():
    """Le lettere come curve: quante normali e quante grasse, l'indice, poi i contorni (x * 2 + "sulla curva", y)."""
    lettere = [chr(n) for n in range(32, 127)] + list("àèéìíòóùúÀÈÉÌÒÙçÇñäöüßâêîôû°·–—‘’“”…€«»")
    tutte = [(600, lettere), (700, lettere)]
    inizio = 4 + 8 * sum(len(q) for _, q in tutte)
    indice, curve = struct.pack("<HH", *(len(q) for _, q in tutte)), b""
    for peso, quali in tutte:
        f = instantiateVariableFont(TTFont(FONT), {"wght": peso, "wdth": 100})
        nomi, glifi, k = f.getBestCmap(), f["glyf"], 1000 / f["head"].unitsPerEm
        for ch in quali:
            nome = nomi.get(ord(ch))
            assert nome, f"Fredoka non ha {ch!r}"
            punti, fini, segni = glifi[nome].getCoordinates(glifi)
            indice += struct.pack("<HhI", ord(ch), round(f["hmtx"][nome][0] * k), inizio + len(curve))
            curve += struct.pack("<h", len(fini))
            da = 0
            for a in fini:
                giro = [(round(x * k), round(y * k), s & 1) for (x, y), s in
                        zip(punti[da:a + 1], segni[da:a + 1], strict=True)]
                if not any(s for *_, s in giro):     # tutti fuori curva: se ne aggiunge uno a meta'
                    giro.insert(0, ((giro[0][0] + giro[-1][0]) // 2, (giro[0][1] + giro[-1][1]) // 2, 1))
                curve += struct.pack("<h", len(giro)) + b"".join(struct.pack("<hh", x * 2 + s, y) for x, y, s in giro)
                da = a + 1
    (DATI / "fredoka.bin").write_bytes(indice + curve)


if __name__ == "__main__":
    colori()
    tocco()
    suono()
    cifre()
    fredoka()
    for n in ("ragazzo", "bimbo"):
        scrivi(Image.open(DATI / f"{n}.png"), n)
    with wave.open(str(DATI / "voce.wav")) as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, 16000)
        (DATI / "voce.bin").write_bytes(w.readframes(w.getnframes()))
    for p in sorted(DATI.glob("*.bin")):
        print(p.name, p.stat().st_size)
