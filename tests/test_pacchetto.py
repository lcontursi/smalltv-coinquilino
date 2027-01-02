"""Il pacchetto per chi riceve la scheda: si ferma se dentro c'e' qualcosa di personale."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "firmware", "freenove"))
import pacchetto  # noqa: E402


def test_trova_quello_che_non_deve_uscire(tmp_path):
    (tmp_path / "a.bin").write_bytes(b"\0\1C:/Us" + b"ers/mario/.platformio\0")
    (tmp_path / "b.txt").write_text("vai su 10.9.8.7 adesso", encoding="utf-8")
    (tmp_path / "c.txt").write_text("rossini e 10.9.80.7", encoding="utf-8")
    assert pacchetto.controlla(tmp_path, ["10.9.8", "rossi"]) == [("a.bin", "una cartella personale"),
                                                                  ("b.txt", "parola vietata n. 1")]


def test_non_scrive_sopra_e_non_parte_incompleto(tmp_path, monkeypatch):
    f = tmp_path / "i.md"
    f.write_text("**[MANCA: il resto]**", encoding="utf-8")
    for cartella in (tmp_path, tmp_path / "nuova", pacchetto.RADICE / "dentro"):
        monkeypatch.setattr(sys, "argv", ["pacchetto.py", str(cartella), "--istruzioni", str(f)])
        with pytest.raises(SystemExit, match="niente"):
            pacchetto.main()
    assert [x.name for x in tmp_path.iterdir()] == ["i.md"] and not (pacchetto.RADICE / "dentro").exists()
