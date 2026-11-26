"""
Il cubo a pagine (3.7): pagine informative al posto del personaggio (`character: pagine`).

Stile: fondo antracite, un solo colore d'accento (giallo), font Inter, due colonne (x 10 e 130),
margini di 10 px, niente riquadri. Le pagine sono 240x200: l'ora e la data in alto le disegna il
firmware, qui c'e' solo la scena. Disegno a 4x e riduzione LANCZOS.

Questo modulo non sa niente di Home Assistant ne' di AppDaemon: riceve dati semplici (dizionari) e
restituisce immagini; le funzioni di calcolo (orari, conti alla rovescia, luna, commenti del
meteo) sono pure, cosi' si provano senza rete.

Interfaccia dei personaggi (come alessio.py e bandit.py): FONT, wrap, render, render_night,
render_photo. Niente render_card: le lavagnette sono di Alessio.
"""

import math
import os
import re
from datetime import date, datetime

from PIL import Image, ImageDraw, ImageFont, ImageOps

import alessio
import meteo

FONT = ("Inter.ttf", "https://raw.githubusercontent.com/google/fonts/main/ofl/inter/Inter%5Bopsz%2Cwght%5D.ttf")

S = 4                       # supersampling
W, H = 240, 200             # la scena del canale Pixel
M, COL = 10, 130            # margine e seconda colonna
FOOT = 190                  # riga in fondo (centro delle maiuscole)

BG = (16, 18, 23)
LINE = (46, 50, 62)
TRACK = (36, 40, 50)
YEL = (255, 204, 0)
WHITE = (242, 242, 238)
GREY = (138, 143, 158)
AZZ = (156, 204, 230)
BLUE = (90, 150, 220)
ORANGE = (240, 140, 40)
AVVISO_BG = (40, 34, 10)
AVVISO_LINE = (90, 76, 20)

GIORNI = meteo.GIORNI
BREVI = meteo.BREVI
MESI = alessio.MESI

_FONT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", FONT[0])
_FONTS = {}


def usa_font(path):
    """Il file di Inter da usare (lo da' l'app; senza, quello nella cartella fonts)."""
    global _FONT_PATH
    if path and os.path.basename(str(path)).lower().startswith("inter") and os.path.exists(path):
        _FONT_PATH = path


def font(peso, px):
    """Inter al peso dato (400-900) e alla dimensione in pixel finali (disegniamo a 4x)."""
    k = (_FONT_PATH, peso, px)
    if k not in _FONTS:
        f = ImageFont.truetype(_FONT_PATH, round(px * S))
        try:
            f.set_variation_by_axes([14, peso])
        except (OSError, AttributeError, ValueError):
            pass
        _FONTS[k] = f
    return _FONTS[k]


def f_lbl(): return font(700, 11)         # etichette gialle maiuscole
def f_txt(): return font(600, 13)         # testo
def f_val(): return font(900, 26)         # valori
def f_ora(): return font(700, 18)


# ================================================================== la pagina
class Page:
    """Una pagina 240x200 con le funzioni di disegno a coordinate "vere" (poi x4)."""

    def __init__(self, bg=BG):
        self.im = Image.new("RGB", (W * S, H * S), bg)
        self.d = ImageDraw.Draw(self.im)

    def T(self, x, y, s, f, fill, v="m", h="l"):
        """Testo allineato sull'inchiostro: il bordo vero del carattere su x (sx, dx o centro) e il
        centro delle maiuscole su y (v="m"), la cima ("t") o la linea di base ("b")."""
        l, _t, r, _b = self.d.textbbox((0, 0), s, font=f, anchor="ls")
        asc = f.getbbox("H", anchor="ls")[1]
        by = y * S - asc / 2 if v == "m" else (y * S - asc if v == "t" else y * S)
        bx = x * S - l if h == "l" else (x * S - r if h == "r" else x * S - (l + r) / 2)
        self.d.text((bx, by), s, font=f, fill=fill, anchor="ls")

    def width(self, s, f):
        l, _t, r, _b = self.d.textbbox((0, 0), s, font=f, anchor="ls")
        return (r - l) / S

    def L(self, pts, w, fill):
        self.d.line([(x * S, y * S) for x, y in pts], width=max(1, round(w * S)), fill=fill, joint="curve")

    def RR(self, x0, y0, x1, y1, r, fill):
        self.d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], r * S, fill=fill)

    def E(self, cx, cy, rx, ry, fill):
        self.d.ellipse([(cx - rx) * S, (cy - ry) * S, (cx + rx) * S, (cy + ry) * S], fill=fill)

    def P(self, pts, fill):
        self.d.polygon([(x * S, y * S) for x, y in pts], fill=fill)

    def paste(self, img, x, y, mask=None):
        self.im.paste(img, (round(x * S), round(y * S)), mask if mask is not None else
                      (img if img.mode == "RGBA" else None))

    def cella(self, x, y, etichetta, valore, sotto, maxw=104):
        """Etichetta gialla, valore grande, riga grigia: il blocco di base di tutte le pagine."""
        self.T(x, y, etichetta, f_lbl(), YEL)
        for px in (26, 22, 18):                    # il valore si rimpicciolisce se non sta nella colonna
            fv = font(900, px)
            if self.width(valore, fv) <= maxw + 4:
                break
        self.T(x, y + 24, valore, fv, WHITE)
        self.T(x, y + 48, adatta(self, sotto, f_txt(), maxw), f_txt(), GREY)

    def riga(self, testo, colore=WHITE, y=FOOT, x=M, maxw=W - 2 * M):
        self.T(x, y, adatta(self, testo, f_txt(), maxw), f_txt(), colore)

    def barra(self, x0, x1, y, resta, totale):
        """Quanto manca: piena = tanto tempo, si svuota verso la traccia scura."""
        quota = max(0.0, min(1.0, resta / totale)) if totale else 0.0
        self.RR(x0, y, x1, y + 4, 2, TRACK)
        if quota > 0:
            self.RR(x0, y, x0 + max(4, (x1 - x0) * quota), y + 4, 2, YEL)

    def fine(self):
        return self.im.resize((W, H), Image.LANCZOS)


def adatta(p, s, f, maxw):
    """Il testo accorciato con i puntini se non sta nella larghezza."""
    s = str(s)
    if p.width(s, f) <= maxw:
        return s
    while len(s) > 1 and p.width(s + "…", f) > maxw:
        s = s[:-1]
    return s.rstrip() + "…"


def a_capo(p, testo, f, maxw, max_righe):
    """Il testo spezzato in righe che stanno in maxw; ([righe], tutto_dentro)."""
    righe, cur = [], ""
    for w in str(testo).split():
        prova = (cur + " " + w).strip()
        if p.width(prova, f) <= maxw or not cur:
            cur = prova
        else:
            righe.append(cur)
            cur = w
    if cur:
        righe.append(cur)
    if len(righe) > max_righe:
        righe = righe[:max_righe]
        righe[-1] = adatta(p, righe[-1] + " …", f, maxw)
        return righe, False
    return righe, True


