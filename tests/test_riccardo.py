"""Il servizio della voce di riserva: il protocollo Wyoming, senza Piper e senza rete fuori da questo PC."""
import importlib.util
import pathlib
import socket
import threading

import pytest

spec = importlib.util.spec_from_file_location(
    "riccardo", pathlib.Path(__file__).parents[1] / "servizi" / "riccardo" / "riccardo.py")
riccardo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(riccardo)


@pytest.fixture
def chiedi():
    def voce(testo):
        if testo == "guasto":
            raise RuntimeError("no")
        return b"ab" * 10000
    s = riccardo.Servizio(("127.0.0.1", 0), voce)
    threading.Thread(target=s.serve_forever, daemon=True).start()

    def fai(tipo, dati=None, grezzo=None):
        with socket.create_connection(s.server_address, 5) as c, c.makefile("rwb") as f:
            if grezzo is None:
                riccardo.scrivi(f, tipo, dati)
            else:
                f.write(grezzo)
                f.flush()
            c.shutdown(socket.SHUT_WR)
            return f.read()
    yield fai
    s.shutdown()
    s.server_close()


def test_si_presenta(chiedi):
    r = chiedi("describe")
    assert b'"info"' in r and b"riccardo-ragazzino" in r and b"it-IT" in r


def test_parla(chiedi):
    r = chiedi("synthesize", {"text": "Ciao", "voice": {"name": "x"}})
    assert r.count(b'"audio-chunk"') == 3 and r.count(b"ab") == 10000
    assert r.index(b'"audio-start"') < r.index(b'"audio-chunk"') < r.index(b'"audio-stop"')


def test_frase_vuota_e_guasto(chiedi):
    assert b'"audio-chunk"' not in chiedi("synthesize", {"text": "  "})
    assert b'"error"' in chiedi("synthesize", {"text": "guasto"})


def test_chi_parla_male_non_lo_ferma(chiedi):
    for g in (b"ciao\n", b"[1]\n", b'{"type":"synthesize","data_length":999999999}\n', b'{"data_length":"x"}\n'):
        assert chiedi("", grezzo=g) == b""
    assert b'"info"' in chiedi("describe")
