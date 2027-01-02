"""Il repo e' pubblico: nessun file deve contenere indirizzi, chiavi o email di una casa vera.

Chi vuole aggiunge le sue parole (nomi, rete, oggetti) in personali.txt, una per riga: git lo ignora.
"""
import re
import subprocess
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parent.parent
FINTI = {"192.168.1.10", "192.168.1.50", "192.168.1.51", "192.168.1.60", "192.168.4.1", "10.0.0.47", "10.9.8.7",
         "10.9.80.7"}                                    # esempi, e la rete che la scheda apre da sola
CERCA = {
    "un indirizzo di rete": re.compile(r"(?<![\d.])(?:192\.168|10\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}"
                                       r"(?![\d.]*\d)"),
    "un indirizzo di scheda": re.compile(r"(?<![0-9A-Fa-f:])(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}(?![0-9A-Fa-f:])"),
    "una chiave": re.compile(r"sk-ant-[\w-]{24,}|\beyJ[\w-]{20,}\.[\w-]{10,}|\b\d{8,10}:AA[\w-]{30,}"),
    "una email": re.compile(r"\b[\w.+-]+@(?![\w.-]*\bexample\b)[A-Za-z0-9-]+\.(?:it|com|net|org|eu)\b"),
}
AMMESSI = FINTI | {"1a:2b:3c:4d:5e:6f", "noreply@anthropic.com"}


def trova(testo, parole=()):
    male = [che for che, r in CERCA.items() if any(m[0] not in AMMESSI for m in r.finditer(testo))]
    return male + [f"riga {n} di personali.txt" for n, p in enumerate(parole, 1)
                   if re.search(rf"(?<!\w){re.escape(p)}(?!\w)", testo, re.I)]


def test_niente_dati_personali():
    try:
        r = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=RADICE, capture_output=True,
                           check=True)
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("non e' una copia di git")
    mie = RADICE / "personali.txt"
    parole = [p.strip() for p in mie.read_text(encoding="utf-8-sig").splitlines() if p.strip()] if mie.exists() else []
    male = []
    for nome in filter(None, r.stdout.decode("utf-8").split("\0")):
        f = RADICE / nome
        if f.is_file():
            male += [f"{nome}: {x}" for x in trova(f.read_bytes().decode("utf-8", "ignore"), parole)]
    assert not male, "da togliere prima di pubblicare:\n" + "\n".join(male)     # dice dove, non che cosa


def test_li_riconosce():
    assert trova("http://192.168." + "7.20:8123") == ["un indirizzo di rete"]
    assert trova("aa:bb:cc:" + "dd:ee:01") == ["un indirizzo di scheda"]
    assert trova("sk-ant-" + "x" * 30) == ["una chiave"]
    assert trova("mario.rossi@" + "gmail.com") == ["una email"]
    assert trova("la casa dei Bianchi", ["Verdi", "bianchi"]) == ["riga 2 di personali.txt"]
    assert trova("192.168.1.50, versione 10.2.3, mario@example.com, Bianchini", ["bianchi"]) == []