# ================================================================== icone
def palla(n, palla_=(242, 242, 238), cucitura=(16, 18, 23), interno=0.58, spessore=0.065):
    """Pallone da pallavolo (RGBA di lato n): tre cuciture dal centro verso il bordo, ognuna con
    una cucitura parallela."""
    r = n / 2
    lay = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.ellipse([0, 0, n - 1, n - 1], fill=palla_)
    w = max(2, round(n * spessore))
    for k in range(3):
        b = -90 + 120 * k
        cx = r + math.cos(math.radians(b)) * r
        cy = r + math.sin(math.radians(b)) * r
        d.arc([cx - r, cy - r, cx + r, cy + r], b + 172, b + 245, fill=cucitura, width=w)
        rr = r * interno
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=cucitura, width=w)
    d.ellipse([r - w * 0.9, r - w * 0.9, r + w * 0.9, r + w * 0.9], fill=cucitura)
    m = Image.new("L", (n, n), 0)
    ImageDraw.Draw(m).ellipse([0, 0, n - 1, n - 1], fill=255)
    out = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    out.paste(lay, (0, 0), m)
    return out


def albero(n):
    """Alberello di Natale stilizzato (RGBA di lato n)."""
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    g1, g2 = (46, 160, 90), (36, 130, 74)
    cx = n / 2
    d.rectangle([cx - n * 0.07, n * 0.80, cx + n * 0.07, n * 0.97], fill=(140, 90, 50))
    for top, bot, half, col in ((0.10, 0.45, 0.24, g1), (0.28, 0.66, 0.34, g2), (0.46, 0.86, 0.44, g1)):
        d.polygon([(cx, n * top), (cx - n * half, n * bot), (cx + n * half, n * bot)], fill=col)
    for x, y, c in ((0.42, 0.40, (255, 90, 90)), (0.60, 0.58, YEL), (0.36, 0.74, (120, 190, 255)),
                    (0.66, 0.78, (255, 90, 90))):
        r = n * 0.045
        d.ellipse([n * x - r, n * y - r, n * x + r, n * y + r], fill=c)
    pts = []
    for i in range(10):
        a = math.radians(-90 + i * 36)
        rr = n * (0.11 if i % 2 == 0 else 0.045)
        pts.append((cx + rr * math.cos(a), n * 0.10 + rr * math.sin(a)))
    d.polygon(pts, fill=YEL)
    return im


