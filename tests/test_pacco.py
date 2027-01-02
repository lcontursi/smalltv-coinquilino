"""Le frasi registrate per la scheda con solo internet: nomi, formato e compressione, senza la voce vera."""
import pathlib
import re
import struct
import sys

import pytest

np = pytest.importorskip("numpy")
RADICE = pathlib.Path(__file__).parents[1]
sys.path.insert(0, str(RADICE / "servizi" / "cosette"))
import pacco  # noqa: E402


def espandi(b, n):
    """Lo stesso conto di scompatta() in sola.cpp."""
    p = i = 0
    out = []
    for k in range(n):
        c, s = b[k // 2] >> (k % 2 * 4) & 15, pacco.PASSI[i]
        e = (s >> 3) + (s if c & 4 else 0) + (s >> 1 if c & 2 else 0) + (s >> 2 if c & 1 else 0)
        p = max(-32768, min(32767, p - e if c & 8 else p + e))
        i = max(0, min(88, i + pacco.SALTI[c & 7]))
        out.append(p)
    return np.array(out)


def test_la_compressione_torna_indietro():
    t = np.arange(8001) / pacco.HZ
    x = (np.sin(2 * np.pi * 300 * t) * 9000 + np.sin(2 * np.pi * 1700 * t) * 3000).astype("<i2")
    b = pacco.comprimi(x)
    y = espandi(b, len(x))
    assert len(b) == 4001 and np.sqrt(((x - y)[200:] ** 2.0).mean()) < 400


def test_le_tabelle_sono_le_stesse_del_firmware():
    cpp = (RADICE / "firmware/freenove/src/alessio/sola.cpp").read_text(encoding="utf-8")
    for nome, mia in (("PASSI", pacco.PASSI), ("SALTI", pacco.SALTI)):
        assert [int(n) for n in re.search(nome + r"\[\] = \{([^}]*)\}", cpp)[1].split(",")] == mia


def test_ogni_frase_che_il_firmware_chiede_esiste():
    cpp = (RADICE / "firmware/freenove/src/alessio/sola.cpp").read_text(encoding="utf-8")
    f = pacco.frasi("Mario")
    chieste = {"ciao", "giorno", "sera", "natale", "anno", "vento_oggi", "vento_domani", "gelo", "caldo", "freddo"}
    assert all(f'"{k}"' in cpp for k in chieste)
    resto = {f"{g}_{c}" for g in ("oggi", "domani") for c in "snptg"} | {f"{q}_{n}" for q in ("ora", "max")
                                                                         for n in range(-12, 44)}
    assert set(f) == chieste | resto
    assert f["ora_1"] == "Adesso c'è un grado." and pacco.frasi("")["ciao"] == "Ciao!"
    assert pacco.a_voce(f["max_1"]) == "La massima è di un grado."
    assert pacco.a_voce(f["max_-3"]) == "La massima è di meno tre gradi."


def test_il_pacco():
    x = np.zeros(101, "<i2")
    b = pacco.scrivi_pacco({"ciao": ("Ciao, è qui!", x)}, [(2, 1, b"abcd")])
    assert b[:4] == b"ALP1" and struct.unpack_from("<I", b, 4) == (2,)
    nome, tipo, testo, misura, dove, byte = struct.unpack_from("<16sHHIII", b, 8)
    assert nome.rstrip(b"\0") == b"ciao" and (tipo, misura, byte) == (1, 101, 51)
    assert b[dove:dove + testo].decode() == "Ciao, è qui!" and dove + testo + byte + 4 == len(b)
    nome, tipo, testo, misura, dove, byte = struct.unpack_from("<16sHHIII", b, 40)
    assert (tipo, misura, b[dove:dove + byte]) == (2, 2 << 16 | 1, b"abcd")


def test_stringi_toglie_il_silenzio():
    hz = 24000
    x = np.concatenate([np.zeros(hz), np.sin(np.arange(hz) * .05) * .2, np.zeros(hz)])
    y = pacco.stringi(x, hz)
    assert abs(len(y) / pacco.HZ - 1.15) < .05 and abs(y).max() < 32000
