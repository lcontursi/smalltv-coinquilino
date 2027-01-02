"""Scrive src/alessio/icone.h: le icone della barra e delle impostazioni come spezzate.

Sono quelle di SEGNI in simulatore/web/scena.js.

Si rilancia solo se cambiano le icone: `python firmware/freenove/icone.py`.
"""

import math
import re
from pathlib import Path

QUI = Path(__file__).parent
NOMI = ["settimana", "casa", "musica", "altro", "voce", "muta", "sole", "luna", "radio", "parlagli"]


def arco(x0, y0, rx, ry, grande, verso, x1, y1):
    """Un arco SVG senza rotazione, a passi di circa 15 gradi."""
    dx, dy = (x0 - x1) / 2, (y0 - y1) / 2
    k = (dx / rx) ** 2 + (dy / ry) ** 2
    if k > 1:
        rx, ry = rx * math.sqrt(k), ry * math.sqrt(k)
    a, b = (rx * dy) ** 2, (ry * dx) ** 2
    q = math.sqrt(max(0, ((rx * ry) ** 2 - a - b) / (a + b))) * (-1 if grande == verso else 1)
    u, v = q * rx * dy / ry, -q * ry * dx / rx
    cx, cy = u + (x0 + x1) / 2, v + (y0 + y1) / 2
    da, al = math.atan2((dy - v) / ry, (dx - u) / rx), math.atan2((-dy - v) / ry, (-dx - u) / rx)
    giro = al - da
    if verso and giro < 0:
        giro += math.tau
    if not verso and giro > 0:
        giro -= math.tau
    n = max(2, math.ceil(abs(giro) / (math.pi / 12)))
    return [(cx + rx * math.cos(da + giro * i / n), cy + ry * math.sin(da + giro * i / n)) for i in range(1, n + 1)]


def spezzate(testo):
    """I contorni di un tracciato con i soli comandi M L H V C A Z, in maiuscolo."""
    fuori, x, y = [], 0.0, 0.0
    for com, resto in re.findall(r"([A-Za-z])([^A-Za-z]*)", testo):
        n = [float(v) for v in re.findall(r"-?\d*\.?\d+", resto)]
        if com == "Z":
            continue
        passo = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "A": 7}[com]
        if not n or len(n) % passo:
            raise ValueError(f"tracciato non previsto: {com}{resto}")
        for i in range(0, len(n), passo):
            p = n[i : i + passo]
            if com == "M" and i == 0:
                fuori.append([])
            if com == "C":
                for j in range(1, 9):
                    t, s = j / 8, 1 - j / 8
                    pesi = (s**3, 3 * s * s * t, 3 * s * t * t, t**3)
                    punto = [sum(w * v for w, v in zip(pesi, q, strict=True)) for q in ((x, *p[::2]), (y, *p[1::2]))]
                    fuori[-1].append(tuple(punto))
            elif com == "A":
                fuori[-1] += arco(x, y, p[0], p[1], p[3], p[4], p[5], p[6])
            else:
                fuori[-1].append((p[0], y) if com == "H" else (x, p[0]) if com == "V" else (p[0], p[1]))
            x, y = fuori[-1][-1]
    return fuori


def main():
    js = (QUI / "../../simulatore/web/scena.js").read_text(encoding="utf-8")
    segni = dict(re.findall(r"(\w+): '(M[^']+)'", js[js.index("const SEGNI") :]))
    righe = [
        "// Fatto da icone.py: non si cambia a mano. Material Design Icons, licenza Apache 2.0.",
        "// Decimi di un quadrato di 24; 255 = comincia un altro contorno.",
        "#pragma once",
        "#include <stdint.h>",
    ]
    for nome in NOMI:
        dati = []
        for i, c in enumerate(spezzate(segni[nome])):
            dati += ([255] if i else []) + [min(240, max(0, round(v * 10))) for p in c for v in p]
        righe.append(f"static const uint8_t I_{nome.upper()}[] = {{{', '.join(map(str, dati))}}};")
    (QUI / "src/alessio/icone.h").write_text("\n".join(righe) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