def _bez(p0, p1, p2, p3, n=16):
    return [((1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * p1[0] + 3 * (1 - t) * t ** 2 * p2[0] + t ** 3 * p3[0],
             (1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * p1[1] + 3 * (1 - t) * t ** 2 * p2[1] + t ** 3 * p3[1])
            for t in [i / n for i in range(n + 1)]]


def vespa(p, cx, cy, k=0.33):
    """Vespa LX azzurra di fianco, muso a destra, centrata su (cx, cy)."""
    azz, azz_s, navy = (118, 166, 198), (118, 166, 198), (38, 58, 86)
    azz = (156, 204, 230)
    nero, gomma, mozzo = (12, 12, 15), (28, 28, 32), (95, 98, 108)
    cromo, rosso, lampada = (205, 210, 218), (215, 45, 45), (255, 242, 200)
    ox, oy = cx - 52 * k, cy - 30 * k

    def q(x, y): return (ox + x * k, oy + y * k)
    def qq(lst): return [q(x, y) for x, y in lst]
    for ccx in (22, 86):
        p.E(*q(ccx, 66), 11 * k, 11 * k, gomma)
        p.E(*q(ccx, 66), 5 * k, 5 * k, mozzo)
    corpo = (_bez((4, 58), (0, 40), (8, 28), (30, 28)) + _bez((30, 28), (44, 28), (52, 34), (52, 46))
             + [(52, 58)] + _bez((52, 58), (40, 64), (18, 64), (4, 58)))
    p.P(qq(corpo), azz)
    p.P(qq(_bez((8, 56), (20, 62), (40, 62), (52, 56)) + [(52, 58), (40, 64), (18, 64), (6, 59)]), azz_s)
    p.P(qq([(50, 56), (76, 56), (80, 62), (48, 63)]), navy)
    p.P(qq(_bez((10, 28), (12, 19), (40, 18), (50, 26)) + [(50, 29), (10, 30)]), nero)
    p.L(qq([(2, 26), (12, 24)]), 1.6, cromo)
    p.P(qq([(2, 36), (6, 34), (7, 41), (3, 42)]), rosso)
    scudo = _bez((74, 60), (76, 40), (78, 20), (84, 8)) + [(92, 8)] + _bez((92, 8), (88, 24), (88, 44), (88, 58))
    p.P(qq(scudo), azz)
    p.P(qq(_bez((76, 58), (80, 50), (94, 50), (98, 58)) + [(98, 59), (76, 60)]), azz)
    p.L(qq([(86, 10), (82, 0)]), 2.2, azz_s)
    p.P(qq(_bez((72, -2), (76, -8), (96, -8), (100, -3)) + [(100, 2), (72, 2)]), azz)
    p.E(*q(100, -1), 4 * k, 4 * k, lampada)
    p.L(qq([(80, -6), (77, -11)]), 1.2, cromo)
    p.E(*q(76, -13), 3.5 * k, 3.5 * k, cromo)


def nuvola(p, cx, cy, s=1.0, col=WHITE):
    p.E(cx - 5 * s, cy + 5 * s, 9 * s, 7 * s, col)
    p.E(cx + 7 * s, cy + 6 * s, 9 * s, 6 * s, col)
    p.E(cx, cy + 1 * s, 7 * s, 6 * s, col)


def meteo_icona(p, tipo, cx, cy, s=1.0):
    """Il pittogramma del cielo: sole | nuvole | sole_nuvola | pioggia | temporale | neve | nebbia."""
    if tipo == "sole":
        p.E(cx, cy, 8 * s, 8 * s, YEL)
    elif tipo == "sole_nuvola":
        p.E(cx + 5 * s, cy - 4 * s, 8 * s, 8 * s, YEL)
        nuvola(p, cx, cy, s)
    elif tipo == "nebbia":
        for i, w in enumerate((9, 11, 8)):
            p.L([(cx - w * s, cy - 5 * s + i * 5 * s), (cx + w * s, cy - 5 * s + i * 5 * s)], 2.2 * s, GREY)
    else:
        nuvola(p, cx, cy, s)
        if tipo == "pioggia":
            for dx in (-6, 0, 6):
                p.L([(cx + dx * s, cy + 14 * s), (cx + dx * s - 2 * s, cy + 20 * s)], 1.6 * s, BLUE)
        elif tipo == "temporale":
            p.P([(cx + 1 * s, cy + 9 * s), (cx - 4 * s, cy + 17 * s), (cx, cy + 17 * s), (cx - 2 * s, cy + 24 * s),
                 (cx + 5 * s, cy + 14 * s), (cx + 1 * s, cy + 14 * s)], YEL)
        elif tipo == "neve":
            for dx in (-6, 0, 6):
                p.E(cx + dx * s, cy + 17 * s, 1.5 * s, 1.5 * s, AZZ)


def aereo(p, x, y, s=1.0):
    p.P([(x - 10 * s, y), (x + 10 * s, y - 1.5 * s), (x + 12 * s, y), (x + 10 * s, y + 1.5 * s)], WHITE)
    p.P([(x - 1 * s, y - 1 * s), (x + 4 * s, y - 1 * s), (x - 4 * s, y - 10 * s), (x - 7 * s, y - 10 * s)], WHITE)
    p.P([(x - 1 * s, y + 1 * s), (x + 4 * s, y + 1 * s), (x - 4 * s, y + 10 * s), (x - 7 * s, y + 10 * s)], WHITE)
    p.P([(x - 10 * s, y - 1 * s), (x - 7 * s, y - 1 * s), (x - 11 * s, y - 5 * s), (x - 12 * s, y - 5 * s)], WHITE)


def luna(p, cx, cy, r, fase):
    """La luna con la sua fase (0 nuova, 0.5 piena): la parte illuminata riga per riga."""
    luce, buio = (235, 232, 215), (44, 48, 60)
    p.E(cx, cy, r, r, buio)
    c = math.cos(2 * math.pi * fase)
    n = int(r * 2 * S)
    for i in range(n + 1):
        dy = (i / S) - r
        w = math.sqrt(max(0.0, r * r - dy * dy))
        if fase <= 0.5:
            x0, x1 = w * c, w                  # cresce: luce a destra
        else:
            x0, x1 = -w, -w * c                # cala: luce a sinistra
        if x1 - x0 > 0.05:
            p.d.line([((cx + x0) * S, (cy + dy) * S), ((cx + x1) * S, (cy + dy) * S)], fill=luce, width=1)


def icona(p, nome, cx, cy, n=24):
    """Le icone dei conti alla rovescia (centrate su cx, cy, alte circa n)."""
    nome = (nome or "").lower()
    if nome == "albero":
        a = albero(n * S)
        p.paste(a, cx - n / 2, cy - n / 2)
    elif nome == "palla":
        a = palla(round(n * S))
        p.paste(a, cx - n / 2, cy - n / 2)
    elif nome == "vespa":
        vespa(p, cx - 2, cy, k=n / 24 * 0.33)
    elif nome == "sole":
        p.E(cx, cy, n * 0.28, n * 0.28, YEL)
        for i in range(8):
            a = math.radians(i * 45)
            p.L([(cx + math.cos(a) * n * 0.40, cy + math.sin(a) * n * 0.40),
                 (cx + math.cos(a) * n * 0.52, cy + math.sin(a) * n * 0.52)], 1.6, YEL)
    elif nome == "libro":
        p.RR(cx - n * 0.42, cy - n * 0.34, cx + n * 0.42, cy + n * 0.34, 2, AZZ)
        p.L([(cx, cy - n * 0.34), (cx, cy + n * 0.34)], 1.4, BG)
    elif nome == "stella":
        pts = []
        for i in range(10):
            a = math.radians(-90 + i * 36)
            rr = n * (0.5 if i % 2 == 0 else 0.22)
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        p.P(pts, YEL)
    elif nome == "lampadina":                     # 3.11: le curiosita'
        r = n * 0.30
        p.E(cx, cy - n * 0.10, r, r, YEL)
        p.RR(cx - r * 0.55, cy + n * 0.12, cx + r * 0.55, cy + n * 0.34, 1.5, YEL)
        p.L([(cx - r * 0.55, cy + n * 0.23), (cx + r * 0.55, cy + n * 0.23)], 1, BG)
        for ang in (-150, -90, -30):
            a = math.radians(ang)
            p.L([(cx + math.cos(a) * n * 0.44, cy - n * 0.10 + math.sin(a) * n * 0.44),
                 (cx + math.cos(a) * n * 0.56, cy - n * 0.10 + math.sin(a) * n * 0.56)], 1.4, YEL)
    else:                                         # senza icona: un cerchio giallo con un punto
        p.E(cx, cy, n * 0.4, n * 0.4, YEL)
        p.E(cx, cy, n * 0.14, n * 0.14, BG)


# ================================================================== configurazione
_GIORNO = {"lun": 0, "mar": 1, "mer": 2, "gio": 3, "ven": 4, "sab": 5, "dom": 6}

CONSIGLI = [
    "Slalom: guarda avanti",
    "Casco allacciato, sempre",
    "Specchietti prima di partire",
    "Il motorino va dove guardi",
    "Prima di svoltare: segnala",
    "In curva: frena prima",
    "Mani morbide sul manubrio",
]

CURIOSITA = [
    "Il Festival di Sanremo si fa dal 1951.",
    "Il primo episodio di Friends è andato in onda nel 1994.",
    "Stranger Things è ambientata a Hawkins, nel 1983.",
    "Un pianoforte ha 88 tasti.",
    "Il Trono di Spade è durato 8 stagioni, dal 2011 al 2019.",
    "Una chitarra classica ha 6 corde, un basso di solito 4.",
    "Spotify è nata a Stoccolma, in Svezia.",
    "La casa di carta è nata in Spagna, su Antena 3.",
    "Un disco in vinile gira a 33 giri al minuto.",
    "Mercoledì Addams, su Netflix, è uscita nel 2022.",
    "Squid Game è una serie coreana uscita nel 2021.",
    "Le note musicali sono sette: do, re, mi, fa, sol, la, si.",
]


def _data(s, oggi):
    """'MM-DD' (ogni anno: la prossima volta) o 'AAAA-MM-GG' -> (data, ricorrente)."""
    s = str(s).strip()
    if re.fullmatch(r"\d{1,2}-\d{1,2}", s):
        m, g = (int(x) for x in s.split("-"))
        d = date(oggi.year, m, g)
        if d < oggi:
            d = date(oggi.year + 1, m, g)
        return d, True
    return date.fromisoformat(s), False


class Cfg:
    """Le opzioni del blocco `pagine:` del file personale, con valori sensati se mancano."""

    def __init__(self, d=None):
        d = d or {}
        self.volley = parse_orari(d.get("volley") or [])
        self.practice = d.get("practice") or None
        self.countdowns = [c for c in (d.get("countdowns") or []) if isinstance(c, dict) and c.get("date")]
        self.tips = [str(t) for t in (d.get("tips") or [])] or list(CONSIGLI)
        self.topics = [str(t) for t in (d.get("topics") or [])] or ["musica", "serie TV"]
        self.page_s = max(6.0, float(d.get("page_seconds", 20)))
        self.echo = d.get("echo") or None
        self.music_grace = float(d.get("music_grace_seconds", 20))
        self.sapevi_every = max(1, int(d.get("sapevi_every", 3)))
        self.city = str(d.get("city") or "")
        self.pages = [str(x) for x in (d.get("pages") or [])] or None
        self.luce = max(0.2, min(1.0, float(d.get("brightness", 0.7))))   # tutto un po' piu' scuro: non distrae
        self.foto_ogni = max(0, int(d.get("photo_every_rounds", 2)))      # una foto ogni 2 giri (0 = mai)
        self.curio_alessio = bool(d.get("alessio_curiosities", True))     # 3.11 (EH): le curiosita' di Alessio


def parse_orari(voci):
    """["lun U12 16:00-17:00", ...] -> {giorno: [(squadra, (h, m), (h, m))]}, in ordine d'inizio.
    Righe che non si leggono: ignorate."""
    out = {}
    for v in voci:
        m = re.fullmatch(r"\s*(\w{3})\w*\s+(\S+(?:\s\S+)*?)\s+(\d{1,2}):(\d{2})\s*[-–]\s*(\d{1,2}):(\d{2})\s*", str(v))
        if not m or m.group(1).lower() not in _GIORNO:
            continue
        g = _GIORNO[m.group(1).lower()]
        out.setdefault(g, []).append((m.group(2), (int(m.group(3)), int(m.group(4))),
                                      (int(m.group(5)), int(m.group(6)))))
    for g in out:
        out[g].sort(key=lambda e: e[1])
    return out


def _min(t):
    return t[0] * 60 + t[1]


def _hhmm(t):
    return f"{t[0]:02d}:{t[1]:02d}"


hhmm = _hhmm


# ================================================================== calcoli (puri)
def prossimi(orari, now, n=2):
    """I prossimi n allenamenti da adesso: [{squadra, inizio, fine, giorno (0 oggi), in_corso, quando}].
    Uno in corso conta finche' non finisce; il weekend senza allenamenti salta al lunedi'."""
    out = []
    adesso = now.hour * 60 + now.minute
    for off in range(0, 15):
        g = (now.weekday() + off) % 7
        for sq, a, b in orari.get(g, []):
            if off == 0 and _min(b) <= adesso:
                continue
            quando = "Oggi" if off == 0 else "Domani" if off == 1 else GIORNI[g].capitalize()
            out.append({"squadra": sq, "inizio": a, "fine": b, "giorno": off, "weekday": g,
                        "in_corso": off == 0 and _min(a) <= adesso, "quando": quando})
            if len(out) >= n:
                return out
    return out


def colori_squadre(orari):
    """Colore di ogni squadra: giallo quella col numero piu' alto (U14), azzurro le altre."""
    nomi = {sq for ev in orari.values() for sq, _a, _b in ev}

    def num(s):
        m = re.search(r"\d+", s)
        return int(m.group()) if m else 0
    alto = max((num(s) for s in nomi), default=0)
    distinti = len({num(s) for s in nomi})
    return {s: (YEL if distinti > 1 and num(s) == alto else AZZ) for s in nomi}


def legenda(settimana, colori):
    """Una voce per colore, con il nome della squadra che compare piu' spesso: [(nome, colore)]."""
    conta = {}
    for g in settimana:
        for sq, _a, _b in g["eventi"]:
            conta[sq] = conta.get(sq, 0) + 1
    per_col = {}
    for sq, n in conta.items():
        col = colori.get(sq, AZZ)
        if col not in per_col or n > conta[per_col[col]]:
            per_col[col] = sq
    return sorted(((sq, col) for col, sq in per_col.items()), key=lambda x: x[0])


def settimana_volley(orari, now):
    """I sette giorni della settimana di adesso: [{lettera, eventi[(squadra, inizio, fine)], oggi, passato}]."""
    out = []
    for g in range(7):
        out.append({"lettera": "LMMGVSD"[g], "eventi": orari.get(g, []), "oggi": g == now.weekday(),
                    "passato": g < now.weekday()})
    return out


def doppio(orari, now):
    """Il primo giorno da oggi in avanti, in questa settimana, con due o piu' allenamenti di fila:
    'Venerdì doppio: 16:00–18:00'."""
    for g in range(now.weekday(), 7):
        ev = orari.get(g, [])
        if len(ev) >= 2 and (g > now.weekday() or _min(ev[-1][2]) > now.hour * 60 + now.minute):
            return f"{GIORNI[g].capitalize()} doppio: {_hhmm(ev[0][1])}–{_hhmm(ev[-1][2])}"
    return None


def conto(c, oggi):
    """Un conto alla rovescia: {nome, giorni, totale, icona} o None se non c'e' (ancora) da mostrare.
    date: 'MM-DD' (ogni anno) o 'AAAA-MM-GG'. 'giorni': la finestra della barra (30); 'da': inizio
    della barra; 'mostra_da': da quanti giorni prima compare (60 per le date che tornano ogni anno)."""
    try:
        d, ricorre = _data(c["date"], oggi)
    except (KeyError, ValueError):
        return None
    resta = (d - oggi).days
    if resta < 0:
        return None
    if c.get("da"):
        try:
            tot = (d - date.fromisoformat(str(c["da"]))).days
        except ValueError:
            tot = int(c.get("giorni", 30))
    else:
        tot = int(c.get("giorni", 30))
    mostra = int(c.get("mostra_da", 60 if ricorre else 99999))
    if resta > mostra:
        return None
    return {"nome": str(c.get("name", "")), "giorni": resta, "totale": max(1, tot), "icona": c.get("icon"),
            "data": d}


def conti(cfg, oggi):
    return [x for x in (conto(c, oggi) for c in cfg.countdowns) if x]


def prova(cfg, oggi):
    """La prova pratica: {nome, giorni, totale, data, icona} o None."""
    pr = cfg.practice
    if not pr or not pr.get("date"):
        return None
    c = dict(pr, name=pr.get("label", "Prova pratica"), da=pr.get("start"), icon=pr.get("icon", "vespa"))
    return conto(c, oggi)


SINODICO = 29.530588853
_LUNA_NUOVA = datetime(2000, 1, 6, 18, 14)       # una luna nuova di riferimento (UTC)


def fase_luna(quando):
    """(fase 0..1, nome, illuminata %) della luna in un istante (UTC o locale: la differenza e' di ore)."""
    giorni = (quando - _LUNA_NUOVA).total_seconds() / 86400
    f = (giorni / SINODICO) % 1.0
    ill = round((1 - math.cos(2 * math.pi * f)) / 2 * 100)
    nomi = [(0.03, "Nuova"), (0.22, "Crescente"), (0.28, "Primo quarto"), (0.47, "Gibbosa"), (0.53, "Piena"),
            (0.72, "Gibbosa"), (0.78, "Ultimo quarto"), (0.97, "Calante"), (1.01, "Nuova")]
    nome = next(n for lim, n in nomi if f < lim)
    return f, nome, ill


def tipo_giorno(g):
    """Il pittogramma di un giorno di Open-Meteo: come meteo.cielo, con 'sole_nuvola' per il poco nuvoloso."""
    return "sole_nuvola" if g.get("codice") == 2 else meteo.cielo(g)


def tipo_condizione(cond):
    """La condizione di Home Assistant -> pittogramma."""
    c = str(cond or "")
    if c in ("sunny", "clear-night"):
        return "sole"
    if c == "partlycloudy":
        return "sole_nuvola"
    if c in ("snowy", "snowy-rainy"):
        return "neve"
    if c.startswith("lightning"):
        return "temporale"
    if c == "fog":
        return "nebbia"
    return "pioggia" if c in ("rainy", "pouring", "hail") else "nuvole"


def commento_meteo(gg, i, oggi=None):
    """La riga sotto la settimana, da regole: 'Weekend al sole', 'Mercoledì: ombrello'..."""
    oggi = oggi or date.today()
    pross = gg[i:i + 7]
    if not pross:
        return ""
    for k, g in enumerate(pross[:2]):                 # pioggia oggi o domani: prima di tutto
        if meteo.piovoso(g):
            return ("Oggi" if k == 0 else "Domani") + ": ombrello"
    sab = next((g for g in pross if g["data"] and g["data"].weekday() == 5), None)
    dom = next((g for g in pross if g["data"] and g["data"].weekday() == 6), None)
    if oggi.weekday() <= 4 and sab and dom:
        cs, cd = meteo.cielo(sab), meteo.cielo(dom)
        if cs == cd == "sole":
            return "Weekend al sole"
        if meteo.piovoso(sab) and meteo.piovoso(dom):
            return "Weekend con la pioggia"
        if meteo.piovoso(sab) or meteo.piovoso(dom):
            return "Sabato" + (" bagnato" if meteo.piovoso(sab) else " sereno") + (
                ", domenica " + ("sotto la pioggia" if meteo.piovoso(dom) else "serena"))
    for k, g in enumerate(pross[2:4], 2):
        if meteo.piovoso(g):
            quando = "Oggi" if k == 0 else "Domani" if k == 1 else GIORNI[g["data"].weekday()].capitalize()
            return f"{quando}: ombrello"
    t0, t1 = pross[0].get("tmax"), pross[min(3, len(pross) - 1)].get("tmax")
    if t0 is not None and t1 is not None and t1 - t0 <= -4:
        return "Nei prossimi giorni fa più freddo"
    if t0 is not None and t1 is not None and t1 - t0 >= 4:
        return "Nei prossimi giorni si scalda"
    mx = [g["tmax"] for g in pross if g.get("tmax") is not None]
    mn = [g["tmin"] for g in pross if g.get("tmin") is not None]
    return f"Fra {round(min(mn))}° e {round(max(mx))}° questa settimana" if mx and mn else ""


def avviso_meteo(w, now, soglia_pioggia=60, soglia_raffica=50):
    """Pioggia o raffiche nelle prossime ore, dai dati orari di Open-Meteo: {tipo, tra_min, prob, fino,
    chiave} o None. 'chiave' identifica l'evento. Se sta gia' piovendo la pioggia non e' "in arrivo"."""
    try:
        h = w["hourly"]
        ore = [datetime.fromisoformat(t) for t in h["time"]]
    except (KeyError, TypeError, ValueError):
        return None
    idx = next((i for i, t in enumerate(ore) if t > now), None)
    if idx is None:
        return None
    piove = ((w.get("current") or {}).get("precipitation") or 0) > 0.1
    for i in range(idx, min(idx + 3, len(ore)) if not piove else 0):
        prob = (h["precipitation_probability"][i] or 0)
        mm = (h["precipitation"][i] or 0)
        if prob >= soglia_pioggia and mm >= 0.3:
            fine = i
            while fine + 1 < len(ore) and (h["precipitation_probability"][fine + 1] or 0) >= soglia_pioggia:
                fine += 1
            return {"tipo": "pioggia", "tra_min": max(0, round((ore[i] - now).total_seconds() / 60)),
                    "prob": prob, "fino": ore[min(fine + 1, len(ore) - 1)].hour,
                    "chiave": f"pioggia{ore[i]:%Y%m%d%H}"}
    for i in range(idx, min(idx + 3, len(ore))):
        raff = h["wind_gusts_10m"][i] or 0
        if raff >= soglia_raffica:
            return {"tipo": "vento", "tra_min": max(0, round((ore[i] - now).total_seconds() / 60)),
                    "kmh": round(raff), "chiave": f"vento{ore[i]:%Y%m%d%H}"}
    return None


def tra(minuti):
    return "ADESSO" if minuti < 5 else f"TRA {minuti} MINUTI" if minuti < 90 else f"TRA {round(minuti / 60)} ORE"


def tema_del_giorno(topics, oggi, scarto=0):
    return topics[(oggi.toordinal() + scarto) % len(topics)] if topics else ""


# ================================================================== le pagine
def principale(d):
    """2x2: pallavolo | meteo / prova pratica | conto a rotazione; in fondo una riga.
    d: volley (da prossimi) o None, meteo {citta, temp, pioggia, tipo}, prova {giorni, data, totale, nome,
    icona} o None, conto {nome, giorni, totale, icona} o None, riga: testo."""
    p = Page()
    v = d.get("volley")
    if v:
        e = v[0] if isinstance(v, list) else v
        sotto = (f"fino {_hhmm(e['fine'])} · {e['squadra']}" if e["in_corso"]
                 else f"{e['quando']} · {e['squadra']}")
        p.cella(M, 14, "PALLAVOLO", _hhmm(e["inizio"]), sotto)
        p.paste(palla(21 * S), 101 - 10.5, 38 - 10.5)
    else:
        p.cella(M, 14, "PALLAVOLO", "–", "nessun allenamento")
    p.L([(COL - 10, 8), (COL - 10, 68)], 1, LINE)
    m = d.get("meteo") or {}
    p.cella(COL, 14, (m.get("citta") or "METEO").upper()[:14],
            f"{round(m['temp'])}°" if m.get("temp") is not None else "–",
            f"Pioggia {m['pioggia']}%" if m.get("pioggia") is not None else "")
    meteo_icona(p, m.get("tipo") or "nuvole", 214, 32)
    p.L([(M, 76), (W - M, 76)], 1, LINE)
    pr = d.get("prova")
    if pr:
        p.T(M, 90, adatta(p, pr["nome"].upper(), f_lbl(), 100), f_lbl(), YEL)
        p.T(M, 114, str(pr["giorni"]), f_val(), WHITE)
        p.T(M, 138, f"giorni · {pr['data'].day}/{pr['data'].month}", f_txt(), GREY)
        icona(p, pr.get("icona") or "vespa", 94, 114, 28)
        p.barra(M, COL - 20, 160, pr["giorni"], pr["totale"])
    p.L([(COL - 10, 84), (COL - 10, 166)], 1, LINE)
    c = d.get("conto")
    if c:
        p.T(COL, 90, adatta(p, c["nome"].upper(), f_lbl(), 70), f_lbl(), YEL)
        p.T(COL, 114, str(c["giorni"]), f_val(), WHITE)
        p.T(COL, 138, "giorno" if c["giorni"] == 1 else "giorni", f_txt(), GREY)
        icona(p, c.get("icona"), 214, 114, 24)
        p.barra(COL, W - M, 160, c["giorni"], c["totale"])
    if d.get("riga"):
        p.riga(d["riga"], y=188)
    return p.fine()


def meteo_settimana(d):
    """Sette colonne: giorno, pittogramma, barretta min-max su scala comune. d: citta, giorni
    [{etichetta, tipo, tmax, tmin}], riga."""
    p = Page()
    p.T(M, 14, f"{(d.get('citta') or 'METEO').upper()} · 7 GIORNI", f_lbl(), YEL)
    gg = d["giorni"][:7]
    if gg:
        gw = (W - 2 * M) / 7
        mx = [g["tmax"] for g in gg if g["tmax"] is not None]
        mn = [g["tmin"] for g in gg if g["tmin"] is not None]
        hi, lo = (max(mx) + 1, min(mn) - 1) if mx and mn else (20, 10)
        top, bot = 78, 166
        for i, g in enumerate(gg):
            cx = M + gw * i + gw / 2
            p.T(cx, 32, g["etichetta"], f_lbl(), WHITE if i == 0 else GREY, h="c")
            bagnato = g["tipo"] in ("pioggia", "temporale", "neve")
            meteo_icona(p, g["tipo"], cx, 46 if bagnato else 50, 0.88 if g["tipo"] == "sole" else 0.62)
            if g["tmax"] is None or g["tmin"] is None:
                continue
            y1 = top + (hi - g["tmax"]) / (hi - lo) * (bot - top)
            y0 = top + (hi - g["tmin"]) / (hi - lo) * (bot - top)
            p.T(cx, y1 - 8, f"{round(g['tmax'])}°", f_lbl(), WHITE, h="c")
            p.RR(cx - 4, y1, cx + 4, max(y0, y1 + 8), 4, YEL if i == 0 else (200, 170, 60))
            p.T(cx, max(y0, y1 + 8) + 9, f"{round(g['tmin'])}°", f_lbl(), GREY, h="c")
    if d.get("riga"):
        p.riga(d["riga"])
    return p.fine()


def pallavolo(d):
    """Oggi/domani in alto, la settimana con i rettangoli delle squadre. d: prossimi (lista di 2),
    settimana (settimana_volley), colori, riga."""
    p = Page()
    pr = d.get("prossimi") or []
    for k, x in enumerate(pr[:2]):
        cx = (M, COL)[k]
        sotto = f"fino alle {_hhmm(x['fine'])}"
        if x["in_corso"]:
            sotto = f"in corso · fino {_hhmm(x['fine'])}"
        p.cella(cx, 14, f"{x['quando'].upper()} · {x['squadra']}"[:16], _hhmm(x["inizio"]), sotto)
        if k == 0:
            p.paste(palla(21 * S), 101 - 10.5, 38 - 10.5)
    if not pr:
        p.T(M, 14, "PALLAVOLO", f_lbl(), YEL)
        p.T(M, 40, "Niente in programma", f_txt(), GREY)
    p.L([(COL - 10, 8), (COL - 10, 68)], 1, LINE)
    p.L([(M, 76), (W - M, 76)], 1, LINE)
    p.T(M, 90, "QUESTA SETTIMANA", f_lbl(), YEL)
    colori = d.get("colori") or {}
    gw = (W - 2 * M) / 7
    for i, g in enumerate(d.get("settimana") or []):
        cx = M + gw * i + gw / 2
        p.T(cx, 110, g["lettera"], f_txt(), WHITE if g["oggi"] else GREY, h="c")
        if not g["eventi"]:
            p.E(cx, 130, 2, 2, TRACK)
        for j, (sq, _a, _b) in enumerate(g["eventi"][:2]):
            col = colori.get(sq, AZZ)
            if g["passato"]:
                col = tuple(int(c * 0.45) for c in col)
            p.RR(cx - 10, 123 + j * 13, cx + 10, 134 + j * 13, 3, col)
        if g["oggi"]:
            p.L([(cx - 9, 156), (cx + 9, 156)], 2, WHITE)
    x = M
    for sq, col in legenda(d.get("settimana") or [], colori):
        p.RR(x, 166, x + 14, 174, 2, col)
        p.T(x + 20, 170, sq, f_txt(), GREY)
        x += 20 + p.width(sq, f_txt()) + 14
    if d.get("riga"):
        p.riga(d["riga"])
    return p.fine()


def cielo(d):
    """La sera: tramonto (o alba), luna, arco del sole. d: ora (datetime), alba, tramonto (datetime),
    alba_dopo (datetime o None), riga facoltativa."""
    p = Page()
    ora, alba, tram = d["ora"], d["alba"], d["tramonto"]
    f, nome, ill = fase_luna(d.get("luna_su") or ora)
    dopo = ora >= tram
    if dopo and d.get("alba_dopo"):
        p.cella(M, 14, "ALBA", f"{d['alba_dopo']:%H:%M}", f"Tramonto {tram:%H:%M}")
    else:
        p.cella(M, 14, "TRAMONTO", f"{tram:%H:%M}", f"Alba {alba:%H:%M}")
    p.L([(COL - 10, 8), (COL - 10, 68)], 1, LINE)
    p.cella(COL, 14, "LUNA", nome if len(nome) < 9 else nome.split()[0], f"{ill}% illuminata", maxw=100)
    luna(p, 218, 17, 9, f)
    p.L([(M, 76), (W - M, 76)], 1, LINE)
    p.T(M, 90, "ARCO DEL SOLE", f_lbl(), YEL)
    ax0, ax1, ay = M + 6, W - M - 6, 158

    def punto(t):
        return ax0 + (ax1 - ax0) * t, ay - math.sin(math.pi * t) * 52
    p.L([(M, ay), (W - M, ay)], 1, LINE)
    p.L([punto(i / 40) for i in range(41)], 1.5, TRACK)
    span = (tram - alba).total_seconds() or 1
    fn = max(0.0, min(1.0, (ora - alba).total_seconds() / span))
    if fn > 0:
        p.L([punto(i / 40 * fn) for i in range(41)], 2, YEL)
    p.E(*punto(fn), 6, 6, YEL if 0 < fn < 1 else GREY)
    p.T(M, 170, f"{alba:%H:%M}", f_lbl(), GREY)
    p.T(W - M, 170, f"{tram:%H:%M}", f_lbl(), GREY, h="r")
    if fn < 1:
        resta = int((tram - ora).total_seconds() // 60)
        p.riga(f"Luce ancora per {resta // 60}h {resta % 60:02d}'" if resta >= 60
               else f"Luce ancora per {resta} minuti")
    else:
        p.riga("Il sole è tramontato")
    return p.fine()


def aerei(d):
    """Aerei sopra casa. d: alt_m, nome (compagnia · tipo), da, a (o None), n (aerei vicini), raggio_km,
    punti [(dx, dy, vicino)] in km rispetto a casa."""
    p = Page()
    alt = d.get("alt_m")
    p.T(M, 14, "SOPRA CASA", f_lbl(), YEL)
    p.T(M, 38, (f"{alt:,} m".replace(",", ".") if alt else "In volo"), f_val(), WHITE)
    p.T(M, 62, adatta(p, d.get("nome") or "Un aereo", f_txt(), 160), f_txt(), GREY)
    aereo(p, 210, 40, 1.0)
    p.L([(M, 76), (W - M, 76)], 1, LINE)
    da, a = d.get("da"), d.get("a")
    p.T(M, 90, adatta(p, f"{da.upper()}  →  {a.upper()}" if da and a else "ROTTA SCONOSCIUTA", f_lbl(), 220),
        f_lbl(), YEL)
    cx, cy = 186, 138
    for r in (14, 28, 42):
        p.d.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], outline=LINE, width=S)
    p.L([(cx - 44, cy), (cx + 44, cy)], 1, LINE)
    p.L([(cx, cy - 44), (cx, cy + 44)], 1, LINE)
    p.E(cx, cy, 2.5, 2.5, WHITE)
    raggio = max(1.0, float(d.get("raggio_km") or 15))
    for dx, dy, vicino in d.get("punti") or []:
        x, y = cx + dx / raggio * 42, cy - dy / raggio * 42
        if (x - cx) ** 2 + (y - cy) ** 2 <= 46 ** 2:
            p.E(x, y, 3.5 if vicino else 2, 3.5 if vicino else 2, YEL if vicino else GREY)
    n = int(d.get("n") or 1)
    p.T(M, 116, str(n), f_val(), WHITE)
    p.T(M, 140, "aereo vicino" if n == 1 else "aerei vicini", f_txt(), GREY)
    p.T(M, 156, f"entro {round(raggio)} km", f_txt(), GREY)
    p.riga("Alza gli occhi!")
    return p.fine()


def sapevi(d):
    """Una curiosità al giorno. d: testo, domani (tema di domani)."""
    p = Page()
    p.T(M, 14, "LO SAPEVI?", f_lbl(), YEL)
    for px in (17, 15, 14):
        f = font(700, px)
        righe, ok = a_capo(p, d.get("testo") or "", f, W - 2 * M, 3 if px == 17 else 4)
        if ok:
            break
    passo = px + 9
    for i, r in enumerate(righe):
        p.T(M, 44 + i * passo, r, f, WHITE)
    if d.get("domani"):
        p.L([(M, 130 + 4), (W - M, 130 + 4)], 1, LINE)
        p.T(M, 148, "DOMANI SI PARLA DI", f_lbl(), YEL)
        p.T(M, 172, adatta(p, str(d["domani"])[:1].upper() + str(d["domani"])[1:], f_val(), W - 2 * M), f_val(), WHITE)
    else:
        p.riga("Una curiosità al giorno", GREY)
    return p.fine()


# 3.11 (EH): le curiosita' di Alessio a pagine, come le fa lui: la foto ferma, il testo che scorre
CURIO_RIGHE_FOTO, CURIO_RIGHE = 3, 5


def curiosita_pagine(testo, con_foto):
    """Il testo spezzato nelle pagine della curiosita': [[righe], ...]."""
    p = Page()
    if con_foto:
        f, n = font(700, 17), CURIO_RIGHE_FOTO
    else:
        f, n = font(700, 20), CURIO_RIGHE
    righe, _ = a_capo(p, testo, f, W - 2 * M, 999)
    return [righe[i:i + n] for i in range(0, len(righe), n)] or [[""]]


def curiosita(d):
    """d: righe (di questa pagina), pagina, di (quante), img (la foto, o None)."""
    p = Page()
    icona(p, "lampadina", M + 7, 15, 18)
    p.T(M + 20, 14, "CURIOSITÀ", f_lbl(), YEL)
    if d.get("di", 1) > 1:
        p.T(W - M, 14, f"{d.get('pagina', 0) + 1}/{d['di']}", f_lbl(), GREY, h="r")
    img = d.get("img")
    if img is not None:
        f, y0, passo = font(700, 17), 42, 22
        x0, y1, x1, y2 = M, 104, W - M, H - 8
        fo = ImageOps.fit(img.convert("RGB"), ((x1 - x0) * S, (y2 - y1) * S), Image.LANCZOS, centering=(0.5, 0.4))
        mask = Image.new("L", fo.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, fo.width - 1, fo.height - 1], 8 * S, fill=255)
        p.im.paste(fo, (x0 * S, y1 * S), mask)
    else:
        f, y0, passo = font(700, 20), 50, 28
    for i, r in enumerate(d.get("righe") or []):
        p.T(M, y0 + i * passo, r, f, WHITE)
    return p.fine()


