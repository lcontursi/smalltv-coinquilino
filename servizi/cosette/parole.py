"""Numeri, unita' e simboli scritti a parole: Pocket TTS le cifre le storpia ("21,5°" diventa una parola inventata)."""
import re

UNITA = ("zero uno due tre quattro cinque sei sette otto nove dieci undici dodici tredici quattordici quindici sedici "
         "diciassette diciotto diciannove").split()
DECINE = ["", "", *"venti trenta quaranta cinquanta sessanta settanta ottanta novanta".split()]
MISURE = {"km/h": ("chilometro all'ora", "chilometri all'ora"), "m/s": ("metro al secondo", "metri al secondo"),
          "kwh": ("chilowattora", "chilowattora"), "wh": ("wattora", "wattora"), "kw": ("chilowatt", "chilowatt"),
          "w": ("watt", "watt"), "mm": ("millimetro", "millimetri"), "cm": ("centimetro", "centimetri"),
          "km": ("chilometro", "chilometri"), "m": ("metro", "metri"), "kg": ("chilo", "chili"),
          "g": ("grammo", "grammi"),
          "l": ("litro", "litri"), "hpa": ("ettopascal", "ettopascal"),
          "ppm": ("parte per milione", "parti per milione"),
          "min": ("minuto", "minuti"), "h": ("ora", "ore"), "%": ("per cento", "per cento"), "€": ("euro", "euro"),
          "°c": ("grado", "gradi"), "°": ("grado", "gradi")}
FEMMINILI = {"h", "ppm"}
MESI = "gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre"
NUMERO = r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?"


def intero(n):
    """0-999.999.999 in lettere."""
    if n < 20:
        return UNITA[n]
    if n < 100:
        d, u = divmod(n, 10)
        t = DECINE[d]
        return t if not u else (t[:-1] if u in (1, 8) else t) + ("tré" if u == 3 else UNITA[u])
    if n < 1000:
        c, r = divmod(n, 100)
        return ("" if c == 1 else UNITA[c]) + "cento" + (intero(r) if r else "")
    if n < 10 ** 6:
        m, r = divmod(n, 1000)
        return ("mille" if m == 1 else intero(m).replace("tré", "tre") + "mila") + (intero(r) if r else "")
    m, r = divmod(n, 10 ** 6)
    return ("un milione" if m == 1 else intero(m) + " milioni") + (" " + intero(r) if r else "")


def cifre(s):
    return " ".join(UNITA[int(c)] for c in s)


def numero(s):
    """"1.250" e "21,5" all'italiana; "21.5" col punto decimale."""
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", s):
        s = s.replace(".", "")
    sano, _, resto = s.replace(".", ",").partition(",")
    if len(sano) > 9 or (len(sano) > 1 and sano[0] == "0"):   # telefoni e codici: una cifra alla volta
        testa = cifre(sano)
    else:
        testa = intero(int(sano))
    resto = resto.rstrip("0")
    if not resto:
        return testa
    return f"{testa} virgola {cifre(resto) if resto[0] == '0' or len(resto) > 2 else intero(int(resto))}"


def ora(m):
    h, minuti = int(m[1]), int(m[2])
    if h > 24 or minuti > 59:
        return m[0]
    dopo = "" if not minuti else " e un minuto" if minuti == 1 else " e " + intero(minuti)
    return ("una" if h == 1 else intero(h)) + dopo


def misura(m):
    meno, n, u = m[1], m[2], m[3].lower()
    uno = n == "1"
    testa = ("una" if u in FEMMINILI else "un") if uno and u not in "%€" else numero(n)
    if uno and u == "h":
        return "un'ora"
    return f"{'meno ' if meno else ''}{testa} {MISURE[u][0 if uno else 1]}"


def a_parole(t):
    """Il testo come va letto ad alta voce."""
    t = re.sub(r"[\U0001F000-\U0001FAFF\u2190-\u21FF\u2600-\u27BF\uFE0F\u200D*_#`]", " ", t)
    t = t.replace("−", "-").replace("…", "...").replace("&", " e ").replace("º", "°")
    t = re.sub(r"€\s*(" + NUMERO + ")", r"\1 €", t)
    t = re.sub(r"(?<![\d.,])((?:\d{1,3}\.)*\d{1,3}|\d+),(\d\d)\s?€",
               lambda m: numero(m[1]) + " euro" + (f" e {intero(int(m[2]))}" if int(m[2]) else ""), t)
    t = re.sub(r"\b(\d{1,2}):(\d{2})\b(?!:)", ora, t)
    t = re.sub(r"\b1°?(?= (?:" + MESI + r")\b)", "primo", t, flags=re.I)
    nomi = "|".join(re.escape(u) for u in sorted(MISURE, key=len, reverse=True))
    t = re.sub(r"(?:(?<![\w.,])(-)\s?)?(?<![\w.,])(" + NUMERO + r")\s?(" + nomi + r")(?![\w/])", misura, t, flags=re.I)
    # sigle e voli, una cifra alla volta
    t = re.sub(r"(?<=[A-Za-z])(?:-?\d+)+|\d+(?=[A-Za-z])", lambda m: f" {cifre(m[0].replace('-', ''))} ", t)
    t = re.sub(r"(?<![\w.,])-(?=\d)", "meno ", t)
    t = re.sub(NUMERO, lambda m: numero(m[0]), t)
    t = t.replace("%", " per cento").replace("°", " gradi").replace("€", " euro")
    return re.sub(r"\s+([,.;:!?])", r"\1", re.sub(r"\s+", " ", t)).strip()