def avviso(d):
    """Pioggia o raffiche in arrivo, sullo sfondo giallo scuro. d: tipo (pioggia|vento), tra_min,
    prob, fino, kmh, impegno (es. 'ALLENAMENTO 16:00') e consiglio (es. 'Ombrello!'), resta_min."""
    p = Page()
    p.RR(0, 4, W, 170, 0, AVVISO_BG)
    p.T(M, 18, tra(d.get("tra_min") or 0), f_lbl(), YEL)
    if d.get("tipo") == "vento":
        p.T(M, 54, "Vento forte", font(900, 32), WHITE)
        p.T(M, 94, f"Raffiche fino a {d.get('kmh', 0)} km/h", f_txt(), GREY)
        meteo_icona(p, "nuvole", 204, 42, 1.5)
    else:
        p.T(M, 54, "Pioggia", font(900, 34), WHITE)
        p.T(M, 94, f"Probabilità {d.get('prob', 0)}% · fino alle {d.get('fino', 0)}", f_txt(), GREY)
        meteo_icona(p, "pioggia", 200, 46, 1.6)
    if d.get("impegno"):
        p.L([(M, 112), (W - M, 112)], 1, AVVISO_LINE)
        p.T(M, 130, adatta(p, d["impegno"], f_lbl(), 220), f_lbl(), YEL)
        p.T(M, 152, d.get("consiglio") or "Occhio!", f_val(), WHITE)
    if d.get("resta_min"):
        p.riga(f"Avviso: resta {d['resta_min']} minuti", GREY)
    return p.fine()


def manca_poco(d):
    """Fino a quattro conti alla rovescia con una barra ciascuno. d: conti [{nome, giorni, totale}]."""
    p = Page()
    p.T(M, 14, "MANCA POCO", f_lbl(), YEL)
    y = 36
    for c in d.get("conti", [])[:4]:
        p.T(M, y, adatta(p, c["nome"], f_txt(), 150), f_txt(), WHITE)
        p.T(W - M, y, f"{c['giorni']} g", font(900, 13), WHITE, h="r")
        p.barra(M, W - M, y + 10, c["giorni"], c["totale"])
        y += 38
    if not d.get("conti"):
        p.T(M, 60, "Niente in programma", f_txt(), GREY)
    return p.fine()


def musica(d):
    """In riproduzione. d: titolo, artista, sorgente, copertina (immagine o None), pos, dur (secondi o
    None), battito (0..3, per l'equalizzatore), in_pausa, riga (impegno successivo)."""
    p = Page()
    p.T(M, 14, d.get("etichetta") or "IN CAMERA · ECHO", f_lbl(), YEL)
    cop, n = d.get("copertina"), 92
    if cop is not None:
        c = cop.convert("RGB").resize((n * S, n * S), Image.LANCZOS)
    else:
        c = Image.new("RGB", (n * S, n * S), TRACK)
        cd = ImageDraw.Draw(c)
        cd.ellipse([n * S * 0.28, n * S * 0.28, n * S * 0.72, n * S * 0.72], outline=GREY, width=3 * S)
    mask = Image.new("L", c.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, n * S - 1, n * S - 1], 6 * S, fill=255)
    p.paste(c, M, 26, mask)
    x = M + n + 10
    larg = W - M - x
    righe, _ok = a_capo(p, d.get("titolo") or "", font(900, 15), larg, 3)
    for i, r in enumerate(righe):
        p.T(x, 32 + i * 18, r, font(900, 15), WHITE)
    y = 32 + len(righe) * 18 + 6
    p.T(x, y, adatta(p, d.get("artista") or "", f_txt(), larg), f_txt(), GREY)
    if d.get("sorgente"):
        p.T(x, y + 18, adatta(p, str(d["sorgente"]).upper(), f_lbl(), larg), f_lbl(), GREY)
    b = int(d.get("battito") or 0)
    if d.get("in_pausa"):
        for i in range(2):
            p.RR(x + i * 8, 100, x + i * 8 + 4, 116, 1.5, YEL)
    else:
        for i, h in enumerate(((10, 16, 7), (15, 8, 13), (7, 12, 16), (13, 6, 10))[b % 4]):
            p.RR(x + i * 7, 116 - h, x + i * 7 + 4, 116, 1.5, YEL)
    pos, dur = d.get("pos"), d.get("dur")
    if pos is not None and dur:
        q = max(0.0, min(1.0, pos / dur))
        p.RR(M, 132, W - M, 136, 2, TRACK)
        p.RR(M, 132, M + (W - 2 * M) * q, 136, 2, YEL)
        p.E(M + (W - 2 * M) * q, 134, 4, 4, WHITE)
        p.T(M, 150, _mmss(pos), f_lbl(), GREY)
        p.T(W - M, 150, _mmss(dur), f_lbl(), GREY, h="r")
    p.L([(M, 164), (W - M, 164)], 1, LINE)
    if d.get("riga"):
        p.paste(palla(14 * S), M, 184 - 7)
        p.T(M + 20, 184, adatta(p, d["riga"], f_txt(), W - 2 * M - 20), f_txt(), WHITE)
    return p.fine()


def _mmss(s):
    s = max(0, int(s))
    return f"{s // 60}:{s % 60:02d}"


def testo(t, etichetta="MESSAGGIO"):
    """Un testo (una risposta in chat): etichetta gialla e righe grandi."""
    p = Page()
    p.T(M, 14, etichetta, f_lbl(), YEL)
    for px in (24, 20, 17):
        f = font(700, px)
        righe, ok = a_capo(p, t, f, W - 2 * M, 5 if px == 17 else 4 if px == 20 else 3)
        if ok:
            break
    for i, r in enumerate(righe):
        p.T(M, 52 + i * (px + 10), r, f, WHITE)
    return p.fine()


def foto(img):
    """Una foto a tutto schermo con un filo giallo ai bordi e gli angoli appena stondati."""
    p = Page()
    f = ImageOps.fit(img.convert("RGB"), (W * S, H * S), Image.LANCZOS, centering=(0.5, 0.45))
    mask = Image.new("L", f.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, W * S - 1, H * S - 1], 8 * S, fill=255)
    p.im.paste(f, (0, 0), mask)
    p.d.rounded_rectangle([S, S, W * S - 1 - S, H * S - 1 - S], 7 * S, outline=YEL, width=round(1.5 * S))
    return p.fine()


def render_photo(photo, sky="day", weather=None, frame=0, festa=None):
    """Le foto (anche quelle appena arrivate e quelle scelte da Home Assistant): a tutto schermo."""
    return foto(photo)


# ================================================================== notte
NOTTE_BG = (6, 8, 14)
NOTTE_ORA = (122, 98, 20)          # il giallo, spento
NOTTE_DIM = (62, 66, 82)


def render_night(now, font_path=None, extra=None):
    """Il quadrante della notte: ora grande nel giallo spento, data, luna vera con la sua fase,
    poche stelle e in fondo il primo impegno di domani. Colori bassi: non deve illuminare la stanza.
    Cambia una volta al minuto (due stelle brillano di piu' e cambiano con il minuto)."""
    usa_font(font_path)
    extra = extra or {}
    p = Page(NOTTE_BG)
    for i in range(H * S):                                  # un velo appena piu' chiaro in basso
        t = i / (H * S)
        p.d.line([(0, i), (W * S, i)], fill=(6 + int(4 * t), 8 + int(5 * t), 14 + int(10 * t)))
    import random
    rng = random.Random(7)
    stelle = [(rng.randint(10, W - 10), rng.randint(8, 70)) for _ in range(12)]
    brillano = random.Random(now.hour * 60 + now.minute).sample(range(len(stelle)), 2)
    for i, (x, y) in enumerate(stelle):
        if x < 150 and y > 20 or x > 180 and y < 44:
            continue                                         # non sopra l'ora, non sulla luna
        r = 2.0 if i in brillano else 1.0
        p.E(x, y, r, r, (110, 120, 150) if i in brillano else NOTTE_DIM)
        if i in brillano:
            p.L([(x - 4, y), (x + 4, y)], 0.8, NOTTE_DIM)
            p.L([(x, y - 4), (x, y + 4)], 0.8, NOTTE_DIM)
    f, nome, _ill = fase_luna(now)
    luna(p, 212, 28, 12, f)
    p.T(W / 2, 92, f"{now.hour:02d}:{now.minute:02d}", font(900, 64), NOTTE_ORA, h="c")
    data = f"{BREVI[now.weekday()].upper()} {now.day} {MESI[now.month - 1][:3].upper()}"
    p.T(W / 2, 132, data, font(700, 15), NOTTE_DIM, h="c")
    if extra.get("testo"):
        p.L([(M + 30, 154), (W - M - 30, 154)], 1, (24, 28, 38))
        p.T(W / 2, 172, extra.get("etichetta") or "DOMANI", font(700, 10), (92, 74, 18), h="c")
        p.T(W / 2, 188, adatta(p, extra["testo"], font(600, 13), 200), font(600, 13), NOTTE_DIM, h="c")
    return p.fine()


# ================================================================== interfaccia dei personaggi
def wrap(testo_, font_path=None):
    """Spezza un testo in pagine da leggere (come alessio.wrap): ogni pagina e' una stringa con al
    massimo ~90 caratteri, tagliata alle parole."""
    usa_font(font_path)
    out, cur = [], ""
    for w in str(testo_).split():
        if len(cur) + len(w) + 1 > 90 and cur:
            out.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        out.append(cur)
    return out or [""]


def render(mood="happy", sky="day", weather=None, text="", frame=0, talking=False, more=False, seed=7,
           font_path=None, festa=None, plane=None, **extra):
    """Una risposta in chat se c'e' (testo), altrimenti una pagina vuota."""
    usa_font(font_path)
    if text:
        return testo(text)
    return Page().fine()

